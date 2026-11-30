"""Exact certificates for the alphabet threshold at lengths 4 through 199.

The upper calculation certifies an infinite tail separately in each residue
class of q modulo n. It uses the Python standard library and no floating point.
"""

from fractions import Fraction


def marked_size(n, a, b):
    old, new = b, a * b - 1
    for _ in range(3, n + 1):
        old, new = new, a * new + old
    return new


def baseline(n, q):
    """Unimodality gives a maximum at one of the two neighbors of qc."""
    s = q * (n - 1) // n
    return max(s**(n - 1) * (q - s), (s + 1)**(n - 1) * (q - s - 1))


def check_four():
    values = []
    for q in range(2, 12):
        exact = max(
            a**3 * b + a * (2 * b - a) * x - x * x
            for a in range((q + 1) // 2, q)
            for b in (q - a,)
            for x in range(a * b + 1)
        )
        if exact != baseline(4, q):
            raise ArithmeticError(f"Length-four comparison failed at {q}")
        values.append(exact)
    return values


def short_max(n, a, b):
    """Exact integer maximum at a first split, for lengths 5, 6 and 7."""
    best = 0
    for x in range(a * b + 1):
        y = a * b - x
        z = a * y + b * x
        t = max(a * a + x, a * b + y)
        for u in range(z + 1):
            v = z - u
            width = a * v + b * u + x * y
            middle = x * v + y * u
            if n == 5:
                score = a * width + middle
            elif n == 6:
                score = t * width + a * middle + u * v
            elif n == 7:
                h = max(a * (t + x) + u, b * t + a * y + v)
                score = h * width + (t * x + a * u) * v + t * y * u
            else:
                raise ValueError("the short formulas require n=5,6,7")
            best = max(best, score)
    return best


def certificate_for_length(n):
    peak = Fraction((n - 1)**(n - 1), n**n)
    m = Fraction(1, n - 1)
    target = Fraction(1, n * (n - 1))
    threshold = (n - 1) * (n // 2 - 1)
    last = threshold - 1
    minority = n // 2 - 1
    if marked_size(n, last - minority, minority) <= baseline(n, last):
        raise ArithmeticError(f"The claimed lower witness fails at length {n}")

    candidates = []
    short = []
    tests = finite = most_steps = 0
    for start in range(threshold, threshold + n):
        q = start
        while True:
            tests += 1
            if q % n == 0:
                # The rounding error is identically zero throughout this tail.
                break
            s = q * (n - 1) // n
            basic = baseline(n, q)
            estimate = Fraction(basic, q**n)
            delta = peak - estimate
            endpoint = estimate - 8 * delta / (m * (1 - m))
            if delta < 0:
                raise ArithmeticError(f"Negative loss at n={n}, q={q}")
            scale = 2 * n * Fraction(s, q)**(n - 2)
            if endpoint > 0 and delta / endpoint + peak / scale <= target:
                # Monotonicity in this residue certifies q,q+n,q+2n, ...
                break
            finite += 1
            bmax = q // 2
            if endpoint > 0:
                root_cap = q * (Fraction(1, n) + delta / endpoint + endpoint / scale)
                bmax = min(bmax, root_cap // 1)
            bmin = q // (n - 1) + 1
            for b in range(bmin, bmax + 1):
                a = q - b
                d = (n - 1) * b - q
                if n <= 7:
                    if short_max(n, a, b) > basic:
                        raise ArithmeticError(f"Short comparison failed: {(n,q,a,b)}")
                    short.append((n, q, b))
                    continue
                if not (0 < d <= b and a >= (n - 3) * b):
                    raise ArithmeticError(f"Two-letter bound inapplicable: {(n, q, a, b)}")
                denominator = 2 * (n - 3) * (n * b - 2 * d)
                gain = basic - b * a**(n - 1)
                if denominator <= 0 or denominator * gain < a**(n - 1) * d**2:
                    raise ArithmeticError(f"Quadratic certificate fails: {(n, q, a, b)}")
                candidates.append((n, q, a, b, d))
            q += n
        most_steps = max(most_steps, (q - start) // n)
    return tests, finite, most_steps, candidates, short


def main():
    total_tests = total_finite = max_steps = 0
    all_candidates = []
    all_short = []
    print("Length-four maxima for q=2,...,11:", check_four())
    for n in range(5, 200):
        tests, finite, steps, candidates, short = certificate_for_length(n)
        total_tests += tests
        total_finite += finite
        max_steps = max(max_steps, steps)
        all_candidates.extend(candidates)
        all_short.extend(short)
    print("n   q   a   b   d")
    for candidate in all_candidates:
        print(*candidate)
    expected = [(n, (n - 1) * ((n - 1) // 2) - 1,
                 (n - 2) * ((n - 1) // 2) - 1, (n - 1) // 2, 1)
                for n in range(9, 24, 2)]
    if all_candidates != expected:
        raise ArithmeticError("Unexpected survivor list")
    expected_short = {
        (5, 4): [2], (5, 7): [2, 3], (5, 8): [3, 4],
        (6, 10): [3, 4, 5], (6, 15): [4, 5, 6, 7],
        (7, 12): [3], (7, 17): [3, 4, 5, 6, 7, 8], (7, 18): [4],
    }
    expected_short = {(n, q, b) for (n, q), parts in expected_short.items() for b in parts}
    if len(all_short) != len(expected_short) or set(all_short) != expected_short:
        raise ArithmeticError("Unexpected small-length first splits")
    if (total_tests, total_finite, max_steps) != (21183, 1293, 2):
        raise ArithmeticError("Unexpected finite certificate size")
    print("Short first splits (n,q,b):", all_short)
    print(f"Certified lengths in the residue check: {len(range(5, 200))}")
    print(f"Infinite residue tails: {sum(range(5, 200))}")
    print(f"Rational tests including tail endpoints: {total_tests}")
    print(f"Finite alphabets before those endpoints: {total_finite}")
    print(f"Largest number of increments in one residue: {max_steps}")
    print("All eight remaining splits satisfy the exact quadratic certificate.")


if __name__ == "__main__":
    main()
