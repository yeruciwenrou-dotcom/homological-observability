"""Infer a true channel count from noisy frames and compare independent experiments."""

from __future__ import annotations

import math

import numpy as np
from scipy.special import logsumexp

from ._integer_io import native_integer
from ._log_propagation import PROPAGATORS, log_mass
from ._marked_experiment import (
    _finish,
    _Schedule,
    _times,
    evidence_identity,
    historical_weights,
    verified_identity,
)
from ._marked_process import PropagationLimit, distribution
from ._record_inputs import fields, number, result_document, text
from ._scientific_result import (
    decide_law as _decision,  # noqa: F401 (historical internal API)
)
from ._scientific_result import decision_from_logs
from .channels import native_request
from .model import _array


def _request(request, task):
    common = {
        "schema_version",
        "model",
        "initial",
        "target",
        "candidates",
        "emissions",
        "time_unit",
        "query",
        "source",
        "weights",
        "limits",
    }
    mandatory = (common - {"weights", "limits"}) | {task}
    common.add("acquisition")
    if "acquisition" in request:
        identity = fields(
            request["acquisition"],
            (
                "id",
                "parent_request_sha256",
                "independent_given_model_of",
                "excluded_by_previous_observation",
            ),
            ("id",),
            "acquisition",
        )
        text(identity["id"], "acquisition ID")
        if "independent_given_model_of" in identity:
            other = text(
                identity["independent_given_model_of"], "earlier acquisition ID"
            )
            if other == identity["id"]:
                raise ValueError(
                    "a new independent experiment requires a distinct acquisition ID"
                )
        excluded = identity.get("excluded_by_previous_observation", [])
        if not isinstance(excluded, list) or any(
            not isinstance(v, str) or not v for v in excluded
        ):
            raise ValueError("excluded mechanisms must be named")
        if excluded and (
            "independent_given_model_of" not in identity
            or set(excluded) & {c["name"] for c in request["candidates"]}
        ):
            raise ValueError(
                "excluded mechanisms must be absent from the new experiment"
            )
        if "parent_request_sha256" in identity:
            import re

            if not re.fullmatch(
                "[0-9a-f]{64}",
                text(identity["parent_request_sha256"], "parent request digest"),
            ):
                raise ValueError("invalid parent request SHA-256")
    if (
        task == "record"
        and isinstance(request.get("record"), dict)
        and "likelihoods" in request["record"]
    ):
        mandatory.discard("emissions")
    fields(
        request,
        common | {task} | ({"sampling"} if task == "protocols" else {"propagation"}),
        mandatory,
        "marked request",
    )
    if native_integer(request["schema_version"], "schema_version") != 2:
        raise ValueError("marked requests use schema_version 2")
    text(request["time_unit"], "time unit")
    text(request["source"], "source and acquisition description")
    from .experiment import calibration

    calibration(
        **{
            k: request[k]
            for k in (
                "model",
                "initial",
                "candidates",
                "time_unit",
                "source",
                "emissions",
            )
            if k in request
        }
    )
    candidates = _array(request["candidates"], label="candidates")
    for c in candidates:
        fields(c, ("name", "rates", "segments"), ("name", "rates"), "candidate")
    fields(
        request["target"],
        ("name", "increments", "endpoint_potential", "unit"),
        ("name", "increments"),
        "channel target",
    )
    names = [text(c["name"], "candidate name") for c in candidates]
    if not names or len(set(names)) != len(names):
        raise ValueError("supply at least one candidate and use distinct names")
    query = fields(
        request["query"],
        ("kind", "false_positive", "false_negative"),
        ("kind",),
        "query",
    )
    if query["kind"] not in ("integer", "nonzero"):
        raise ValueError("choose an integer or nonzero-event query")
    if query["kind"] == "integer" and len(query) != 1:
        raise ValueError("integer queries use exact-hit loss")
    for key in ("false_positive", "false_negative"):
        if number(query.get(key, 1), key) <= 0:
            raise ValueError("error costs must be positive")
    weights = request.get("weights")
    if weights is None:
        return names, None
    fields(
        weights,
        (
            "basis",
            "source",
            "values",
            "evidence_sha256",
            "prior_values",
            "prior_log_values",
            "log_values",
            "source_record",
            "inheritance",
            "qualification",
            "definition",
            "prior_definition",
        ),
        ("basis", "source", "values"),
        "model weights",
    )
    text(weights["source"], "weight source")
    if weights["basis"] not in ("prior", "conditioned_on_current_record"):
        raise ValueError(
            "weight basis must identify whether the current record was used"
        )
    if task == "protocols" and weights["basis"] == "conditioned_on_current_record":
        # Bare point weights are supported by older planning requests. A source
        # observation or qualification must be verified before it becomes a prior.
        if set(weights) - {"basis", "source", "values", "log_values"} or (
            "independent_given_model_of" in request.get("acquisition", {})
        ):
            raise ValueError(
                "Transfer current weights from their source record with "
                "RecordStudy.from_request(source).next_experiment(...) before "
                "comparing protocols for a new acquisition."
            )
    if not isinstance(weights["values"], dict) or set(weights["values"]) != set(names):
        raise ValueError("explicit weights must cover every candidate")
    if "prior_values" in weights:
        if not isinstance(weights["prior_values"], dict) or set(
            weights["prior_values"]
        ) != set(names):
            raise ValueError("source prior must cover every candidate")
        distribution(weights["prior_values"], names, "source prior")
    if "prior_log_values" in weights and "prior_values" not in weights:
        raise ValueError("source log weights require source prior probabilities")
    if (
        "qualification" in weights
        and weights["basis"] != "conditioned_on_current_record"
    ):
        raise ValueError("current qualifications require current model weights")
    for field, projected in (
        ("definition", "values"),
        ("prior_definition", "prior_values"),
    ):
        if field in weights:
            from ._weight_definition import Distribution

            authority = Distribution.from_document(weights[field])
            if (weights["basis"] == "prior" or field == "prior_definition") and (
                authority.origin["operation"]
                == "condition_on_exact_relative_likelihood"
                and "inheritance" not in weights
            ):
                raise ValueError(
                    "a derived prior definition requires its source observation and proof"
                )
            if set(authority.names) != set(names) or authority.project_binary64()[
                "values"
            ] != weights.get(projected):
                raise ValueError(
                    "weight projection differs from its authoritative definition"
                )
            if projected.replace("values", "log_values") in weights:
                raise ValueError(
                    "authoritative weights already specify the log interpretation"
                )
            if (
                weights["basis"] == "conditioned_on_current_record"
                and field == "definition"
                and (
                    weights.get("qualification", {}).get("witness_method")
                    != "finite_authoritative_bayes_v1"
                    and weights.get("qualification", {}).get("kind") != "declared_input"
                )
            ):
                raise ValueError(
                    "a current definition requires a verified source or an explicit declaration"
                )
    if "inheritance" in weights:
        from .weight_knowledge import check_inheritance

        check_inheritance(request)
    return names, distribution(weights["values"], names, "model weights")


