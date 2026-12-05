"""Exact finite Bayes witness for single-step absorption with a common exit rate."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from fractions import Fraction as Q


class Stop(Exception):
    def __init__(self, status, reason):
        self.status, self.reason = status, reason
        super().__init__(reason)


@dataclass
class Budget:
    max_states: int = 128
    max_channels: int = 512
    max_candidates: int = 128
    max_rational_bits: int = 8192
    max_binding_bytes: int = 2_000_000
    peak_rational_bits: int = 0

    def scalar(self, q):
        q = Q(q)
        bits = max(q.numerator.bit_length(), q.denominator.bit_length())
        self.peak_rational_bits = max(self.peak_rational_bits, bits)
        if bits > min(self.max_rational_bits, 8192):
            raise Stop("resource_limit", "rational_bits_budget")
        return q

    def sum(self, values):
        answer = Q()
        for value in values:
            answer = self.scalar(answer + value)
        return answer


def obj(value, allowed, required, label):
    if not isinstance(value, dict):
        raise Stop("invalid_input", label + "_must_be_object")
    if set(value) - set(allowed):
        raise Stop("unsupported", label + "_unknown_fields")
    if set(required) - set(value):
        raise Stop("invalid_input", label + "_missing_fields")
    return value


def name(value, label):
    if not isinstance(value, str) or not value.strip():
        raise Stop("invalid_input", label + "_must_be_nonempty_string")
    return value


def number(value, label, budget):
    # Match public number()'s conversion before treating a numeric parameter as
    # an exact rational. Decimal/rational strings are not public rate/weight
    # marked input parameters, so they are not silently accepted here.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Stop("invalid_input", label + "_requires_json_number")
    try:
        v = float(value)
    except (ValueError, OverflowError):
        raise Stop("invalid_input", label + "_outside_binary64_range")
    if not math.isfinite(v) or v < 0:
        raise Stop("invalid_input", label + "_must_be_finite_nonnegative")
    return budget.scalar(Q(v))


def clock(value):
    # Public marked_time semantics: integer ticks stay exact; floating ticks
    # retain binary64; time strings represent exact rationals.
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise Stop("invalid_input", "invalid_clock_type")
    try:
        q = Q(value)
    except (ValueError, OverflowError, ZeroDivisionError):
        raise Stop("invalid_input", "invalid_clock_value")
    return q


def artifact_identity(request, *, legacy=False, budget=None):
    """Reproduce the existing binding format, INCLUDING list-order sensitivity.

    This compatibility specification was read from _marked_experiment.py;
    it is not a new scientific identity or an independent cryptographic design.
    It does not contain q or the original prior and never proves Bayes' rule.
    """
    b = Budget() if budget is None else budget
    record = request["record"]
    parts = {
        key: request.get(key) for key in ("model", "initial", "candidates", "time_unit")
    }
    if "acquisition" in request:
        parts["acquisition_id"] = request["acquisition"]["id"]
    if "symbols" in record:
        parts["emissions"] = request.get("emissions")
    parts["record"] = record
    if not legacy:

        def time_key(value):
            q = b.scalar(clock(value))
            return q.numerator if q.denominator == 1 else str(q)

        if "times" in record:
            parts["record"] = dict(record, times=[time_key(t) for t in record["times"]])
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

    def canonical(value):
        if isinstance(value, dict):
            return {k: canonical(v) for k, v in value.items()}
        if isinstance(value, list):
            return [canonical(v) for v in value]
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value

    try:
        data = json.dumps(
            canonical(parts), sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    except (TypeError, ValueError, OverflowError):
        raise Stop("invalid_input", "source_not_canonical_json")
    if len(data) > b.max_binding_bytes:
        raise Stop("resource_limit", "binding_bytes_budget")
    return hashlib.sha256(data).hexdigest()


def exact_distribution(raw, keys, label, budget, *, require_all=False):
    if not isinstance(raw, dict) or set(raw) - set(keys):
        raise Stop("invalid_input", label + "_unknown_labels")
    if require_all and set(raw) != set(keys):
        raise Stop("invalid_input", label + "_must_cover_candidates")
    weights = {key: number(raw.get(key, 0), label, budget) for key in keys}
    if budget.sum(weights.values()) != 1:
        # Public code permits a small normalization tolerance. This certificate
        # intentionally proves only exact normalized probabilities, never
        # guesses which nearby exact distribution was intended.
        raise Stop("unsupported", label + "_not_exactly_normalized")
    return weights


def _parse_source(request, budget):
    allowed = {
        "schema_version",
        "model",
        "initial",
        "candidates",
        "emissions",
        "time_unit",
        "source",
        "target",
        "query",
        "weights",
        "record",
        "acquisition",
        "limits",
        "propagation",
    }
    obj(
        request,
        allowed,
        {
            "schema_version",
            "model",
            "initial",
            "candidates",
            "time_unit",
            "weights",
            "record",
        },
        "request",
    )
    if type(request["schema_version"]) is not int or request["schema_version"] != 2:
        raise Stop("invalid_input", "schema_2_marked_record_required")
    name(request["time_unit"], "time_unit")
    if "acquisition" in request:
        acquisition = obj(
            request["acquisition"],
            {
                "id",
                "parent_request_sha256",
                "independent_given_model_of",
                "excluded_by_previous_observation",
            },
            {"id"},
            "acquisition",
        )
        name(acquisition["id"], "acquisition_id")
    model = obj(
        request["model"],
        {"states", "channels", "initial_states"},
        {"states", "channels"},
        "model",
    )
    states = model["states"]
    if not isinstance(states, list) or not states or len(states) > budget.max_states:
        raise Stop(
            "resource_limit"
            if isinstance(states, list) and states
            else "invalid_input",
            "state_list_limit_or_type",
        )
    for state in states:
        name(state, "state")
    if len(set(states)) != len(states):
        raise Stop("invalid_input", "duplicate_states")
    initial_states = model.get("initial_states", states)
    if (
        not isinstance(initial_states, list)
        or not initial_states
        or len(set(initial_states)) != len(initial_states)
        or not set(initial_states) <= set(states)
    ):
        raise Stop("invalid_input", "invalid_initial_states")
    initial = exact_distribution(request["initial"], states, "preparation", budget)
    prepared = [state for state, mass in initial.items() if mass]
    if len(prepared) != 1 or initial[prepared[0]] != 1:
        raise Stop("unsupported", "single_prepared_state_required")
    ready = prepared[0]
    if ready not in initial_states:
        raise Stop("invalid_input", "preparation_outside_initial_states")
    rows = model["channels"]
    if not isinstance(rows, list) or len(rows) > budget.max_channels:
        raise Stop(
            "resource_limit" if isinstance(rows, list) else "invalid_input",
            "channel_list_limit_or_type",
        )
    channels = {}
    for row in rows:
        obj(row, {"id", "from", "to"}, {"id", "from", "to"}, "channel")
        eid = name(row["id"], "channel_id")
        if eid in channels or row["from"] not in states or row["to"] not in states:
            raise Stop("invalid_input", "duplicate_channel_or_unknown_endpoint")
        channels[eid] = (row["from"], row["to"])
    candidates = request["candidates"]
    if (
        not isinstance(candidates, list)
        or not candidates
        or len(candidates) > budget.max_candidates
    ):
        raise Stop(
            "resource_limit"
            if isinstance(candidates, list) and candidates
            else "invalid_input",
            "candidate_list_limit_or_type",
        )
    rates_by_name = {}
    for candidate in candidates:
        obj(candidate, {"name", "rates", "segments"}, {"name", "rates"}, "candidate")
        cname = name(candidate["name"], "candidate_name")
        if cname in rates_by_name:
            raise Stop("invalid_input", "duplicate_candidates")
        if candidate.get("segments"):
            raise Stop("unsupported", "constant_rates_only")
        if "segments" in candidate and not isinstance(candidate["segments"], list):
            raise Stop("invalid_input", "segments_must_be_array")
        rates = candidate["rates"]
        if not isinstance(rates, dict) or set(rates) != set(channels):
            raise Stop("invalid_input", "rates_must_cover_channels")
        rates_by_name[cname] = {
            eid: number(rate, "rate", budget) for eid, rate in rates.items()
        }
    record = obj(
        request["record"],
        {"times", "symbols", "likelihoods", "counter", "exact_readout"},
        {"times"},
        "record",
    )
    if "counter" in record or "exact_readout" in record:
        raise Stop("unsupported", "additional_count_evidence")
    if not isinstance(record["times"], list) or len(record["times"]) != 1:
        raise Stop("unsupported", "single_terminal_frame_required")
    horizon = budget.scalar(clock(record["times"][0]))
    if horizon <= 0:
        raise Stop("unsupported", "strictly_positive_horizon_required")
    if ("symbols" in record) == ("likelihoods" in record):
        raise Stop("invalid_input", "choose_one_frame_encoding")
    if "symbols" in record:
        if not isinstance(record["symbols"], list) or len(record["symbols"]) != 1:
            raise Stop("invalid_input", "one_symbol_required")
        symbol = name(record["symbols"][0], "observed_symbol")
        emissions = request.get("emissions")
        if not isinstance(emissions, dict) or set(emissions) != set(states):
            raise Stop("invalid_input", "emissions_must_cover_states")
        if any(not isinstance(row, dict) for row in emissions.values()):
            raise Stop("invalid_input", "emission_rows_must_be_objects")
        labels = sorted({label for row in emissions.values() for label in row})
        for label in labels:
            name(label, "emission_label")
        mask = {}
        for state in states:
            row = exact_distribution(emissions[state], labels, "emissions", budget)
            mask[state] = row.get(symbol, Q())
    else:
        frames = record["likelihoods"]
        if (
            not isinstance(frames, list)
            or len(frames) != 1
            or not isinstance(frames[0], dict)
            or set(frames[0]) != set(states)
        ):
            raise Stop("invalid_input", "one_full_likelihood_frame_required")
        mask = {
            state: number(frames[0][state], "frame_likelihood", budget)
            for state in states
        }
    if any(value not in (0, 1) for value in mask.values()):
        raise Stop("unsupported", "indicator_terminal_observation_required")
    if mask[ready] != 0:
        raise Stop("unsupported", "observation_includes_unjumped_preparation")
    observed = {state for state, value in mask.items() if value == 1}
    if not observed:
        raise Stop("unsupported", "empty_observed_terminal_set")
    factors, total_by_name = {}, {}
    for cname, rates in rates_by_name.items():
        total = event = Q()
        for eid, rate in rates.items():
            start, end = channels[eid]
            if rate and (start != ready or end == ready):
                raise Stop("unsupported", "nonabsorbing_or_self_event_channel")
            total = budget.scalar(total + rate)
            if end in observed:
                event = budget.scalar(event + rate)
        if total <= 0:
            raise Stop("unsupported", "no_positive_exit_clock")
        total_by_name[cname] = total
        factors[cname] = event
    totals = list(total_by_name.values())
    if any(total != totals[0] for total in totals[1:]):
        raise Stop("unsupported", "no_exact_common_total_exit_rate")
    return dict(
        states=states,
        ready=ready,
        horizon=horizon,
        observed=observed,
        factors=factors,
        total=totals[0],
        names=tuple(rates_by_name),
    )


def verify_current_posterior(request, *, prior_role="asserted_bayes", budget=None):
    """Return a typed certificate result; never run numerical propagation.

    status: certified | contradicted | not_certified | unsupported |
            invalid_binding | invalid_input | resource_limit
    prior_values asserts a historical Bayes relation. The caller checks source
    completeness before interpreting this mathematical witness.
    """
    b = Budget() if budget is None else budget
    answer = {
        "verifier": "single_absorption_common_factor_v1",
        "scope": "exact Bayes relation for this bound source; not propagation completion or empirical calibration",
        "number_semantics": "public numeric parameters converted to binary64 then exact Fraction; integer/time-string clocks exact",
        "prior_role": prior_role,
    }
    try:
        if prior_role != "asserted_bayes":
            raise Stop("invalid_input", "only_asserted_Bayes_prior_role_supported")
        if (
            not isinstance(request, dict)
            or "record" not in request
            or "weights" not in request
        ):
            raise Stop("invalid_input", "complete_marked_request_required")
        spec = obj(
            request["weights"],
            {
                "basis",
                "source",
                "values",
                "evidence_sha256",
                "prior_values",
                "prior_log_values",
                "log_values",
                "source_record",
            },
            {"basis", "values"},
            "weights",
        )
        if spec["basis"] != "conditioned_on_current_record":
            raise Stop("unsupported", "current_posterior_basis_required")
        supplied = spec.get("evidence_sha256")
        if (
            not isinstance(supplied, str)
            or len(supplied) != 64
            or any(c not in "0123456789abcdef" for c in supplied)
        ):
            raise Stop("invalid_binding", "missing_or_malformed_evidence_digest")
        current = artifact_identity(request, budget=b)
        legacy = artifact_identity(request, legacy=True, budget=b)
        if supplied not in (current, legacy):
            raise Stop(
                "invalid_binding", "evidence_digest_does_not_bind_current_source"
            )
        answer.update(
            artifact_evidence_sha256=current,
            supplied_evidence_sha256=supplied,
            binding_verified=True,
            legacy_binding_used=supplied != current,
        )
        if "source_record" in spec:
            copy = spec["source_record"]
            if not isinstance(copy, dict):
                raise Stop("invalid_input", "source_record_must_be_object")
            # This is deliberately the narrow current-record path. A different
            # explicit archived record must go through the revision contract;
            # it is never silently ignored because current binding is good.
            encoded_copy = json.dumps(
                copy, sort_keys=True, separators=(",", ":"), allow_nan=False
            )
            encoded_current = json.dumps(
                request["record"],
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            if encoded_copy != encoded_current:
                raise Stop(
                    "unsupported", "different_explicit_source_record_requires_revision"
                )
            answer["explicit_source_record_verified"] = True
        if "log_values" in spec or "prior_log_values" in spec:
            raise Stop("unsupported", "log_precision_requires_distinct_exact_semantics")
        # Validate the complete finite proof pattern directly from actual fields.
        parsed = _parse_source(request, b)
        q = exact_distribution(
            spec["values"], parsed["names"], "current_values", b, require_all=True
        )
        answer["declared_current_values_exact"] = {
            n: str(v) for n, v in sorted(q.items())
        }
        answer["likelihood_factors_exact"] = {
            n: str(v) for n, v in sorted(parsed["factors"].items())
        }
        answer["proof_pattern_verified"] = True
        if "prior_values" not in spec:
            raise Stop("not_certified", "no_original_prior")
        prior = exact_distribution(
            spec["prior_values"], parsed["names"], "original_prior", b, require_all=True
        )
        answer["prior_values_exact"] = {n: str(v) for n, v in sorted(prior.items())}
        checked_claim = {
            "artifact_evidence_sha256": current,
            "basis": "conditioned_on_current_record",
            "prior_role": "asserted_bayes",
            "values_exact": answer["declared_current_values_exact"],
            "prior_values_exact": answer["prior_values_exact"],
        }
        answer["checked_weight_claim_sha256"] = hashlib.sha256(
            json.dumps(checked_claim, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        mass = {n: b.scalar(prior[n] * parsed["factors"][n]) for n in parsed["names"]}
        z = b.sum(mass.values())
        if z == 0:
            raise Stop("contradicted", "record_impossible_under_asserted_prior")
        posterior = {n: b.scalar(value / z) for n, value in mass.items()}
        answer["posterior_exact"] = {n: str(v) for n, v in sorted(posterior.items())}
        answer["normalizer_without_common_factor_exact"] = str(z)
        mismatched = [n for n in parsed["names"] if b.scalar(q[n] * z) != mass[n]]
        if mismatched:
            answer["mismatched_candidates"] = sorted(mismatched)
            raise Stop("contradicted", "current_values_do_not_equal_exact_Bayes_update")
        answer.update(
            status="certified",
            reason="exact_bound_source_common_factor_and_Bayes_identity",
            proof={
                "kind": "single_absorption_common_likelihood_factor",
                "prepared_state": parsed["ready"],
                "observed_terminal_states": sorted(parsed["observed"]),
                "time_exact": str(parsed["horizon"]),
                "common_total_exit_rate_exact": str(parsed["total"]),
                "common_factor_expression": "(1-exp(-lambda*time))/lambda",
                "common_factor_strictly_positive": True,
                "check": "q_i * sum_j(prior_j * factor_j) == prior_i * factor_i for every candidate",
            },
            qualification="Bayes relation verified in the exact declared model; origin is not inferred from hash",
        )
    except Stop as error:
        answer.update(status=error.status, reason=error.reason)
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError) as error:
        answer.update(
            status="invalid_input", reason=type(error).__name__ + ": " + str(error)
        )
    answer["work"] = {"peak_rational_bits": b.peak_rational_bits}
    return answer
