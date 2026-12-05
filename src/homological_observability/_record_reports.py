"""Human-readable decisions from marked-record and recording-design results."""

import math
import sys
from decimal import Decimal
from fractions import Fraction

from ._scientific_result import bound_text, confidence_percent


def _clock_text(value):
    if isinstance(value, str) and "/" in value:
        exact = Fraction(value)
        decimal = Decimal(exact.numerator) / Decimal(exact.denominator)
        return str(decimal) if Fraction(decimal) == exact else value
    return str(value).removesuffix(".0") if isinstance(value, float) else str(value)


def _percent(value):
    if 0 < value < 0.0001:
        return f"{100 * value:.4g}%"
    if 0.9999 < value < 1:
        return f"1 minus {1 - value:.4g}"
    return f"{value:.2%}"


def _use_log(row, key, authoritative=False):
    return row.get("log_" + key) is not None and (
        row[key] == 0 or authoritative and 0 < row[key] < sys.float_info.min
    )


def _risk(row, key, unit_loss, *, authoritative=False):
    if _use_log(row, key, authoritative):
        return f"exp({row['log_' + key]:.8g}) " + (
            "error probability" if unit_loss else "loss units"
        )
    return _percent(row[key]) if unit_loss else f"{row[key]:.6g} loss units"


def _bounds(pair, *, percent=False):
    factor = 100 if percent else 1
    lo, hi = (Fraction.from_float(float(v)) * factor for v in pair)
    return f"[{bound_text(lo, 6, upper=False)}, {bound_text(hi, 6)}]" + (
        "%" if percent else ""
    )


def _unit(value, unit):
    if abs(value) == 1 and unit in (
        "counts",
        "electrons",
        "turns",
        "steps",
        "clicks",
        "frames",
    ):
        return unit[:-1]
    return unit


def _action(decision):
    action = decision["action"]
    if "event_probability" in decision:
        return {True: "report nonzero", False: "report zero", None: "unresolved"}[
            action
        ]
    if decision["action_status"] == "numerically_indistinguishable":
        return (
            "counts with numerically indistinguishable leading probabilities: "
            + ", ".join(map(str, decision["leading_labels"]))
        )
    return str(action)


def _event_probability(d, *, precise=False, authoritative=False):
    if _use_log(d, "event_probability", authoritative):
        return f"exp({d['log_event_probability']:.8g})"
    if d["event_probability"] > 0.9999:
        zero = d.get("zero_probability")
        if authoritative and zero and _use_log(d, "zero_probability", True):
            return f"1 minus exp({d['log_zero_probability']:.8g})"
        if zero:
            return f"1 minus {zero:.4g}"
        if d.get("log_zero_probability") is not None:
            return f"1 minus exp({d['log_zero_probability']:.8g})"
        if zero == 0 and d["event_probability"] < 1:
            # The nonzero masses can sum one ulp below one even when no
            # zero-count mass was found. Subtracting them invents a tail.
            return "approximately 100%"
    if precise and 0 < d["event_probability"] < 1:
        return f"{100 * d['event_probability']:.12g}%"
    return _percent(d["event_probability"])


def _count_probability(atom, decision):
    p = atom["probability"]
    if not p and atom.get("log_probability") is not None:
        return f"exp({atom['log_probability']:.8g})"
    if atom["value"] == decision["action"] and p > 0.9999:
        # The loss for this integer is the independently accumulated mass
        # on all competing counts, including when the leading mass rounds to 1.
        if decision["risk"] > 0:
            return f"1 minus {decision['risk']:.4g}"
        if decision.get("log_risk") is not None:
            return f"1 minus exp({decision['log_risk']:.8g})"
        if p < 1:
            return "approximately 100%"
    return _percent(p)


def _action_losses(d, fp, fn, *, authoritative=False):
    values = [d["loss_if_positive"], d["loss_if_negative"]]
    for digits in (6, 8, 12, 17):
        texts = [f"{value:.{digits}g}" for value in values]
        if texts[0] != texts[1] or values[0] == values[1]:
            break
    for i, (mass, cost, key) in enumerate(
        (("zero", fp, "loss_if_positive"), ("event", fn, "loss_if_negative"))
    ):
        if authoritative and _use_log(d, key, True):
            texts[i] = f"exp({d['log_' + key]:.8g})"
            continue
        log_mass = d.get(f"log_{mass}_probability")
        if values[i] == 0 and log_mass is not None:
            texts[i] = f"exp({log_mass + math.log(cost):.8g})"
    return (
        f" Action losses: report nonzero {texts[0]}; "
        f"report zero {texts[1]} (loss units)."
    )