def _weight_logs(spec, names, weights, key="log_values"):
    if key not in spec:
        return log_mass(weights)
    raw = spec[key]
    if not isinstance(raw, dict) or set(raw) != set(names):
        raise ValueError("log weights must cover all candidates")
    logs = np.array(
        [
            -math.inf if raw[n] is None else number(raw[n], "log model weight")
            for n in names
        ]
    )
    if np.any((weights == 0) & np.isfinite(logs)):
        raise ValueError(
            "a finite log weight requires a representable positive declared weight"
        )
    projected = np.exp(logs)
    provenance = spec
    if key == "prior_log_values" or spec.get("basis") == "prior":
        provenance = (
            spec.get("inheritance", {}).get("source_request", {}).get("weights", {})
        )
    qualification = provenance.get("qualification", {})
    if qualification.get("operation") == "adopt":
        qualification = (
            qualification.get("parent_request", {})
            .get("weights", {})
            .get("qualification", {})
        )
    if (
        qualification.get("numerical_qualification", {}).get("posterior_point_method")
        == "normalized_finite_interval_midpoints"
    ):
        # A proved positive finite midpoint may round below binary64. Its
        # source-bound projection preserves support at the minimum positive
        # float, while the retained log carries the numerical point.
        projected = np.where(
            np.isfinite(logs), np.maximum(math.ulp(0.0), projected), 0.0
        )
    if abs(float(logsumexp(logs))) > 1e-12 or not np.allclose(
        projected, weights, rtol=1e-11, atol=0
    ):
        raise ValueError("log weights must match the declared probabilities")
    return logs


def _consistent_weights(weights, weight_logs, expected, tolerance, compare_rare_logs):
    normalizer = logsumexp(expected)
    if not math.isfinite(normalizer):
        return False
    normalized = np.asarray(expected) - normalizer
    if not np.allclose(weights, np.exp(normalized), rtol=1e-10, atol=tolerance):
        return False
    if compare_rare_logs:
        rare = (weights > 0) & (weights < np.finfo(float).tiny)
        return np.allclose(weight_logs[rare], normalized[rare], rtol=0, atol=1e-8)
    return True


def _known_risk(log_weights, risk_logs):
    """Weight conditional losses before rounding the final positive sum."""
    total = float(logsumexp([w + r for w, r in zip(log_weights, risk_logs)]))
    estimate = math.exp(total)
    result = {"risk_with_model_known": estimate}
    if math.isfinite(total) and estimate < np.finfo(float).tiny:
        result["log_risk_with_model_known"] = total
    return result


def _risk_log(value):
    return math.log(value) if value else -math.inf


def _posterior_law(logs):
    """Project normalized conditional log masses without losing finite support."""
    finite = {z: float(p) for z, p in logs.items() if math.isfinite(p)}
    if len(finite) == 1:
        z = next(iter(finite))
        finite[z] = 0.0
    elif finite and max(finite.values()) > 0:
        # A positive log mass is a rounding artifact of normalization. Work
        # on the full log support, including probabilities below display range.
        offset = float(logsumexp(list(finite.values())))
        finite = {z: p - offset for z, p in finite.items()}
    return finite, {z: math.exp(p) for z, p in finite.items()}


def _pmf(law, logs):
    rows = []
    for z, p in sorted(law.items()):
        if p:
            rows.append({"value": z, "probability": float(p)})
        elif math.isfinite(logs[z]):
            rows.append(
                {"value": z, "probability": 0.0, "log_probability": float(logs[z])}
            )
    return rows


