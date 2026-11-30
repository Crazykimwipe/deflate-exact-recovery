"""Measure the declared and emitted code-length counts in a first dynamic block."""
from extra_distance import Reader, tree, symbol


def dynamic_count(data):
    reader = Reader(data)
    reader.take(1)
    if reader.take(2) != 2:
        raise ValueError("expected a dynamic first block")
    total = 258 + reader.take(5) + reader.take(5)
    nc = 4 + reader.take(4)
    widths = [0]*19
    order = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]
    for k in order[:nc]:
        widths[k] = reader.take(3)
    codes = tree(widths, singleton=False)
    count = 0
    while count < total:
        k = symbol(reader, codes)
        count += (1 if k < 16 else
                  3 + reader.take(2) if k == 16 else
                  3 + reader.take(3) if k == 17 else 11 + reader.take(7))
    return total, count
