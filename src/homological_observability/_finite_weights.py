"""Finite observation likelihoods and certified binary decisions for named candidate models."""

from __future__ import annotations

import math
import sys
from copy import deepcopy
from fractions import Fraction as F

from . import _weight_definition as rep
from ._marked_experiment import _times
from ._source_knowledge import _same_observation_law


class Stop(ValueError):
    def __init__(self, reason, status="INPUTS_REQUIRED"):
        self.reason, self.status = reason, status
        super().__init__(reason)


def number(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float, F))
        or not math.isfinite(value)
    ):
        raise Stop("finite_number_required")
    return F(value)


def _mask(request):
    r = request["record"]
    if set(r) - {"times", "symbols", "likelihoods"} or len(r["times"]) != 1:
        raise Stop("finite_kernel_requires_one_frame_without_counter", "LIMIT_REACHED")
    if "likelihoods" in r:
        if len(r["likelihoods"]) != 1 or set(r["likelihoods"][0]) != set(
            request["model"]["states"]
        ):
            raise Stop("likelihood_mask_must_cover_states")
        mask = {s: number(v) for s, v in r["likelihoods"][0].items()}
        if any(v < 0 or v > 1 for v in mask.values()):
            raise Stop("likelihood_mask_outside_unit_interval")
        return mask
    if len(r["symbols"]) != 1:
        raise Stop("one_symbol_required")
    symbol = r["symbols"][0]
    return {
        s: number(row.get(symbol, 0)) / sum(number(v) for v in row.values())
        for s, row in request["emissions"].items()
    }


def finite_kernels(request, *, bits=192):
    """Exact rational enclosures of one-absorption observation and event masses."""
    raw = deepcopy(request)
    raw.pop("weights", None)
    from .marked_records import _request

    _request(raw, "record")
    if request["query"]["kind"] != "nonzero":
        raise Stop("finite_kernel_requires_binary_event", "LIMIT_REACHED")
    if request["target"].get("endpoint_potential"):
        raise Stop("finite_kernel_endpoint_potential_not_in_scope", "LIMIT_REACHED")
    increments = request["target"]["increments"]
    if any(v not in (0, 1) for v in increments.values()):
        raise Stop("finite_kernel_requires_zero_one_channel_marks", "LIMIT_REACHED")
    prepared = [s for s, v in request["initial"].items() if number(v) > 0]
    if len(prepared) != 1:
        raise Stop("finite_kernel_requires_deterministic_preparation", "LIMIT_REACHED")
    start = prepared[0]
    mask = _mask(raw)
    t = F(_times(raw["record"]["times"])[0])
    if t < 0:
        raise Stop("negative_time")
    rows = {}
    for c in raw["candidates"]:
        if c.get("segments"):
            raise Stop("finite_kernel_segments_not_in_scope", "LIMIT_REACHED")
        edges = raw["model"]["channels"]
        rates = {n: number(v) for n, v in c["rates"].items()}
        active = [e for e in edges if e["from"] == start and rates[e["id"]] > 0]
        if any(e["to"] == start for e in active):
            raise Stop("finite_kernel_self_loop_not_in_scope", "LIMIT_REACHED")
        terminals = {e["to"] for e in active}
        if any(e["from"] in terminals and rates[e["id"]] > 0 for e in edges):
            raise Stop("finite_kernel_requires_absorbing_terminals", "LIMIT_REACHED")
        lam = sum(rates[e["id"]] for e in active)
        branch = sum(rates[e["id"]] * mask[e["to"]] for e in active)
        marked = sum(
            rates[e["id"]] * mask[e["to"]] * increments.get(e["id"], 0) for e in active
        )
        if lam == 0:
            elo = ehi = F(1)
            L = (mask[start], mask[start])
            N = (F(0), F(0))
        else:
            elo, ehi = rep.exp_negative_interval(-lam * t, bits=bits)
            ratio = branch / lam
            slope = mask[start] - ratio
            L = (
                ratio + slope * (elo if slope >= 0 else ehi),
                ratio + slope * (ehi if slope >= 0 else elo),
            )
            N = (marked / lam * (1 - ehi), marked / lam * (1 - elo))
        rows[c["name"]] = {
            "likelihood": L,
            "event_joint": N,
            "total_rate": lam,
            "observed_branch_rate": branch,
            "marked_branch_rate": marked,
            "initial_mask": mask[start],
        }
    return rows


