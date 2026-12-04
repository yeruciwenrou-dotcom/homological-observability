"""Finite instrument memory for missed physical events and independent dark counts."""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
from scipy.stats import poisson

from ._integer_io import native_integer
from ._marked_process import PropagationLimit
from ._record_inputs import fields, marked_time, number
from .channels import ChannelQuantity, ChannelSupport


def add_counter(request):
    """Lift the recorded detection count, allowing overflow as an absorbing count level."""
    spec = fields(
        request["record"]["counter"],
        ("value", "efficiencies", "dark_mean"),
        ("value", "efficiencies", "dark_mean"),
        "recorded total",
    )
    k = native_integer(spec["value"], "detected total")
    mean = number(spec["dark_mean"], "mean dark counts for the whole record")
    if k < 0 or mean < 0:
        raise ValueError("detected count and expected dark count must be nonnegative")
    graph = ChannelSupport.parse(request["model"])
    target = ChannelQuantity.parse(request["target"], graph)
    if (
        not isinstance(spec["efficiencies"], dict)
        or spec["efficiencies"].keys() != graph.channels.keys()
    ):
        raise ValueError("declare a detection probability for every physical channel")
    eta = {
        e: number(v, "detection probability") for e, v in spec["efficiencies"].items()
    }
    if any(v < 0 or v > 1 for v in eta.values()):
        raise ValueError("detection probabilities must be between zero and one")
    levels = k + 2
    budget = native_integer(
        request.get("limits", {}).get("max_cells", 200000), "max_cells"
    )
    if levels * (len(graph.states) + 2 * len(graph.channels)) > budget:
        raise PropagationLimit("detector_count_budget")
    ids = {
        (s, j): str(i * levels + j)
        for i, s in enumerate(graph.states)
        for j in range(levels)
    }
    channels = []
    origins = {}
    increments = {}
    for e, ch in graph.channels.items():
        for j in range(levels):
            for detected, f in ((0, 1 - eta[e]), (1, eta[e])):
                if not f:
                    continue
                name = str(len(channels))
                dest = min(j + detected, levels - 1)
                channels.append(
                    {
                        "id": name,
                        "from": ids[ch.source, j],
                        "to": ids[ch.destination, dest],
                    }
                )
                origins[name] = e, f
                increments[name] = target.step(e)

    import sys

    from ._marked_experiment import effective_candidate

    candidates = [
        effective_candidate(c, request["record"]["times"][-1])
        for c in request["candidates"]
    ]
    rates_used = [
        rates
        for c in candidates
        for rates in [c["rates"], *(s["rates"] for s in c.get("segments", []))]
    ]
    peak_rate = (
        max(number(r, "channel rate") for row in rates_used for r in row.values())
        if graph.channels
        else 0
    )
    tiny_split = any(
        0 < r and 0 < f and r * f < sys.float_info.min
        for row in rates_used
        for e, r in row.items()
        for f in (eta[e], 1 - eta[e])
    )
    exponent = math.frexp(peak_rate)[1] if tiny_split and peak_rate else 0

    def expand(rates):
        if set(rates) != graph.channels.keys():
            raise ValueError("rates must cover exactly the original physical events")
        result = {}
        for u, (e, f) in origins.items():
            rate = number(rates[e], "rate")
            result[u] = math.ldexp(rate, -exponent) * f
            if rate > 0 and f > 0 and result[u] < sys.float_info.min:
                raise PropagationLimit("positive_detector_rate_outside_numeric_range")
        return result

    def candidate(c):
        fields(c, ("name", "rates", "segments"), ("name", "rates"), "candidate")
        expanded = {"name": c["name"], "rates": expand(c["rates"])}
        if "segments" in c:
            expanded["segments"] = []
            for s in c["segments"]:
                fields(s, ("start", "rates"), ("start", "rates"), "rate segment")
                expanded["segments"].append(
                    {"start": s["start"], "rates": expand(s["rates"])}
                )
        return expanded

    if set(request["emissions"]) != set(graph.states) or set(request["initial"]) - set(
        graph.states
    ):
        raise ValueError(
            "detector augmentation requires declared emission and preparation states"
        )
    initial = {ids[s, 0]: p for s, p in request["initial"].items()}
    emissions = {u: request["emissions"][s] for (s, _), u in ids.items()}
    lifted = dict(
        request,
        model={
            "states": list(ids.values()),
            "initial_states": [ids[s, 0] for s in graph.starts],
            "channels": channels,
        },
        target={
            "name": target.name,
            "increments": increments,
            "endpoint_potential": {
                u: target.offsets.get(s, 0) for (s, _), u in ids.items()
            },
        },
        candidates=[candidate(c) for c in candidates],
        initial=initial,
        emissions=emissions,
    )
    log_terms = poisson.logpmf(np.arange(k, -1, -1), mean)
    peak = float(np.max(log_terms))
    if not math.isfinite(peak):
        raise PropagationLimit("dark_count_likelihood_below_precision")
    terminal = np.tile(np.r_[log_terms - peak, -np.inf], len(graph.states))
    lifted["_clock_exponent"] = exponent
    return lifted, terminal, peak, ids


def _count_window(graph, initial, candidate, horizon):
    """Return positive-duration rate intervals and their union support."""
    from ._marked_experiment import effective_candidate
    from ._marked_process import reachable_states

    active = effective_candidate(candidate, horizon)
    rows = [candidate["rates"], *(s["rates"] for s in active["segments"])]
    starts = [
        0,
        *(marked_time(s["start"], "rate breakpoint") for s in active["segments"]),
    ]
    intervals = [
        (row, stop - start)
        for row, start, stop in zip(rows, starts, starts[1:] + [horizon])
        if stop > start
    ]
    available = {
        e: max((row[e] for row, _ in intervals), default=0) for e in graph.channels
    }
    return intervals, available, reachable_states(graph, initial, available)


