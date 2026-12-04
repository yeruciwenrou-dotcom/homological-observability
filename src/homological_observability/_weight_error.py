"""Exact reference for same-record source-error accounting.

This module is independent of the product solver. Fractions are authoritative;
binary64 numbers are projections only. A source certificate is a *mathematical
input* whose provenance must be verified by the production adapter. A hash binds
data; it is not proof that the stated truncation bound was produced honestly.
"""

from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from typing import Mapping

VERSION = "same-record-tv-v1"


def _certificate_digest(cert):
    payload = {k: v for k, v in cert.items() if k != "certificate_sha256"}
    data = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def _seal_source(cert):
    cert["certificate_sha256"] = _certificate_digest(cert)
    return cert


def rational(value) -> Fraction:
    if isinstance(value, bool):
        raise ValueError("booleans are not numbers")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("finite numeric value required")
    return Fraction(value)


def probability(value) -> Fraction:
    result = rational(value)
    if not 0 <= result <= 1:
        raise ValueError("probability/bound must be in [0,1]")
    return result


def normalized(values: Mapping) -> dict:
    if not values or any(not isinstance(k, str) or not k for k in values):
        raise ValueError("named nonempty distribution required")
    result = {k: probability(v) for k, v in values.items()}
    if sum(result.values()) != 1:
        raise ValueError("authoritative probabilities must sum exactly to one")
    return result


def ratio_string(value) -> str:
    return str(rational(value))


def canonical_weights(weights: Mapping) -> dict:
    return {k: ratio_string(v) for k, v in sorted(normalized(weights).items())}