def input_definition(spec):
    if "definition" in spec:
        return rep.Distribution.from_document(spec["definition"])
    logs = spec.get("log_values")
    interpretation = (
        "binary64-normalized-log-v1"
        if logs is not None
        else "binary64-relative-values-v1"
    )
    return rep.Distribution.from_legacy(
        spec["values"], logs, interpretation=interpretation
    )


def derive(source, rows):
    spec = source["weights"]
    prior = input_definition(spec)
    viable = {
        r["name"] for r in rows if r.get("pmf") and r.get("log_evidence") is not None
    }
    excluded = {r["name"] for r in rows if r.get("outcome") == "impossible_record"}
    if viable | excluded != set(prior.names):
        raise Stop("source_evidence_incomplete", "LIMIT_REACHED")
    live = [
        c
        for c in source["candidates"]
        if c["name"] in viable and spec["values"][c["name"]] > 0
    ]
    if not live:
        raise Stop("record_impossible_under_source_prior")
    if _same_observation_law(source, live):
        factors = {n: int(n in viable) for n in prior.names}
        method = "strict_zero_and_common_observation_law"
    else:
        evidence = dict(
            source,
            target={"name": "evidence", "increments": {}},
            query={"kind": "nonzero"},
        )
        kernels = finite_kernels(evidence)
        living = [kernels[c["name"]] for c in live]
        if (
            not _times(source["record"]["times"])[0]
            or len({r["total_rate"] for r in living}) != 1
            or any(r["initial_mask"] or r["total_rate"] <= 0 for r in living)
        ):
            raise Stop("source_relative_likelihood_not_proved", "LIMIT_REACHED")
        factors = {
            n: str(kernels[n]["observed_branch_rate"]) if n in viable else "0"
            for n in prior.names
        }
        method = "single_absorption_common_factor"
    posterior = prior.condition(factors)
    projection = posterior.project_binary64()
    return {
        "status": "QUALIFIED",
        "weights": {
            "values": projection["values"],
            "definition": posterior.to_document(),
        },
        "relation": {
            "status": "certified",
            "method": method,
            "factors": {n: str(v) for n, v in factors.items()},
            "definition_sha256": posterior.definition_hash,
        },
    }


