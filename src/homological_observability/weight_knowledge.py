"""Origin and evidence for model weights carried between independent acquisitions."""

import math
from copy import deepcopy
from fractions import Fraction

from ._artifacts import _sha256 as digest
from ._bayes_certificate import verify_current_posterior
from ._clock_io import preserve_native_clocks
from ._marked_experiment import evidence_identity, verified_identity
from ._marked_process import distribution
from .channels import native_request

IDENTITY = "named-candidates-evidence-v1"
PROOF_KIND = "single_absorption_common_factor_v1"
VERIFY_METHOD = "finite_source_weight_proofs_v1"


def knowledge_identity(source):
    """Identify the exact acquisition independently of candidate display order."""
    canonical = deepcopy(source)
    canonical["candidates"] = sorted(canonical["candidates"], key=lambda c: c["name"])
    native = evidence_identity(canonical, canonical["record"])
    return digest({"scheme": IDENTITY, "canonical_evidence_sha256": native})


def distribution_identity(source, *, point_only=False):
    spec = source["weights"]
    return digest(
        {
            "scheme": "current-distribution-v1",
            "knowledge_identity": knowledge_identity(source),
            "values": spec["values"],
            "log_values": spec.get("log_values"),
            **(
                {"definition": spec["definition"]}
                if "definition" in spec and not point_only
                else {}
            ),
        }
    )


def _plain(source):
    source = deepcopy(source)
    weights = source["weights"]
    weights.pop("qualification", None)
    weights.pop("inheritance", None)
    return source


def _stamp(source, kind, operation):
    spec = source["weights"]
    if spec["basis"] != "conditioned_on_current_record":
        raise ValueError(
            "a current distribution and its original observation are required"
        )
    previous = spec.get("qualification", {})
    original = previous.get("original_artifact_request", _plain(source))
    return {
        "version": 1,
        "kind": kind,
        "operation": operation,
        "knowledge_identity_scheme": IDENTITY,
        "knowledge_sha256": knowledge_identity(source),
        "distribution_sha256": distribution_identity(source),
        "original_artifact_request": deepcopy(original),
        "original_artifact_sha256": digest(original),
    }


def _native(source):
    return native_request(preserve_native_clocks(source))


def declare_current_weights(request, *, note):
    """Declare external current probabilities as an input assumption."""
    source = _native(request)
    if source["weights"].get("qualification") is not None:
        raise ValueError(
            "use adopt_current_weights to make a new assumption from existing knowledge"
        )
    if not isinstance(note, str) or not note.strip():
        raise ValueError("record a nonempty declaration note")
    q = _stamp(source, "declared_input", "declare")
    q["note"] = note
    source["weights"]["qualification"] = q
    return source


def adopt_current_weights(request, *, note):
    """Adopt a represented point as a new input and archive its full parent."""
    if not isinstance(note, str) or not note.strip():
        raise ValueError("record a nonempty adoption note")
    source = _native(request)
    parent = deepcopy(source)
    source["weights"].pop("definition", None)
    q = _stamp(source, "declared_input", "adopt")
    if "qualification" not in parent["weights"]:
        q["original_artifact_request"] = _plain(parent)
        q["original_artifact_sha256"] = digest(q["original_artifact_request"])
    q.update(note=note, parent_request=parent, parent_request_sha256=digest(parent))
    for key in ("prior_values", "prior_log_values", "prior_definition"):
        source["weights"].pop(key, None)
    source["weights"]["qualification"] = q
    return source


def verify_current_weights(request):
    """Request exact Bayes verification from the archived prior and observation."""
    source = _native(request)
    q = _stamp(source, "verified_bayes", "verify_bayes")
    q["witness_method"] = VERIFY_METHOD
    source["weights"]["qualification"] = q
    return source


def numeric_qualification(source, bound):
    q = _stamp(source, "derived_numeric", "bayes_update")
    q["numerical_qualification"] = {
        "conditional_truncation_bound": bound,
        "floating_point": "unenclosed",
    }
    return q


def _stop(status, reason, **details):
    return {"status": status, "reason": reason, **details}