def infer_marked_record(request):
    from ._finite_weights import Stop, apply_exact
    from ._marked_experiment import historical_precision
    from ._weight_definition import PrecisionLimit
    from ._weight_reread import apply_ledger, verified_formation
    from .weight_knowledge import knowledge_identity

    doc = _infer_marked_record(request)
    if historical_precision.get() or doc["status"] == "INPUTS_REQUIRED":
        return doc
    spec = request.get("weights", {})
    qual = spec.get("qualification", {})
    result = doc["result"]
    reason = None
    same = qual.get("original_artifact_request")
    try:
        if spec.get("basis") == "prior" and "definition" in spec:
            try:
                reason = apply_exact(request, result, spec["definition"])
            except Stop as exc:
                # The ordinary joint solver already uses this exact relative prior
                # when its representation-to-backend conversion has zero TV.
                from ._weight_definition import Distribution

                projection = Distribution.from_document(
                    spec["definition"]
                ).project_binary64()
                if (
                    exc.status != "LIMIT_REACHED"
                    or projection["weight_tv_conversion_bound"] != "0"
                ):
                    raise
                result["weight_projection"] = projection
                return doc
        elif same and knowledge_identity(same) == knowledge_identity(request):
            if qual["kind"] == "derived_numeric":
                delta, center, migrated = verified_formation(request)
                if migrated is not None:
                    # Keep the original archived input in the result document.
                    # The scientific calculation and its next export use the
                    # independently reproduced, corrected numerical point.
                    doc = _infer_marked_record(dict(request, weights=migrated))
                    result = doc["result"]
                    doc["request"] = native_request(request)
                reason = apply_ledger(request, result, delta, point_weights=center)
            elif "definition" in spec:
                from fractions import Fraction

                from ._weight_definition import Distribution

                projection = Distribution.from_document(
                    spec["definition"]
                ).project_binary64()
                if (
                    qual.get("witness_method") == "finite_authoritative_bayes_v1"
                    and request["query"]["kind"] == "nonzero"
                ):
                    try:
                        reason = apply_exact(request, result, spec["prior_definition"])
                    except Stop as exc:
                        if exc.status != "LIMIT_REACHED":
                            raise
                        reason = apply_ledger(
                            request,
                            result,
                            0,
                            representation_tv=Fraction(
                                projection["weight_tv_conversion_bound"]
                            ),
                        )
                else:
                    reason = apply_ledger(
                        request,
                        result,
                        0,
                        representation_tv=Fraction(
                            projection["weight_tv_conversion_bound"]
                        ),
                    )
        elif (
            "definition" in spec
            and spec.get("basis") == "conditioned_on_current_record"
        ):
            if "prior_definition" not in spec:
                raise Stop(
                    "changed_observation_requires_original_authoritative_prior",
                    "LIMIT_REACHED",
                )
            reason = apply_exact(request, result, spec["prior_definition"])
        else:
            return doc
    except (Stop, PrecisionLimit) as exc:
        result["mixture"] = None
        result["reason"] = getattr(exc, "reason", str(exc))
        return result_document(
            "marked-posterior",
            doc["request"],
            getattr(exc, "status", "LIMIT_REACHED"),
            result,
        )
    if reason:
        result["reason"] = reason
        status = "LIMIT_REACHED"
    elif (
        "finite_conditioning" in result
        and result.get("decision_scope", {}).get("unresolved_models") == []
    ):
        result.pop("reason", None)
        result.pop("decision_scope", None)
        status = "COMPLETE"
    else:
        status = doc["status"]
    return result_document("marked-posterior", doc["request"], status, result)


