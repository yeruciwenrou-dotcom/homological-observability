"""Preparation, evidence identity and execution of a marked experiment."""

import hashlib
import json
import math

from scipy.special import logsumexp

from ._marked_process import MarkedProcess, PropagationLimit
from ._record_inputs import fields, marked_time, number, result_document
from .channels import native_request
from .model import _array


def model_prior(
    knowledge, source, *, original=False, source_request=None, verified=None
):
    """Project archived knowledge onto the prior for an acquisition."""
    values, logs = (
        ("prior_values", "prior_log_values") if original else ("values", "log_values")
    )
    prior = dict(basis="prior", source=source, values=knowledge[values])
    definition = "prior_definition" if original else "definition"
    if definition in knowledge:
        prior["definition"] = knowledge[definition]
    if logs in knowledge:
        prior["log_values"] = knowledge[logs]
    if source_request is not None and verified is not None:
        from .weight_knowledge import inheritance_record

        prior["inheritance"] = inheritance_record(source_request, verified)
    elif original and "inheritance" in knowledge:
        from copy import deepcopy

        prior["inheritance"] = deepcopy(knowledge["inheritance"])
    return prior


def independent_acquisition(acquisition_id, previous_id, parent_digest):
    from ._record_inputs import text

    text(acquisition_id, "new acquisition ID")
    text(previous_id, "earlier acquisition ID")
    if acquisition_id == previous_id:
        raise ValueError("a new independent experiment needs its own acquisition ID")
    return {
        "id": acquisition_id,
        "independent_given_model_of": previous_id,
        "parent_request_sha256": parent_digest,
    }


def posterior_prior(knowledge, previous_id, **origin):
    source = f"posterior from {previous_id}"
    if knowledge.get("evidence_sha256"):
        source += f" ({knowledge['evidence_sha256']})"
    return model_prior(knowledge, source, **origin)


WEIGHT_ADOPTION_HINT = (
    "To use a numerical estimate as a planning assumption, take conditioned_weights "
    "from the source posterior and call adopt_current_weights on that current-weight "
    "request. See docs/FINITE_RECORDS.md#using-a-numerical-posterior-for-planning. "
    "To locate the installed guide, run homological-observability posterior --help."
)


class UnresolvedSource(ValueError):
    """The predecessor cannot supply model knowledge for another acquisition."""

    def __init__(self, status, reason, *, details=None):
        self.status = status
        self.reason = reason
        self.details = details or {}
        message = (
            f"resolve the current evidence before using the next experiment: {reason}"
        )
        if reason == "derived_numeric_not_transfer_qualified" or self.details.get(
            "can_adopt_numeric_weights"
        ):
            message += ". " + WEIGHT_ADOPTION_HINT
        super().__init__(message)