def _delta(value, unit_loss):
    if unit_loss:
        return f"{100 * abs(value):.4g} percentage points"
    return f"{abs(value):.6g} loss units"


def _finite_model_gain(proof, unit_loss):
    """Compare the two certified risk bounds before describing model value."""
    decision = proof["decision"]
    negative = list(map(Fraction, decision["risk_false_interval"]))
    positive = list(map(Fraction, decision["risk_true_interval"]))
    risk = [min(x, y) for x, y in zip(negative, positive, strict=True)]
    known = list(map(Fraction, proof["risk_with_model_known_range"]))
    lower, upper = risk[0] - known[1], risk[1] - known[0]
    # Knowing the model cannot increase the optimal expected loss: one can
    # always use the original action. Thus an upper bound of zero proves equality.
    if upper == 0:
        return "Identifying the model would leave the optimal expected loss unchanged."
    if lower > 0:
        scale = 100 if unit_loss else 1
        unit = "percentage points" if unit_loss else "loss units"
        if lower == upper:
            return (
                "Identifying the model on this record would reduce expected loss "
                f"by exactly {scale * lower} {unit}."
            )
        return (
            "Identifying the model on this record would reduce expected loss by "
            f"[{bound_text(scale * lower, 6, upper=False)}, "
            f"{bound_text(scale * upper, 6)}] {unit}."
        )
    return "The gain from identifying the model on this record is unresolved at the reported precision."


def _ledger_model_gain(ledger, mixture, unit_loss):
    """Describe only a gain separated by the recorded same-record bounds."""
    optimal = ledger["decision"].get("optimal_risk_range")
    if optimal is None:
        # Integer decisions store their outward risk interval in the mixture.
        optimal = mixture["decision"]["optimal_risk_range"]
    risks = tuple(map(Fraction, optimal))
    known = tuple(map(Fraction, ledger["risk_with_model_known_range"]))
    lower = risks[0] - known[1]
    # The ledger does not enclose floating-point rounding. Apply the same
    # display guard used for protocol comparisons before claiming separation.
    precision = 32 * max(math.ulp(float(v)) for v in (*risks, *known))
    if lower <= precision:
        return "The gain from identifying the model on this record is unresolved at the reported precision."
    amount = bound_text(lower * (100 if unit_loss else 1), 6, upper=False)
    units = "percentage points" if unit_loss else "loss units"
    return (
        "Within the reported truncation and weight bounds, identifying the model "
        f"would reduce expected loss by at least {amount} {units}. "
        "Floating-point rounding is unenclosed."
    )