def _infer_marked_record(request):
    names, weights = _request(request, "record")
    method = request.get("propagation", "auto")
    if not isinstance(method, str) or method not in PROPAGATORS:
        raise ValueError(
            f"choose a marked record propagation method from {tuple(PROPAGATORS)}"
        )
    advance = PROPAGATORS[method]
    record = fields(
        request["record"],
        ("times", "symbols", "likelihoods", "counter", "exact_readout"),
        ("times",),
        "instrument record",
    )
    times = _times(record["times"])
    if ("symbols" in record) == ("likelihoods" in record):
        raise ValueError(
            "provide instrument symbols or a state likelihood vector per frame"
        )
    frames = _array(
        record.get("symbols", record.get("likelihoods")), label="recorded frames"
    )
    if len(times) != len(frames):
        raise ValueError("supply one observation for each acquisition time")
    result = {"target": request["target"]["name"], "models": [], "mixture": None}
    weight_spec = request.get("weights", {})
    prior_values = weight_spec.get("prior_values")
    prior_log_values = weight_spec.get("prior_log_values")
    origin_logs = (
        _weight_logs(
            weight_spec,
            names,
            distribution(prior_values, names, "source prior"),
            "prior_log_values",
        )
        if prior_values is not None
        else None
    )
    fingerprint = evidence_identity(request, record)
    if "qualification" in weight_spec:
        from .weight_knowledge import qualify_current_weights

        source = request
        if "source_record" in weight_spec and weight_spec["source_record"] != record:
            # Validate the old binding before deciding whether a revision uses
            # a joint likelihood ratio or restarts from its original prior.
            source = dict(request, record=weight_spec["source_record"])
        elif (
            isinstance(weight_spec["qualification"], dict)
            and weight_spec["qualification"].get("kind") == "derived_numeric"
            and prior_values is not None
        ):
            original = weight_spec["qualification"].get("original_artifact_request", {})
            if (
                isinstance(original, dict)
                and original.get("weights", {}).get("prior_values") == prior_values
                and original.get("weights", {}).get("prior_log_values")
                == prior_log_values
                and "record" in original
            ):
                source = dict(request, record=original["record"])
        resolved = qualify_current_weights(source, transfer=False)
        if resolved["status"] not in ("VALID", "QUALIFIED"):
            return result_document(
                "marked-posterior",
                native_request(request),
                resolved["status"],
                dict(result, reason=resolved["reason"]),
            )
        weight_spec = dict(
            weight_spec, evidence_sha256=evidence_identity(source, source["record"])
        )
    if signature := weight_spec.get("evidence_sha256"):
        for bound in (record, weight_spec.get("source_record")):
            if bound is not None and (
                updated := verified_identity(request, bound, signature)
            ):
                weight_spec = dict(weight_spec, evidence_sha256=updated)
                if updated != signature:
                    result["evidence_migration"] = {
                        "original_sha256": signature,
                        "canonical_sha256": updated,
                        "clock_interpretation": "exact-native-v1",
                    }
                break
    source_logs = None
    source_error = 0.0
    weight_logs = (
        _weight_logs(weight_spec, names, weights) if weights is not None else None
    )
    use_prior = weight_spec.get("basis") == "prior"
    if use_prior:
        prior_values = weight_spec["values"]
        origin_logs = weight_logs
        prior_log_values = weight_spec.get("log_values")
        if prior_log_values is None and any(
            0 < w < np.finfo(float).tiny for w in weights
        ):
            prior_log_values = dict(
                zip(
                    names, (float(v) if math.isfinite(v) else None for v in origin_logs)
                )
            )
    elif weight_spec.get("evidence_sha256", fingerprint) != fingerprint or (
        weight_spec.get("basis") == "conditioned_on_current_record"
        and "parent_request_sha256" in request.get("acquisition", {})
        and "evidence_sha256" not in weight_spec
    ):
        if (
            prior_values is not None
            and prior_log_values is None
            and any(0 < w < np.finfo(float).tiny for w in prior_values.values())
        ):
            return result_document(
                "marked-posterior",
                native_request(request),
                "INPUTS_REQUIRED",
                dict(
                    result, reason="changed_evidence_requires_original_log_model_prior"
                ),
            )
        source = weight_spec.get("source_record")
        if source is not None and "evidence_sha256" in weight_spec:
            from ._marked_experiment import extends_record

            if evidence_identity(request, source) == weight_spec[
                "evidence_sha256"
            ] and extends_record(source, record):
                # Zero target makes this purely a record-likelihood calculation.
                old = dict(
                    request,
                    record=source,
                    target={"name": "evidence", "increments": {}},
                    query={"kind": "integer"},
                )
                old.pop("weights")
                baseline = infer_marked_record(old)
                if baseline["status"] == "COMPLETE":
                    source_logs = [
                        row["log_evidence"] for row in baseline["result"]["models"]
                    ]
                    if any(w and v is None for w, v in zip(weights, source_logs)):
                        return result_document(
                            "marked-posterior",
                            native_request(request),
                            "INPUTS_REQUIRED",
                            dict(
                                result,
                                reason="source_weights_conflict_with_impossible_observation",
                            ),
                        )
                    source_error = max(
                        (
                            m.get("conditional_truncation_bound", 0)
                            for m in baseline["result"]["models"]
                        ),
                        default=0,
                    )
                    if prior_values is not None:
                        expected = [
                            w + v if v is not None else -math.inf
                            for w, v in zip(origin_logs, source_logs)
                        ]
                        if not _consistent_weights(
                            weights,
                            weight_logs,
                            expected,
                            source_error,
                            prior_log_values is not None
                            and "log_values" in weight_spec,
                        ):
                            return result_document(
                                "marked-posterior",
                                native_request(request),
                                "INPUTS_REQUIRED",
                                dict(
                                    result,
                                    reason="clarify_external_weight_precision_or_source_prior",
                                ),
                            )
                        source_logs = None
                        source_error = 0.0
        if prior_values is None and source_logs is None:
            return result_document(
                "marked-posterior",
                native_request(request),
                "INPUTS_REQUIRED",
                dict(result, reason="changed_evidence_requires_original_model_prior"),
            )
        if prior_values is not None:
            weights = distribution(prior_values, names, "source prior")
            weight_logs = origin_logs
        use_prior = True
    laws = []
    log_errors = []
    evidence = []
    try:
        active = request
        if "emissions" not in active and "likelihoods" in record:
            active = dict(
                request,
                emissions={
                    state: {"unsampled": 1} for state in request["model"]["states"]
                },
            )
        terminal = None
        log_scale = 0.0
        ids = None
        extra_tail = -math.inf
        overflow_states = set()
        excluded_counts = set()
        if "exact_readout" in record:
            if "counter" in record:
                raise ValueError(
                    "at most one observed integer coordinate accompanies the target"
                )
            from ._instrument_record import add_exact_count, excluded_count_candidates

            readout = fields(
                record["exact_readout"],
                ("quantity", "value"),
                ("quantity", "value"),
                "exact observed count",
            )
            value = native_integer(readout["value"], "observed integer")
            excluded_counts = excluded_count_candidates(
                active, readout["quantity"], value, times[-1]
            )
            if len(excluded_counts) == len(names):
                terminal = np.zeros(len(active["model"]["states"]))
            else:
                active, labels, ids, extra_tail = add_exact_count(
                    active, readout["quantity"], times[-1]
                )
                terminal = np.array([z == value for z in labels])
                overflow_states = {u for u, z in enumerate(labels) if z is None}
        if "counter" in record:
            from ._instrument_record import add_counter

            active, terminal, log_scale, ids = add_counter(active)
        for candidate in active["candidates"]:
            schedule = _Schedule(active, candidate, times[-1])
            process = schedule.base
            array = log_mass(process.initial.ravel())
            possible = set(np.flatnonzero(process.initial.sum(axis=0)))
            readout_tail = -math.inf
            log_z = frame_scale = 0.0
            previous = 0
            for i, (now, frame) in enumerate(zip(times, frames)):
                array = schedule.propagate(array, previous, now, advance=advance)
                if "symbols" in record:
                    mask = process.readout(frame)[: len(process.states)]
                else:
                    states = request["model"]["states"]
                    if not isinstance(frame, dict) or set(frame) != set(states):
                        raise ValueError(
                            "each frame likelihood must cover every declared state"
                        )
                    v = {s: number(frame[s], "frame likelihood") for s in states}
                    if any(p < 0 or p > 1 for p in v.values()):
                        raise ValueError(
                            "frame likelihoods must lie between zero and one"
                        )
                    values = (
                        [v[s] for s, _ in ids]
                        if ids is not None
                        else [v[s] for s in states]
                    )
                    mask = np.asarray(values)
                maximum = float(max(mask))
                if maximum:
                    mask = mask / maximum
                    frame_scale += math.log(maximum)
                array += np.tile(log_mass(mask), process.shape[0])
                possible = {
                    u
                    for u in schedule.reachable(possible, previous, now)
                    if mask[u] > 0
                }
                if terminal is not None and i == len(times) - 1:
                    terminal_log = (
                        terminal if "counter" in record else log_mass(terminal)
                    )
                    array += np.tile(terminal_log, process.shape[0])
                    log_z += log_scale
                    if "counter" in record:
                        detected = request["record"]["counter"]["value"]
                        possible = {
                            u
                            for u in possible
                            if (
                                u % (detected + 2) <= detected
                                if request["record"]["counter"]["dark_mean"] > 0
                                else u % (detected + 2) == detected
                            )
                        }
                    else:
                        if process.name in excluded_counts:
                            possible.clear()
                        # A path which ever left the retained count range keeps
                        # its overflow flag through every subsequent frame.
                        overflow_possible = not possible.isdisjoint(overflow_states)
                        if overflow_possible:
                            readout_tail = extra_tail
                        possible = {u for u in possible if terminal[u] > 0}
                        if not possible and overflow_possible:
                            raise PropagationLimit(
                                "zero_retained_signed_readout_evidence"
                            )
                if not possible:
                    break
                mass = float(np.logaddexp.reduce(array))
                if not math.isfinite(mass):
                    raise PropagationLimit(f"zero_retained_evidence: {process.name}")
                log_z += mass
                array -= mass
                previous = now
            if not possible:
                result["models"].append(
                    {
                        "name": process.name,
                        "outcome": "impossible_record",
                        "decision": None,
                        "pmf": None,
                        "log_evidence": None,
                    }
                )
                log_errors.append(-math.inf)
                laws.append({})
                evidence.append(-math.inf)
                continue
            # Collapse each integer fiber before returning to probability scale.
            log_law = {}
            for state, offset in enumerate(process.offsets):
                for j, score in enumerate(array[state :: len(process.states)]):
                    if np.isfinite(score):
                        label = process.low + j + offset
                        log_law[label] = np.logaddexp(
                            log_law.get(label, -math.inf), score
                        )
            log_law, law = _posterior_law(log_law)
            log_error = min(
                0.0,
                float(np.logaddexp(schedule.log_bound(log_z), readout_tail - log_z)),
            )
            log_errors.append(log_error)
            error = _probability_upper(log_error)
            if error > process.tolerance:
                raise PropagationLimit(f"conditional_truncation_budget: {process.name}")
            result["models"].append(
                {
                    "name": process.name,
                    "log_evidence": log_z + frame_scale,
                    "pmf": _pmf(law, log_law),
                    "decision": decision_from_logs(
                        log_law, request["query"], error, log_error
                    ),
                    "conditional_truncation_bound": error,
                    "propagation_methods": sorted(
                        set().union(*(p.methods for _, p in schedule.entries))
                    ),
                    "floating_point": "unenclosed",
                }
            )
            laws.append(log_law)
            evidence.append(log_z + frame_scale)
        if not any(laws):
            result["outcome"] = "impossible_record"
            return _finish(request, "marked-posterior", result)
        if weights is not None:
            if not any(w and law for w, law in zip(weights, laws)):
                result["outcome"] = "impossible_record_under_supplied_weights"
                return _finish(request, "marked-posterior", result)
            if (
                not use_prior
                and prior_values is not None
                and "qualification" not in weight_spec
            ):
                prior_logs = origin_logs + evidence
                if not _consistent_weights(
                    weights,
                    weight_logs,
                    prior_logs,
                    _probability_upper(max(log_errors)),
                    prior_log_values is not None and "log_values" in weight_spec,
                ):
                    return result_document(
                        "marked-posterior",
                        native_request(request),
                        "INPUTS_REQUIRED",
                        dict(
                            result,
                            reason="clarify_external_weight_precision_or_source_prior",
                        ),
                    )
            if not use_prior and any(w and not law for w, law in zip(weights, laws)):
                raise ValueError(
                    "conditioned weights assign mass to a model where the record is impossible"
                )
            if use_prior:
                logs = weight_logs + evidence
                if source_logs is not None:
                    logs -= np.asarray(
                        [v if v is not None else 0.0 for v in source_logs]
                    )
                weight_logs = logs - logsumexp(logs)
                weights = np.exp(weight_logs)
                if np.any(np.isfinite(logs) & (weights == 0)):
                    raise PropagationLimit(
                        "positive_model_weight_outside_numeric_range"
                    )
            mixed_logs = {
                z: float(
                    logsumexp(
                        [
                            w + row[z]
                            for w, row in zip(weight_logs, laws)
                            if math.isfinite(w) and z in row
                        ]
                    )
                )
                for z in set().union(*laws)
            }
            mixed_logs, law = _posterior_law(mixed_logs)
            conditioned = dict(
                basis="conditioned_on_current_record",
                source=weight_spec["source"],
                values=dict(zip(names, map(float, weights))),
                evidence_sha256=fingerprint,
            )
            if any(0 < w < np.finfo(float).tiny for w in weights):
                conditioned["log_values"] = {
                    n: float(v) if math.isfinite(v) else None
                    for n, v in zip(names, weight_logs)
                }
            if prior_values is not None:
                conditioned["prior_values"] = dict(prior_values)
                if prior_log_values is not None:
                    conditioned["prior_log_values"] = dict(prior_log_values)
            # With prior updating, retained joint masses form a submeasure of the
            # exact joint law. Its conditional missing fraction is at most the
            # largest model-conditional omitted/retained bound.
            mixture_log_error = (
                max(log_errors)
                if use_prior
                else float(
                    logsumexp(
                        [
                            w + e
                            for w, e in zip(weight_logs, log_errors)
                            if math.isfinite(w)
                        ]
                    )
                )
            )
            if source_error:
                # Dividing by retained source likelihoods distorts relative weights by
                # at most their maximum omitted/retained ratio.
                mixture_log_error = min(
                    0.0, float(np.logaddexp(mixture_log_error, math.log(source_error)))
                )
            mixture_error = _probability_upper(mixture_log_error)
            if mixture_error > process.tolerance:
                raise PropagationLimit("model_update_truncation_budget")
            if not use_prior and "qualification" in weight_spec:
                from copy import deepcopy

                conditioned = deepcopy(request["weights"])
            elif use_prior and not historical_weights.get():
                from .weight_knowledge import numeric_qualification

                if not use_prior and "log_values" in weight_spec:
                    conditioned["log_values"] = dict(weight_spec["log_values"])
                if "definition" in weight_spec:
                    conditioned["prior_definition"] = weight_spec["definition"]
                    # The definition retains the original input/log semantics.
                    # Automatically generated projection logs are not a second
                    # authoritative interpretation, including for a numeric
                    # destination posterior with no exact current definition.
                    conditioned.pop("prior_log_values", None)
                if "inheritance" in weight_spec:
                    conditioned["inheritance"] = weight_spec["inheritance"]
                conditioned["qualification"] = numeric_qualification(
                    dict(request, weights=conditioned), mixture_error
                )
                from ._marked_experiment import historical_precision

                if not historical_precision.get():
                    conditioned["qualification"]["formation_request"] = native_request(
                        request
                    )
            result["mixture"] = {
                "conditional_truncation_bound": mixture_error,
                "conditioned_weights": conditioned,
                "weights": dict(zip(names, map(float, weights))),
                "pmf": _pmf(law, mixed_logs),
                "decision": decision_from_logs(
                    mixed_logs,
                    request["query"],
                    mixture_error,
                    mixture_log_error,
                ),
                **_known_risk(
                    weight_logs,
                    [
                        row["decision"].get(
                            "log_risk", _risk_log(row["decision"]["risk"])
                        )
                        if row["decision"]
                        else -math.inf
                        for row in result["models"]
                    ],
                ),
            }
    except PropagationLimit as reason:
        return _finish(request, "marked-posterior", result, reason)
    decisions = [m["decision"] for m in result["models"] if m["decision"]]
    if result["mixture"]:
        decisions.append(result["mixture"]["decision"])
    if any(d["action"] is None for d in decisions):
        result["decision_scope"] = {
            "evidence_complete": True,
            "unresolved_models": [
                m["name"]
                for m in result["models"]
                if m["decision"] and m["decision"]["action"] is None
            ],
            "mixture_action_status": result["mixture"]["decision"]["action_status"]
            if result["mixture"]
            else None,
        }
        return _finish(
            request,
            "marked-posterior",
            result,
            "event_action_depends_on_conditional_truncation",
        )
    return _finish(request, "marked-posterior", result)