def _exact_update(source, result, *, derive=False):
    """Prove a source update from its input prior and complete evidence.

    Reusing the identical declared prior under a common observation law adds
    no new numerical representation. After strict exclusions, a newly formed
    rational distribution must be exactly representable by the public values.
    General computed likelihoods and merely close posterior points do not pass.
    """

    spec = source["weights"]
    if derive and spec["basis"] == "prior":
        from ._finite_weights import Stop
        from ._finite_weights import derive as derive_definition
        from ._marked_experiment import historical_precision
        from ._weight_definition import PrecisionLimit

        old_exact = (
            _exact_update_legacy(source, result, derive=derive)
            if "definition" not in spec
            else {
                "status": "LIMIT_REACHED",
                "reason": "authoritative_definition_requires_proof",
            }
        )
        if not historical_precision.get() and (
            "definition" in spec
            or old_exact.get("relation", {}).get("method")
            in {
                "common_observation_law_preserves_declared_prior",
                "strict_zero_and_common_observation_law",
                PROOF_KIND,
            }
            or old_exact.get("reason")
            in {
                "exact_source_weights_not_representable",
                "source_prior_not_exactly_normalized",
                "source_conditional_log_precision_not_certified",
                "source_weight_consistency_not_certified",
            }
        ):
            try:
                proven = derive_definition(source, result["models"])
                if old_exact["status"] == "QUALIFIED":
                    proven["relation"] = dict(
                        old_exact["relation"],
                        definition_sha256=proven["weights"]["definition"][
                            "definition_sha256"
                        ],
                    )
                return proven
            except Stop as exc:
                if old_exact["status"] == "QUALIFIED" and exc.status == "LIMIT_REACHED":
                    return old_exact
                return _stop(exc.status, exc.reason)
            except PrecisionLimit as exc:
                return _stop("LIMIT_REACHED", str(exc))
        return old_exact
    return _exact_update_legacy(source, result, derive=derive)


