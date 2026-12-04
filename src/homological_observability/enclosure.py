"""Bound total variation for a uniformly prepared marked process with ideal state masks."""

import math
from contextvars import ContextVar
from fractions import Fraction
from time import monotonic

import numpy as np
from scipy.sparse import coo_matrix

from ._frequency_enclosure import enclose_frequency
from ._integer_io import native_integer
from ._interval_boxes import (
    _iv,
    cadd,
    cmul,
    cpoint,
    iv_real_box,
    mul,
    phase_box,
    rational_box,
)
from ._record_inputs import fields, marked_time, number, result_document, text


def fraction_up(value):
    value = Fraction(value)
    candidate = float(value)
    if Fraction.from_float(candidate) < value:
        candidate = float(np.nextafter(candidate, np.inf))
    return candidate


def fraction_down(value):
    value = Fraction(value)
    candidate = float(value)
    if Fraction.from_float(candidate) > value:
        candidate = float(np.nextafter(candidate, -np.inf))
    return candidate


def sqrt_fraction_up(value):
    value = Fraction(value)
    candidate = math.sqrt(float(value))
    while Fraction.from_float(candidate) ** 2 < value:
        candidate = float(np.nextafter(candidate, np.inf))
    return candidate


def normalized_exact(weights):
    values = [Fraction.from_float(max(float(x), 0.0)) for x in weights]
    total = sum(values, Fraction())
    if total <= 0:
        raise ArithmeticError("no positive retained evidence")
    return [x / total for x in values], total


def report_distribution(values):
    rounded = [float(x) for x in values]
    rounding = (
        sum(
            (abs(Fraction.from_float(y) - x) for x, y in zip(values, rounded)),
            Fraction(),
        )
        / 2
    )
    return rounded, fraction_up(rounding)


def poisson_tail_upper(mean, retained_events):
    mean = Fraction(mean)
    mu = _iv.mpf(mean.numerator) / mean.denominator
    term = _iv.mpf(1)
    total = term
    for k in range(1, retained_events + 1):
        term = term * mu / k
        total = total + term
    tail = 1 - _iv.exp(-mu) * total
    return float(iv_real_box(tail)[1])


