#!/bin/sh
# Test the flipped archives with independent integrity checkers.
# usage: sh examples/undetected/check_tools.sh NAME   (run from the repository root)
set -u
d=examples/undetected
n=$1
member=$(python3 -c "import json;print(json.load(open('$d/$n.json'))['member'])")
orig=$(python3 -c "import json;print(json.load(open('$d/$n.json'))['sha256_original'])")
echo "## $n   original sha256 $orig"
echo "### Info-ZIP: unzip -t"
unzip -t "$d/$n-flipped.zip"; echo "exit $?"
echo "### Info-ZIP: unzip -p | sha256sum"
unzip -p "$d/$n-flipped.zip" "$member" | sha256sum
echo "### Python: python3 -m zipfile -t"
python3 -m zipfile -t "$d/$n-flipped.zip"; echo "exit $?"
echo "### GNU gzip -t (same DEFLATE stream in a gzip member)"
gzip -tv "$d/$n-flipped.gz"; echo "exit $?"
echo "### GNU gzip -dc | sha256sum"
gzip -dc "$d/$n-flipped.gz" | sha256sum
echo "### bsdtar (libarchive) -xO | sha256sum"
if command -v bsdtar >/dev/null; then bsdtar -xOf "$d/$n-flipped.zip" | sha256sum; echo "exit $?"; else echo "bsdtar not installed"; fi
echo "### versions"
unzip -v | head -1; python3 --version; gzip --version | head -1