def _exact_update_legacy(source, result, *, derive=False):
    from ._source_knowledge import _same_observation_law

    spec = source["weights"]
    if spec["basis"] == "prior":
        values, logs = "values", "log_values"
    elif "prior_values" in spec:
        values, logs = "prior_values", "prior_log_values"
    else:
        # An explicitly qualified current distribution can be the input to a
        # same-acquisition extension. Only a proof for that extension may carry
        # it on; a free-standing numerical current distribution cannot use this.
        from ._marked_experiment import extends_record

        earlier = spec.get("source_record")
        if (
            not derive
            or not isinstance(earlier, dict)
            or not extends_record(earlier, source["record"])
            or qualify_current_weights(dict(source, record=earlier))["status"]
            != "QUALIFIED"
        ):
            return _stop("LIMIT_REACHED", "source_update_requires_original_prior")
        values, logs = "values", "log_values"
    prior = spec[values]
    possible = {
        m["name"]
        for m in result["models"]
        if m.get("pmf")
        and m.get("log_evidence") is not None
        and math.isfinite(m["log_evidence"])
    }
    impossible = {
        m["name"] for m in result["models"] if m.get("outcome") == "impossible_record"
    }
    if possible | impossible != {c["name"] for c in source["candidates"]}:
        return _stop("LIMIT_REACHED", "source_evidence_incomplete")
    survivors = [
        c
        for c in source["candidates"]
        if prior[c["name"]] > 0 and c["name"] in possible
    ]
    if not survivors:
        return _stop("INPUTS_REQUIRED", "record_impossible_under_source_prior")
    excluded = any(prior[n] > 0 for n in impossible)
    relation = {
        "status": "not_certified",
        "verifier": "source_weight_update_v1",
        "source_evidence_sha256": evidence_identity(source, source["record"]),
    }
    if _same_observation_law(source, survivors):
        if not excluded:
            expected = {"values": deepcopy(prior)}
            if logs in spec:
                expected["log_values"] = deepcopy(spec[logs])
            relation["method"] = "common_observation_law_preserves_declared_prior"
            relation["status"] = "certified"
        else:
            equal_survivor_values = (
                len({float(prior[c["name"]]) for c in survivors}) == 1
            )
            if (
                len(survivors) > 1
                and sum(Fraction(float(p)) for p in prior.values()) != 1
                and not equal_survivor_values
            ):
                return _stop(
                    "LIMIT_REACHED",
                    "source_prior_not_exactly_normalized",
                    relation=relation,
                )
            exact = {
                n: Fraction(float(p)) if n in possible else Fraction(0)
                for n, p in prior.items()
            }
            total = sum(exact.values())
            exact = {n: p / total for n, p in exact.items()}
            relation.update(
                method="strict_zero_and_common_observation_law",
                posterior_exact={n: str(p) for n, p in exact.items()},
            )
            if logs in spec and len(survivors) > 1:
                relation["posterior_from_values_exact"] = relation.pop(
                    "posterior_exact"
                )
                return _stop(
                    "LIMIT_REACHED",
                    "source_conditional_log_precision_not_certified",
                    relation=relation,
                )
            relation["status"] = "certified"
            if any(Fraction(float(p)) != p for p in exact.values()):
                return _stop(
                    "LIMIT_REACHED",
                    "exact_source_weights_not_representable",
                    relation=relation,
                    represented_values={n: float(p) for n, p in exact.items()},
                    floating_point="unenclosed",
                )
            expected = {"values": {n: float(p) for n, p in exact.items()}}
            if logs in spec:
                expected["log_values"] = {
                    n: 0.0 if p else None for n, p in exact.items()
                }
    else:
        # The finite witness computes its factors directly from the actual
        # channels. A raw-prior request asserts no current q; it may derive a
        # representable exact q rather than promoting the numerical estimate.
        canonical = deepcopy(source)
        current = (
            deepcopy(result["mixture"]["conditioned_weights"])
            if spec["basis"] == "prior"
            else deepcopy(spec)
        )
        current.pop("qualification", None)
        current.pop("inheritance", None)
        current["evidence_sha256"] = evidence_identity(source, source["record"])
        if derive:
            # Supply a normalized trial point only to ask the independent
            # finite verifier for its exact posterior. The returned point is
            # then checked afresh; the numerical posterior is never certified.
            names = list(current["values"])
            current["values"] = {n: float(i == 0) for i, n in enumerate(names)}
            current.pop("log_values", None)
        canonical["weights"] = current
        finite = verify_current_posterior(canonical)
        exact = finite.get("posterior_exact")
        if not exact:
            return _stop(
                "LIMIT_REACHED",
                "source_weight_consistency_not_certified",
                relation=finite,
            )
        fractions = {n: Fraction(p) for n, p in exact.items()}
        if any(Fraction(float(p)) != p for p in fractions.values()):
            return _stop(
                "LIMIT_REACHED",
                "exact_source_weights_not_representable",
                relation=finite,
                represented_values={n: float(p) for n, p in fractions.items()},
                floating_point="unenclosed",
            )
        expected = {"values": {n: float(p) for n, p in fractions.items()}}
        if derive:
            canonical["weights"]["values"] = expected["values"]
            finite = verify_current_posterior(canonical)
        if finite["status"] != "certified":
            return _stop(
                "INPUTS_REQUIRED"
                if finite["status"] == "contradicted"
                else "LIMIT_REACHED",
                "source_prior_bayes_relation_contradicted"
                if finite["status"] == "contradicted"
                else "source_weight_consistency_not_certified",
                relation=finite,
            )
        relation.update(method=PROOF_KIND, witness=finite)
        relation["status"] = "certified"
    if not derive and spec["values"] != expected["values"]:
        return _stop(
            "INPUTS_REQUIRED",
            "source_prior_bayes_relation_contradicted",
            relation=relation,
        )
    if (
        not derive
        and spec.get("log_values") != expected.get("log_values")
        and not (
            len(survivors) == 1
            and "log_values" not in spec
            and set(expected["values"].values()) <= {0, 1}
        )
    ):
        return _stop(
            "LIMIT_REACHED",
            "source_conditional_log_precision_not_certified",
            relation=relation,
        )
    return {"status": "QUALIFIED", "weights": expected, "relation": relation}


