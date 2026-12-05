"""Recover the producer's numerical weight error on a second reading of its evidence."""

from fractions import Fraction

from . import _weight_error as error
from ._finite_weights import Stop
from .weight_knowledge import knowledge_identity


def normalized(values):
    masses = {n: Fraction(v) for n, v in values.items()}
    total = sum(masses.values())
    return {n: v / total for n, v in masses.items()}


def verified_formation(current):
    from .tasks import infer_history

    spec = current["weights"]
    qual = spec["qualification"]
    original = qual["original_artifact_request"]
    old = original["weights"]
    if "prior_values" not in old:
        raise Stop("formation_prior_not_retained", "LIMIT_REACHED")
    for key in ("prior_values", "prior_log_values"):
        if key in spec and spec[key] != old.get(key):
            raise Stop("source_prior_changed")
    prior = dict(basis="prior", source=old["source"], values=old["prior_values"])
    if "prior_log_values" in old:
        prior["log_values"] = old["prior_log_values"]
    if "inheritance" in spec:
        prior["inheritance"] = spec["inheritance"]
    if "prior_definition" in old:
        prior["definition"] = old["prior_definition"]
    request = qual.get("formation_request", dict(original, weights=prior))
    if {k: v for k, v in request.items() if k != "weights"} != {
        k: v for k, v in original.items() if k != "weights"
    }:
        raise Stop("formation_request_differs_from_original")
    if request.get("weights", {}).get("basis") == "prior":
        source_weights = request["weights"]
        if (
            source_weights["values"] != old["prior_values"]
            or source_weights["source"] != old["source"]
            or source_weights.get("inheritance") != spec.get("inheritance")
            or source_weights.get("definition") != old.get("prior_definition")
            or (
                "log_values" in source_weights
                and source_weights["log_values"] != old.get("prior_log_values")
            )
        ):
            raise Stop("formation_prior_does_not_reproduce")
    result = infer_history(request)
    mix = result["result"].get("mixture")
    if not mix:
        raise Stop("formation_recompute_incomplete", "LIMIT_REACHED")
    formed = mix["conditioned_weights"]
    issued = formed.get("qualification", {}).get("numerical_qualification")
    if not issued:
        raise Stop("source_error_does_not_reproduce")
    bound = error.probability(issued["conditional_truncation_bound"])
    finite_point = (
        issued.get("posterior_point_method") == "normalized_finite_interval_midpoints"
    )
    center = None
    expected = formed
    if finite_point:
        from ._finite_weights import apply_exact, posterior_center

        center = posterior_center(
            result["result"]["finite_conditioning"]["posterior_weight_ranges"]
        )
        if "posterior_point_method" not in qual["numerical_qualification"]:
            # An older archive bound a different backend projection. Reproduce
            # that exact vector AND its original bound before migrating it.
            from .marked_records import _infer_marked_record

            previous = _infer_marked_record(request)["result"]
            apply_exact(
                request,
                previous,
                request["weights"]["definition"],
                historical_projection=True,
            )
            expected = previous["mixture"]["conditioned_weights"]
    if any(expected.get(k) != spec.get(k) for k in ("values", "log_values")):
        raise Stop("formation_values_do_not_reproduce")
    previous_qualification = expected.get("qualification", {}).get(
        "numerical_qualification"
    )
    if previous_qualification != qual["numerical_qualification"]:
        raise Stop("source_error_does_not_reproduce")
    bound = max(
        bound, error.probability(previous_qualification["conditional_truncation_bound"])
    )
    return bound, center, formed if expected is not formed else None


def display(interval):
    lo, hi = map(Fraction, interval)
    return [error.outward_binary64(lo)["lower"], error.outward_binary64(hi)["upper"]]


