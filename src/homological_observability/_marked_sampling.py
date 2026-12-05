"""Paired prospective losses from new marked paths and shared detector draws."""

import math
from functools import lru_cache

import numpy as np

from ._integer_io import native_integer
from ._marked_experiment import _finish, _Schedule, _times
from ._marked_process import PropagationLimit, distribution
from ._record_inputs import fields, marked_time, number, text
from .channels import ChannelQuantity


def _sample_path(rng, process, candidate, frame_times, initial, quantities, budget):
    states = process.states
    graph = process.graph
    state = rng.choice(len(states), p=initial)
    start = states[state]
    totals = [0] * len(quantities)
    symbols = {}
    rates = candidate["rates"]
    changes = {
        marked_time(row["start"], "rate breakpoint"): row["rates"]
        for row in candidate.get("segments", [])
        if marked_time(row["start"], "rate breakpoint") <= max(frame_times)
    }
    previous = 0
    events = 0
    for stop in sorted(frame_times | changes.keys()):
        duration = float(stop - previous)
        if stop > previous and duration == 0 and any(rates.values()):
            raise PropagationLimit("positive_clock_interval_outside_numeric_range")
        now = 0.0
        while now < duration:
            outgoing = [
                c
                for c in graph.channels.values()
                if c.source == states[state] and rates[c.name] > 0
            ]
            rate = math.fsum(rates[c.name] for c in outgoing)
            if not rate:
                break
            hazard = rng.exponential()
            if hazard > (duration - now) * rate:
                break
            next_time = now + hazard / rate
            if next_time <= now:
                raise PropagationLimit("sampled_event_time_outside_numeric_resolution")
            now = min(next_time, duration)
            events += 1
            if events > budget:
                raise PropagationLimit("sampled_path_event_budget")
            channel = outgoing[
                rng.choice(len(outgoing), p=[rates[c.name] / rate for c in outgoing])
            ]
            state = states.index(channel.destination)
            for i, q in enumerate(quantities):
                totals[i] += q.step(channel.name)
        if stop in frame_times:
            symbols[stop] = str(
                rng.choice(process.symbols, p=process.emission[:, state])
            )
        rates = changes.get(stop, rates)
        previous = stop
    for i, q in enumerate(quantities):
        totals[i] += q.offsets.get(states[state], 0) - q.offsets.get(start, 0)
    return symbols, totals