def inherit_qualified_source(source, destination, *, record_inheritance=True):
    """Use source evidence and a finite proof independently of its old action."""
    from ._marked_experiment import (
        UnresolvedSource,
        extends_record,
        posterior_prior,
    )
    from .tasks import infer_history

    spec = source.get("weights", {})
    earlier = spec.get("source_record")
    extension = (
        spec.get("basis") == "conditioned_on_current_record"
        and isinstance(earlier, dict)
        and "times" in earlier
        and earlier != source["record"]
        and extends_record(earlier, source["record"])
        and (
            verified_identity(source, earlier, spec.get("evidence_sha256"))
            or "qualification" in spec
            and _binding(dict(source, record=earlier)) is None
        )
    )
    if spec.get("basis") == "conditioned_on_current_record" and not extension:
        verdict = qualify_current_weights(source)
        if verdict["status"] != "QUALIFIED":
            raise UnresolvedSource(verdict["status"], verdict["reason"])
        destination["weights"] = posterior_prior(
            spec,
            source.get("acquisition", {}).get("id") or "previous record",
            **(
                {"source_request": source, "verified": verdict["relation"]}
                if record_inheritance
                else {}
            ),
        )
        return None
    if extension and spec.get("qualification", {}).get("kind") == "derived_numeric":
        original = spec["qualification"]["original_artifact_request"]["weights"]
        if any(
            spec.get(k) != original.get(k)
            for k in ("prior_values", "prior_log_values")
            if k in spec
        ):
            raise UnresolvedSource("INPUTS_REQUIRED", "source_prior_changed")
    evidence_source = deepcopy(source)
    evidence_source["target"] = {"name": "source evidence only", "increments": {}}
    evidence_source["query"] = {"kind": "integer"}
    if spec.get("basis") == "prior" and "definition" in spec:
        evidence_source.pop("weights")
    document = infer_history(evidence_source)
    result = document["result"]
    rows = result.get("models", [])
    names = {c["name"] for c in source["candidates"]}
    if (
        document["status"] != "COMPLETE"
        or {m["name"] for m in rows} != names
        or result.get("outcome", "").startswith("impossible")
    ):
        raise UnresolvedSource(
            document["status"]
            if document["status"] != "COMPLETE"
            else "INPUTS_REQUIRED",
            result.get("reason")
            or result.get("outcome")
            or "source_evidence_incomplete",
        )
    if spec:
        verdict = _exact_update(source, result, derive=True)
        if verdict["status"] != "QUALIFIED":
            details = {
                k: v for k, v in verdict.items() if k not in {"status", "reason"}
            }
            # Evidence-only inference has already completed for every candidate.
            # Offer a new input assumption only when it yielded a numerical posterior
            # and the obstacle concerns the reach of the exact transfer proof.
            point = (result.get("mixture") or {}).get("conditioned_weights", {})
            if (
                verdict["status"] == "LIMIT_REACHED"
                and point.get("qualification", {}).get("kind") == "derived_numeric"
                and (
                    verdict["reason"].startswith("finite_kernel_")
                    or verdict["reason"]
                    in {
                        "source_weight_consistency_not_certified",
                        "source_relative_likelihood_not_proved",
                        "exact_source_weights_not_representable",
                    }
                )
            ):
                details["can_adopt_numeric_weights"] = True
            raise UnresolvedSource(
                verdict["status"], verdict["reason"], details=details
            )
        destination["weights"] = posterior_prior(
            verdict["weights"],
            source.get("acquisition", {}).get("id") or "previous record",
        )
        relation = {"status": "source_update", "proof": verdict["relation"]}
    else:
        viable = {
            m["name"]
            for m in rows
            if m.get("pmf")
            and m.get("log_evidence") is not None
            and math.isfinite(m["log_evidence"])
        }
        impossible = {
            m["name"] for m in rows if m.get("outcome") == "impossible_record"
        }
        if viable | impossible != names or not viable:
            raise UnresolvedSource("LIMIT_REACHED", "source_evidence_incomplete")
        destination["candidates"] = [
            c for c in source["candidates"] if c["name"] in viable
        ]
        if impossible and destination.get("acquisition", {}).get(
            "independent_given_model_of"
        ):
            destination["acquisition"]["excluded_by_previous_observation"] = sorted(
                impossible
            )
        if len(viable) == 1:
            destination["weights"] = {
                "basis": "prior",
                "source": "only compatible mechanism",
                "values": {next(iter(viable)): 1.0},
            }
        relation = {
            "status": "source_update",
            "proof": {"method": "unique_compatible_mechanism"},
        }
    if record_inheritance and "weights" in destination:
        destination["weights"]["inheritance"] = inheritance_record(source, relation)
    return result.get("evidence_migration")


