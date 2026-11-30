CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17
SOURCES = zipcert.cpp deflate_tokens.hpp layout_crc.inc

zipcert.so: $(SOURCES)
	$(CXX) $(CXXFLAGS) -fPIC -shared zipcert.cpp -lz -o $@

# Native MinGW, or cross-build on Linux with CXX=x86_64-w64-mingw32-g++.
zipcert.dll: $(SOURCES)
	$(CXX) $(CXXFLAGS) -shared -static -s zipcert.cpp -lz -o $@

test: zipcert.so
	python3 check.py --deep
	python3 check_archive.py

.PHONY: test
