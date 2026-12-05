"""Sufficient conditions for inheriting model weights when a source action is tied."""

from collections import defaultdict
from fractions import Fraction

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