def certified_destination(authority, destination, bits=192):
    kernels = finite_kernels(destination, bits=bits)
    q = authority.enclose(bits=bits)
    numerator = (
        sum(q[n][0] * kernels[n]["event_joint"][0] for n in q),
        sum(q[n][1] * kernels[n]["event_joint"][1] for n in q),
    )
    denominator = (
        sum(q[n][0] * kernels[n]["likelihood"][0] for n in q),
        sum(q[n][1] * kernels[n]["likelihood"][1] for n in q),
    )
    if denominator[0] <= 0:
        raise Stop("positive_evidence_lower_bound_not_resolved", "LIMIT_REACHED")
    interval = (
        max(F(0), numerator[0] / denominator[1]),
        min(F(1), numerator[1] / denominator[0]),
    )
    positive = [n for n, c, e in authority.terms if c]
    posterior_definition = None
    common_factor = (
        F(_times(destination["record"]["times"])[0]) > 0
        and len({kernels[n]["total_rate"] for n in positive}) == 1
        and all(
            kernels[n]["total_rate"] > 0 and kernels[n]["initial_mask"] == 0
            for n in positive
        )
    )
    if common_factor:
        factors = {n: str(kernels[n]["observed_branch_rate"]) for n in q}
        posterior_definition = authority.condition(factors).to_document()
        den = (
            sum(q[n][0] * kernels[n]["observed_branch_rate"] for n in q),
            sum(q[n][1] * kernels[n]["observed_branch_rate"] for n in q),
        )
        num = (
            sum(q[n][0] * kernels[n]["marked_branch_rate"] for n in q),
            sum(q[n][1] * kernels[n]["marked_branch_rate"] for n in q),
        )
        if den[0] > 0:
            interval = (num[0] / den[1], min(F(1), num[1] / den[0]))
    query = destination["query"]
    decision = rep.binary_action_interval(
        tuple(str(v) for v in interval),
        false_positive=str(number(query.get("false_positive", 1))),
        false_negative=str(number(query.get("false_negative", 1))),
    )
    fp, fn = (number(query.get(k, 1)) for k in ("false_positive", "false_negative"))
    risk_bounds = {}
    for n, r in kernels.items():
        if common_factor and n in positive:
            joint = r["marked_branch_rate"]
            mass = r["observed_branch_rate"]
            risk = min(fn * joint, fp * (mass - joint))
            risk_bounds[n] = (risk, risk)
        else:
            a, b = r["event_joint"]
            lower, upper = r["likelihood"]
            risk_bounds[n] = (
                min(fn * a, fp * max(0, lower - b)),
                min(fn * b, fp * max(0, upper - a)),
            )
    evidence = den if common_factor else denominator
    known = (
        sum(q[n][0] * risk_bounds[n][0] for n in q) / evidence[1],
        min(
            fp * fn / (fp + fn),
            sum(q[n][1] * risk_bounds[n][1] for n in q) / evidence[0],
        ),
    )
    current_bounds = {
        n: (
            q[n][0] * kernels[n]["likelihood"][0] / denominator[1],
            min(F(1), q[n][1] * kernels[n]["likelihood"][1] / denominator[0]),
        )
        for n in q
    }
    return {
        "method": "authoritative_weighted_joint_over_evidence",
        "decision": decision,
        "event_probability_range": list(map(str, interval)),
        "evidence_probability_range": list(map(str, denominator)),
        "posterior_weight_ranges": {
            n: list(map(str, pair)) for n, pair in current_bounds.items()
        },
        "posterior_definition": posterior_definition,
        "risk_with_model_known_range": list(map(str, known)),
        "prior_projection": authority.project_binary64(),
        "arithmetic_scope": "rational_outward_enclosure",
    }


def _exact_log(value):
    """Project a positive rational's logarithm without underflowing its mass."""
    return math.log(value.numerator) - math.log(value.denominator)


def _set_exact_scalar(target, name, value):
    """Keep the point and any rare-mass display on the same exact value."""
    target[name] = float(value)
    log_name = "log_" + name
    target.pop(log_name, None)
    if value and target[name] < sys.float_info.min:
        target[log_name] = _exact_log(value)


def posterior_center(ranges):
    """Normalize posterior interval midpoints as a single rational point."""
    masses = {n: (F(lo) + F(hi)) / 2 for n, (lo, hi) in ranges.items()}
    total = sum(masses.values())
    return {n: value / total for n, value in masses.items()}