def _protocol_log_law(
    request, candidate, times, count_labels=None, extra_tail=-math.inf
):
    schedule = _Schedule(request, candidate, times[-1])
    proc = schedule.base
    max_records = native_integer(
        request.get("limits", {}).get("max_records", 4096), "max_records"
    )
    max_cells = native_integer(
        request.get("limits", {}).get("max_cells", 200000), "max_cells"
    )
    cells = proc.initial.size
    if max_records < 1:
        raise ValueError("max_records must be positive")
    records = len(proc.symbols) ** len(times)
    categories = (
        sorted({z for z in count_labels if z is not None})
        if count_labels is not None
        else []
    )
    joint_records = records * len(categories)
    possible_targets = proc.shape[0] + max(proc.offsets) - min(proc.offsets)
    required_cells = max(cells * records, joint_records * possible_targets)
    required_records = max(records, joint_records)
    if required_records > max_records or required_cells > max_cells:
        reason = (
            "enumerated_record_budget"
            if records > max_records or cells * records > max_cells
            else "enumerated_counter_record_budget"
        )
        failure = PropagationLimit(reason)
        failure.requirements = dict(
            max_records=required_records, max_cells=required_cells
        )
        raise failure
    array = log_mass(proc.initial.reshape(-1, 1))
    masks = np.stack([proc.readout(symbol) for symbol in proc.symbols], axis=1)
    previous = 0
    for t in times:
        array = schedule.propagate(array, previous, t, advance=PROPAGATORS["auto"])
        array = (array[:, :, None] + log_mass(masks[:, None, :])).reshape(cells, -1)
        previous = t
    omitted = min(0.0, float(np.logaddexp(schedule.log_bound(0), extra_tail)))
    if omitted > math.log(proc.tolerance):
        raise PropagationLimit("protocol_truncation_budget")
    if count_labels is None:
        law = {}
        for i, offset in enumerate(proc.offsets):
            for j, row in enumerate(array[i :: len(proc.states)]):
                z = proc.low + j + offset
                law[z] = np.logaddexp(law.get(z, -np.inf), row)
        return law, records, omitted, None
    # The same clock envelope is used for every candidate so a record column
    # denotes the same frame sequence and signed counter value in every law.
    column = {z: i for i, z in enumerate(categories)}
    law = {}
    for i, z in enumerate(count_labels):
        if z is None:
            continue
        first = column[z] * records
        for j, values in enumerate(array[i :: len(proc.states)]):
            target = proc.low + j + proc.offsets[i]
            if target not in law:
                law[target] = np.full(joint_records, -np.inf)
            segment = law[target][first : first + records]
            np.logaddexp(segment, values, out=segment)
    return law, joint_records, omitted, [categories[0], categories[-1]]