def sample_protocols(request, names, weights, protocols, *, infer):
    settings = fields(
        request["sampling"],
        ("pairs", "seed", "confidence", "max_events_per_path"),
        ("pairs", "seed"),
        "paired sampling",
    )
    pairs = native_integer(settings["pairs"], "pairs")
    seed = native_integer(settings["seed"], "seed")
    confidence = number(settings.get("confidence", 0.95), "confidence")
    budget = native_integer(
        settings.get("max_events_per_path", 100000), "max_events_per_path"
    )
    if pairs < 2 or seed < 0 or not 0 < confidence < 1 or budget < 1:
        raise ValueError(
            "sampling needs at least two pairs, a nonnegative seed, a positive event budget and confidence between zero and one"
        )
    rng = np.random.default_rng(seed)
    schedules, labels = [], []
    for p in protocols:
        fields(
            p, ("name", "times", "exact_readout"), ("name", "times"), "future protocol"
        )
        labels.append(text(p["name"], "protocol name"))
        schedules.append(_times(p["times"]))
    if len(set(labels)) != len(labels) or len({t[-1] for t in schedules}) != 1:
        raise ValueError(
            "future protocols need distinct names and the same target horizon"
        )
    result = {
        "target": request["target"]["name"],
        "protocols": [],
        "sampling": {
            "method": "candidate-stratified independent paths; shared path and detector draws across protocols",
            "pairs_per_model": pairs,
            "seed": seed,
            "confidence": confidence,
            "completed_pairs": 0,
            "equal_retained_loss_action": False,
            "interval_scope": "per comparison Hoeffding interval for the expected loss of the numerical decision rule; floating-point propagation unenclosed",
        },
    }
    future = {k: v for k, v in request.items() if k not in {"protocols", "sampling"}}
    if "weights" in request:
        future["weights"] = dict(request["weights"], basis="prior")
    query = request["query"]
    fp, fn = query.get("false_positive", 1), query.get("false_negative", 1)
    bound = max(fp, fn) if query["kind"] == "nonzero" else 1

    # The estimator accumulates normalized empirical losses. Reject a scale
    # that cannot retain one observed loss after stratification and averaging.
    if query["kind"] == "nonzero":
        smallest_weight = (
            min((w for w in weights if w > 0), default=1) if weights is not None else 1
        )
        if math.log(min(fp, fn)) - math.log(bound) + math.log(
            smallest_weight
        ) - math.log(pairs) < math.log(float.fromhex("0x1p-1022")):
            return _finish(
                request,
                "marked-protocol-comparison",
                result,
                "sampled_loss_scale_outside_numeric_range",
            )

    def loss(action, value):
        if query["kind"] == "integer":
            return float(value != action)
        return (
            (fp / bound if value == 0 else fn / bound) if bool(value) != action else 0.0
        )

    @lru_cache(maxsize=256)
    def decisions(i, symbols, observed):
        rec = {"times": protocols[i]["times"], "symbols": list(symbols)}
        if observed is not None:
            rec["exact_readout"] = {
                "quantity": protocols[i]["exact_readout"],
                "value": observed,
            }
        posterior = infer(dict(future, record=rec))
        r = posterior["result"]
        decisions = [m["decision"] for m in r["models"]]
        mixture = (
            r["mixture"]["decision"]
            if r["mixture"]
            else (decisions[0] if len(decisions) == len(names) == 1 else None)
        )
        if posterior["status"] != "COMPLETE":
            if r.get("reason") != "event_action_depends_on_conditional_truncation":
                raise PropagationLimit(r["reason"])
            for d in [*decisions, mixture]:
                if d is not None and d["action"] is None:
                    if d["loss_if_positive"] != d["loss_if_negative"]:
                        raise PropagationLimit(r["reason"])
                    # The sampled object is the declared numerical decision rule.
                    d["action"] = False
        return decisions, mixture

    n, m = len(protocols), len(names)
    per_model = np.zeros((n, m))
    mix_total = np.zeros(n)
    delta_total = np.zeros(n)
    times = set(t for ts in schedules for t in ts)
    try:
        processes = [
            _Schedule(request, c, schedules[0][-1]).base for c in request["candidates"]
        ]
        graph = processes[0].graph
        initial = distribution(request["initial"], graph.states, "preparation")
        quantities = [processes[0].target]
        readouts = {}
        for i, p in enumerate(protocols):
            if "exact_readout" in p:
                readouts[i] = len(quantities)
                quantities.append(ChannelQuantity.parse(p["exact_readout"], graph))
        for rep in range(pairs):
            mix = np.zeros(n)
            for j, (process, candidate) in enumerate(
                zip(processes, request["candidates"])
            ):
                frames, counts = _sample_path(
                    rng, process, candidate, times, initial, quantities, budget
                )
                for i, ts in enumerate(schedules):
                    per, mixed = decisions(
                        i,
                        tuple(frames[t] for t in ts),
                        counts[readouts[i]] if i in readouts else None,
                    )
                    if per[j] is None or (
                        weights is not None and weights[j] and mixed is None
                    ):
                        raise PropagationLimit(
                            "sampled_record_lacks_supported_decision"
                        )
                    per_model[i, j] += loss(per[j]["action"], counts[0])
                    if weights is not None and weights[j]:
                        mix[i] += weights[j] * loss(mixed["action"], counts[0])
            mix_total += mix
            delta_total += mix[0] - mix
            result["sampling"]["completed_pairs"] = rep + 1
    except PropagationLimit as reason:
        return _finish(request, "marked-protocol-comparison", result, reason)

    radius = math.sqrt(math.log(2 / (1 - confidence)) / (2 * pairs))

    def interval(mean, rad, low, high):
        return [bound * max(low, mean - rad), bound * min(high, mean + rad)]

    for i, (p, risks) in enumerate(zip(protocols, per_model / pairs)):
        row = {
            "name": labels[i],
            "number_of_frames": len(schedules[i]),
            "times": p["times"],
            "paired_samples": pairs,
            "record_count_scope": "paired paths per model",
            "extra_counter": p.get("exact_readout", {}).get("name"),
            "risks_by_model": {
                name: bound * min(1.0, risk)
                for name, risk in zip(names, risks.tolist())
            },
            "intervals_by_model": {
                k: interval(v, radius, 0, 1) for k, v in zip(names, risks.tolist())
            },
            "mixture_risk": None,
            "risk_with_model_known": None,
            "floating_point": "unenclosed",
        }
        if weights is not None:
            risk, delta = float(mix_total[i] / pairs), float(delta_total[i] / pairs)
            known = float(np.dot(weights, risks))
            same = schedules[i] == schedules[0] and p.get("exact_readout") == protocols[
                0
            ].get("exact_readout")
            row.update(
                mixture_risk=bound * min(1.0, max(-1.0, risk)),
                mixture_risk_interval=interval(risk, radius, 0, 1),
                risk_with_model_known=bound * min(1.0, max(-1.0, known)),
                model_known_risk_interval=interval(known, radius, 0, 1),
                improvement_from_baseline=bound * min(1.0, max(-1.0, delta)),
                paired_improvement_interval=[0.0, 0.0]
                if same
                else interval(delta, 2 * radius, -1, 1),
            )
        result["protocols"].append(row)
    return _finish(request, "marked-protocol-comparison", result)
