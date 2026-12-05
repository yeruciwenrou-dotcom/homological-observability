"""Decision and evidence semantics shared by evaluation and replay."""

import math
import sys
from decimal import Decimal
from fractions import Fraction


def outward_float(x: Fraction, upward: bool) -> float | None:
    """An outward binary64 display bound; exact rational remains authoritative."""
    try:
        y = float(x)
    except OverflowError:
        return None
    if not math.isfinite(y):
        return None
    qy = Fraction(y)
    if upward and qy < x:
        y = math.nextafter(y, math.inf)
    elif not upward and qy > x:
        y = math.nextafter(y, -math.inf)
    return y


def confidence_percent(value):
    """Keep all supplied digits when converting a probability threshold to percent."""
    percent = (Decimal(str(value)) * 100).normalize()
    return (
        str(percent) if 0 < percent < Decimal("1e-6") else format(percent, "f")
    ) + "%"


def bound_text(value, digits=4, *, upper=True):
    from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, localcontext

    with localcontext() as context:
        context.prec = digits
        context.rounding = ROUND_CEILING if upper else ROUND_FLOOR
        if isinstance(value, Fraction):
            return str(Decimal(value.numerator) / Decimal(value.denominator)).lower()
        return str(+Decimal.from_float(float(value))).lower()


def feasible_binary_actions(negative, positive):
    """Retain each action whose lower loss can beat the alternative's upper loss."""
    return ([False] if negative[0] <= positive[1] else []) + (
        [True] if positive[0] <= negative[1] else []
    )


def decide_law(law, query, error=0.0):
    labels = sorted(law)
    if query["kind"] == "integer":
        action, _, rest = map_masses(law)
        near = sorted(
            z
            for z in labels
            if law[action] - law[z] <= 2 * error + 8 * math.ulp(float(law[action]))
        )
        return {
            "action": action,
            "risk": rest,
            "leading_labels": near,
            "action_status": "numerically_indistinguishable"
            if len(near) > 1
            else "leading_estimate",
        }
    zero = min(1.0, float(law.get(0, 0)))
    event = min(1.0, math.fsum(mass for z, mass in law.items() if z != 0))
    report = zero * query.get("false_positive", 1)
    silent = event * query.get("false_negative", 1)
    fp, fn = query.get("false_positive", 1), query.get("false_negative", 1)
    positive_range = [max(0.0, zero - error) * fp, min(1.0, zero + error) * fp]
    negative_range = [max(0.0, event - error) * fn, min(1.0, event + error) * fn]
    ambiguous = (
        bool(error)
        and len(feasible_binary_actions(negative_range, positive_range)) == 2
    )
    return {
        "action_status": "unresolved" if ambiguous else "resolved_within_truncation",
        "risk_if_positive_range": positive_range,
        "risk_if_negative_range": negative_range,
        "action": None if ambiguous else bool(report < silent),
        "risk": float(min(report, silent)),
        "event_probability": event,
        "zero_probability": zero,
        "loss_if_positive": report,
        "loss_if_negative": silent,
    }


