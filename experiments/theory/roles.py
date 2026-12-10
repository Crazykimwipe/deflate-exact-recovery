"""Density q of valid single flips, by bit role, and the exact same-token model.

For each input and zlib level, flipscan classifies every single-bit flip of the
stream. q = (flips giving a valid stream of the original length) / B.
model_immediate counts the flips that keep the decoded token's width and output
count (literal -> literal of the same code length; distance code -> same total
width and distance within history; distance extra -> distance within history;
stored data -> always). Every such flip is valid, so the model is a lower bound
on q computed from the token list alone.

usage: python3 experiments/theory/roles.py OUT.json FILE...
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402


def main():
    out, files = sys.argv[1], sys.argv[2:]
    res = []
    for path in files:
        data = open(path, "rb").read()
        for lv in (1, 6, 9):
            raw = fsio.deflate(data, lv)
            s = fsio.run(raw, size=len(data))[0]
            B = s["bits"]
            roles = {}
            for role, c in s["counts"].items():
                n = sum(c.values())
                v = c.get("valid", 0)
                same = c.get("same", 0)
                imm = s["model_immediate"].get(role, [0, n])[0]
                roles[role] = {"bits": n, "valid": v, "same": same, "model": imm}
            valid = sum(r["valid"] for r in roles.values())
            model = sum(r["model"] for r in roles.values())
            same = sum(r["same"] for r in roles.values())
            row = {"file": os.path.relpath(path, ROOT), "level": lv, "N": len(data), "compressed": len(raw), "B": B,
                   "q": valid / B, "q_same": same / B, "q_model": model / B, "roles": roles,
                   "block_types": s["block_types"]}
            res.append(row)
            print(f"{row['file']} L{lv} B={B} q={row['q']:.3f} model={row['q_model']:.3f} same={row['q_same']:.4f}",
                  flush=True)
    json.dump({"env": fsio.env(), "rows": res}, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
