"""Certify absolute output byte values after a known raw-DEFLATE erasure."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

from crc_projection import project
from deflate import Bits, Invalid, Short, emit, prefix, stored_expressions, token


def b64(raw):
    return base64.b64encode(raw).decode("ascii")


def pack(left, gap, right, size, crc):
    return {"format": "deflate-erasure-1", "left": b64(left), "gap": gap,
            "right": b64(right), "size": size, "crc32": "%08x" % crc}


def unpack(req):
    if set(req) != {"format", "left", "gap", "right", "size", "crc32"} or req["format"] != "deflate-erasure-1":
        raise ValueError("expected a deflate-erasure-1 request")
    gap, n = req["gap"], req["size"]
    if type(gap) is not int or gap < 1 or type(n) is not int or n < 0:
        raise ValueError("invalid gap or size")
    crc = int(req["crc32"], 16)
    if len(req["crc32"]) != 8 or not 0 <= crc < 2 ** 32:
        raise ValueError("CRC must have eight hex digits")
    left, right = (base64.b64decode(req[k], validate=True) for k in ("left", "right"))
    return left, gap, right, n, crc


def digest(req):
    data = json.dumps(req, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def spans(values):
    result, start = [], 0
    for i in range(len(values) + 1):
        if i == len(values) or values[i] < 0:
            if i > start:
                result.append([start, b64(bytes(values[start:i]))])
            start = i + 1
    return result


def as_values(runs, size):
    data, last = [-1] * size, 0
    for start, encoded in runs:
        raw = base64.b64decode(encoded, validate=True)
        if not raw or not last <= start < start + len(raw) <= size:
            raise ValueError("invalid certified span")
        last = start + len(raw)
        data[start:last] = raw
    return data


def suffix_paths(right, trees, n, p):
    """Share deterministic suffix syntax. totals[pos]=(remaining output, required history)."""
    reader, nodes, totals = Bits(right), {}, {}
    for phase in range(min(48, len(right) * 8)):
        pos, path = phase, []
        while pos not in totals:
            reader.pos = pos
            try:
                length, arg = token(reader, trees)
            except (Short, Invalid):
                totals[pos] = None
                break
            if length == 0:
                totals[pos] = (0, 0) if (reader.pos + 7) // 8 == len(right) else None
                break
            nodes[pos] = (reader.pos, length, arg)
            path.append(pos)
            pos = reader.pos
        for here in reversed(path):
            succ, length, arg = nodes[here]
            tail = totals[succ]
            if tail is None or tail[0] + length > n - p:
                totals[here] = None
            else:
                totals[here] = (length + tail[0], max(0, arg, tail[1] - length))
        if totals[phase] is not None:
            length, need = totals[phase]
            if n - length >= max(need, p):
                yield phase, n - length, nodes


def meet(previous, values, start):
    if previous is None:
        return values
    for i in range(start, len(previous)):
        if previous[i] != values[i]:
            previous[i] = -1
    return previous


def huffman_branches(pre, trees, right, n, crc):
    p = len(pre)
    cold = warm = checked = None
    phases = []
    for q, s, nodes in suffix_paths(right, trees, n, p):
        expr = list(range(256, 256 + s))
        pos = q
        while pos in nodes:
            pos, length, arg = nodes[pos]
            emit(expr, length, arg, n)
        if len(expr) != n:
            raise AssertionError("suffix length changed")
        # Prefix roots have known values when aligned from the right. Each
        # middle root occurs once in [p,s); track which also have descendants.
        boundary = 256 + p
        used = bytearray(s - p)
        for v in expr[s:]:
            if v >= boundary:
                used[v - boundary] = 1
        plain = [v if v < 256 else pre[v - 256] if v < boundary else -1 for v in expr]
        cold_values = list(pre) + [v if v < 256 else -1 for v in expr[p:]]
        # Two disjoint unreferenced 4-byte runs let CRC take any value even
        # with any one root prescribed. One contiguous 8-byte run also suffices.
        first = used.find(bytes(4))
        if first >= 0 and used.find(bytes(4), first + 4) >= 0:
            constrained = plain
            info = {"crc": "two-patches", "rank": 32}
        else:
            reduced = [v if v < 256 else pre[v - 256] if v < boundary else v - p for v in expr]
            constrained, info, _ = project(reduced, s - p, crc)
            info["crc"] = "elimination" if constrained is not None else "inconsistent"
        phases.append(dict(q=q, start=s, **info))
        cold = meet(cold, cold_values, p)
        warm = meet(warm, plain.copy(), p)
        if constrained is not None:
            checked = meet(checked, constrained.copy(), p)
    return checked, warm, cold, phases


def solve(req, *, controls=False, max_bytes=2_000_000):
    left, gap, right, n, crc = unpack(req)
    if max(n, len(left) + gap + len(right)) > max_bytes:
        raise ValueError("input exceeds the configured resource limit")
    report = {"format": "deflate-erasure-certificate-1", "request_sha256": digest(req)}
    pre, state = [], ("invalid",)
    try:
        pre, state = prefix(left, n)
    except Invalid:
        pass
    p = len(pre)
    partial = list(pre) + [-1] * (n - p)
    checked = warm = cold = partial
    status = "conditional"
    route = "prefix-only"
    report["prefix_bytes"] = p
    if state[0] in ("invalid", "past-end"):
        checked, route = None, "invalid-prefix"
    elif state[0] == "stored" and len(left) + gap <= state[1] + state[2]:
        route = "stored-exact"
        try:
            expr = stored_expressions(left, gap, right, n)
            cold_expr = stored_expressions(left, gap, right, n, cold=True)
            checked, info, fills = project(expr, gap, crc, witnesses=True)
            report.update(linear=info, fills=fills)
            warm = [v if v < 256 else -1 for v in expr]
            cold = list(pre) + [v if v < 256 else -1 for v in cold_expr[p:]]
            status = "exact"
        except (Short, Invalid):
            checked = None
    elif state[0] == "huffman" and state[1] and len(right) >= 3:
        route = "final-fixed" if state[2] == 1 else "final-dynamic"
        checked, warm, cold, phases = huffman_branches(pre, state[3], right, n, crc)
        report["phases"] = phases
    else:
        report["reason"] = ("nonfinal-huffman" if state[0] == "huffman" and not state[1]
                            else "short-tail" if state[0] == "huffman"
                            else "stored-boundary" if state[0] == "stored" else "header")
    if checked is None:
        status = "empty"
    report.update(status=status, route=route, spans=spans(checked or []))
    if controls:
        report["cold"] = spans(cold or [])
        report["warm"] = spans(warm or [])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="redacted JSON request")
    parser.add_argument("--verify", type=Path, help="recompute a previously issued certificate")
    parser.add_argument("--controls", action="store_true", help="include no-CRC component controls")
    parser.add_argument("--max-bytes", type=int, default=2_000_000)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.resolve() == args.request.resolve():
        parser.error("the certificate and redacted observation must have different paths")
    req = json.loads(args.request.read_text(encoding="utf-8"))
    given = json.loads(args.verify.read_text(encoding="utf-8")) if args.verify else None
    result = solve(req, controls=args.controls or (given is not None and "cold" in given),
                   max_bytes=args.max_bytes)
    if given is not None:
        if given != result:
            raise SystemExit("certificate differs from replay")
        print("verified", result["request_sha256"], result["status"])
    elif args.output:
        args.output.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    else:
        print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
