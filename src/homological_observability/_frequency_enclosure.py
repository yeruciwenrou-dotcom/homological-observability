"""Enclose the BDF interpolant residual at a single character of the marked count."""

from fractions import Fraction
from time import monotonic

import numpy as np
from scipy.integrate import BDF
from scipy.sparse import coo_matrix

from ._interval_boxes import (
    add,
    cmul,
    complex_abs_upper,
    cpoint,
    csub,
    dense_to_bernstein,
    divide,
    down,
    initial_box,
    mul,
    phase_box,
    point,
    rational_box,
    real_abs_upper,
    sub,
    up,
)


def sum_upper(values, axis=0):
    a = np.moveaxis(np.asarray(values, dtype=float), axis, 0)
    if not len(a):
        return np.zeros(a.shape[1:])
    while len(a) > 1:
        pairs = len(a) // 2
        b = up(a[: 2 * pairs : 2] + a[1 : 2 * pairs : 2])
        a = np.concatenate([b, a[-1:]], axis=0) if len(a) % 2 else b
    return a[0]


def complex_sum(box):
    result = []
    for lo, hi in box:
        a, b = lo.copy(), hi.copy()
        while len(a) > 1:
            pairs = len(a) // 2
            low = down(a[: 2 * pairs : 2] + a[1 : 2 * pairs : 2])
            high = up(b[: 2 * pairs : 2] + b[1 : 2 * pairs : 2])
            if len(a) % 2:
                low = np.r_[low, a[-1]]
                high = np.r_[high, b[-1]]
            a, b = low, high
        result.append((a[0], b[0]))
    return tuple(result)


def packed(box):
    return np.r_[box[0][0], box[1][0]], np.r_[box[0][1], box[1][1]]


class Scatter:
    def __init__(self, destinations, size):
        destinations = np.asarray(destinations, dtype=int)
        self.size = size
        self.groups = []
        if not len(destinations):
            return
        order = np.argsort(destinations, kind="stable")
        indices = destinations[order]
        starts = np.r_[0, np.flatnonzero(np.diff(indices)) + 1]
        lengths = np.diff(np.r_[starts, len(order)])
        ranks = np.arange(len(order)) - np.repeat(starts, lengths)
        for rank in range(int(lengths.max())):
            selected = order[ranks == rank]
            self.groups.append((selected, destinations[selected]))

    def __call__(self, box):
        result = (
            np.zeros((self.size,) + box[0].shape[1:]),
            np.zeros((self.size,) + box[1].shape[1:]),
        )
        for selected, dest in self.groups:
            result[0][dest] = down(result[0][dest] + box[0][selected])
            result[1][dest] = up(result[1][dest] + box[1][selected])
        return result


class ComplexChannelGenerator:
    def __init__(self, channels, n, duration, frequency, modulus):
        self.n = n
        src = np.array([c["source"] for c in channels], dtype=int)
        dst = np.array([c["target"] for c in channels], dtype=int)
        rates = np.array([c["rate"] for c in channels])
        marks = np.array([c["mark"] for c in channels])
        assert np.all(np.isfinite(rates)) and np.all(rates >= 0)
        self.source = np.r_[src, src + n]
        self.incoming = Scatter(np.r_[dst, dst + n], 2 * n)
        self.outgoing = Scatter(self.source, 2 * n)
        self.rates = mul(point(np.r_[rates, rates][:, None]), rational_box(duration))
        self.slow = []
        for mark in np.unique(marks):
            if not mark or not frequency:
                continue
            mask = marks == mark
            coefficient = mul(point(rates[mask, None]), rational_box(duration))
            self.slow.append(
                (
                    src[mask],
                    Scatter(dst[mask], n),
                    coefficient,
                    csub(phase_box(frequency, modulus, int(mark)), cpoint(1.0)),
                )
            )

    def action(self, coefficients):
        flow = mul(
            self.rates, (coefficients[0][self.source], coefficients[1][self.source])
        )
        result = sub(self.incoming(flow), self.outgoing(flow))
        for src, scatter, coefficient, delta in self.slow:
            real = mul(coefficient, (coefficients[0][src], coefficients[1][src]))
            imag = mul(
                coefficient,
                (coefficients[0][src + self.n], coefficients[1][src + self.n]),
            )
            correction = cmul((real, imag), delta)
            correction = packed((scatter(correction[0]), scatter(correction[1])))
            result = add(result, correction)
        return result