def _protocol_law(request, candidate, times, count_labels=None, extra_tail=-math.inf):
    logs, count, tail, window = _protocol_log_law(
        request, candidate, times, count_labels, extra_tail
    )
    return {z: np.exp(v) for z, v in logs.items()}, count, math.exp(tail), window


def _risk(law, query):
    # Linear joint laws are still accepted by the small-model reference path.
    columns = zip(*law.values())
    return math.fsum(
        _decision(dict(zip(law, values)), query)["risk"] for values in columns
    )


def _protocol_log_loss(law, query):
    labels = sorted(law)
    values = np.stack([law[z] for z in labels])
    if query["kind"] == "integer":
        winners = np.argmax(values, axis=0)
        loss = logsumexp(
            np.where(np.arange(len(labels))[:, None] == winners, -np.inf, values),
            axis=0,
        )
    else:
        zero = law.get(0, -np.inf)
        event = logsumexp(values[np.asarray(labels) != 0], axis=0)
        loss = np.minimum(
            event + math.log(query.get("false_negative", 1)),
            zero + math.log(query.get("false_positive", 1)),
        )
    return float(logsumexp(loss))


def _probability_upper(log_bound):
    if log_bound == -math.inf:
        return 0.0
    value = math.exp(log_bound)
    # Round subnormal upper bounds outward, including finite log values that
    # underflow on conversion. An exactly absent tail has log bound -infinity.
    return math.nextafter(value, math.inf) if value < np.finfo(float).tiny else value