def _posterior(doc, unit_loss):
    r, req = doc["result"], doc["request"]
    models, mixture = r.get("models", []), r.get("mixture")
    n = len(req["candidates"])
    viable = [m for m in models if m.get("pmf")]
    row = mixture
    if row is None and len(models) == n and len(viable) == 1:
        row = viable[0]
    if r.get("outcome", "").startswith("impossible"):
        verdict = (
            "The record has zero probability under the supplied model or model weights."
        )
    elif doc["status"] != "COMPLETE" and (
        not row
        or row["decision"]["action"] is None
        or len(models) != n
        or r.get("reason") != "event_action_depends_on_conditional_truncation"
    ):
        verdict = f"Overall decision unresolved. Evaluated {len(models)} of {n} candidate models."
    elif row is None:
        verdict = "Each model compatible with this record gives its own decision. Combining them requires model weights."
    else:
        d = row["decision"]
        authoritative = row is mixture and r.get("finite_conditioning", {}).get(
            "point_estimate_method"
        ) in {"exact_rational", "rational_interval_midpoint"}
        if "event_probability" in d:
            fp, fn = [
                req["query"].get(key, 1) for key in ("false_positive", "false_negative")
            ]
            threshold = Decimal.from_float(float(fp)) / (
                Decimal.from_float(float(fp)) + Decimal.from_float(float(fn))
            )
            close = abs(d["event_probability"] - float(threshold)) <= 0.0001
            complement = Decimal.from_float(float(fn)) / (
                Decimal.from_float(float(fp)) + Decimal.from_float(float(fn))
            )
            threshold_text = (
                f"1 minus {complement:.4g}"
                if complement < Decimal("0.0001")
                else f"{threshold * 100:.{12 if close else 4}g}%"
            )
            estimate = _event_probability(d, precise=close, authoritative=authoritative)
            expected_loss = _risk(d, "risk", unit_loss, authoritative=authoritative)
            verdict = f"{_action(d).capitalize()}. Nonzero probability {estimate}, reporting threshold {threshold_text} (missed nonzero count {fn:g}, false nonzero report {fp:g}). Expected loss {expected_loss}."
            if close:
                verdict += _action_losses(d, fp, fn, authoritative=authoritative)
        elif d["action_status"] == "numerically_indistinguishable":
            verdict = f"The record supports {_action(d)}. Conditional wrong-count risk {_risk(d, 'risk', unit_loss)}."
        else:
            value = d["action"]
            atom = next(atom for atom in row["pmf"] if atom["value"] == value)
            verdict = f"Best count estimate: {value} {_unit(value, req['target'].get('unit', 'counts'))} (posterior probability {_count_probability(atom, d)}). Conditional wrong-count risk {_risk(d, 'risk', True)}."
        if len(models) > 1:
            if mixture:
                verdict = "Combined models: " + verdict
            elif len(viable) == 1:
                verdict = (
                    f"Only {row['name']} is compatible with this record. " + verdict
                )
    lines = ["Verdict: " + verdict]
    if mixture and len(models) > 1:
        d = mixture["decision"]
        known = mixture["risk_with_model_known"]
        logs = mixture["conditioned_weights"].get("log_values", {})
        decisions = [
            m["decision"]
            for m in models
            if mixture["weights"][m["name"]] > 0 or logs.get(m["name"]) is not None
        ]
        statuses = {"leading_estimate", "resolved_within_truncation"}
        resolved = all(a and a["action_status"] in statuses for a in [d, *decisions])
        if proof := r.get("finite_conditioning"):
            lines.append(_finite_model_gain(proof, unit_loss))
        elif "risk_with_model_known_range" in r.get("error_ledger", {}):
            lines.append(_ledger_model_gain(r["error_ledger"], mixture, unit_loss))
        elif resolved and all(a["action"] == d["action"] for a in decisions):
            lines.append(
                "Every contributing model selects the same action. Identifying the model would leave this decision and its expected loss unchanged."
            )
        elif (
            resolved
            and d["risk"] > known
            and "log_risk_with_model_known" not in mixture
            and "log_risk" not in d
        ):
            lines.append(
                f"Identifying the model on this record would reduce expected loss to {_risk(mixture, 'risk_with_model_known', unit_loss)}, a gain of {_delta(d['risk'] - known, unit_loss)}."
            )
        else:
            lines.append(
                "The gain from identifying the model on this record is unresolved at the reported precision."
            )
    if models:
        lines.extend(["", "Candidate evidence"])
    for m in models:
        name, d = m["name"], m["decision"]
        weight = ""
        if mixture:
            w = mixture["conditioned_weights"]
            prior = w.get("prior_values", {}).get(name)
            posterior = mixture["weights"][name]
            weight = (
                f" (weight {prior:.4g} → {posterior:.4g})"
                if prior is not None
                else f" (posterior weight {posterior:.4g})"
            )
        if d is None:
            lines.append(f"  {name}{weight}: this record is impossible.")
            continue
        summary = (
            f"  {name}{weight}: {_action(d)}, "
            + ("wrong-decision risk " if unit_loss else "expected loss ")
            + _risk(d, "risk", unit_loss)
        )
        if "event_probability" in d:
            summary += f", P(nonzero) {_event_probability(d)}"
        else:
            top = sorted(m["pmf"], key=lambda x: -x["probability"])[:3]
            atoms = [
                f"{x['value']:+d} ({_count_probability(x, d)})"
                if x["value"]
                else f"0 ({_count_probability(x, d)})"
                for x in top
            ]
            summary += ". Leading counts: " + ", ".join(atoms)
        lines.append(summary + ".")
    if mixture and req["query"]["kind"] == "integer":
        top = sorted(mixture["pmf"], key=lambda x: -x["probability"])[:3]
        lines.append(
            "  Combined leading counts: "
            + ", ".join(
                f"{a['value']} ({_count_probability(a, mixture['decision'])})"
                for a in top
            )
            + "."
        )
    return lines