def residual_integral(coefficients, h, generator, order):
    derivative = mul(
        divide(point(float(order)), h),
        sub(
            (coefficients[0][:, 1:], coefficients[1][:, 1:]),
            (coefficients[0][:, :-1], coefficients[1][:, :-1]),
        ),
    )
    elevated = [(derivative[0][:, 0], derivative[1][:, 0])]
    for j in range(1, order):
        elevated.append(
            add(
                mul(
                    (derivative[0][:, j - 1], derivative[1][:, j - 1]),
                    rational_box(Fraction(j, order)),
                ),
                mul(
                    (derivative[0][:, j], derivative[1][:, j]),
                    rational_box(Fraction(order - j, order)),
                ),
            )
        )
    elevated.append((derivative[0][:, -1], derivative[1][:, -1]))
    elevated = tuple(np.stack([x[side] for x in elevated], axis=1) for side in (0, 1))
    residual = sub(elevated, generator.action(coefficients))
    norm = sum_upper(real_abs_upper(residual), axis=0)
    return float(mul(divide(h, point(float(order + 1))), point(sum_upper(norm)))[1])


def enclose_frequency(
    channels, occupancy, q, times, likelihoods, frequency, modulus, deadline, certify
):
    n = len(occupancy)
    p0 = np.full(n, 1 / n)
    angle = 2 * np.pi * frequency / modulus
    phase = np.exp(1j * angle)
    tilted = q.astype(complex)
    for mark in (-1, 1):
        events = [c for c in channels if c["mark"] == mark]
        mat = coo_matrix(
            (
                [c["rate"] for c in events],
                ([c["source"] for c in events], [c["target"] for c in events]),
            ),
            shape=q.shape,
        ).tocsc()
        tilted = tilted + (phase**mark - 1) * mat
    y = p0.astype(complex) * np.exp(1j * angle * occupancy)
    previous = packed(initial_box(n, occupancy, frequency, modulus))
    error = 0.0
    total_steps = 0
    for left, right, likelihood in zip(times, times[1:], likelihoods):
        duration = right - left
        operator = (float(duration) * tilted.T).tocsc()
        generator = (
            ComplexChannelGenerator(channels, n, duration, frequency, modulus)
            if certify
            else None
        )
        solver = BDF(
            lambda s, z: operator @ z, 0.0, y, 1.0, jac=operator, rtol=1e-8, atol=1e-13
        )

        while solver.status == "running":
            if monotonic() >= deadline:
                raise TimeoutError("frequency enclosure budget reached")
            solver.step()
            if solver.status == "failed":
                raise ArithmeticError("BDF failed")
            total_steps += 1
            if not certify:
                continue
            dense = solver.dense_output()
            d = np.concatenate([dense.D.real, dense.D.imag], axis=1)
            coefficients, h = dense_to_bernstein(
                d, dense.t_old, dense.t, dense.t_shift, dense.denom, dense.order
            )
            first = (coefficients[0][:, 0], coefficients[1][:, 0])
            jump = float(sum_upper(real_abs_upper(sub(first, previous))))
            integral = residual_integral(coefficients, h, generator, int(dense.order))
            error = float(up(up(error + jump) + integral))
            previous = (coefficients[0][:, -1], coefficients[1][:, -1])
        if not certify:
            if (
                not np.isfinite(solver.y).all()
                or float(np.abs(solver.y).sum()) > 1 + 1e-6
            ):
                raise ArithmeticError("propagation_failed_contraction_check")
            y = solver.y * likelihood
            continue
        evaluation = float(
            sum_upper(real_abs_upper(sub(packed(cpoint(solver.y)), previous)))
        )
        error = float(up(error + evaluation))
        y = solver.y * likelihood
        previous = packed(cpoint(y))  # exact 0/1 observation, hence contraction
    terminal = cpoint(y)
    transformed = [[a.copy() for a in part] for part in terminal]
    for value in np.unique(occupancy):
        mask = occupancy == value
        subset = tuple(tuple(a[mask] for a in part) for part in terminal)
        corrected = cmul(subset, phase_box(frequency, modulus, -int(value)))
        for j in (0, 1):
            for side in (0, 1):
                transformed[j][side][mask] = corrected[j][side]
    scalar = complex_sum(tuple(tuple(a for a in part) for part in transformed))
    midpoint = complex(
        float((scalar[0][0] + scalar[0][1]) / 2),
        float((scalar[1][0] + scalar[1][1]) / 2),
    )
    if frequency == 0:
        midpoint = complex(midpoint.real, 0.0)
    scalar_eval = float(complex_abs_upper(csub(scalar, cpoint(midpoint))))
    scalar_error = float(up(error + scalar_eval))
    return midpoint, scalar_error, total_steps