def weights_digest(weights: Mapping) -> str:
    data = json.dumps(canonical_weights(weights), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def source_certificate(
    weights,
    evidence_id,
    truncation_bound,
    *,
    floating_point="unenclosed",
    proof_method="prior_joint_submeasure",
):
    """Bind an already justified source bound, without claiming hash=proof."""
    if not isinstance(evidence_id, str) or not evidence_id:
        raise ValueError("full observation identity is required")
    if floating_point not in ("unenclosed", "exact_reference"):
        raise ValueError("unknown arithmetic qualification")
    if proof_method not in (
        "prior_joint_submeasure",
        "exact_reference_joint_submeasure",
    ):
        raise ValueError("source bound needs a joint-submeasure theorem")
    return _seal_source(
        {
            "version": VERSION,
            "scope": "model_weight_tv_for_bound_record",
            "evidence_id": evidence_id,
            "weights_sha256": weights_digest(weights),
            "weights": canonical_weights(weights),
            "truncation_tv_upper": ratio_string(probability(truncation_bound)),
            "floating_point": floating_point,
            "arithmetic_scope": "ideal_nonnegative_truncation"
            if floating_point == "unenclosed"
            else "exact_finite_reference",
            "proof_method": proof_method,
        }
    )


def validate_source(cert, weights, evidence_id):
    if cert.get("certificate_sha256") != _certificate_digest(cert):
        raise ValueError("source error certificate content changed")
    if (
        cert.get("version") != VERSION
        or cert.get("scope") != "model_weight_tv_for_bound_record"
    ):
        raise ValueError("unsupported source error certificate")
    if cert.get("evidence_id") != evidence_id:
        raise ValueError(
            "new observation requires a conditioning theorem or full recomputation"
        )
    digest = weights_digest(weights)
    if (
        cert.get("weights_sha256") != digest
        or weights_digest(cert.get("weights", {})) != digest
    ):
        raise ValueError("source error is bound to a different weight vector")
    if cert.get("proof_method") not in (
        "prior_joint_submeasure",
        "exact_reference_joint_submeasure",
    ):
        raise ValueError("source bound does not have the required scope")
    if cert.get("floating_point") not in ("unenclosed", "exact_reference"):
        raise ValueError("source arithmetic qualification is missing")
    expected_scope = (
        "ideal_nonnegative_truncation"
        if cert["floating_point"] == "unenclosed"
        else "exact_finite_reference"
    )
    if cert.get("arithmetic_scope") != expected_scope:
        raise ValueError("source bound arithmetic scope changed")
    return probability(cert["truncation_tv_upper"])


def combine_same_record(
    weights,
    conditional_bounds,
    source,
    evidence_id,
    *,
    representation_tv=0,
    requested_tv_budget=1,
):
    """Combine source-weight and fresh per-model conditional truncation budgets.

    q is the exact/reference normalized vector. The surrounding solver may only
    justify this relation in the ideal-truncation layer; that qualification is
    explicitly retained. representation_tv covers only a separately proved
    conversion step and never upgrades unknown propagation roundoff.
    """
    q = normalized(weights)
    if set(conditional_bounds) != set(q):
        raise ValueError("every candidate needs a conditional bound")
    delta = validate_source(source, q, evidence_id)
    eta = probability(representation_tv)
    model_term = sum(q[i] * probability(conditional_bounds[i]) for i in q)
    truncation = min(Fraction(1), delta + model_term)
    total = min(Fraction(1), delta + eta + model_term)
    budget = probability(requested_tv_budget)
    return {
        "version": VERSION,
        "scope": "same_record_mixture",
        "evidence_id": evidence_id,
        "weights_sha256": weights_digest(q),
        "source_weight_truncation_tv_upper": str(delta),
        "conditional_component_tv_upper": str(model_term),
        "representation_tv_upper": str(eta),
        "combined_truncation_tv_upper": str(truncation),
        "combined_with_representation_tv_upper": str(total),
        "floating_point": source["floating_point"],
        "arithmetic_scope": source["arithmetic_scope"],
        "full_floating_point_enclosure": False
        if source["floating_point"] == "unenclosed"
        else None,
        "requested_tv_budget": str(budget),
        "budget_satisfied": total <= budget,
        "status": "COMPLETE" if total <= budget else "LIMIT_REACHED",
        "reason": None
        if total <= budget
        else (
            "source_weight_error_exceeds_requested_budget"
            if delta + eta > budget
            else "combined_mixture_error_exceeds_requested_budget"
        ),
    }


def event_interval(estimate, bound):
    p, e = probability(estimate), probability(bound)
    return max(Fraction(0), p - e), min(Fraction(1), p + e)


def binary_decision(estimate, bound, false_positive=1, false_negative=1):
    """Exact probability/risk intervals; no floating threshold comparison."""
    p, e = probability(estimate), probability(bound)
    fp, fn = rational(false_positive), rational(false_negative)
    if fp <= 0 or fn <= 0:
        raise ValueError("losses must be positive")
    lo, hi = event_interval(p, e)
    threshold = fp / (fp + fn)
    if hi < threshold:
        action, status = False, "resolved_within_recorded_error"
    elif lo > threshold:
        action, status = True, "resolved_within_recorded_error"
    elif e == 0 and lo == hi == threshold:
        action, status = False, "exact_tie_false_selected"
    else:
        action, status = None, "unresolved_within_recorded_error"

    def bayes_risk(x):
        return min(fn * x, fp * (1 - x))

    peak = min(max(threshold, lo), hi)
    return {
        "decision_basis": "assuming_the_supplied_total_variation_bound",
        "event_probability": str(p),
        "event_probability_range": [str(lo), str(hi)],
        "action_threshold": str(threshold),
        "risk_if_negative_range": [str(fn * lo), str(fn * hi)],
        "risk_if_positive_range": [str(fp * (1 - hi)), str(fp * (1 - lo))],
        "optimal_risk_range": [
            str(min(bayes_risk(lo), bayes_risk(hi))),
            str(bayes_risk(peak)),
        ],
        "action": action,
        "action_status": status,
    }


def integer_decision(pmf, bound):
    p, e = normalized(pmf), probability(bound)
    chosen = max(sorted(p), key=p.get)
    lower = max(Fraction(0), p[chosen] - e)
    # An omitted, currently unseen label can have at most e mass.
    alternative_upper = max(
        [e] + [min(Fraction(1), v + e) for k, v in p.items() if k != chosen]
    )
    unique = lower > alternative_upper
    return {
        "action": chosen if unique else None,
        "leading_estimate": chosen,
        "action_status": "resolved_within_recorded_error"
        if unique
        else "unresolved_within_recorded_error",
        "selected_label_risk_range": [
            str(max(Fraction(0), 1 - p[chosen] - e)),
            str(min(Fraction(1), 1 - p[chosen] + e)),
        ],
    }


def known_model_binary_risk(
    weights,
    event_estimates,
    conditional_bounds,
    source,
    evidence_id,
    false_positive=1,
    false_negative=1,
    representation_tv=0,
):
    """Bound the separately reported risk if the candidate model were known."""
    q = normalized(weights)
    if set(event_estimates) != set(q) or set(conditional_bounds) != set(q):
        raise ValueError("every candidate needs a probability and conditional bound")
    delta = min(
        Fraction(1),
        validate_source(source, q, evidence_id) + probability(representation_tv),
    )
    fp, fn = rational(false_positive), rational(false_negative)
    if fp <= 0 or fn <= 0:
        raise ValueError("losses must be positive")
    risk_cap = fp * fn / (fp + fn)
    lower = upper = point = Fraction(0)
    for name in q:
        event = probability(event_estimates[name])
        row = binary_decision(event, conditional_bounds[name], fp, fn)
        lo, hi = map(rational, row["optimal_risk_range"])
        lower += q[name] * lo
        upper += q[name] * hi
        point += q[name] * min(fn * event, fp * (1 - event))
    source_allowance = risk_cap * delta
    return {
        "risk_with_model_known": str(point),
        "risk_with_model_known_range": [
            str(max(Fraction(0), lower - source_allowance)),
            str(min(risk_cap, upper + source_allowance)),
        ],
        "source_weight_risk_allowance": str(source_allowance),
        "risk_cap": str(risk_cap),
        "floating_point": source["floating_point"],
        "arithmetic_scope": source["arithmetic_scope"],
    }


def outward_binary64(value):
    """Outward conversion only, with exact fractions retained on under/overflow."""
    q = rational(value)
    try:
        point = float(q)
    except OverflowError:
        return {
            "exact": str(q),
            "lower": None,
            "upper": None,
            "status": "outside_binary64_range",
        }
    if not math.isfinite(point):
        return {
            "exact": str(q),
            "lower": None,
            "upper": None,
            "status": "outside_binary64_range",
        }
    exact_point = Fraction(point)
    lower = math.nextafter(point, -math.inf) if exact_point > q else point
    upper = math.nextafter(point, math.inf) if exact_point < q else point
    return {
        "exact": str(q),
        "point": point,
        "lower": lower,
        "upper": upper,
        "status": "positive_below_binary64_range"
        if q > 0 and point == 0
        else "represented_with_outward_interval",
    }