def _protocol_difference(row, unit_loss, sampled, same_observations=False):
    if same_observations:
        return "identical observations and equal risk"
    value = row.get("improvement_from_baseline")
    if value is None:
        return None
    interval = (
        row.get("paired_improvement_interval")
        if sampled
        else row.get("improvement_truncation_range")
    )
    if row.get("improvement_status") == "unresolved" or (
        interval and interval[0] <= 0 <= interval[1]
    ):
        return (
            "difference unresolved at the reported precision"
            if not sampled
            else "paired sample does not resolve the difference"
        )
    if value == 0:
        return "equal point estimates"
    measure = "risk" if unit_loss else "expected loss"
    direction = "reduced" if value > 0 else "increased"
    return f"{measure} {direction} by {_delta(value, unit_loss)}"


def _protocols(doc, unit_loss):
    from ._clock_io import same_schedule

    r, req = doc["result"], doc["request"]
    rows = r.get("protocols", [])
    sample = r.get("sampling")
    designs = [
        {k: v for k, v in item.items() if k not in ("name", "times")}
        for item in req["protocols"]
    ]
    same_observations = [
        design == designs[0]
        and same_schedule(protocol["times"], req["protocols"][0]["times"])
        for design, protocol in zip(designs, req["protocols"])
    ]
    if doc["status"] != "COMPLETE":
        verdict = f"Overall comparison unresolved. Evaluated {len(rows)} of {len(req['protocols'])} protocols."
    elif any(row.get("mixture_risk") is None for row in rows):
        verdict = "Compare expected loss within each candidate model. An overall ranking requires model weights."
    elif len(rows) == 1:
        verdict = f"Expected loss with {rows[0]['name']}: {_risk(rows[0], 'mixture_risk', unit_loss)}."
    else:
        best = min(rows, key=lambda row: row["mixture_risk"])
        baseline = rows[0]
        if len(rows) == 2:
            change = _protocol_difference(
                rows[1], unit_loss, bool(sample), same_observations[1]
            )
            verdict = f"{rows[1]['name']} compared with {baseline['name']}: {change or 'the risk difference is unavailable'}."
        else:
            verdict = f"Lowest point estimate: {best['name']} ({_risk(best, 'mixture_risk', unit_loss)}). Comparisons below use {baseline['name']} as the reference."
            if sum(row["mixture_risk"] == best["mixture_risk"] for row in rows) > 1:
                verdict = f"Several protocols share the lowest point estimate ({_risk(best, 'mixture_risk', unit_loss)}). Comparisons below use {baseline['name']} as the reference."
    query = req["query"]
    if query["kind"] == "integer":
        objective = "Estimate the integer count; a wrong count costs 1. Risk is the probability of a wrong count."
    else:
        fp, fn = (query.get(key, 1) for key in ("false_positive", "false_negative"))
        objective = (
            f"Decide whether the count is nonzero. A false nonzero report costs {fp:g}, a missed nonzero count costs {fn:g}. "
            + (
                "Risk is the probability of a wrong decision."
                if unit_loss
                else "Risk is expected loss in loss units."
            )
        )
    out = ["Verdict: " + verdict, "Decision and loss: " + objective]
    if sample:
        out.append(
            "Paired simulated paths estimate the expected loss of the numerical "
            "decision rule under the supplied model and detector. Each sampling "
            "interval covers one comparison."
        )
    if rows:
        out.extend(["", "Recording protocols on a new independent trajectory"])
    for index, row in enumerate(rows):
        n = row.get("number_of_records", row.get("paired_samples"))
        plural = "" if n == 1 else "s"
        scope = {
            "retained_counter_window": f"frame-sequence and counter-value combination{plural} in the retained window",
            "paired paths per model": f"paired path{plural} per model",
        }.get(row.get("record_count_scope"), f"enumerated frame sequence{plural}")
        name = row["name"] + (
            " (baseline)" if index == 0 and row["name"].lower() != "baseline" else ""
        )
        times = row.get("times", [])
        timing = (
            ", ".join(map(_clock_text, times))
            if len(times) <= 8
            else f"{_clock_text(times[0])} … {_clock_text(times[-1])}"
        )
        out.append(
            f"  {name}: {len(times)} {_unit(len(times), 'frames')}"
            + (f" at {timing} {req['time_unit']}" if times else "")
            + f", {n} {scope}."
        )
        risk = row.get("mixture_risk")
        if risk is None:
            out.append(
                "    Expected loss by model: "
                + ", ".join(
                    f"{k} = {_percent(v) if unit_loss else format(v, '.6g')}"
                    for k, v in row["risks_by_model"].items()
                )
                + "."
            )
        else:
            val = _risk(row, "mixture_risk", unit_loss)
            evidence = row.get("mixture_risk_truncation_range")
            if evidence:
                val += f" (omitted-path bounds {_bounds(evidence, percent=unit_loss)})"
            change = (
                _protocol_difference(
                    row, unit_loss, bool(sample), same_observations[index]
                )
                if index and len(rows) > 2
                else None
            )
            out.append(
                "    "
                + ("Wrong-decision risk: " if unit_loss else "Expected loss: ")
                + val
                + (f", {change} relative to baseline" if change else "")
                + "."
            )
            known = row.get("risk_with_model_known")
            if known is not None and len(row["risks_by_model"]) > 1:
                gain = risk - known
                high_known = row.get("model_known_risk_truncation_range")
                precision = 32 * max(math.ulp(risk), math.ulp(known))
                supported = (
                    evidence and high_known and evidence[0] - high_known[1] > precision
                )
                if supported and gain > 0:
                    detail = f"reduction of {_delta(gain, unit_loss)}"
                elif sample and gain > 0:
                    detail = f"sampled reduction of {_delta(gain, unit_loss)}"
                else:
                    detail = "gain unresolved at the reported precision"
                out.append(
                    f"    With the model identified beforehand: {_risk(row, 'risk_with_model_known', unit_loss)} ({detail})."
                )
        if row.get("extra_counter"):
            out.append(f"    Extra counter: {row['extra_counter']}.")
        if row.get("risk_identity") == "target_determined_by_exact_observed_count":
            out.append("    The exact counter determines the target on every path.")
        if row.get("counter_window") is not None:
            out.append(
                f"    Retained counter window {row['counter_window']}. Omitted mass at most {bound_text(row['omitted_mass_upper'])}."
            )
        if row.get("mixture_risk_interval") is not None:
            out.append(
                f"    {confidence_percent(sample['confidence'])} sampling interval for "
                + (
                    "wrong-decision risk: "
                    if unit_loss
                    else "expected loss (loss units): "
                )
                + _bounds(row["mixture_risk_interval"], percent=unit_loss)
                + "."
            )
        if index and row.get("paired_improvement_interval") is not None:
            out.append(
                f"    {confidence_percent(sample['confidence'])} paired sampling interval for the "
                + (
                    "risk reduction (percentage points): "
                    if unit_loss
                    else "loss reduction (loss units): "
                )
                + _bounds(
                    row["paired_improvement_interval"],
                    percent=unit_loss,
                ).removesuffix("%")
                + "."
            )
    return out


