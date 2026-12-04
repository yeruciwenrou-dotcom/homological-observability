"""Sufficient conditions for inheriting model weights when a source action is tied."""

from collections import defaultdict
from fractions import Fraction
from math import isfinite

from ._record_inputs import marked_time


def _blind_frames(source):
    record = source["record"]
    if "likelihoods" in record:
        return all(len(set(frame.values())) == 1 for frame in record["likelihoods"])

    # Emission rows are normalized by the calibration. Only symbols actually
    # present in the record matter to its likelihood.
    symbols = sorted(set(record["symbols"]))
    masks = set()
    for row in source["emissions"].values():
        total = sum(map(Fraction, row.values()))
        masks.add(tuple(Fraction(row.get(s, 0)) / total for s in symbols))
    return len(masks) == 1


def _prepared_reachable_states(source, candidates, horizon):
    """Overapproximate the source path support using positive in-window rates."""
    active = set()
    for candidate in candidates:
        for segment in (
            dict(start=0, rates=candidate["rates"]),
            *candidate.get("segments", []),
        ):
            if marked_time(segment["start"], "source rate breakpoint") >= horizon:
                break
            active.update(eid for eid, rate in segment["rates"].items() if rate > 0)
    edges = defaultdict(set)
    for channel in source["model"]["channels"]:
        if channel["id"] in active:
            edges[channel["from"]].add(channel["to"])
    reachable = {state for state, mass in source["initial"].items() if mass > 0}
    pending = list(reachable)
    for state in pending:
        for end in edges[state] - reachable:
            reachable.add(end)
            pending.append(end)
    return reachable


def _same_observation_law(source, candidates):
    """Compare exact generators on the recorded state and instrument count."""
    if len(candidates) == 1:
        return True
    record = source["record"]
    if not {"counter", "exact_readout"}.intersection(record) and _blind_frames(source):
        return True
    horizon = marked_time(record["times"][-1], "source horizon")
    counter = record.get("counter")
    increments = (
        record.get("exact_readout", {}).get("quantity", {}).get("increments", {})
    )
    transitions = []
    reachable = _prepared_reachable_states(source, candidates, horizon)
    for channel in source["model"]["channels"]:
        eid = channel["id"]
        start, end = channel["from"], channel["to"]
        if start not in reachable:
            continue
        if counter is not None:
            eta = Fraction(counter["efficiencies"][eid])
            marks = ((0, 1 - eta), (1, eta))
        else:
            marks = ((increments.get(eid, 0), 1),)
        for mark, factor in marks:
            if factor and (start != end or mark):
                transitions.append((eid, (start, end, mark), factor))

    def schedule(candidate):
        changes = []
        for segment in (
            dict(start=0, rates=candidate["rates"]),
            *candidate.get("segments", []),
        ):
            t = marked_time(segment["start"], "source rate breakpoint")
            if t >= horizon:
                break
            rates = defaultdict(Fraction)
            for eid, key, factor in transitions:
                rates[key] += Fraction(segment["rates"][eid]) * factor
            if not changes or changes[-1][1] != rates:
                changes.append((t, rates))
        return changes

    reference = schedule(candidates[0])
    return all(schedule(c) == reference for c in candidates[1:])


def transferable_weights(source, result):
    """Return declared weights that Bayes' rule preserves exactly, or None."""
    from ._marked_experiment import extends_record, verified_identity

    if not result.get("mixture"):
        return None
    spec = source["weights"]
    record = source["record"]
    signature = spec.get("evidence_sha256")
    current = verified_identity(source, record, signature) if signature else None

    if spec["basis"] == "prior":
        values, logs = "values", "log_values"
    elif "prior_values" in spec:
        values, logs = "prior_values", "prior_log_values"
    elif current:
        # The current, verified, externally supplied posterior already includes
        # every frame. Running the old target decision adds no new evidence.
        values, logs = "values", "log_values"
    elif (
        signature
        and spec.get("source_record") is not None
        and verified_identity(source, spec["source_record"], signature)
        and extends_record(spec["source_record"], record)
    ):
        values, logs = "values", "log_values"
    else:
        return None

    known = spec[values]
    compatible = {
        m["name"]
        for m in result["models"]
        if m.get("pmf")
        and m.get("log_evidence") is not None
        and isfinite(m["log_evidence"])
    }
    impossible = {
        m["name"] for m in result["models"] if m.get("outcome") == "impossible_record"
    }
    supported = [c for c in source["candidates"] if known[c["name"]] > 0]
    if not all(c["name"] in compatible | impossible for c in supported):
        return None
    supported = [c for c in supported if c["name"] in compatible]
    if not supported:
        return None
    supplied_current = current and values == "values" and spec["basis"] != "prior"
    if not supplied_current and not _same_observation_law(source, supported):
        return None
    if not any(known[name] > 0 for name in impossible):
        return {"values": known, **({"log_values": spec[logs]} if logs in spec else {})}

    # Only a proven zero likelihood removes prior support. Equal nonzero
    # likelihoods on the survivors preserve their original relative weights.
    retained = {
        name: Fraction(v) if name in compatible else Fraction(0)
        for name, v in known.items()
    }
    normalizer = sum(retained.values())
    transferred = {
        "values": {name: float(v / normalizer) for name, v in retained.items()}
    }
    if logs in spec:
        from scipy.special import logsumexp

        shift = float(
            logsumexp([spec[logs][name] for name, v in retained.items() if v])
        )
        transferred["log_values"] = {
            name: spec[logs][name] - shift if v else None
            for name, v in retained.items()
        }
    return transferred