def binary_event_reference(decision):
    """Use the retained smaller side, with a bounded conversion of a stored log.

    This conversion covers exp of the recorded binary64 log only; it does
    not enclose errors in propagation or in formation of that log.
    """
    from ._weight_definition import exp_negative_interval

    event, zero = (
        Fraction(decision[k]) for k in ("event_probability", "zero_probability")
    )
    small_is_event = event <= zero
    key = "event_probability" if small_is_event else "zero_probability"
    log_p = decision.get("log_" + key)
    if log_p is None:
        lower = upper = min(event, zero)
    else:
        x = Fraction(log_p)
        if x > 0 or x < -6000:
            # Avoid issuing an invented positive point or a zero log risk
            # outside this finite conversion budget. The source ledger stays.
            raise Stop(
                "retained_binary_log_outside_reread_conversion_budget", "LIMIT_REACHED"
            )
        # Bound exp(x / 2**k) on an ordinary scale. Then square with
        # outward dyadic rounding at a *relative* precision, so rare positive
        # masses do not collapse to a distant midpoint of an absolute grid.
        k = max(0, abs(x.numerator).bit_length() - x.denominator.bit_length() + 2)
        lower, upper = exp_negative_interval(x / (1 << k), bits=160)
        for _ in range(k):
            lower, upper = lower * lower, upper * upper
            grid = 1 << max(
                0, 160 + upper.denominator.bit_length() - upper.numerator.bit_length()
            )
            lower = Fraction(lower.numerator * grid // lower.denominator, grid)
            upper = Fraction(-(-upper.numerator * grid // upper.denominator), grid)
    center, radius = (lower + upper) / 2, (upper - lower) / 2
    return (center if small_is_event else 1 - center), radius


def apply_ledger(request, result, delta, *, representation_tv=0, point_weights=None):
    q = (
        point_weights
        if point_weights is not None
        else normalized(request["weights"]["values"])
    )
    identity = knowledge_identity(request)
    budget = Fraction(request.get("limits", {}).get("tolerance", 1e-7))
    cert = error.source_certificate(q, identity, delta)
    mix = result.get("mixture")
    if not mix:
        result["error_ledger"] = {
            "version": error.VERSION,
            "scope": "same_record_mixture",
            "source_weight_truncation_tv_upper": str(delta),
            "representation_tv_upper": str(representation_tv),
            "conditional_component_tv_upper": None,
            "combined_truncation_tv_upper": None,
            "combined_with_representation_tv_upper": None,
            "requested_tv_budget": str(budget),
            "combined_bound_not_evaluated": True,
            "budget_satisfied": False if delta > budget else None,
            "floating_point": "unenclosed",
            "arithmetic_scope": "ideal_nonnegative_truncation",
        }
        return (
            "source_weight_error_exceeds_requested_budget"
            if delta > budget
            else result.get("reason")
        )
    rows = {r["name"]: r for r in result["models"]}
    eps = {
        n: error.probability(r["conditional_truncation_bound"])
        if r.get("pmf")
        else Fraction(0)
        for n, r in rows.items()
    }
    ledger = error.combine_same_record(
        q,
        eps,
        cert,
        identity,
        representation_tv=representation_tv,
        requested_tv_budget=budget,
    )
    if point_weights is not None:
        ledger["weight_point_method"] = "normalized_finite_interval_midpoints"
    result["error_ledger"] = ledger
    bound = Fraction(ledger["combined_with_representation_tv_upper"])
    mix["conditional_truncation_bound"] = error.outward_binary64(bound)["upper"]
    dec = mix["decision"]
    query = request["query"]
    if query["kind"] == "nonzero":
        fp, fn = (
            Fraction(query.get(k, 1)) for k in ("false_positive", "false_negative")
        )
        from ._finite_weights import _set_exact_scalar

        references = {
            n: binary_event_reference(r["decision"])
            if r.get("decision")
            else (Fraction(0), Fraction(0))
            for n, r in rows.items()
        }
        if point_weights is None:
            event, radius = binary_event_reference(dec)
        else:
            # Use one numerical distribution for the mixture and the
            # known-model comparison, even below the linear display range.
            event = sum(q[n] * row[0] for n, row in references.items())
            radius = sum(q[n] * row[1] for n, row in references.items())
        decision = error.binary_decision(event, min(1, bound + radius), fp, fn)
        decision["binary_log_conversion_radius"] = str(radius)
        decision["model_binary_log_conversion_radii"] = {
            n: str(radius_i) for n, (_, radius_i) in references.items()
        }
        known = error.known_model_binary_risk(
            q,
            {n: point for n, (point, _) in references.items()},
            {n: min(1, eps[n] + r[1]) for n, r in references.items()},
            cert,
            identity,
            false_positive=fp,
            false_negative=fn,
            representation_tv=representation_tv,
        )
        for k in (
            "event_probability_range",
            "risk_if_negative_range",
            "risk_if_positive_range",
            "optimal_risk_range",
        ):
            dec[k] = display(decision[k])
        risk = min(fp * (1 - event), fn * event)
        for name, value in (
            ("event_probability", event),
            ("zero_probability", 1 - event),
            ("loss_if_positive", fp * (1 - event)),
            ("loss_if_negative", fn * event),
            ("risk", risk),
        ):
            _set_exact_scalar(dec, name, value)
        dec.pop("risk_status", None)
        if risk and not dec["risk"]:
            dec["risk_status"] = "positive_below_display_range"
        _set_exact_scalar(
            mix, "risk_with_model_known", Fraction(known["risk_with_model_known"])
        )
        known_range = known["risk_with_model_known_range"]
        for k in list(dec):
            if k.startswith("log_risk_if_") and k.endswith("_range"):
                del dec[k]
    else:
        masses = normalized({r["value"]: r["probability"] for r in mix["pmf"]})
        decision = error.integer_decision({str(k): v for k, v in masses.items()}, bound)
        if decision["action"] is not None:
            decision["action"] = int(decision["action"])
        peak = max(masses.values())
        dec["optimal_risk_range"] = display(
            (max(0, 1 - peak - bound), min(1, 1 - peak + bound))
        )
        risks = {
            n: 1
            - max(normalized({v["value"]: v["probability"] for v in r["pmf"]}).values())
            if r.get("pmf")
            else Fraction(0)
            for n, r in rows.items()
        }
        known_range = [
            max(
                0,
                sum(q[n] * max(0, risks[n] - eps[n]) for n in q)
                - delta
                - representation_tv,
            ),
            min(
                1,
                sum(q[n] * min(1, risks[n] + eps[n]) for n in q)
                + delta
                + representation_tv,
            ),
        ]
    mix["risk_with_model_known_range"] = display(known_range)
    dec.update(action=decision["action"], action_status=decision["action_status"])
    ledger["decision"] = decision
    ledger["risk_with_model_known_range"] = list(map(str, known_range))
    return ledger["reason"] or (
        "mixture_action_depends_on_source_and_conditional_error"
        if dec["action"] is None
        else None
    )