def evidence_identity(request, record, *, legacy=False):
    # Targets and decision losses do not change the likelihood of this record.
    parts = {
        key: request.get(key) for key in ("model", "initial", "candidates", "time_unit")
    }
    if "acquisition" in request:
        parts["acquisition_id"] = request["acquisition"]["id"]
    if "symbols" in record:
        parts["emissions"] = request.get("emissions")
    parts["record"] = record

    if not legacy:

        def time_key(v):
            t = marked_time(v, "evidence clock")
            return t.numerator if t.denominator == 1 else str(t)

        if "times" in record:
            parts["record"] = dict(record, times=[time_key(v) for v in record["times"]])
        if parts["candidates"]:
            parts["candidates"] = [
                dict(
                    c,
                    segments=[
                        dict(s, start=time_key(s["start"])) for s in c["segments"]
                    ],
                )
                if "segments" in c
                else c
                for c in parts["candidates"]
            ]

    def canonical(v):
        if isinstance(v, dict):
            return {k: canonical(x) for k, x in v.items()}
        if isinstance(v, list):
            return [canonical(x) for x in v]
        if isinstance(v, float) and v.is_integer():
            return int(v)
        return v

    data = json.dumps(
        canonical(parts), sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(data.encode()).hexdigest()


def verified_identity(request, record, signature):
    """Upgrade only evidence whose original record and instrument verify the signature."""
    current = evidence_identity(request, record)
    if signature == current or (
        signature and signature == evidence_identity(request, record, legacy=True)
    ):
        return current
    return None


def canonical_continuation(request, document):
    """Derive a fresh request only from a verified legacy evidence binding."""
    result = document["result"]
    onboard = document["schema_name"] == "homological-observability.onboard"
    details = result.get("acquisition", {}) if onboard else result
    migration = details.get("evidence_migration")
    if not migration:
        return request
    source = request["mechanism"] if onboard else request
    weights = source["weights"]
    old, new = migration["original_sha256"], migration["canonical_sha256"]
    if weights.get("evidence_sha256") != old or old == new:
        return request
    records = [source.get("record"), weights.get("source_record")]
    if onboard and not source.get("record"):
        # An imported table itself can carry the original, bound observation.
        source_request = result["posterior_request"]
        bindings = [(source_request, source_request["record"])]
    else:
        bindings = [(source, record) for record in records if record is not None]
    if not any(
        verified_identity(model, record, old) == new for model, record in bindings
    ):
        return request
    canonical = dict(source, weights=dict(weights, evidence_sha256=new))
    return dict(request, mechanism=canonical) if onboard else canonical


def extends_record(old, new):
    """Determine inclusion for point observations and whole-window counters."""
    frames = "symbols" if "symbols" in old else "likelihoods"
    if frames not in new:
        return False
    old_times, new_times = _times(old["times"]), _times(new["times"])
    observations = dict(zip(new_times, new[frames]))
    if any(observations.get(t) != frame for t, frame in zip(old_times, old[frames])):
        return False
    return all(
        key not in old or (old[key] == new.get(key) and old_times[-1] == new_times[-1])
        for key in ("counter", "exact_readout")
    )


def _times(raw):
    times = [marked_time(t, "acquisition time") for t in _array(raw, label="times")]
    if not times or times[0] < 0 or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("times must be nonnegative and strictly increasing")
    return times


def effective_candidate(candidate, horizon):
    horizon = marked_time(horizon, "record horizon")
    return dict(
        candidate,
        segments=[
            s
            for s in candidate.get("segments", [])
            if marked_time(s["start"], "rate breakpoint") < horizon
        ],
    )


class _Schedule:
    def __init__(self, request, candidate, horizon):
        fields(
            candidate,
            ("name", "rates", "segments"),
            ("name", "rates"),
            "rate candidate",
        )
        self.clock_exponent = request.get("_clock_exponent", 0)
        entries = [(0, candidate["rates"])]
        for row in _array(candidate.get("segments", []), label="rate segments"):
            fields(row, ("start", "rates"), ("start", "rates"), "rate segment")
            start = marked_time(row["start"], "rate breakpoint")
            if start >= horizon:
                continue  # Full calibration was validated before selecting the window.
            if start <= entries[-1][0]:
                raise ValueError(
                    "breakpoints must increase within the observation window"
                )
            entries.append((start, row["rates"]))
        rates = entries[0][1]
        if any(
            not isinstance(row, dict) or row.keys() != rates.keys()
            for _, row in entries
        ):
            raise ValueError("segments must share the same directed channels")
        window = {e: max(number(row[e], "rate") for _, row in entries) for e in rates}
        # A closed interval contributes no jumps. Bound the common lattice for
        # every segment using the time during which a physical channel is open.
        active_time = sum(
            stop - start
            for (start, r), stop in zip(
                entries, [t for t, _ in entries[1:]] + [horizon]
            )
            if any(r.values())
        )
        try:
            duration = math.ldexp(active_time, self.clock_exponent)
        except OverflowError as error:
            raise PropagationLimit("active_clock_outside_numeric_range") from error
        self.entries = [
            (
                t,
                MarkedProcess(
                    request,
                    {"name": candidate["name"], "rates": r},
                    duration,
                    window,
                ),
            )
            for t, r in entries
        ]
        self.base = self.entries[0][1]

    def propagate(self, array, start, end, *, advance=MarkedProcess.propagate):
        for i, (t, p) in enumerate(self.entries):
            stop = (
                min(end, self.entries[i + 1][0]) if i + 1 < len(self.entries) else end
            )
            dt = stop - max(start, t)
            if dt > 0 and p.nu:
                scaled_dt = math.ldexp(dt, self.clock_exponent)
                if not scaled_dt:
                    raise PropagationLimit(
                        "positive_clock_interval_outside_numeric_range"
                    )
                array = advance(p, array, scaled_dt)
        if sum(p.steps for _, p in self.entries) > self.base.max_steps:
            raise PropagationLimit("uniformization_step_budget")
        return array

    def reachable(self, states, start, end):
        for i, (t, process) in enumerate(self.entries):
            stop = (
                min(end, self.entries[i + 1][0]) if i + 1 < len(self.entries) else end
            )
            if stop <= max(start, t):
                continue
            queue = list(states)
            for u in queue:
                for v in process.adjacent[u]:
                    if v not in states:
                        states.add(v)
                        queue.append(v)
        return states

    def log_bound(self, log_z):
        terms = [self.base.log_escape_bound] + [
            x for _, p in self.entries for x in p.log_step_tails
        ]
        return min(0.0, float(logsumexp(terms)) - log_z)

    def bound(self, log_z):
        return math.exp(self.log_bound(log_z))


def _finish(request, name, result, reason=None):
    if reason:
        result["reason"] = str(reason)
    return result_document(
        name, native_request(request), "LIMIT_REACHED" if reason else "COMPLETE", result
    )