def decision_from_logs(log_law, query, error=0.0, log_error=-math.inf):
    from scipy.special import logsumexp

    law = {z: math.exp(p) for z, p in log_law.items()}
    decision = decide_law(law, query, error)
    if query["kind"] == "integer":
        alternatives = [v for z, v in log_law.items() if z != decision["action"]]
        if (
            alternatives
            and decision["risk"] == 0
            and math.isfinite(float(logsumexp(alternatives)))
        ):
            from ._marked_process import PropagationLimit

            raise PropagationLimit("positive_integer_risk_outside_display_range")
        return decision
    event = float(logsumexp([v for z, v in log_law.items() if z]))
    zero = float(log_law.get(0, -math.inf))
    costs = (query.get("false_positive", 1), query.get("false_negative", 1))
    masses = (min(0.0, zero), min(0.0, event))
    tiny = sys.float_info.min
    for key, mass in zip(("zero_probability", "event_probability"), masses):
        if math.isfinite(mass) and decision[key] < tiny:
            decision["log_" + key] = mass
    log_losses = [m + math.log(c) for m, c in zip(masses, costs)]
    if not (
        any(math.isfinite(v) and v < math.log(tiny) for v in (*masses, *log_losses))
        or (error < tiny and math.isfinite(log_error))
    ):
        return decision

    def loss_bounds(mass, cost):
        # Compare in log space before projecting either action onto binary64.
        low = -math.inf
        if mass > log_error:
            low = mass + math.log(-math.expm1(log_error - mass))
        high = min(0.0, float(logsumexp([mass, log_error])))
        return (low + math.log(cost), high + math.log(cost))

    ranges = [loss_bounds(m, c) for m, c in zip(masses, costs)]
    feasible = feasible_binary_actions(ranges[1], ranges[0])
    chosen = log_losses[0] < log_losses[1]
    risk_log = min(log_losses)

    def project(value, cost):
        return cost if value >= math.log(cost) else math.exp(value)

    values = [project(v, c) for v, c in zip(log_losses, costs)]
    displayed = []
    for (lo, hi), c in zip(ranges, costs):
        upper = project(hi, c)
        if math.isfinite(hi) and not upper:
            upper = math.ulp(0.0)
        displayed.append([project(lo, c), upper])
    if math.isfinite(risk_log) and min(values) < tiny:
        decision["log_risk"] = risk_log
        if min(values) == 0:
            decision["risk_status"] = "positive_below_display_range"
    ambiguous = math.isfinite(log_error) and len(feasible) != 1
    decision.update(
        loss_if_positive=values[0],
        loss_if_negative=values[1],
        risk=min(values),
        risk_if_positive_range=displayed[0],
        risk_if_negative_range=displayed[1],
        action=None if ambiguous else chosen,
        action_status="unresolved" if ambiguous else "resolved_within_truncation",
    )
    return decision


def interval_evidence(left, right, inherited=None):
    """An unenclosed propagation interval covers truncation alone."""
    if all(v.get("floating_point") == "unenclosed" for v in (left, right)):
        return "truncation"
    if all(v.get("floating_point_certified") is False for v in (left, right)):
        if any(
            "rational" in str(v.get("numerical_diagnostics", {}).get("arithmetic", ""))
            for v in (left, right)
        ):
            return "exact"
        return "truncation"
    return inherited


def map_masses(law, accumulate=math.fsum):
    """Accumulate error directly, retaining the law's arithmetic."""
    winner = max(law, key=law.get)
    return winner, law[winner], accumulate(p for z, p in law.items() if z != winner)


def result_evidence(task, status, result):
    """Describe the qualification actually achieved by a research run."""
    if task == "channel-target":
        kind = (
            "exact_local_witness"
            if result.get("witnesses")
            else "complete_local_search"
            if result.get("complete_pair_search")
            else "no_local_witness_found"
        )
    elif task == "enclosed-posterior":
        kind = (
            "outward_enclosure"
            if result.get("total_variation_upper") is not None
            else "fourier_estimate"
            if "pmf" in result or "residue_pmf" in result
            else "no_probability_result"
        )
    elif task == "critical-recovery":
        rational = "rational" in result.get("numerical_diagnostics", {}).get(
            "arithmetic", ""
        )
        kind = (
            "exact_conditional_decisions"
            if result.get("conditional_mass_certificate")
            and "target_pmf" in result
            and not rational
            else "rational_finite_law"
            if rational or result.get("comparison_arithmetic") == "rational_finite_law"
            else "truncation_with_unenclosed_rounding"
            if "target_pmf" in result or "schemes" in result
            else "no_probability_result"
        )
    elif task == "marked-protocol-comparison":
        kind = (
            "paired_sampling_interval"
            if "sampling" in result and result.get("protocols")
            else "truncation_with_unenclosed_rounding"
            if result.get("protocols")
            else "no_probability_result"
        )
    elif task == "marked-posterior":
        kind = (
            "truncation_with_unenclosed_rounding"
            if any(m.get("pmf") for m in result["models"])
            else "no_probability_result"
        )
    elif task == "onboard":
        kind = "measurement_and_declared_calibration"
    else:
        return None
    return dict(execution=status, evidence=kind)
