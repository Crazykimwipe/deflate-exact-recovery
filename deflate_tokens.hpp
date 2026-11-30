#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

namespace zipcert {

// The caller supplies four zero lookahead bytes. Reads past the logical end
// can fill a lookup index, but may never supply a consumed bit.
struct Bits {
    const uint8_t* bytes;
    int end;
    unsigned peek(int pos, int width) const {
        const uint8_t* p = bytes + pos / 8;
        unsigned word = p[0] | (unsigned(p[1]) << 8) | (unsigned(p[2]) << 16);
        return (word >> (pos % 8)) & ((1u << width) - 1);
    }
    int take(int& pos, int width) const {
        if (width > end - pos) { pos = end; return -1; }
        int value = int(peek(pos, width));
        pos += width;
        return value;
    }
};

struct Code { uint16_t symbol = 0; uint8_t length = 0; };
struct Alphabet {
    int width = 0;
    std::vector<Code> lookup;

    bool build(const std::vector<int>& lengths, bool singleton=true, bool empty=false) {
        std::array<int, 16> count{}, next{};
        width = 0;
        for (int n : lengths) {
            if (n < 0 || n > 15) return false;
            if (n) { ++count[n]; width = std::max(width, n); }
        }
        for (int n = 1; n <= width; ++n) {
            next[n] = (next[n-1] + count[n-1]) * 2;
            if (next[n] + count[n] > (1 << n)) return false;
        }
        if (!width && !empty) return false;
        if (width && next[width]+count[width]!=(1<<width) && !(singleton && width==1)) return false;
        lookup.assign(size_t(1) << width, {});
        for (int sym = 0; sym < int(lengths.size()); ++sym) {
            const int n = lengths[sym];
            if (!n) continue;
            int code = next[n]++, reversed = 0;
            for (int i = 0; i < n; ++i) reversed = 2 * reversed + ((code >> i) & 1);
            for (int i = reversed; i < int(lookup.size()); i += 1 << n)
                lookup[i] = {uint16_t(sym), uint8_t(n)};
        }
        return true;
    }
    int read(Bits input, int& pos) const {
        const Code c = lookup[input.peek(pos, width)];
        if (c.length && c.length <= input.end - pos) {
            pos += c.length;
            return c.symbol;
        }
        // A missing code may depend on any of the inspected prefix bits.
        pos = std::min(input.end, pos + width);
        return -1;
    }
};

struct Token {
    int end, count, value;
    // count: -1 invalid, 0 EOB, 1 literal, >=3 copy. value: byte or distance.
};

struct Tables {
    Alphabet literals, distances;

    bool load(Bits input, bool fixed, int& pos) {
        if (fixed) {
            std::vector<int> ll(288, 8);
            std::fill(ll.begin()+144, ll.begin()+256, 9);
            std::fill(ll.begin()+256, ll.begin()+280, 7);
            return literals.build(ll) && distances.build(std::vector<int>(32, 5));
        }
        const int nl = input.take(pos, 5), nd = input.take(pos, 5), nc = input.take(pos, 4);
        if (nl < 0 || nl>29 || nd < 0 || nc < 0) return false;
        constexpr int order[] = {16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15};
        std::vector<int> cl(19), lengths;
        for (int i=0; i<nc+4; ++i) cl[order[i]] = input.take(pos, 3);
        Alphabet codes;
        if (!codes.build(cl,false)) return false;
        const int split = nl+257, total = split+nd+1;
        while (int(lengths.size()) < total) {
            int sym = codes.read(input, pos);
            if (sym < 0) return false;
            if (sym < 16) { lengths.push_back(sym); continue; }
            if (sym == 16 && lengths.empty()) return false;
            int n = input.take(pos, sym == 16 ? 2 : sym == 17 ? 3 : 7);
            if (n < 0) return false;
            n += sym == 18 ? 11 : 3;
            if (int(lengths.size())+n > total) return false;
            const int v = sym == 16 ? lengths.back() : 0;
            lengths.insert(lengths.end(), n, v);
        }
        return lengths[256]!=0 && literals.build({lengths.begin(), lengths.begin()+split}) &&
               distances.build({lengths.begin()+split, lengths.end()},true,true);
    }

    Token read(Bits input, int pos) const {
        int symbol = literals.read(input, pos);
        if (symbol < 0 || symbol > 285) return {pos,-1,0};
        if (symbol < 256) return {pos,1,symbol};
        if (symbol == 256) return {pos,0,0};
        constexpr int base[] = {3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,
                                35,43,51,59,67,83,99,115,131,163,195,227,258};
        const int index = symbol-257;
        const int le = index == 28 ? 0 : std::max(0, index/4-1);
        const int more = input.take(pos, le);
        if (more < 0) return {pos,-1,0};
        const int d = distances.read(input, pos);
        if (d < 0 || d > 29) return {pos,-1,0};
        const int de = std::max(0, d/2-1);
        const int low = input.take(pos, de);
        if (low < 0) return {pos,-1,0};
        const int distance = d < 4 ? d+1 : 1+((2+d%2)<<de);
        return {pos,base[index]+more,distance+low};
    }
};

} // namespace zipcert