def _binding(source):
    spec = source["weights"]
    q = spec.get("qualification")
    if not isinstance(q, dict):
        return _stop("INPUTS_REQUIRED", "legacy_current_weights_unqualified")
    original = q.get("original_artifact_request")
    if not isinstance(original, dict) or q.get("original_artifact_sha256") != digest(
        original
    ):
        return _stop("INPUTS_REQUIRED", "invalid_original_evidence_binding")
    signature = original["weights"].get("evidence_sha256")
    if not signature or not verified_identity(original, original["record"], signature):
        return _stop("INPUTS_REQUIRED", "invalid_original_evidence_binding")
    if spec.get("evidence_sha256") != signature:
        return _stop("INPUTS_REQUIRED", "invalid_current_artifact_binding")
    identity = knowledge_identity(source)
    if identity != knowledge_identity(original):
        return _stop("INPUTS_REQUIRED", "source_evidence_changed")
    if (
        q.get("version") != 1
        or q.get("knowledge_identity_scheme") != IDENTITY
        or q.get("knowledge_sha256") != identity
    ):
        return _stop("INPUTS_REQUIRED", "qualification_evidence_binding_mismatch")
    if q.get("distribution_sha256") != distribution_identity(
        source
    ) or distribution_identity(
        original, point_only=q.get("operation") == "adopt"
    ) != distribution_identity(source):
        return _stop("INPUTS_REQUIRED", "qualification_distribution_binding_mismatch")
    operations = {
        "declared_input": {"declare", "adopt"},
        "verified_bayes": {"verify_bayes"},
        "derived_numeric": {"bayes_update"},
    }
    kind = q.get("kind")
    op = q.get("operation")
    if kind not in operations or op not in operations[kind]:
        return _stop("INPUTS_REQUIRED", "qualification_kind_operation_conflict")
    if kind == "declared_input" and not (
        isinstance(q.get("note"), str) and q["note"].strip()
    ):
        return _stop("INPUTS_REQUIRED", "explicit_adoption_record_required")
    if kind == "verified_bayes" and q.get("witness_method") not in {
        PROOF_KIND,
        VERIFY_METHOD,
        "finite_authoritative_bayes_v1",
    }:
        return _stop("LIMIT_REACHED", "unsupported_witness_method")
    if kind == "derived_numeric" and not isinstance(
        q.get("numerical_qualification"), dict
    ):
        return _stop("INPUTS_REQUIRED", "missing_numeric_qualification")
    if op == "adopt":
        parent = q.get("parent_request")
        if (
            not isinstance(parent, dict)
            or digest(parent) != q.get("parent_request_sha256")
            or distribution_identity(parent, point_only=True)
            != distribution_identity(source)
            or parent["weights"]
            .get("qualification", {})
            .get("original_artifact_request", _plain(parent))
            != original
            or any(k in spec for k in ("prior_values", "prior_log_values"))
        ):
            return _stop("INPUTS_REQUIRED", "invalid_adoption_lineage")
    elif kind != "derived_numeric" and any(
        spec.get(k) != original["weights"].get(k)
        for k in ("prior_values", "prior_log_values", "prior_definition")
    ):
        return _stop("INPUTS_REQUIRED", "source_prior_changed")
    if "source_record" in spec and evidence_identity(
        source, spec["source_record"]
    ) != evidence_identity(source, source["record"]):
        return _stop(
            "INPUTS_REQUIRED", "explicit_source_record_does_not_match_current_source"
        )
    return None