def _weight_qualification(req):
    weights = req.get("weights", {})
    inherited = (
        weights.get("inheritance", {}).get("source_request")
        if "qualification" not in weights
        else None
    )
    relation = weights.get("inheritance", {}).get("relation", {})
    if (
        inherited
        and relation.get("status") == "source_update"
        and relation.get("proof")
    ):
        return [
            "Source model weights: reconstructed from the source input and observation with a finite proof."
        ]
    origin = inherited.get("weights", {}) if inherited else weights
    qualification = origin.get("qualification", {})
    kind = qualification.get("kind")
    label = "Source model weights" if inherited else "Input model weights"
    if kind == "declared_input":
        if qualification.get("operation") == "adopt":
            detail = "explicitly adopted as a new input assumption"
        else:
            detail = "supplied as an explicit input assumption"
        lines = [f"{label}: {detail}."]
        if note := qualification.get("note"):
            lines.append("Input assumption: " + note)
        return lines
    if kind == "verified_bayes":
        return [
            f"{label}: Bayes relation verified from the original prior and observation."
        ]
    if kind == "derived_numeric":
        return [f"{label}: numerical posterior estimate."]
    return []


def render_marked(doc):
    r, req = doc["result"], doc["request"]
    query = req["query"]
    unit_loss = query.get("false_positive", 1) == query.get("false_negative", 1) == 1
    rec = req.get("record")
    is_posterior = doc["schema_name"].endswith(".marked-posterior")
    lines = [f"Target: {r['target']}", f"Status: {doc['status']}"]
    lines.extend(
        _posterior(doc, unit_loss) if is_posterior else _protocols(doc, unit_loss)
    )
    lines.extend(["", "Scope and numerical bounds"])
    if doc["status"] == "COMPLETE" or r.get("mixture"):
        lines.extend(_weight_qualification(req))
    if ledger := r.get("error_ledger"):
        source = bound_text(Fraction(ledger["source_weight_truncation_tv_upper"]))
        combined = ledger.get("combined_with_representation_tv_upper")
        lines.append(f"Original weight truncation bound: {source} in total variation.")
        if combined is not None:
            lines.append(
                f"Combined bound for this reading: {bound_text(Fraction(combined))} in total variation. Floating-point propagation remains unenclosed."
            )
    if proof := r.get("finite_conditioning"):
        lo, hi = proof["event_probability_range"]
        if lo == hi:
            lines.append(
                f"Exact event probability from the new preparation and observation: {lo}."
            )
        elif proof.get("point_estimate_method") == "rational_interval_midpoint":
            lines.append(
                "The reported event probability is the midpoint of its certified "
                f"rational interval; outward-rounded bounds: "
                f"[{bound_text(Fraction(lo), 12, upper=False)}, "
                f"{bound_text(Fraction(hi), 12)}]."
            )
        if proof["decision"]["both_actions_optimal"]:
            lines.append(
                "Both actions (report zero or report nonzero) have the same expected loss. "
                "The saved decision is to report zero."
            )
    if identity := req.get("acquisition"):
        lines.append(f"Acquisition ID: {identity['id']}.")
        if earlier := identity.get("independent_given_model_of"):
            lines.append(
                f"Acquisitions {earlier} and {identity['id']} share the calibrated model. Their trajectories are assumed independent given that model."
            )
    if rec:
        times = rec["times"]
        timing = (
            f"at {_clock_text(times[0])}"
            if len(times) == 1
            else f"from {_clock_text(times[0])} to {_clock_text(times[-1])}"
        )
        lines.append(
            f"Observed {len(times)} {_unit(len(times), 'frames')} {timing} {req['time_unit']}. "
            "The count accumulates from preparation to the final frame."
        )
        if 1 < len(times) <= 6 and rec.get("symbols"):
            readings = ", ".join(
                f"{symbol} at {_clock_text(t)}"
                for symbol, t in zip(rec["symbols"], times, strict=True)
            )
            lines.append(
                f"Detector symbols and times ({req['time_unit']}): {readings}."
            )
        if observed := rec.get("exact_readout"):
            q = observed["quantity"]
            increments = ", ".join(
                f"{k} {v:+d}" for k, v in q.get("increments", {}).items()
            )
            value = observed["value"]
            lines.append(
                f"Observed {q['name']}: {value} {_unit(value, q.get('unit', 'counts'))}"
                + (f" ({increments})" if increments else "")
                + "."
            )
        if counter := rec.get("counter"):
            lines.append(
                f"Observed detector clicks: {counter['value']}. Expected dark counts over this acquisition: {counter['dark_mean']:g}. Detection efficiencies are in request.json."
            )
    if not is_posterior and req.get("weights"):
        w = req["weights"]
        lines.append(
            "Model weights ("
            + w["basis"].replace("_", " ")
            + ", "
            + w["source"]
            + "): "
            + ", ".join(f"{k} = {v:.4g}" for k, v in w["values"].items())
            + "."
        )
    bounds = [
        v["conditional_truncation_bound"]
        for v in r.get("models", [])
        if v.get("conditional_truncation_bound") is not None
    ]
    if r.get("mixture"):
        bounds.append(r["mixture"]["conditional_truncation_bound"])
    if bounds:
        lines.append(
            f"Conditional truncation bound at most {bound_text(max(bounds), 4)} across the reported distributions. Floating-point propagation is estimated."
        )
    elif not is_posterior:
        lines.append(
            "Risks use the supplied process, instrument and preparation. Floating-point rounding is unenclosed."
        )
    if r.get("reason"):
        reason = r["reason"]
        lines.append("Calculation stopped: " + reason.replace("_", " ") + ".")
        if "step_budget" in reason or "exponential_budget" in reason:
            lines.append(
                "Increase limits.max_steps and save the new run in a separate directory."
            )
        if r.get("required_limits"):
            usage = r["resource_usage"]
            lines.append(
                f"{r['limited_protocol']} needs {usage['max_records']:,} possible records and {usage['max_cells']:,} propagation cells. Increase limits.max_records and limits.max_cells or use paired sampling."
            )
    lines.append(req["source"])
    return "\n".join(lines) + "\n"