def apply_exact(request, result, definition, *, historical_projection=False):
    from ._weight_reread import display
    from .weight_knowledge import _stamp

    authority = rep.Distribution.from_document(definition)
    outcome = certified_destination(authority, request)
    result["finite_conditioning"] = outcome
    mix = result.get("mixture")
    if not mix:
        return result.get("reason") or "conditional_components_unavailable"
    proof = outcome["decision"]
    dec = mix["decision"]
    fp, fn = (
        F(request["query"].get(k, 1)) for k in ("false_positive", "false_negative")
    )
    lo, hi = map(F, outcome["event_probability_range"])
    dec.update(
        action=proof["action"],
        action_status=proof["status"],
        both_actions_optimal=proof["both_actions_optimal"],
        event_probability_range=display((lo, hi)),
        risk_if_positive_range=display(proof["risk_true_interval"]),
        risk_if_negative_range=display(proof["risk_false_interval"]),
    )
    # The displayed aggregate follows the authoritative computation, including
    # nondegenerate enclosures. The old backend projection can differ greatly
    # in relative terms for a subnormal mass even when its TV distance is tiny.
    point = (lo + hi) / 2
    outcome["point_estimate_method"] = (
        "exact_rational" if lo == hi else "rational_interval_midpoint"
    )
    risk = min(fn * point, fp * (1 - point))
    for name, value in (
        ("event_probability", point),
        ("zero_probability", 1 - point),
        ("loss_if_negative", fn * point),
        ("loss_if_positive", fp * (1 - point)),
        ("risk", risk),
    ):
        _set_exact_scalar(dec, name, value)
    dec.pop("risk_status", None)
    if risk and not dec["risk"]:
        dec["risk_status"] = "positive_below_display_range"
    peak = min(max(fp / (fp + fn), lo), hi)
    dec["optimal_risk_range"] = display(
        (
            min(fn * lo, fp * (1 - lo), fn * hi, fp * (1 - hi)),
            min(fn * peak, fp * (1 - peak)),
        )
    )
    # Preserve a positive count's support when its display rounds to zero.
    mix["pmf"] = []
    for value, mass in ((0, 1 - point), (1, point)):
        if mass:
            row = {"value": value, "probability": float(mass)}
            if not row["probability"]:
                row["log_probability"] = _exact_log(mass)
            mix["pmf"].append(row)
    mix["risk_with_model_known_range"] = display(outcome["risk_with_model_known_range"])
    known_lo, known_hi = map(F, outcome["risk_with_model_known_range"])
    _set_exact_scalar(mix, "risk_with_model_known", (known_lo + known_hi) / 2)
    posterior = outcome["posterior_definition"]
    if posterior:
        conditioned = mix["conditioned_weights"]
        projection = rep.Distribution.from_document(posterior).project_binary64()
        conditioned.update(
            definition=posterior,
            prior_definition=definition,
            values=projection["values"],
        )
        conditioned.pop("log_values", None)
        mix["weights"] = dict(conditioned["values"])
        conditioned.pop("qualification", None)
        conditioned["qualification"] = _stamp(
            dict(request, weights=conditioned), "verified_bayes", "verify_bayes"
        )
        conditioned["qualification"]["witness_method"] = "finite_authoritative_bayes_v1"
    elif request["weights"]["basis"] == "prior":
        from ._weight_error import outward_binary64
        from ._weight_reread import normalized
        from .weight_knowledge import numeric_qualification

        ranges = outcome["posterior_weight_ranges"]
        conditioned = mix["conditioned_weights"]
        points = []
        # A numerical posterior with a rare component already carries logs.
        # Recover its *model* masses from the same finite calculation as the
        # event. Taking log after projecting a prior to a subnormal can lose
        # a large fraction of a small posterior.
        if conditioned.get("log_values") and not historical_projection:
            center = posterior_center(ranges)
            values = {n: float(q) for n, q in center.items()}
            logs = {
                n: (
                    _exact_log(q)
                    if values[n] < sys.float_info.min
                    else math.log(values[n])
                )
                if q
                else None
                for n, q in center.items()
            }
            # The public wire format validates exp(log) against its binary64
            # companion. Charge its actual projection even at a rounding edge.
            values = {
                n: max(math.ulp(0.0), math.exp(v)) if v is not None else 0.0
                for n, v in logs.items()
            }
            formation = conditioned.pop("qualification")["formation_request"]
            conditioned.update(values=values, log_values=logs)
            conditioned["qualification"] = numeric_qualification(
                dict(request, weights=conditioned), mix["conditional_truncation_bound"]
            )
            conditioned["qualification"]["formation_request"] = formation
            conditioned["qualification"]["numerical_qualification"][
                "posterior_point_method"
            ] = "normalized_finite_interval_midpoints"
            mix["weights"] = dict(values)
            points.append(center)
        points.append(normalized(mix["weights"]))
        delta = max(
            sum(
                max(abs(point[n] - F(v)) for v in bounds)
                for n, bounds in ranges.items()
            )
            / 2
            for point in points
        )
        bound = min(F(1), max(delta, F(mix["conditional_truncation_bound"])))
        mix["conditional_truncation_bound"] = outward_binary64(bound)["upper"]
        qualification = mix["conditioned_weights"]["qualification"][
            "numerical_qualification"
        ]
        qualification["conditional_truncation_bound"] = mix[
            "conditional_truncation_bound"
        ]
        if bound > F(request.get("limits", {}).get("tolerance", 1e-7)):
            return "finite_posterior_weight_bound_exceeds_requested_budget"
    if proof["action"] is None:
        return "finite_destination_decision_unresolved"
    return None
