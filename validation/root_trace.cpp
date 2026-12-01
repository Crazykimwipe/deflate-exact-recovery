// Export a fixed parse's literal-edit syndromes to the corpus experiment.
#include "../literal_roots.hpp"
#include <iostream>
#include <iterator>
#include <string>

static void word(uint32_t x) {
    for (unsigned i=0; i<4; ++i) std::cout.put(char((x>>(8*i))&255));
}

int main(int argc, char** argv) {
    if (argc!=2) return 2;
    std::vector<uint8_t> raw(std::istreambuf_iterator<char>(std::cin),{});
    if (raw.size()>64*1024*1024) return 2;
    int bits = int(raw.size())*8, size = std::stoi(argv[1]);
    if (size<0 || size>64*1024*1024) return 2;
    raw.resize(raw.size()+4);
    zipcert::LiteralRoots trace;
    if (!trace.build({raw.data(),bits},size,[]{})) return 1;
    word(trace.blocks);
    word(trace.cross_block_bytes);
    for (int end : trace.block_ends) word(end);
    for (const auto& e : trace.edits) {
        word(e.bit);
        word(e.root);
        word(e.syndrome);
    }
    return std::cout ? 0 : 2;
}
