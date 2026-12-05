"""Recover a declared affine target after conditioning on observed opportunities."""

from __future__ import annotations

import json
import math
import sys
from fractions import Fraction
from importlib import resources

from ._artifacts import _sha256
from ._conditional_event import event_certificate
from ._conditional_mass import (
    Budget,
    ResourceLimit,
    conditional_mass,
    encoded_interval,
    exact_number,
)
from ._critical_comparison import compare_readouts, recovery_identity
from ._critical_recovery_kernel import (
    AbelianGroup,
    GroupMap,
    KernelModel,
    TruncatedKernel,
    VisibleType,
    average_over_environments,
    entropy_tail_budget,
    evaluate_kernel,
    partition_decision,
    poisson_cutoff,
    recovery_collision,
    recovery_ranges,
    validate_environment,
)
from ._integer_io import native_integer
from ._record_inputs import fields, number, result_document, text
from ._scientific_result import bound_text, confidence_percent, outward_float
from .model import _array


def _group(row):
    fields(row, ("free_rank", "finite_moduli"), ("free_rank", "finite_moduli"), "group")
    return AbelianGroup(
        native_integer(row["free_rank"], "free rank"),
        tuple(native_integer(m, "modulus") for m in row["finite_moduli"]),
    )


def _map(group, row):
    fields(row, ("codomain", "matrix"), ("codomain", "matrix"), "group map")
    return GroupMap(
        group,
        _group(row["codomain"]),
        tuple(
            tuple(native_integer(x, "matrix entry") for x in r) for r in row["matrix"]
        ),
    )


def _nonnegative_float(raw, *, preserve_support=False):
    if isinstance(raw, bool):
        raise ValueError("expected a nonnegative numeric intensity or probability")
    exact = exact_number(raw)
    if exact < 0:
        raise ValueError("intensities and probabilities must be nonnegative")
    try:
        value = float(exact)
    except OverflowError:
        value = math.inf
    if exact and not value and preserve_support:
        # A shadow weight is used only to validate the support. The explicit-cutoff
        # conditional solver reads the original rational for every numerical decision.
        return math.ulp(0.0)
    if not math.isfinite(value) or (exact and not value):
        raise ArithmeticError("positive_input_outside_binary64_range")
    return value


def _weights(group, rows, field, *, preserve_support=False):
    weights = {}
    for row in _array(rows, label="mark law"):
        fields(row, ("mark", field), ("mark", field), "mark")
        mark = group.canonical(row["mark"])
        if mark in weights:
            raise ValueError("mark law contains duplicate group elements")
        if isinstance(row[field], bool):
            raise ValueError("mark weight must be numeric")
        w = _nonnegative_float(row[field], preserve_support=preserve_support)
        if not math.isfinite(w) or w < 0:
            raise ValueError("mark weight must be finite and nonnegative")
        weights[mark] = w
    return weights


def _finite_law(request, counts, group):
    """Condition the finite visible-opportunity law without dropping positive atoms."""
    law = {group.zero: Fraction(1)}
    for opportunity, count in zip(request["opportunities"], counts):
        atoms = [
            (a["mark"], Fraction(a["probability"]))
            for a in opportunity["law"]
            if Fraction(a["probability"])
        ]
        total = sum(w for _, w in atoms)
        for _ in range(count):
            updated = {}
            for u, w in law.items():
                for mark, weight in atoms:
                    v = group.add(u, mark)
                    updated[v] = updated.get(v, 0) + w * weight / total
            law = updated
    return law


def _display_range(value):
    rounded = float(value)
    return [
        math.nextafter(rounded, -math.inf) if rounded > value else rounded,
        math.nextafter(rounded, math.inf) if rounded < value else rounded,
    ]


def _finite_entropy(pmf):
    from decimal import Decimal, localcontext

    with localcontext() as ctx:
        ctx.prec = 50
        total = Decimal(0)
        for mass in pmf.values():
            probability = Decimal(mass.numerator) / Decimal(mass.denominator)
            if probability == 1:
                # log(1-q) = -q + O(q²); q may be much smaller than 1 ulp at 1.
                total += Decimal(mass.denominator - mass.numerator) / Decimal(
                    mass.denominator
                )
            else:
                total -= probability * probability.ln()
        return float(total)


