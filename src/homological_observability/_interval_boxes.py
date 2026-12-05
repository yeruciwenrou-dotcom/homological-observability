"""Outward-rounded boxes for marked-semigroup residuals and a Fourier inversion."""

from fractions import Fraction
from math import comb

import numpy as np
from mpmath.ctx_iv import MPIntervalContext

_iv = MPIntervalContext()
_iv.dps = 60


def down(x):
    return np.nextafter(np.asarray(x, dtype=float), -np.inf)


def up(x):
    return np.nextafter(np.asarray(x, dtype=float), np.inf)


def point(x):
    x = np.asarray(x, dtype=float)
    return x, x


def add(a, b):
    return down(a[0] + b[0]), up(a[1] + b[1])


def neg(a):
    return -a[1], -a[0]


def sub(a, b):
    return add(a, neg(b))


def mul(a, b):
    products = np.stack(
        np.broadcast_arrays(a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    )
    return down(products.min(axis=0)), up(products.max(axis=0))


def cpoint(x):
    x = np.asarray(x, dtype=complex)
    return point(x.real), point(x.imag)


def cadd(a, b):
    return add(a[0], b[0]), add(a[1], b[1])


def csub(a, b):
    return sub(a[0], b[0]), sub(a[1], b[1])


def cmul(a, b):
    return sub(mul(a[0], b[0]), mul(a[1], b[1])), add(mul(a[0], b[1]), mul(a[1], b[0]))


def real_abs_upper(a):
    return np.maximum(abs(a[0]), abs(a[1]))


def complex_abs_upper(box):
    # |z| <= |Re z|+|Im z|; no unverified floating sqrt is needed.
    return up(real_abs_upper(box[0]) + real_abs_upper(box[1]))


def rational_box(value):
    value = Fraction(value)
    rounded = float(value)
    exact_float = Fraction.from_float(rounded)
    return (
        np.array(rounded if exact_float <= value else np.nextafter(rounded, -np.inf)),
        np.array(rounded if exact_float >= value else np.nextafter(rounded, np.inf)),
    )


def iv_real_box(value):
    return down(float(value.a)), up(float(value.b))


def iv_complex_box(value):
    return iv_real_box(value.real), iv_real_box(value.imag)


def phase_box(k, modulus, multiplier=1):
    if not k or not multiplier:
        return cpoint(1.0)
    phase = 2 * _iv.pi * int(k) * int(multiplier) / int(modulus)
    return iv_complex_box(_iv.exp(_iv.mpc(0, phase)))


def initial_box(n, occupancy=None, frequency=0, modulus=25):
    probabilities = rational_box(Fraction(1, n))
    output = [
        [np.full(n, float(probabilities[0])), np.full(n, float(probabilities[1]))],
        [np.zeros(n), np.zeros(n)],
    ]
    if frequency:
        if occupancy is None:
            raise ValueError("Initial gauge occupancy is needed")
        for value in np.unique(occupancy):
            mask = np.asarray(occupancy) == value
            local = cmul(
                tuple(tuple(v[mask] for v in x) for x in output),
                phase_box(frequency, modulus, int(value)),
            )
            for part in range(2):
                for side in range(2):
                    output[part][side][mask] = local[part][side]
    return tuple(tuple(v for v in x) for x in output)


def divide(a, b):
    if np.any(b[0] <= 0):
        raise ValueError("This division requires a positive denominator")
    reciprocal = down(1 / b[1]), up(1 / b[0])
    return mul(a, reciprocal)


def dense_to_bernstein(d, t0, t1, t_shift, denom, order):
    """Intervals for y(u), u=(s-t0)/(t1-t0), in degree-order Bernstein basis."""
    h = sub(point(t1), point(t0))
    basis = [point(1.0)]
    n = d.shape[1]
    coefficients = [point(d[0].copy())] + [point(np.zeros(n)) for _ in range(order)]
    for j in range(1, order + 1):
        a = divide(sub(point(t0), point(t_shift[j - 1])), point(denom[j - 1]))
        b = divide(h, point(denom[j - 1]))
        following = [point(0.0) for _ in range(j + 1)]
        for power, coefficient in enumerate(basis):
            following[power] = add(following[power], mul(coefficient, a))
            following[power + 1] = add(following[power + 1], mul(coefficient, b))
        basis = following
        for power, coefficient in enumerate(basis):
            coefficients[power] = add(
                coefficients[power], mul(point(d[j]), coefficient)
            )
    bernstein = []
    for j in range(order + 1):
        value = point(np.zeros(n))
        for power in range(j + 1):
            weight = rational_box(Fraction(comb(j, power), comb(order, power)))
            value = add(value, mul(coefficients[power], weight))
        bernstein.append(value)
    return (
        np.stack([x[0] for x in bernstein], axis=1),
        np.stack([x[1] for x in bernstein], axis=1),
    ), h