def _assemble(
    phi, eta, clock, duration, span, tolerance, certify, confidence, evidence_lower
):
    modulus = 2 * len(phi) - 1
    radius = modulus // 2
    counts = list(range(-radius, radius + 1))
    phi = phi + [v.conjugate() for v in phi[:0:-1]]
    eta = eta + eta[:0:-1]
    if not certify and (
        not 0 < phi[0].real <= 1 + 1e-8
        or any(abs(z) > phi[0].real * (1 + 1e-5) for z in phi)
    ):
        raise ArithmeticError("characteristic_function_exceeds_record_evidence")
    raw = []
    inversion_error = Fraction()
    for z in counts:
        v = cpoint(0.0)
        for k, p in enumerate(phi):
            v = cadd(v, cmul(cpoint(p), phase_box(k, modulus, -z)))
        lo, hi = map(float, mul(v[0], rational_box(Fraction(1, modulus))))
        lo, hi = Fraction(lo), Fraction(hi)
        mid = float((lo + hi) / 2)
        inversion_error += max(Fraction(mid) - lo, hi - Fraction(mid))
        raw.append(mid)
    probs, positive_mass = normalized_exact(raw)
    reported, rounding = report_distribution(probs)
    order = sorted(range(modulus), key=probs.__getitem__, reverse=True)
    i, j = order[:2]
    result = {
        "pmf": [{"value": z, "probability": p} for z, p in zip(counts, reported)],
        "map_candidate": counts[i],
        "map_probability": reported[i],
        "map_risk": float(1 - probs[i]),
        "record_evidence_midpoint": phi[0].real,
        "unique_map_certified": None,
        "total_variation_upper": None,
        "requested_tv": tolerance,
        "confidence": confidence,
    }
    alias = Fraction(
        max(0.0, min(1.0, poisson_tail_upper(clock * duration, radius - span)))
    )
    if not certify:
        conditional = (
            min(Fraction(1), alias / evidence_lower)
            if evidence_lower > 0
            else Fraction(1)
        )
        result.update(
            poisson_alias_upper=float(alias),
            conditional_alias_tv_upper=fraction_up(conditional),
            propagation_precision="estimated",
            record_evidence_lower=fraction_down(evidence_lower),
        )
        if conditional > Fraction(tolerance) or probs[i] - probs[j] <= 2 * conditional:
            result["residue_pmf"] = [
                {"residue": z % modulus, "probability": p}
                for z, p in zip(counts, reported)
            ]
            for field in ("pmf", "map_candidate", "map_probability", "map_risk"):
                result.pop(field)
            result["reason"] = "integer_unresolved_on_fourier_grid"
        return result
    parseval = sqrt_fraction_up(sum((Fraction(v) ** 2 for v in eta), Fraction()))
    joint = Fraction(parseval) + inversion_error
    lower = max(Fraction(phi[0].real) - Fraction(eta[0]), positive_mass - joint)
    upper = min(Fraction(phi[0].real) + Fraction(eta[0]), positive_mass + joint)
    if lower <= 0 or lower > upper:
        for key in ("map_candidate", "map_probability", "map_risk", "pmf"):
            result.pop(key)
        result["reason"] = "insufficient_record_evidence"
        return result
    total = min(Fraction(1), (joint + alias) / lower + Fraction(rounding))
    result.update(
        record_evidence_interval=[fraction_down(lower), fraction_up(upper)],
        joint_propagation_l1_upper=fraction_up(joint),
        poisson_alias_upper=float(alias),
        conditional_alias_tv_upper=fraction_up(alias / lower),
        posterior_rounding_tv_upper=rounding,
        total_variation_upper=fraction_up(total),
        unique_map_certified=probs[i] - probs[j] > 2 * total,
        map_probability_lower=fraction_down(max(Fraction(0), probs[i] - total)),
        confidence_threshold_met=(
            True
            if probs[i] - total >= Fraction(confidence)
            else False
            if probs[i] + total < Fraction(confidence)
            else None
        ),
    )
    if alias / lower > Fraction(tolerance):
        result["residue_pmf"] = [
            {"residue": z % modulus, "probability": p} for z, p in zip(counts, reported)
        ]
        for key in (
            ("pmf",)
            if result["unique_map_certified"]
            else ("pmf", "map_candidate", "map_probability", "map_risk")
        ):
            result.pop(key)
        result["reason"] = "integer_unresolved_on_fourier_grid"
    return result


def named_enclosure_request(request, certification):
    """Translate the common physical domain without weakening the requested evidence."""
    from ._marked_experiment import _times, effective_candidate
    from .channels import ChannelQuantity, ChannelSupport
    from .marked_records import _request

    _request(request, "record")
    times = _times(request["record"]["times"])
    candidates = [effective_candidate(c, times[-1]) for c in request["candidates"]]
    if (
        len(candidates) != 1
        or candidates[0].get("segments")
        or request["query"]["kind"] != "integer"
        or request.get("propagation", "auto") != "auto"
        or request.get("limits")
    ):
        return None
    weights = request.get("weights")
    if weights and weights["basis"] != "prior":
        return None
    record = request["record"]
    if set(record) not in ({"times", "likelihoods"}, {"times", "symbols"}):
        return None
    graph = ChannelSupport.parse(request["model"])
    states = graph.states
    if len({request["initial"].get(s, 0) for s in states}) != 1:
        return None
    indices = {s: i for i, s in enumerate(states)}
    target = ChannelQuantity.parse(request["target"], graph)
    potential = [target.offsets.get(s, 0) for s in states]
    channels = [
        [
            indices[e.source],
            indices[e.destination],
            candidates[0]["rates"][k],
            target.step(k),
        ]
        for k, e in graph.channels.items()
    ]
    if any(abs(row[-1]) > 1 for row in channels):
        return None
    if "likelihoods" in record:
        if any(set(row) != set(states) for row in record["likelihoods"]):
            raise ValueError("each likelihood must cover the declared states")
        masks = [
            [number(row[s], "likelihood") for s in states]
            for row in record["likelihoods"]
        ]
    else:
        emissions = request["emissions"]
        masks = [
            [emissions[s].get(symbol, 0) for s in states]
            for symbol in record["symbols"]
        ]
        if any(
            not any(symbol in emissions[s] for s in states)
            for symbol in record["symbols"]
        ):
            raise ValueError("unknown observation symbol")
    if len(masks) != len(times):
        raise ValueError("supply one observation for each acquisition time")
    if any(v not in (0, 1) for row in masks for v in row):
        return None
    if times[0] == 0:
        if len(times) == 1 or not all(v == 1 for v in masks[0]):
            return None
        times, masks = times[1:], masks[1:]
    numerics = {"mode": "enclosure"}
    if "budget_seconds" in certification:
        numerics["budget_seconds"] = certification["budget_seconds"]
    return dict(
        schema_version=3,
        model={
            "endpoint_potential": [v - potential[0] for v in potential],
            "channels": channels,
        },
        source=request["source"],
        time_unit=request["time_unit"],
        target=target.name,
        initial="uniform",
        record={"times": record["times"][-len(times) :], "state_masks": masks},
        numerics=numerics,
    )