def _tiny_poisson_diagnostics(lam, cutoff, retained_fiber, scaled_tail, budget):
    """Bound absolute masses before either the survival function or its scale underflows."""
    term = partial = Fraction(1)
    for n in range(1, cutoff + 1):
        term = budget.scalar(term * lam / n)
        partial = budget.scalar(partial + term)
    # exp(lam) = partial + R, with 0 <= R <= scaled_tail. The full
    # evidence lies between retained_fiber/(partial+R) and
    # (retained_fiber+R)/(partial+R); the latter increases in R.
    normalizer = budget.scalar(partial + scaled_tail)
    lower = outward_float(retained_fiber / normalizer, False)
    upper = outward_float((retained_fiber + scaled_tail) / normalizer, True)
    omission = outward_float(scaled_tail / normalizer, True)
    # E[N; N > cutoff] = lam * P(N >= cutoff).
    moment = outward_float(lam * (term + scaled_tail) / normalizer, True)
    return [lower, upper], omission, moment


def _condition_result(
    request, model, counts, readout, target, shift, cutoff, event, budget
):
    from scipy.stats import poisson

    cert, fiber = conditional_mass(
        request, model.group, readout, target, shift, cutoff, budget
    )
    cert["request_sha256"] = _sha256(request)
    cert["work"] = budget.stats()
    result = dict(
        conditional_mass_certificate=cert,
        visible_counts=list(counts),
        residue=list(readout.codomain.canonical(request["residue"])),
        floating_point_certified=False,
        status=cert["status"],
    )
    if not cert.get("evidence_positive"):
        return dict(result, reason=cert["reason"], map_actions=None)
    total = Fraction(cert["retained_fiber_mass_exact"])
    tail = Fraction(cert["omitted_fiber_mass_upper_exact"])
    lam = Fraction(cert["projected_intensity_exact"])
    denom = budget.scalar(total + tail)
    pmf = {z: budget.scalar(w / total) for z, w in fiber.items()}
    best = max(fiber.values())
    success = encoded_interval(best / denom, (best + tail) / denom, budget)
    risk = encoded_interval(1 - (best + tail) / denom, 1 - best / denom, budget)
    log_evidence = math.log(total.numerator) - math.log(total.denominator) - float(lam)
    evidence = math.exp(min(0.0, log_evidence)) if lam else float(total)
    omitted = float(poisson.sf(cutoff, float(lam))) if lam else 0.0
    retained_lower = evidence
    moment = float(lam) * float(poisson.sf(cutoff - 1, float(lam))) if lam else 0.0
    if lam and omitted < sys.float_info.min:
        evidence_range, omitted, moment = _tiny_poisson_diagnostics(
            lam, cutoff, total, tail, budget
        )
        retained_lower = evidence_range[0]
    elif lam:
        evidence_range = [evidence, min(1.0, evidence + omitted)]
    else:
        evidence_range = _display_range(total)
    if lam and not float(lam):
        entropy_tail = {
            "absolute_entropy_error_bound_nats": None,
            "reason": "projected intensity below binary64 display range",
        }
    elif lam and retained_lower:
        kernel = TruncatedKernel(
            model,
            counts,
            cutoff,
            {},
            omitted,
            moment,
        )
        entropy_tail = entropy_tail_budget(
            kernel, target, pmf, retained_lower, shift=shift
        )
        entropy_tail = {
            k: v if not isinstance(v, float) or math.isfinite(v) else None
            for k, v in entropy_tail.items()
        }
    elif lam:
        entropy_tail = {
            "absolute_entropy_error_bound_nats": None,
            "reason": "absolute_evidence_outside_display_range",
        }
    else:
        entropy_tail = dict(
            absolute_entropy_error_bound_nats=0,
            conditional_omitted_probability_upper=0,
            conditional_omitted_free_first_moment_upper=0,
            retained_target_support_size=len(pmf),
        )
    cert["map_success"] = success
    cert["map_risk"] = risk
    unique = cert["status"] == "certified_unique"
    map_status = {
        "certified_unique": "resolved_within_truncation" if tail else "exact_unique",
        "certified_exact_tie": "exact_tie",
        "unresolved": "unresolved",
    }[cert["status"]]
    result.update(
        status="positive_retained_evidence",
        map_status=map_status,
        numerical_diagnostics={
            "arithmetic": "exact joint masses with analytic Poisson tail"
            if lam
            else "rational finite fiber; displayed probabilities rounded"
        },
        quantity_qualification=dict(
            conditional_map=cert["status"],
            absolute_evidence="truncation endpoints evaluated in binary64; floating-point rounding unenclosed"
            if lam
            else "exact finite mass; outward display",
            entropy="numerical estimate with analytic tail evaluated in binary64"
            if lam
            else "numerical entropy of exact finite law",
            risk_scope="conditional on the declared model, counts and readout; empirical calibration requires independent reference records",
        ),
        target_pmf=[
            dict(
                target=list(z),
                probability=float(w),
                **(
                    {"log_probability": math.log(w.numerator) - math.log(w.denominator)}
                    if not float(w)
                    else {}
                ),
            )
            for z, w in sorted(pmf.items())
        ],
        map_actions=cert["map_candidates"],
        map_gap_exceeds_truncation_error=unique,
        map_success=float(best / total),
        map_risk=float(1 - best / total),
        map_success_analytic_range=success["display_outward"],
        map_risk_analytic_range=risk["display_outward"],
        conditional_tv_analytic_bound=cert["conditional_omitted_fraction_upper"][
            "display_outward"
        ][1],
        retained_evidence=evidence or None,
        log_evidence=log_evidence,
        unconditional_poisson_omission=omitted,
        evidence_analytic_range=evidence_range,
        entropy_nats=_finite_entropy(pmf),
        entropy_tail=entropy_tail,
    )
    if event is not None:
        index, fp, fn = event
        invariant = all(
            readout(z) == readout.codomain.zero and target(z)[index] == 0
            for z in model.levy
        )
        decision = event_certificate(
            cert, fiber, target.codomain, index, fp, fn, invariant, budget
        )
        dstatus = decision["status"]
        result["quantity_qualification"]["binary_event"] = dstatus
        e = Fraction(decision["event_retained_scaled_mass_exact"]) / total

        def displayed_loss(value):
            try:
                return float(value)
            except OverflowError:
                return None

        result["bounded_decision"] = dict(
            certificate=decision,
            action=decision["action"],
            action_status={
                "certified_exact_tie": "exact_tie",
                "certified_unique": "exact_action"
                if invariant or not tail
                else "resolved_within_truncation",
                "unresolved": "unresolved",
            }[dstatus],
            feasible_actions=decision["feasible_actions"],
            risk=displayed_loss(min(fn * e, fp * (1 - e)))
            if dstatus != "unresolved"
            else None,
            event_probability_retained=float(e),
            event_probability_analytic_range=decision["event_probability"][
                "display_outward"
            ],
            risk_if_negative_range=decision["risk_if_false"]["display_outward"],
            risk_if_positive_range=decision["risk_if_true"]["display_outward"],
            risk_analytic_range=decision["optimal_risk"]["display_outward"],
            loss_bound=displayed_loss(max(fp, fn)),
            loss_bound_exact=str(max(fp, fn)),
            qualification="Expected loss under the declared model. Exact rational risk bounds include all omitted mass.",
        )
    cert["work"] = budget.stats()
    return result


