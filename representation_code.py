"""Shortened binary two-error BCH profile on a byte-aligned physical payload."""
from functools import lru_cache
from math import isqrt


def multiply(a, b, modulus):
    top = 1 << (modulus.bit_length() - 1)
    value = 0
    while b:
        if b & 1:
            value ^= a
        b >>= 1
        a <<= 1
        if a & top:
            a ^= modulus
    return value


def power(a, exponent, modulus):
    result = 1
    while exponent:
        if exponent & 1:
            result = multiply(result, a, modulus)
        a = multiply(a, a, modulus)
        exponent >>= 1
    return result


def prime_divisors(n):
    divisors = []
    d = 2
    while d * d <= n:
        if n % d == 0:
            divisors.append(d)
            while n % d == 0:
                n //= d
        d += 1
    if n > 1:
        divisors.append(n)
    return divisors


class Basis:
    """Independent columns; the carried bits identify a subset of accepted columns."""
    def __init__(self):
        self.rows = {}

    def reduce(self, value):
        combination = 0
        while value:
            row = self.rows.get(value.bit_length() - 1)
            if row is None:
                break
            value ^= row[0]
            combination ^= row[1]
        return value, combination

    def add(self, value):
        remainder, combination = self.reduce(value)
        if remainder:
            combination ^= 1 << len(self.rows)
            self.rows[remainder.bit_length() - 1] = remainder, combination
            return True
        return False

    def obstruction(self, target):
        remainder, _ = self.reduce(target)
        if not remainder:
            return None
        dual = 1 << (remainder.bit_length() - 1)
        for pivot, (row, _) in sorted(self.rows.items()):
            if (row & dual).bit_count() % 2:
                dual |= 1 << pivot
        return dual


class Field:
    def __init__(self, degree):
        self.m = degree
        self.order = (1 << degree) - 1
        factors = prime_divisors(self.order)
        self.modulus = next(p for p in range((1 << degree) + 1, 2 << degree, 2)
                            if power(2, self.order, p) == 1 and
                            all(power(2, self.order // q, p) != 1 for q in factors))
        self.step = isqrt(self.order) + 1
        self.baby = {}
        value = 1
        for j in range(self.step):
            self.baby[value] = j
            value = multiply(value, 2, self.modulus)
        self.giant = power(2, (-self.step) % self.order, self.modulus)
        self.quad = Basis()
        self.unit_roots = []
        for j in range(degree):
            unit = 1 << j
            if self.quad.add(self.mul(unit, unit) ^ unit):
                self.unit_roots.append(unit)
        self.byte3 = [self.byte_value(b, 3) for b in range(256)]
        if degree >= 8:
            shift = power(2, 8, self.modulus)
            self.reduction = [self.mul(b << (degree - 8), shift) for b in range(256)]

    def mul(self, a, b):
        return multiply(a, b, self.modulus)

    def byte_value(self, byte, stride):
        value = 0
        for j in range(8):
            if byte >> j & 1:
                value ^= power(2, stride * j, self.modulus)
        return value

    def column(self, position):
        x = power(2, position, self.modulus)
        return x | self.mul(x, self.mul(x, x)) << self.m

    def syndrome(self, data):
        a = b = 0
        if self.m < 8:
            for i, byte in enumerate(data):
                for j in range(8):
                    if byte >> j & 1:
                        a ^= self.column(8*i + j)
            return a
        mask, red, shift, byte3 = self.order, self.reduction, self.m - 8, self.byte3
        for value in reversed(data):
            a = ((a << 8) & mask) ^ red[a >> shift] ^ value
            for _ in range(3):
                b = ((b << 8) & mask) ^ red[b >> shift]
            b ^= byte3[value]
        return a | b << self.m

    def log(self, x):
        for i in range(self.step + 1):
            j = self.baby.get(x)
            if j is not None:
                return (i * self.step + j) % self.order
            x = self.mul(x, self.giant)
        raise ValueError("zero has no logarithm")

    def locate(self, syndrome, bits):
        if not syndrome:
            return ()
        a, b = syndrome & self.order, syndrome >> self.m
        if not a:
            return None
        cube = self.mul(a, self.mul(a, a))
        if b == cube:
            positions = (self.log(a),)
        else:
            # With locators X and Y, (X/a)^2 + X/a = (a^3 + b)/a^3.
            t = self.mul(cube ^ b, power(cube, self.order - 1, self.modulus))
            remainder, solution = self.quad.reduce(t)
            if remainder:
                return None
            z = 0
            for index, root in enumerate(self.unit_roots):
                if solution >> index & 1:
                    z ^= root
            x = self.mul(a, z)
            positions = tuple(sorted((self.log(x), self.log(x ^ a))))
        return positions if positions[-1] < bits else None


@lru_cache(maxsize=32)
def field_for_degree(m):
    if m < 3:
        raise ValueError("field degree must be at least three")
    return Field(m)


def field_for(data):
    if not data:
        raise ValueError("empty physical word")
    return field_for_degree(max(3, (8 * len(data)).bit_length()))


def flip_bits(data, positions):
    result = bytearray(data)
    for pos in positions:
        result[pos // 8] ^= 1 << (pos % 8)
    return bytes(result)


def correct(received):
    """Decode an enrolled word. Only received bytes and their length are inputs."""
    field = field_for(received)
    positions = field.locate(field.syndrome(received), 8 * len(received))
    if positions is None:
        return None
    return flip_bits(received, positions)