def original_evidence_request(source):
    original = source["weights"]["qualification"]["original_artifact_request"]
    return dict(
        original,
        weights={
            "basis": "prior",
            "source": source["weights"]["source"],
            "values": source["weights"]["prior_values"],
        },
    )


def qualify_current_weights(source, *, transfer=True):
    """Recheck the original binding, source evidence and any asserted relation."""
    from .marked_records import _request, _weight_logs
    from .tasks import infer_history

    try:
        spec = source["weights"]
        error = _binding(source)
        if error:
            return error
        names, values = _request(source, "record")
        _weight_logs(spec, names, values)
        if "prior_values" in spec:
            _weight_logs(
                spec,
                names,
                distribution(spec["prior_values"], names, "source prior"),
                "prior_log_values",
            )
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        return _stop("INPUTS_REQUIRED", "invalid_source_input", detail=str(exc))
    q = spec["qualification"]
    kind = q["kind"]
    if q.get("witness_method") == "finite_authoritative_bayes_v1":
        from ._finite_weights import certified_destination
        from ._weight_definition import Distribution, PrecisionLimit

        try:
            prior = Distribution.from_document(spec["prior_definition"])
            witness = certified_destination(prior, original_evidence_request(source))
            if witness["posterior_definition"] != spec.get("definition"):
                return _stop("INPUTS_REQUIRED", "finite_source_definition_changed")
            return {
                "status": "QUALIFIED",
                "relation": {
                    "status": "certified",
                    "method": "finite_authoritative_bayes_v1",
                    "definition_sha256": spec["definition"]["definition_sha256"],
                },
            }
        except (ValueError, KeyError, PrecisionLimit) as exc:
            return _stop(getattr(exc, "status", "INPUTS_REQUIRED"), str(exc))
    if kind == "derived_numeric" and not transfer:
        return {"status": "VALID"}
    # Recompute source likelihood completeness with a zero target. The old
    # action, loss, and its scalar COMPLETE/LIMIT status do not qualify weights.
    evidence_request = deepcopy(source)
    evidence_request.pop("weights")
    evidence_request["target"] = {"name": "source evidence only", "increments": {}}
    evidence_request["query"] = {"kind": "integer"}
    try:
        evidence = infer_history(evidence_request)
    except (ValueError, TypeError, KeyError) as exc:
        return _stop("INPUTS_REQUIRED", "invalid_source_evidence", detail=str(exc))
    result = evidence["result"]
    if result.get("outcome", "").startswith("impossible"):
        return _stop("INPUTS_REQUIRED", result["outcome"])
    rows = result.get("models", [])
    if evidence["status"] != "COMPLETE":
        return _stop(
            evidence["status"],
            result.get("reason")
            or result.get("outcome")
            or "source_evidence_incomplete",
            stage="source_evidence",
            source_evidence=evidence,
        )
    if {m["name"] for m in rows} != set(names):
        return _stop(
            "LIMIT_REACHED", "source_evidence_incomplete", source_evidence=evidence
        )
    possible = {
        m["name"]
        for m in rows
        if m.get("pmf")
        and m.get("log_evidence") is not None
        and math.isfinite(m["log_evidence"])
    }
    impossible = {m["name"] for m in rows if m.get("outcome") == "impossible_record"}
    if possible | impossible != set(names):
        return _stop(
            "LIMIT_REACHED", "source_evidence_incomplete", source_evidence=evidence
        )
    if any(spec["values"][n] > 0 for n in impossible) or not possible:
        return _stop(
            "INPUTS_REQUIRED",
            "current_weights_conflict_with_source_support",
            source_evidence=evidence,
        )

    if kind == "derived_numeric":
        return _stop("LIMIT_REACHED", "derived_numeric_not_transfer_qualified")
    relation = {"status": "not_asserted"}
    if "prior_values" in spec or kind == "verified_bayes":
        canonical = _plain(source)
        canonical["weights"]["evidence_sha256"] = evidence_identity(
            source, source["record"]
        )
        relation = verify_current_posterior(canonical)
        if relation["status"] == "contradicted":
            return _stop(
                "INPUTS_REQUIRED",
                "source_prior_bayes_relation_contradicted",
                relation=relation,
            )
        if relation["status"] in {"invalid_input", "invalid_binding"}:
            return _stop("INPUTS_REQUIRED", "invalid_relation_input", relation=relation)
        if relation["status"] != "certified":
            if kind == "verified_bayes" and q.get("witness_method") == PROOF_KIND:
                return _stop(
                    "LIMIT_REACHED",
                    "source_weight_consistency_not_certified",
                    relation=relation,
                )
            alternative = _exact_update(source, result)
            if alternative["status"] == "QUALIFIED":
                relation = alternative["relation"]
            elif alternative["reason"] != "source_update_requires_original_prior":
                return alternative
            else:
                return _stop(
                    "LIMIT_REACHED",
                    "source_weight_consistency_not_certified",
                    relation=relation,
                )
    return {"status": "QUALIFIED", "relation": relation}