def run_critical_request(request):
    from .tasks import execute_request

    return execute_request("critical", request)


def _solve_critical(request):
    try:
        return _evaluate_critical_request(request)
    except ResourceLimit as error:
        return result_document(
            "critical-recovery",
            request,
            "LIMIT_REACHED",
            {
                "reason": str(error),
                "map_actions": None,
                "candidate_set_complete": False,
            },
        )
    except ArithmeticError as error:
        return result_document(
            "critical-recovery", request, "UNRESOLVED", {"reason": str(error)}
        )


def _evaluate_critical_request(request):
    required = (
        "schema_version",
        "source",
        "group",
        "levy",
        "opportunities",
        "target",
        "readouts",
        "operation",
    )
    fields(
        request,
        (
            *required,
            "counts",
            "readout",
            "residue",
            "target_shift",
            "limits",
            "endpoint_types",
            "event",
        ),
        required,
        "critical recovery",
    )
    text(request["source"], "catalogue and coordinate source")
    if native_integer(request["schema_version"], "schema_version") != 1:
        raise ValueError("critical recovery requests use schema_version 1")
    exact_limits = (
        "max_states",
        "max_products",
        "max_rational_bits",
        "max_scalar_terms",
        "max_input_atoms",
    )
    limits = fields(
        request.get("limits", {}),
        (
            "tail",
            "max_events",
            "max_environments",
            "max_atoms",
            "event_cutoff",
            *exact_limits,
        ),
        (),
        "critical budgets",
    )
    tail = number(limits.get("tail", 1e-12), "Poisson tail budget")
    if not 0 < tail < 1:
        raise ValueError("tail must be between zero and one")
    max_events = native_integer(limits.get("max_events", 128), "max_events")
    max_env = native_integer(limits.get("max_environments", 10000), "max_environments")
    max_atoms = native_integer(limits.get("max_atoms", 100000), "max_atoms")
    if min(max_events, max_env, max_atoms) < 1:
        raise ValueError("critical search budgets must be positive")

    budget = Budget(
        **{
            key: native_integer(limits[key], key)
            for key in exact_limits
            if key in limits
        }
    )
    if any(getattr(budget, key) < 1 for key in exact_limits):
        raise ValueError("exact work budgets must be positive")
    if request["operation"] != "condition" and set(limits).intersection(exact_limits):
        raise ValueError("joint-mass budgets apply to condition only")
    budget.max_states = min(max_atoms, budget.max_states)
    if request["operation"] == "condition":
        raw_atoms = sum(
            len(o["law"])
            for o in request["opportunities"]
            if isinstance(o, dict) and isinstance(o.get("law"), list)
        )
        if raw_atoms + len(request["levy"]) > budget.max_input_atoms:
            raise ResourceLimit("input_atoms_budget")
    group = _group(request["group"])
    target = _map(group, request["target"])
    visible = []
    for row in _array(request["opportunities"], label="opportunities"):
        fields(row, ("name", "rate", "law"), ("name", "rate", "law"), "opportunity")
        visible.append(
            VisibleType(
                text(row["name"], "opportunity name"),
                _weights(group, row["law"], "probability"),
                _nonnegative_float(row["rate"]),
            )
        )
    if "endpoint_types" in request:
        totals = {v.name: Fraction() for v in visible}
        seen = set()
        for entry in _array(request["endpoint_types"], label="source endpoint types"):
            fields(
                entry,
                ("start", "end", "group", "intensity"),
                ("start", "end", "group", "intensity"),
                "source endpoint type",
            )
            endpoints = (text(entry["start"], "start"), text(entry["end"], "end"))
            weight = exact_number(entry["intensity"])
            group_id = entry["group"]
            if (
                endpoints in seen
                or weight < 0
                or (group_id is not None and group_id not in totals)
            ):
                raise ValueError("invalid or duplicate endpoint type")
            seen.add(endpoints)
            if group_id is not None:
                totals[group_id] += weight
        for row in request["opportunities"]:
            if totals[row["name"]] != Fraction(row["rate"]):
                raise ValueError(
                    "source endpoint intensities must sum to each declared opportunity rate"
                )
    model = KernelModel(
        group,
        _weights(
            group,
            request["levy"],
            "intensity",
            preserve_support=request["operation"] == "condition"
            and "event_cutoff" in limits,
        ),
        tuple(visible),
    )
    maps = {
        text(k, "readout name"): _map(group, v)
        for k, v in fields(
            request["readouts"], request["readouts"], (), "readout maps"
        ).items()
    }
    if not maps:
        raise ValueError("supply at least one readout map, possibly the trivial map")

    def done(status, result):
        return result_document("critical-recovery", request, status, result)

    exact_scores = {}
    operation = request["operation"]
    counts = ()
    if "event" in request and operation != "condition":
        raise ValueError("an event decision requires a conditioned critical record")
    if operation in ("condition", "compare_given_counts"):
        names = [v.name for v in visible]
        cs = request.get("counts")
        if not isinstance(cs, dict) or set(cs) != set(names):
            return done(
                "INPUTS_REQUIRED",
                {
                    "reason": "complete_visible_opportunity_counts_required",
                    "required": names,
                },
            )
        counts = tuple(native_integer(cs[k], "opportunity count") for k in names)
        if any(c < 0 for c in counts):
            raise ValueError("opportunity counts must be nonnegative")
        validate_environment(model, counts)
        m = sum(counts)
    elif operation == "average":
        if any(k in request for k in ("counts", "readout", "residue")):
            raise ValueError("an environment average takes prospective readout maps")
        if model.visible_rate > 2 * max_events or len(visible) > 64:
            return done("LIMIT_REACHED", {"reason": "environment_budget"})
        m = poisson_cutoff(model.visible_rate, tail)
        if math.comb(m + len(visible), len(visible)) > max_env:
            return done("LIMIT_REACHED", {"reason": "environment_budget"})
    else:
        raise ValueError("choose condition, compare_given_counts, or average")
    if operation == "condition" and request.get("readout") in maps:
        observable = maps[request["readout"]]
        # Independent Poisson marks in the joint kernel integrate to one exactly.
        model = KernelModel(
            group,
            {
                z: v
                for z, v in model.levy.items()
                if observable(z) != observable.codomain.zero
                or target(z) != target.codomain.zero
            },
            tuple(visible),
        )
    if model.invisible_rate > max_events * 2:
        return done("LIMIT_REACHED", {"reason": "invisible_event_budget"})
    n = (
        poisson_cutoff(model.invisible_rate, tail)
        if "event_cutoff" not in limits
        else native_integer(limits["event_cutoff"], "event_cutoff")
    )
    if n < 0:
        raise ValueError("event_cutoff must be nonnegative")
    if max(m, n) > max_events:
        return done("LIMIT_REACHED", {"reason": "event_budget"})
    if operation != "condition":
        marks = set(model.levy).union(*(v.kappa for v in visible))
        atoms = math.prod(group.moduli)
        for j in range(group.free_rank):
            atoms *= 1 + 2 * (n + m) * max((abs(a[j]) for a in marks), default=0)
        if atoms > max_atoms:
            return done("LIMIT_REACHED", {"reason": "group_atom_budget"})
    if "target_shift" in request:
        shift = target.codomain.canonical(request["target_shift"])
    else:
        shift = None
    if operation == "average":
        result = average_over_environments(
            model,
            maps,
            target=target,
            tail_budget=tail,
            event_cutoff=n,
            environment_cutoff=m,
        )
    else:
        if operation == "condition":
            label = request.get("readout")
            if label not in maps or "residue" not in request:
                raise ValueError(
                    "condition requires a declared readout and its observed residue"
                )
            event = None
            if "event" in request:
                spec = fields(
                    request["event"],
                    ("nonzero_coordinate", "false_positive", "false_negative"),
                    ("nonzero_coordinate",),
                    "bounded event decision",
                )
                index = native_integer(spec["nonzero_coordinate"], "target coordinate")
                if not 0 <= index < target.codomain.dimension:
                    raise ValueError("event coordinate is outside the target group")
                fp, fn = (
                    budget.scalar(exact_number(spec.get(k, 1)))
                    for k in ("false_positive", "false_negative")
                )
                if min(fp, fn) <= 0:
                    raise ValueError("event losses must be positive")
                event = (index, fp, fn)
            result = _condition_result(
                request,
                model,
                counts,
                maps[label],
                target,
                target.codomain.zero if shift is None else shift,
                n,
                event if shift is not None else None,
                budget,
            )
            if result["status"] == "impossible_record":
                return done("IMPOSSIBLE_RECORD", result)
            if shift is None:
                return done(
                    "INPUTS_REQUIRED",
                    dict(reason="declare_affine_target_shift", relative_target=result),
                )
            if (
                not result.get("target_pmf")
                or result.get("bounded_decision", {}).get("action_status")
                == "unresolved"
            ):
                return done(
                    "UNRESOLVED",
                    dict(
                        result,
                        reason=result.get(
                            "reason", "event_action_depends_on_omitted_mass"
                        ),
                    ),
                )
        else:
            if model.invisible_rate:
                kernel = evaluate_kernel(model, counts, event_cutoff=n)
                law, tail = kernel.weights, kernel.poisson_tail
            else:
                law, tail = _finite_law(request, counts, group), 0
            result = {
                "schemes": {},
                "poisson_tail": tail,
                "comparison_arithmetic": "truncation_with_unenclosed_rounding"
                if model.invisible_rate
                else "rational_finite_law",
            }
            for name, readout in maps.items():
                fibers = {}
                for mark, mass in law.items():
                    fiber = fibers.setdefault(readout(mark), {})
                    z = target(mark)
                    fiber[z] = fiber.get(z, 0) + mass
                success, risk = partition_decision(
                    fibers, math.fsum if model.invisible_rate else sum
                )

                if not model.invisible_rate:
                    exact_scores[name] = success

                success_range, risk_range = recovery_ranges(success, risk, tail)
                result["schemes"][name] = {
                    "map_success_retained_submeasure": min(1.0, float(success)),
                    "map_success_analytic_range": success_range,
                    "map_risk_retained_submeasure": min(1.0, float(risk)),
                    "map_risk_analytic_range": risk_range,
                }
                if risk > 0:
                    result["schemes"][name]["positive_support_collision"] = (
                        recovery_collision(fibers, counts)
                    )
    if schemes := result.get("schemes"):
        for name, row in schemes.items():
            if shift is not None and (witness := row.get("positive_support_collision")):
                # Translation preserves MAP risk but the witness must name
                # possible values of the requested affine target.
                witness["targets"] = [
                    list(target.codomain.add(tuple(label), shift))
                    for label in witness["targets"]
                ]
            identity = recovery_identity(maps[name], target)
            if identity:
                row["full_law_identity"] = identity
                row["truncation_only_success_range"] = row["map_success_analytic_range"]
                row["truncation_only_risk_range"] = row["map_risk_analytic_range"]
                row["map_success_analytic_range"] = [1.0, 1.0]
                row["map_risk_analytic_range"] = [0.0, 0.0]
        result["readout_comparison"] = compare_readouts(
            request, group, target, maps, schemes, counts, n, m, exact_scores
        )
    return done("COMPLETE", result)


