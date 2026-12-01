# Completion budget for the independent distance control

The fresh-inflater control specified in MATCHED-DISTANCE.md reached its
60-second deadline at all three centers for `dickens-30k-7zip`, trial 1.
It had tested 162,596, 159,950 and 196,922 of the 236,241 masks per center.
These partial runs are retained. The input, decoder and acceptance rules
are fixed. Repeat all three complete, unpruned enumerations from scratch
with three CPU workers and a 180-second wall-clock limit per center.
For the check to complete, each enumeration must visit all 236,241 masks
and return the same status and plaintext set as its corresponding
optimized run.