_frequency_progress = ContextVar("frequency_progress", default=None)


def solve_enclosure_request(request):
    required = (
        "schema_version",
        "model",
        "initial",
        "record",
        "target",
        "time_unit",
        "source",
    )
    fields(request, (*required, "numerics"), required, "marked enclosure request")
    if native_integer(request["schema_version"], "schema_version") != 3:
        raise ValueError("enclosure requests use schema_version 3")
    text(request["source"], "source")
    text(request["time_unit"], "time unit")
    target = text(request["target"], "target")
    model = fields(
        request["model"],
        ("endpoint_potential", "channels", "source_orbits"),
        ("endpoint_potential", "channels"),
        "marked mechanism",
    )
    params = fields(
        request.get("numerics", {}),
        ("mode", "budget_seconds", "tolerance", "grid_size", "confidence"),
        (),
        "numerics",
    )
    mode = params.get("mode", "estimate")
    if mode not in ("estimate", "enclosure"):
        raise ValueError("choose estimate or enclosure")
    budget = number(params.get("budget_seconds", 600), "budget_seconds")
    tol = number(params.get("tolerance", 1e-4), "tolerance")
    confidence = number(params.get("confidence", 0.95), "confidence")
    modulus = native_integer(params.get("grid_size", 25), "grid_size")
    if (
        budget <= 0
        or not 0 < tol < 1
        or not 0 < confidence <= 1
        or modulus < 3
        or modulus % 2 == 0
    ):
        raise ValueError(
            "invalid time, accuracy, confidence or odd Fourier-grid budget"
        )
    deadline = monotonic() + budget
    result = {"target": target, "mode": mode, "completed_frequencies": 0}

    def finish(status, reason=None):
        if reason:
            result["reason"] = reason
        return result_document("enclosed-posterior", request, status, result)

    if request["initial"] != "uniform":
        return finish("UNSUPPORTED", "exact_uniform_preparation_required")
    potential = [
        native_integer(v, "endpoint potential") for v in model["endpoint_potential"]
    ]
    if not potential:
        raise ValueError("no states in the marked mechanism")
    n = len(potential)
    span = max(potential) - min(potential)
    if span > modulus // 2 and "grid_size" not in params:
        modulus = 2 * span + 1
    if span > modulus // 2:
        return finish("LIMIT_REACHED", "grid_too_small_for_endpoint_span")
    if n > 5000 or len(model["channels"]) > 100000 or modulus > 257:
        return finish("LIMIT_REACHED", "marked_matrix_or_frequency_budget")
    occupancy = np.array([potential[0] - v for v in potential], dtype=int)
    rates = [Fraction() for _ in range(n)]
    channels = []
    for row in model["channels"]:
        if not isinstance(row, list) or len(row) != 4:
            raise ValueError(
                "each channel requires source, destination, rate and signed mark"
            )
        u, v = map(lambda x: native_integer(x, "channel endpoint"), row[:2])
        rate = number(row[2], "rate")
        mark = native_integer(row[3], "channel mark")
        if min(u, v) < 0 or max(u, v) >= n or rate < 0:
            raise ValueError("invalid channel endpoints or rate")
        if abs(mark) > 1:
            return finish("UNSUPPORTED", "one_unit_clock_marks_required")
        if mark:
            rates[u] += Fraction(rate)
        channels.append({"source": u, "target": v, "rate": rate, "mark": mark})
    rec = fields(
        request["record"], ("times", "state_masks"), ("times", "state_masks"), "record"
    )
    if not isinstance(rec["times"], list) or not rec["times"]:
        raise ValueError("supply acquisition times")
    times = [Fraction(0)]
    for raw in rec["times"]:
        t = marked_time(raw, "time")
        if t <= times[-1]:
            raise ValueError("mask times must increase strictly after preparation")
        times.append(t)
    masks = np.asarray(rec["state_masks"])
    if "source_orbits" in model:
        orbits = model["source_orbits"]
        if (
            not isinstance(orbits, list)
            or len(orbits) != n
            or not all(isinstance(row, list) and row for row in orbits)
        ):
            raise ValueError(
                "provide one nonempty original-state orbit per quotient state"
            )
        indices = [
            native_integer(i, "original state index") for row in orbits for i in row
        ]
        if (
            sorted(indices) != list(range(len(indices)))
            or len({len(row) for row in orbits}) != 1
        ):
            raise ValueError(
                "uniform preparation requires an equal-size partition of all original states"
            )
        if len(indices) != n and masks.shape == (len(times) - 1, len(indices)):
            expanded = masks[:, np.asarray(orbits)]
            if not np.all(expanded == expanded[:, :, :1]):
                return finish(
                    "UNSUPPORTED",
                    "observation_breaks_quotient_symmetry_original_process_required",
                )
            masks = expanded[:, :, 0]
    if masks.shape != (len(times) - 1, n):
        raise ValueError("a likelihood row is required for each time and hidden state")
    if not np.all((masks == 0) | (masks == 1)):
        return finish("UNSUPPORTED", "ideal_zero_one_likelihoods_required")
    # Every interval is strictly positive. A state has positive mass after an
    # interval exactly when it is reachable through positive-rate channels.
    adjacency = [[] for _ in range(n)]
    for channel in channels:
        if channel["rate"] > 0:
            adjacency[channel["source"]].append(channel["target"])
    reachable = set(range(n))
    for mask in masks:
        queue = list(reachable)
        for u in queue:
            for v in adjacency[u]:
                if v not in reachable:
                    reachable.add(v)
                    queue.append(v)
        reachable = {u for u in reachable if mask[u]}
        if not reachable:
            result["outcome"] = "impossible_record"
            return finish(
                "IMPOSSIBLE_RECORD", "no_positive_rate_path_through_observations"
            )
    src = [c["source"] for c in channels]
    dst = [c["target"] for c in channels]
    data = [c["rate"] for c in channels]
    q = coo_matrix(
        (data + [-r for r in data], (src + src, dst + src)), shape=(n, n)
    ).tocsc()
    clock = max(rates)
    lower = Fraction(1) if masks.all() else Fraction(0)
    phi, eta, steps = [], [], 0
    progress = _frequency_progress.get()
    if progress:
        progress(0, modulus // 2 + 1)
    try:
        k = 0
        while k <= modulus // 2:
            if monotonic() >= deadline:
                raise TimeoutError
            mid, err, count = enclose_frequency(
                channels,
                occupancy,
                q,
                times,
                masks,
                k,
                modulus,
                deadline,
                mode == "enclosure" or (k == 0 and not masks.all()),
            )
            if not all(math.isfinite(v) for v in (mid.real, mid.imag, err)):
                raise ArithmeticError("nonfinite_frequency_result")
            phi.append(mid)
            eta.append(err)
            steps += count
            if k == 0:
                if not masks.all():
                    lower = max(Fraction(0), Fraction(mid.real) - Fraction(err))
                if "grid_size" not in params and lower > 0:
                    while (
                        modulus < 257
                        and poisson_tail_upper(clock * times[-1], modulus // 2 - span)
                        > Fraction(tol) * lower
                    ):
                        modulus += 2
                result["fourier_grid_size"] = modulus
            k += 1
            result.update(completed_frequencies=k, BDF_steps=steps)
            if progress:
                progress(k, modulus // 2 + 1)
        result.update(
            _assemble(
                phi,
                eta,
                clock,
                times[-1],
                span,
                tol,
                mode == "enclosure",
                confidence,
                lower,
            )
        )
    except TimeoutError:
        return finish("LIMIT_REACHED", "time_budget_exhausted")
    except ArithmeticError as e:
        return finish("UNRESOLVED", str(e))
    if result.get("reason") == "integer_unresolved_on_fourier_grid":
        return finish("UNRESOLVED", result["reason"])
    if mode == "enclosure" and (
        result["total_variation_upper"] is None or result["total_variation_upper"] > tol
    ):
        return finish(
            "UNRESOLVED",
            result.get("reason", "requested_posterior_accuracy_not_reached"),
        )
    return finish("COMPLETE")
