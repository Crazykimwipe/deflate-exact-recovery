#pragma once
#include "deflate_tokens.hpp"
#include <zlib.h>

namespace zipcert {

struct LiteralEdit {
    int bit, root;
    uint8_t delta;
    uint32_t syndrome = 0;
};

// Trace one exact-length parse. Every output position inherits the index of
// its literal root, including overlapping copies and references across blocks.
struct LiteralRoots {
    std::vector<LiteralEdit> edits;
    std::vector<int> block_ends;
    std::vector<int> root_positions;
    int blocks = 0, cross_block_bytes = 0;

    template<class Poll>
    bool build(Bits input, int size, Poll poll) {
        using Columns = std::array<uint32_t,8>;
        std::vector<int> roots;
        std::vector<Columns> weights;
        int pos = 0;
        for (;;) {
            poll();
            int flags = input.take(pos,3);
            if (flags < 0 || (flags >> 1) == 3) return false;
            ++blocks;
            const int block_start = int(roots.size());
            if ((flags >> 1) == 0) {
                pos = (pos+7) & ~7;
                int n = input.take(pos,16), inverse = input.take(pos,16);
                if (n < 0 || inverse != 65535-n || n > size-block_start ||
                    n > (input.end-pos)/8) return false;
                for (int i=0; i<n; ++i, pos+=8) {
                    poll();
                    int root = int(weights.size());
                    for (int b=0; b<8; ++b)
                        edits.push_back({pos+b,root,uint8_t(1u<<b)});
                    root_positions.push_back(int(roots.size()));
                    weights.push_back({});
                    roots.push_back(root);
                }
            } else {
                Tables tables;
                if (!tables.load(input,(flags >> 1)==1,pos)) return false;
                for (;;) {
                    poll();
                    int begin = pos;
                    Token token = tables.read(input,pos);
                    pos = token.end;
                    if (token.count == 0) break;
                    int written = int(roots.size());
                    if (token.count < 0 || token.count > size-written) return false;
                    if (token.count == 1) {
                        int root = int(weights.size());
                        auto& alphabet = tables.literals;
                        unsigned code = input.peek(begin,alphabet.width);
                        auto before = edits.size();
                        for (int b=0; b<pos-begin; ++b) {
                            Code alt = alphabet.lookup[code ^ (1u<<b)];
                            if (alt.length == pos-begin && alt.symbol < 256)
                                edits.push_back({begin+b,root,uint8_t(token.value ^ alt.symbol)});
                        }
                        if (edits.size()==before) roots.push_back(-1);
                        else {
                            root_positions.push_back(int(roots.size()));
                            weights.push_back({});
                            roots.push_back(root);
                        }
                    } else {
                        if (token.value > written) return false;
                        for (int j=0; j<token.count; ++j) {
                            int from = written+j-token.value;
                            cross_block_bytes += from < block_start;
                            int root = roots[from];
                            roots.push_back(root);
                        }
                    }
                }
            }
            block_ends.push_back(pos);
            if (flags & 1) break;
        }
        if ((pos+7)/8 != input.end/8 || int(roots.size()) != size) return false;
        Columns column{};
        uint8_t zero = 0;
        for (int b=0; b<8; ++b) {
            uint8_t one = uint8_t(1u<<b);
            column[b] = uint32_t(crc32(0,&one,1) ^ crc32(0,&zero,1));
        }
        const auto* table = get_crc_table();
        for (int i=size-1; i>=0; --i) {
            poll();
            int root = roots[i];
            for (int b=0; b<8; ++b) {
                uint32_t w = column[b];
                if (root >= 0) weights[root][b] ^= w;
                column[b] = uint32_t(table[w & 255]) ^ (w>>8);
            }
        }
        for (auto& e : edits) {
            poll();
            for (int b=0; b<8; ++b)
                if (e.delta & (1u<<b)) e.syndrome ^= weights[e.root][b];
        }
        return true;
    }
};

} // namespace zipcert