def _percentage_range(pair):
    low, high = pair
    short = format(low, ".2%")
    if short == format(high, ".2%"):
        if short not in ("0.00%", "100.00%") or (low == high and low in (0, 1)):
            return short
        if low == high:
            return confidence_percent(low)
        estimate = format(100 * low, ".8g")
        if estimate not in ("0", "100") and estimate == format(100 * high, ".8g"):
            return f"about {estimate}%"
    digits = 17 if low > 0.9999 else 8
    lower = bound_text(Fraction(low) * 100, digits, upper=False)
    upper = bound_text(Fraction(high) * 100, digits)
    return f"[{lower}%, {upper}%]"


def _gain_range(pair, reference):
    low = 100 * (Fraction(pair[0]) - Fraction(reference[1]))
    high = 100 * (Fraction(pair[1]) - Fraction(reference[0]))
    if format(float(low), "+.3g") == format(float(high), "+.3g"):
        return f"{float(low):+.3g} pp"
    return f"[{bound_text(low, 6, upper=False)}, {bound_text(high, 6)}] pp"


def critical_example(name):
    return json.loads(
        resources.files("homological_observability")
        .joinpath("data", "examples", "critical_" + name + ".json")
        .read_text(encoding="utf-8")
    )


def render_recovery(doc):
    r = doc["result"]
    group = doc["request"]["target"]["codomain"]
    lines = ["Task: critical group recovery", f"Status: {doc['status']}"]
    labels = {}
    if r.get("schemes"):
        example = critical_example("winding-parity")
        if all(
            doc["request"].get(k) == example[k]
            for k in ("group", "readouts", "target", "source")
        ):
            labels = {
                "none": "No counter",
                "p": "Torsion parity (Z/2)",
                "b": "Free winding",
                "p_plus_b": "Parity of winding plus torsion",
                "both": "Free winding and torsion parity",
            }
    schemes = r.get("schemes", {})
    zero_map = doc["request"]["readouts"].get("none")
    baseline = (
        schemes.get("none")
        if zero_map and all(not any(row) for row in zero_map["matrix"])
        else None
    )
    if schemes:
        comparison = r.get("readout_comparison", {})
        possible = comparison.get("possible_best", sorted(schemes))
        verdict = comparison.get("verdict", "unresolved_arithmetic")

        def success(name):
            return _percentage_range(schemes[name]["map_success_analytic_range"])

        fixed_counts = doc["request"]["operation"] == "compare_given_counts"
        scope = (
            "at the supplied opportunity counts"
            if fixed_counts
            else "across opportunity counts"
        )
        if len(schemes) == 1:
            name = possible[0]
            lines.append(
                f"Verdict: Mean recovery {scope} with {name}: {success(name)}."
            )
        elif verdict == "exact_tie":
            lines.append(
                "Verdict: "
                + ", ".join(possible)
                + f" tie exactly for highest mean recovery {scope} ({success(possible[0])})."
            )
        elif verdict == "unique_best":
            name = possible[0]
            lines.append(
                f"Verdict: Highest mean recovery {scope}: {labels.get(name, name)} ({success(name)})."
            )
        elif verdict == "unresolved_truncation":
            lines.append(
                "Verdict: The ranking of "
                + ", ".join(possible)
                + " is unresolved at this truncation. Tighten the Poisson truncation to compare these readouts."
            )
        else:
            lines.append(
                "Verdict: The available arithmetic evidence leaves the ranking of "
                + ", ".join(possible)
                + " unresolved."
            )
        if labels and all(name in schemes for name in ("p", "b", "p_plus_b", "none")):
            lines.append(
                f"With one parity bit, torsion alone recovers {success('p')}, and parity of winding plus torsion recovers {success('p_plus_b')}. With no counter: {success('none')}."
            )
        lines.extend(
            [
                "",
                (
                    "Readout | Mean recovery (full law at supplied counts)"
                    if fixed_counts
                    else "Readout | Mean recovery (full law over counts)"
                )
                + (" | Gain vs no counter" if baseline else "")
                + " | Upper bound on recovery error",
            ]
        )
        for name, row in schemes.items():
            pair = row["map_success_analytic_range"]
            gain = ""
            if baseline:
                gain = (
                    " | reference"
                    if name == "none"
                    else " | "
                    + _gain_range(pair, baseline["map_success_analytic_range"])
                )
            lines.append(
                f"  {labels.get(name, name)} | {success(name)}{gain} | {bound_text(row['map_risk_analytic_range'][1], 4)}"
            )
            if row.get("full_law_identity"):
                retained = row["map_success_retained_submeasure"]
                error_bound = row["truncation_only_risk_range"][1]
                mass = (
                    "approximately 100%"
                    if retained == 1 and error_bound > 0
                    else _percentage_range((retained, retained))
                )
                lines.append(
                    f"    This readout determines the target exactly. Retained success mass: {mass}. The truncation calculation alone gives error at most {bound_text(error_bound, 4)}."
                )
    elif decision := r.get("bounded_decision"):
        actions = [
            "report nonzero" if choice else "report zero"
            for choice in decision["feasible_actions"]
        ]
        interval = decision.get("certificate", {}).get("optimal_risk", {}).get("exact")
        if interval:
            lo, hi = map(Fraction, interval)
            risk = f" Full-law expected loss in [{bound_text(lo, 8, upper=False)}, {bound_text(hi, 8)}] loss units."
        else:
            risk = ""
        lines.append(
            f"Verdict: {' or '.join(actions).capitalize()} ({decision['action_status'].replace('_', ' ')}).{risk}"
        )
    elif r.get("map_status") == "exact_tie":
        lines.append(
            "Verdict: Several target labels tie exactly in the full conditional law."
        )
    elif "map_success" in r:
        lines.append(
            "Verdict: "
            + (
                "The leading target is unresolved."
                if r.get("map_status") == "unresolved"
                else f"Leading target {r['map_actions'][0]}. Its conditional recovery probability lies in {r['map_success_analytic_range']}."
            )
        )
    else:
        lines.append(
            "Verdict: "
            + str(
                r.get("reason", "The requested recovery calculation is incomplete")
            ).replace("_", " ")
            + "."
        )
    lines.extend(
        [
            "",
            f"Target group: free rank {group['free_rank']}"
            + (
                ", finite moduli " + ", ".join(map(str, group["finite_moduli"]))
                if group["finite_moduli"]
                else ""
            )
            + ".",
        ]
    )
    lines.append("Model: declared marked-Poisson critical limit.")
    supplied = doc["request"].get("counts")
    if isinstance(supplied, dict):
        counts = ", ".join(f"{key} = {value}" for key, value in supplied.items())
        lines.append(f"Supplied opportunity counts: {counts or '{}'}.")
    if doc["request"]["operation"] == "condition":
        if "readout" in doc["request"]:
            lines.append(f"Supplied readout: {doc['request']['readout']}.")
        if "residue" in doc["request"]:
            lines.append(f"Observed residue: {doc['request']['residue']}.")
        event = doc["request"].get("event")
        if isinstance(event, dict) and "nonzero_coordinate" in event:
            lines.append(
                f"Event: target coordinate {event['nonzero_coordinate']} is nonzero "
                f"(zero-based index). Loss for a false positive: {event.get('false_positive', 1)}. "
                f"Loss for a false negative: {event.get('false_negative', 1)}."
            )
    if r.get("reason") == "complete_visible_opportunity_counts_required":
        names = r["required"]
        lines.append(
            "Supply opportunity counts for "
            + (", ".join(names) or "the empty opportunity set {}")
            + "."
        )
        if isinstance(supplied, dict) and supplied.keys() - set(names):
            lines.append(
                "Remove undeclared opportunity counts: "
                + ", ".join(sorted(supplied.keys() - set(names)))
                + "."
            )
    elif doc["request"]["operation"] == "average":
        if schemes:
            lines.append(
                "Averaged over opportunity counts and readout outcomes. Error bounds include the omitted Poisson tail. Floating-point rounding is unenclosed."
            )
        else:
            lines.append(
                "No readout comparison was computed over opportunity counts and readout outcomes."
            )
    elif doc["request"]["operation"] == "compare_given_counts":
        if schemes:
            lines.append(
                "Each scheme averages over possible readout outcomes at these counts."
            )
        else:
            lines.append("No readout comparison was computed at these counts.")
        if r.get("comparison_arithmetic"):
            lines.append(
                "Comparison arithmetic: "
                + str(r["comparison_arithmetic"]).replace("_", " ")
                + "."
            )
    if "target" in doc["request"]:
        lines.append(
            f"Target map {doc['request']['target']['matrix']}, affine shift {doc['request'].get('target_shift', 'unspecified')}."
        )
    if "target_shift" not in doc["request"]:
        lines.append("Labels are relative to the reference history.")
    if "map_success" in r:
        retained = f"{r['map_success']:.6%}"
        if retained == "100.000000%" and len(r["target_pmf"]) > 1:
            # Risk is summed from the competing masses before conversion to float.
            retained = (
                f"1 minus {r['map_risk']:.6g}"
                if r["map_risk"] > 0
                else "below 100% (positive competing mass is below floating-point range)"
            )
        lines.append(
            f"Full-law MAP candidates among retained labels {r['map_actions']}. Full conditional law: success range {r['map_success_analytic_range']}. Success after normalizing the retained mass: {retained}."
        )
    if r.get("map_status") == "unresolved":
        lines.append(
            "The retained probabilities and omitted mass leave the leading label unresolved."
        )
    cert = r.get("conditional_mass_certificate", {})
    success = cert.get("map_success", {}).get("exact")
    if success and success[0] == success[1] and len(success[0]) <= 30:
        lines.append(f"Exact full-law MAP success probability: {success[0]}.")
    if cert.get("proof"):
        lines.append("MAP proof: " + cert["proof"] + ".")
    if cert.get("unseen_target_candidate"):
        lines.append(
            "An unseen label may still win. The listed candidates are incomplete."
        )
    if cert:
        lines.append(
            "Conditioned model risk uses the declared catalogue. Absolute evidence and entropy carry separate numerical qualifications."
        )
    if "bounded_decision" in r:
        d = r["bounded_decision"]
        feasible = [
            "report nonzero" if a else "report zero" for a in d["feasible_actions"]
        ]
        lines.append(
            "Event decision: "
            + " or ".join(feasible)
            + f" ({d['action_status'].replace('_', ' ')}). Conditional nonzero probability range: {d['event_probability_analytic_range']}."
        )
        bounds = d.get("certificate", {}).get("optimal_risk", {}).get("exact")
        if bounds:
            lo, hi = map(Fraction, bounds)
            lines.append(
                f"Conditional expected loss including all omitted mass: "
                f"[{bound_text(lo, 8, upper=False)}, {bound_text(hi, 8)}]. "
                "Exact rational endpoints are in result.json."
            )
        elif d.get("risk_analytic_range") is not None:
            lines.append(f"Reported loss range: {d['risk_analytic_range']}.")
        if d["risk"] is not None:
            lines.append(
                f"Retained-mass point estimate (rounded for display): {d['risk']:.8g}."
            )
        lines.append(d.get("qualification", ""))
    if "reason" in r:
        lines.append(r["reason"])
    lines.append("Source note: " + doc["request"]["source"])
    return "\n".join(lines) + "\n"