def excluded_count_candidates(request, quantity, value, horizon):
    """Prove a readout lies beyond a candidate's one-sided count support."""
    from ._marked_process import distribution

    graph = ChannelSupport.parse(request["model"])
    counter = ChannelQuantity.parse(quantity, graph)
    initial = distribution(request["initial"], graph.states, "preparation")
    potentials = {s: counter.offsets.get(s, 0) for s in graph.states}
    prepared = [potentials[s] for s, p in zip(graph.states, initial) if p > 0]
    excluded = set()
    for c in request["candidates"]:
        _, available, reached = _count_window(graph, initial, c, horizon)
        steps = [
            counter.step(e)
            for e, ch in graph.channels.items()
            if available[e] > 0 and ch.source in reached
        ]
        # Endpoint differences telescope along every path. These total edge
        # increments do not depend on the quantity's cochain representation.
        total_steps = [
            counter.step(e) + potentials[ch.destination] - potentials[ch.source]
            for e, ch in graph.channels.items()
            if available[e] > 0 and ch.source in reached
        ]
        # The endpoint potential is measured relative to the prepared state.
        # The union graph gives a safe superset across the entire schedule.
        if (
            (
                value < min(potentials[s] for s in reached) - max(prepared)
                and all(a >= 0 for a in steps)
            )
            or (
                value > max(potentials[s] for s in reached) - min(prepared)
                and all(a <= 0 for a in steps)
            )
            or (value < 0 and all(a >= 0 for a in total_steps))
            or (value > 0 and all(a <= 0 for a in total_steps))
        ):
            excluded.add(c["name"])
    return excluded


def add_exact_count(request, quantity, horizon):
    """Lift a signed observable and return the final count attached to each state."""
    from ._marked_process import (
        distribution,
        poisson_cutoff,
        truncation_log_budget,
    )

    graph = ChannelSupport.parse(request["model"])
    counter = ChannelQuantity.parse(quantity, graph)
    target = ChannelQuantity.parse(request["target"], graph)
    max_load = max_step = 0
    preparation = distribution(request["initial"], graph.states, "preparation")
    for c in request["candidates"]:
        intervals, _, reached = _count_window(graph, preparation, c, horizon)
        load = 0
        for r, duration in intervals:
            if not isinstance(r, dict) or r.keys() != graph.channels.keys():
                raise ValueError(
                    "each segment must define the declared physical channels"
                )
            per_state = dict.fromkeys(graph.states, 0.0)
            for name, ch in graph.channels.items():
                rate = number(r[name], "channel rate")
                if rate < 0:
                    raise ValueError("channel rates must be nonnegative")
                if ch.source in reached and rate and counter.step(name):
                    per_state[ch.source] += rate
                    max_step = max(max_step, abs(counter.step(name)))
            load += Fraction(max(per_state.values())) * duration
        max_load = max(max_load, load)
    if max_load > 10**7:
        raise PropagationLimit("observed_clock_budget")
    # One upward rounding of the integrated rate bounds every segment.
    cutoff, tail = poisson_cutoff(
        math.nextafter(float(max_load), math.inf) if max_load else 0.0,
        truncation_log_budget(request),
    )
    pot = {s: counter.offsets.get(s, 0) for s in graph.states}
    low = -max(pot.values()) - cutoff * max_step
    high = -min(pot.values()) + cutoff * max_step
    width = high - low + 1
    budget = native_integer(
        request.get("limits", {}).get("max_cells", 200000), "max_cells"
    )
    if (width + 1) * (len(graph.channels) + len(graph.states)) > budget:
        raise PropagationLimit("signed_readout_budget")
    # Outside the retained window, keep all rates and make the lost-count flag permanent.
    levels = range(width + 1)
    ids = {
        (s, j): str(i * (width + 1) + j)
        for i, s in enumerate(graph.states)
        for j in levels
    }
    channels = []
    origins = {}
    increments = {}
    for e, ch in graph.channels.items():
        for j in levels:
            dest = j + counter.step(e)
            if j == width or not 0 <= dest < width:
                dest = width
            key = str(len(channels))
            channels.append(
                {"id": key, "from": ids[ch.source, j], "to": ids[ch.destination, dest]}
            )
            origins[key] = e
            increments[key] = target.step(e)

    def expand(rates):
        return {key: rates[e] for key, e in origins.items()}

    candidates = []
    for c in request["candidates"]:
        fields(c, ("name", "rates", "segments"), ("name", "rates"), "candidate")
        candidates.append(
            {
                "name": c["name"],
                "rates": expand(c["rates"]),
                "segments": [
                    {"start": r["start"], "rates": expand(r["rates"])}
                    for r in c.get("segments", [])
                ],
            }
        )
    if set(request["emissions"]) != set(graph.states) or set(request["initial"]) - set(
        graph.states
    ):
        raise ValueError(
            "signed observations require declared emission and preparation states"
        )
    initial = {ids[s, -pot[s] - low]: p for s, p in request["initial"].items()}
    lifted = dict(
        request,
        model={
            "states": list(ids.values()),
            "initial_states": [ids[s, -pot[s] - low] for s in graph.starts],
            "channels": channels,
        },
        target={
            "name": target.name,
            "increments": increments,
            "endpoint_potential": {
                u: target.offsets.get(s, 0) for (s, j), u in ids.items()
            },
        },
        candidates=candidates,
        initial=initial,
        emissions={u: request["emissions"][s] for (s, _), u in ids.items()},
    )
    labels = [low + j + pot[s] if j != width else None for s, j in ids]
    return lifted, labels, ids, tail