def inheritance_record(source, relation):
    return {
        "version": 1,
        "source_request": deepcopy(source),
        "source_request_sha256": digest(source),
        "relation": deepcopy(relation),
    }


def check_inheritance(request):
    spec = request["weights"]
    entry = spec.get("inheritance")
    if not isinstance(entry, dict):
        raise ValueError("invalid inherited source")
    source = entry.get("source_request")
    if (
        not isinstance(source, dict)
        or entry.get("version") != 1
        or digest(source) != entry.get("source_request_sha256")
    ):
        raise ValueError("invalid inherited source binding")
    if "definition" in spec or "prior_definition" in spec:

        def calibration(r):
            return {
                k: (
                    sorted(r[k], key=lambda c: c["name"]) if k == "candidates" else r[k]
                )
                for k in ("model", "candidates", "time_unit")
                if k in r
            }

        if calibration(request) != calibration(source):
            raise ValueError("inherited model calibration changed")
    identity = request.get("acquisition", {})
    previous = source.get("acquisition", {}).get("id")
    if previous is not None and identity.get("independent_given_model_of") != previous:
        raise ValueError("inherited source acquisition mismatch")
    if entry.get("relation", {}).get("status") == "source_update":
        from ._marked_experiment import inherit_record_knowledge

        source_spec = source.get("weights", {})
        if (
            source_spec.get("basis") == "conditioned_on_current_record"
            and source_spec.get("source_record", source["record"]) == source["record"]
        ):
            raise ValueError(
                "independent current weights require their original qualification"
            )
        carried = {}
        inherit_record_knowledge(source, carried)
        origin = carried["weights"]
        if origin.get("inheritance", {}).get("relation") != entry.get("relation"):
            raise ValueError("inherited source proof changed")
    else:
        origin = source["weights"]
        result = qualify_current_weights(source)
        if result["status"] != "QUALIFIED" or result["relation"] != entry.get(
            "relation"
        ):
            raise ValueError(
                "inherited source qualification failed: "
                + result.get("reason", "relation changed")
            )
    if spec["basis"] == "prior":
        values, logs = "values", "log_values"
    elif "prior_values" in spec:
        values, logs = "prior_values", "prior_log_values"
    else:
        return
    key = "definition" if values == "values" else "prior_definition"
    if spec.get(key) != origin.get("definition"):
        raise ValueError("inherited authoritative definition differs from source")
    origin_logs = origin.get("log_values")
    if (
        origin_logs is None
        and logs == "prior_log_values"
        and logs in spec
        and any(0 < w < float.fromhex("0x1p-1022") for w in origin["values"].values())
    ):
        from .marked_records import _weight_logs

        names = [candidate["name"] for candidate in request["candidates"]]
        raw = _weight_logs(
            origin,
            names,
            distribution(origin["values"], names, "inherited model weights"),
        )
        origin_logs = {
            n: float(x) if math.isfinite(x) else None for n, x in zip(names, raw)
        }
    if (
        origin["values"] != spec.get(values)
        or (logs in spec or "log_values" in origin)
        and origin_logs != spec.get(logs)
    ):
        raise ValueError("inherited prior differs from qualified source")
