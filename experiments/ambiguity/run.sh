#!/bin/sh
# Reproduces experiments/ambiguity/sweep.jsonl (run from the repository root).
set -e
P=experiments/dmin/inputs/_pydecimal.py
OUT=experiments/ambiguity/sweep.jsonl
rm -f "$OUT"
python3 experiments/ambiguity/sweep.py "$OUT" --trials 30 \
  $P:4800 $P:9600 $P:19200 $P:38400 $P:76800 $P:153600 $P
python3 experiments/ambiguity/sweep.py "$OUT" --trials 10 packers/originals/pdf