def critical_request_from_catalogue(catalogue):
    """Translate a completed critical experiment into a recovery request in its own coordinates."""
    from collections import defaultdict

    from .critical_experiment import (
        CriticalExperimentResult,
        critical_experiment_to_dict,
    )

    if isinstance(catalogue, CriticalExperimentResult):
        catalogue = critical_experiment_to_dict(catalogue)
    if (
        catalogue.get("schema_name") != "homological-observability.critical-experiment"
        or catalogue.get("status") != "COMPLETE"
    ):
        raise ValueError("a complete critical experiment is required")
    graded = catalogue["groups"]["graded"]
    group = AbelianGroup(graded["free_rank"], tuple(graded["torsion_factors"]))

    def element(label):
        return group.canonical(label["free"] + label["torsion"])

    exp = catalogue["limit_experiment"]
    levy = [
        {"mark": list(element(a["label"])), "intensity": a["intensity"]}
        for a in exp["common_endpoint_component"]["levy_measure"]
    ]
    groups = {}
    endpoint_map = []
    for comp in exp["critical_endpoint_components"]:
        atoms = defaultdict(Fraction)
        for a in comp["conditional_mark_law"]:
            atoms[element(a["label"])] += Fraction(a["probability"])
        signature = tuple(sorted(atoms.items()))
        name = None
        if signature != ((group.zero, Fraction(1)),):
            if signature not in groups:
                groups[signature] = [f"opportunity-{len(groups) + 1}", Fraction()]
            groups[signature][1] += Fraction(comp["poisson_intensity"])
            name = groups[signature][0]
        endpoint_map.append(
            {
                "start": comp["start"],
                "end": comp["end"],
                "group": name,
                "intensity": comp["poisson_intensity"],
            }
        )
    opp = [
        {
            "name": name,
            "rate": str(rate),
            "law": [{"mark": list(mark), "probability": str(p)} for mark, p in law],
        }
        for law, (name, rate) in groups.items()
    ]

    def mapping(m):
        return {"codomain": m.codomain.as_dict(), "matrix": [list(r) for r in m.matrix]}

    visible = catalogue["groups"]["visible"]
    output = AbelianGroup(visible["free_rank"], tuple(visible["torsion_factors"]))
    induced = catalogue["groups"]["induced_readout"]
    images = (
        induced["source_free_generator_images"]
        + induced["source_torsion_generator_images"]
    )
    columns = [output.canonical(v["free"] + v["torsion"]) for v in images]
    matrix = tuple(tuple(col[j] for col in columns) for j in range(output.dimension))
    original = GroupMap(group, output, matrix)
    readouts = {"none": mapping(GroupMap.trivial(group))}
    if any(any(col) for col in columns):
        readouts["configured_counters"] = mapping(original)

    return {
        "schema_version": 1,
        "source": "Critical catalogue for normalized model "
        + catalogue["normalized_model_sha256"]
        + ". Coordinates are ordered as free, then finite factors."
        + (
            " The configured counters carry no further graded information."
            if len(readouts) == 1
            else " The configured counters use the induced graded readout."
        ),
        "group": group.as_dict(),
        "levy": levy,
        "opportunities": opp,
        "endpoint_types": endpoint_map,
        "target": mapping(GroupMap.identity(group)),
        "readouts": readouts,
        "operation": "average",
    }
