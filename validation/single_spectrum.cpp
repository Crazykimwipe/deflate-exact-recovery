// Export the exact one-bit spectrum around a clean, fixed-length source.
#include "../zipcert.cpp"
#include <iostream>
#include <iterator>

static void word(uint32_t value) {
    for (int i=0;i<4;++i) std::cout.put(char((value>>(8*i))&255));
}

int main(int argc,char** argv) {
    if (argc!=2) return 2;
    std::vector<uint8_t> raw(std::istreambuf_iterator<char>(std::cin),{});
    int size=std::stoi(argv[1]);
    if (raw.size()>640*1024 || size<0 || size>4*1024*1024) return 2;
    uint64_t stats[12]{};
    zipcert::Solver solver(raw.data(),int(raw.size()),size,0,86400,stats);
    zipcert::SingleSpectrum values;
    solver.spectrum=&values;
    if (!solver.single_edit()) return 1;
    for (auto [bit,syndrome]:values.changed) { word(bit); word(syndrome); }
    return std::cout ? 0 : 2;
}