def _display_protocol_risk(retained):
    if math.isfinite(retained) and not math.exp(retained):
        raise PropagationLimit("positive_protocol_risk_outside_display_range")
    return math.exp(retained)


def compare_marked_protocols(request):
    """Risk before a newly prepared trajectory, summing over all future records."""
    names, weights = _request(request, "protocols")
    if weights is None and len(names) == 1:
        weights = np.ones(1)
    weight_logs = (
        _weight_logs(request.get("weights", {}), names, weights)
        if weights is not None
        else None
    )
    protocols = _array(request["protocols"], label="protocols")
    if not protocols:
        raise ValueError("supply at least one protocol")
    projection = None
    if "definition" in request.get("weights", {}):
        from ._weight_definition import Distribution

        projection = Distribution.from_document(
            request["weights"]["definition"]
        ).project_binary64()
    if "sampling" in request:
        if projection and projection["weight_tv_conversion_bound"] != "0":
            return _finish(
                request,
                "marked-protocol-comparison",
                {
                    "target": request["target"]["name"],
                    "protocols": [],
                    "weight_projection": projection,
                },
                "sampling_risk_under_authoritative_prior_not_bounded",
            )
        from ._marked_sampling import sample_protocols

        return sample_protocols(
            request, names, weights, protocols, infer=infer_marked_record
        )
    seen = set()
    horizon = None
    result = {"target": request["target"]["name"], "protocols": []}
    try:
        for protocol in protocols:
            fields(
                protocol,
                ("name", "times", "exact_readout"),
                ("name", "times"),
                "future protocol",
            )
            name = text(protocol["name"], "protocol name")
            times = _times(protocol["times"])
            if name in seen or (horizon is not None and times[-1] != horizon):
                raise ValueError(
                    "future protocols need distinct names and the same target horizon"
                )
            horizon = times[-1]
            seen.add(name)
            active = request
            labels = None
            observed_target = False
            tail = -math.inf
            if "exact_readout" in protocol:
                from ._instrument_record import add_exact_count
                from .channels import ChannelQuantity, ChannelSupport

                graph = ChannelSupport.parse(request["model"])

                def increments(quantity):
                    q = ChannelQuantity.parse(quantity, graph)
                    return [
                        q.step(k)
                        + q.offsets.get(c.destination, 0)
                        - q.offsets.get(c.source, 0)
                        for k, c in graph.channels.items()
                    ]

                measured = increments(protocol["exact_readout"])
                target_steps = increments(request["target"])
                observed_target = measured == target_steps or measured == [
                    -v for v in target_steps
                ]
                active, labels, _, tail = add_exact_count(
                    request, protocol["exact_readout"], horizon
                )
            laws = []
            tails = []
            for candidate in active["candidates"]:
                law, count, omitted, window = _protocol_log_law(
                    active, candidate, times, labels, tail
                )
                laws.append(law)
                tails.append(omitted)
            risk_logs = [_protocol_log_loss(law, request["query"]) for law in laws]
            risks = [_display_protocol_risk(v) for v in risk_logs]
            bound = max(
                request["query"].get("false_positive", 1),
                request["query"].get("false_negative", 1),
            )

            def risk_range(value, omission):
                if observed_target:
                    return [0.0, 0.0]
                if omission == -math.inf:
                    return [value, value]
                value = min(value, bound)
                missing_loss = math.exp(
                    min(math.log(bound), math.log(bound) + omission)
                )
                return [
                    value,
                    min(bound, math.nextafter(value + missing_loss, math.inf)),
                ]

            row = {
                "name": name,
                "number_of_records": count,
                "record_count_scope": "retained_counter_window"
                if labels is not None
                else "enumerated_frame_sequences",
                "counter_window": window,
                "omitted_mass_upper": 0.0
                if max(tails) == -math.inf
                else min(1.0, math.nextafter(math.exp(max(tails)), math.inf)),
                "floating_point": "unenclosed",
                "number_of_frames": len(times),
                "extra_counter": protocol.get("exact_readout", {}).get("name"),
                "times": protocol["times"],
                "risks_by_model": dict(zip(names, risks)),
                "risk_truncation_ranges_by_model": {
                    key: risk_range(v, e) for key, v, e in zip(names, risks, tails)
                },
                "mixture_risk": None,
                "risk_with_model_known": None,
            }
            if observed_target:
                row["risk_identity"] = "target_determined_by_exact_observed_count"
            if weights is not None:
                joint = {
                    z: np.logaddexp.reduce(
                        [
                            w + pmf.get(z, np.full(count, -np.inf))
                            for w, pmf in zip(weight_logs, laws)
                            if math.isfinite(w)
                        ]
                    )
                    for z in set().union(*laws)
                }
                row["mixture_risk"] = _display_protocol_risk(
                    _protocol_log_loss(joint, request["query"])
                )
                row.update(_known_risk(weight_logs, risk_logs))
                omitted = float(
                    logsumexp(
                        [w + e for w, e in zip(weight_logs, tails) if math.isfinite(w)]
                    )
                )
                row["mixture_risk_truncation_range"] = risk_range(
                    row["mixture_risk"], omitted
                )
                row["model_known_risk_truncation_range"] = risk_range(
                    row["risk_with_model_known"], omitted
                )
                if projection:
                    from fractions import Fraction

                    from ._weight_reread import display

                    result["weight_projection"] = projection
                    allowance = Fraction(bound) * Fraction(
                        projection["weight_tv_conversion_bound"]
                    )
                    if allowance and not observed_target:
                        for key in (
                            "mixture_risk_truncation_range",
                            "model_known_risk_truncation_range",
                        ):
                            lo, hi = map(Fraction, row[key])
                            row[key] = display(
                                (max(0, lo - allowance), min(bound, hi + allowance))
                            )
                if (
                    row["risk_with_model_known"] == 0
                    and "log_risk_with_model_known" in row
                ):
                    interval = row["model_known_risk_truncation_range"]
                    interval[1] = max(interval[1], math.ulp(0.0))
            if row["mixture_risk"] is not None:
                baseline = (
                    result["protocols"][0]["mixture_risk"]
                    if result["protocols"]
                    else row["mixture_risk"]
                )
                row["improvement_from_baseline"] = baseline - row["mixture_risk"]
                a = (result["protocols"] or [row])[0]["mixture_risk_truncation_range"]
                b = row["mixture_risk_truncation_range"]
                row["improvement_truncation_range"] = (
                    [a[0] - b[1], a[1] - b[0]] if result["protocols"] else [0.0, 0.0]
                )
                lo, hi = row["improvement_truncation_range"]
                rounding = 32 * max(math.ulp(baseline), math.ulp(row["mixture_risk"]))
                row["improvement_status"] = (
                    "baseline"
                    if not result["protocols"]
                    else "unresolved"
                    if lo <= rounding and hi >= -rounding
                    else "estimated_decrease"
                    if lo > 0
                    else "estimated_increase"
                )
            result["protocols"].append(row)
    except PropagationLimit as reason:
        result["limited_protocol"] = name
        if hasattr(reason, "requirements"):
            result["resource_usage"] = reason.requirements
            current = dict(max_records=4096, max_cells=200000)
            current.update(request.get("limits", {}))
            result["required_limits"] = {
                k: max(v, current[k]) for k, v in reason.requirements.items()
            }
        return _finish(request, "marked-protocol-comparison", result, reason)
    return _finish(request, "marked-protocol-comparison", result)
