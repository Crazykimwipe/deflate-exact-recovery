"""Trace token fields in a previously validated raw DEFLATE payload."""
from extra_distance import DISTANCE_BASES, LENGTH_BASES, Reader, dynamic, symbol, tree


def token_trace(raw):
    reader = Reader(raw)
    blocks = []
    while True:
        start = reader.pos
        final, kind = reader.take(1), reader.take(2)
        tables = None
        tokens = []
        if kind == 0:
            reader.pos = (reader.pos + 7) // 8 * 8
            length, inverse = reader.take(16), reader.take(16)
            assert inverse == 65535 - length
            body = reader.pos
            reader.pos += 8 * length
            tokens.append((body, reader.pos, "stored", length, 0))
        else:
            assert kind in (1, 2)
            if kind == 1:
                literals, distances = tree([8]*144 + [9]*112 + [7]*24 + [8]*8), tree([5]*32)
            else:
                literals, distances = dynamic(reader)
            tables = literals, distances
            body = reader.pos
            while True:
                beginning = reader.pos
                value = symbol(reader, literals)
                if value == 256:
                    tokens.append((beginning, reader.pos, "eob", 0, 0))
                    break
                if value < 256:
                    tokens.append((beginning, reader.pos, "literal", value, 0))
                else:
                    i = value - 257
                    length = LENGTH_BASES[i] + reader.take(0 if i == 28 else max(0, i // 4 - 1))
                    j = symbol(reader, distances)
                    distance = DISTANCE_BASES[j] + reader.take(max(0, j // 2 - 1))
                    tokens.append((beginning, reader.pos, "copy", length, distance))
        blocks.append(((start, body, reader.pos, kind), tables, tokens))
        if final:
            assert (reader.pos + 7) // 8 == len(raw)
            return blocks
