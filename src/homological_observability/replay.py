"""Read a previous task as evidence and save a new calculation separately."""

from __future__ import annotations

import hashlib
import json
import math
import re
from fractions import Fraction
from pathlib import Path

from ._artifacts import _sha256, write_task_archive
from ._scientific_result import interval_evidence
from ._task_contract import requested_status


def _pmf_masses(rows, label_key):
    masses = {}
    for index, row in enumerate(rows):
        if (
            not isinstance(row, dict)
            or label_key not in row
            or "probability" not in row
        ):
            return None, {"reason": "malformed_atom", "index": index}
        label = json.dumps(row[label_key], sort_keys=True)
        mass = row["probability"]
        if label in masses:
            return None, {
                "reason": "duplicate_label",
                "index": index,
                "label": row[label_key],
            }
        if type(mass) not in (int, float) or not 0 <= mass <= 1:
            return None, {
                "reason": "invalid_probability",
                "index": index,
                "value": repr(mass),
            }
        masses[label] = mass
    total = math.fsum(masses.values())
    if not math.isclose(total, 1.0, abs_tol=1e-14, rel_tol=1e-10):
        return None, {"reason": "probabilities_do_not_sum_to_one", "sum": total}
    return masses, None


def _replay_metadata(result):
    invalid, actions = [], {}

    def visit(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                location = f"{path}.{key}"
                if key in ("pmf", "target_pmf") and isinstance(child, list) and child:
                    _, error = _pmf_masses(
                        child, "target" if key == "target_pmf" else "value"
                    )
                    if error:
                        invalid.append({"path": location, **error})
                elif key in (
                    "action",
                    "map_actions",
                    "feasible_actions",
                    "leading_labels",
                ):
                    actions[location] = child
                else:
                    visit(child, location)
        elif isinstance(value, list):
            for i, row in enumerate(value):
                visit(row, f"{path}[{i}]")

    visit(result, "result")
    return invalid, actions


_ONBOARD_DOCUMENTS = {
    "posterior": (
        "homological-observability.posterior",
        "homological-observability.marked-posterior",
        "homological-observability.enclosed-posterior",
    ),
    "structure": (
        "homological-observability.target-task",
        "homological-observability.channel-target",
    ),
}


def _comparison_view(document):
    """Separate run identity only at the envelopes emitted by the task."""

    def provenance(envelope):
        return {k: envelope[k] for k in ("software", "producer") if k in envelope}

    def scientific_payload(envelope):
        result = envelope["result"]
        onboard = envelope["schema_name"] == "homological-observability.onboard"
        details = result.get("acquisition", {}) if onboard else result
        migration = details.get("evidence_migration")
        if not isinstance(migration, dict):
            return result
        request = envelope.get("request", {})
        source = request.get("mechanism", {}) if onboard else request
        if (
            migration.get("canonical_request_sha256") != envelope.get("request_sha256")
            or migration.get("canonical_sha256")
            != source.get("weights", {}).get("evidence_sha256")
            or _sha256(request) != envelope.get("request_sha256")
        ):
            return result
        # This receipt records the one-time transition to the already bound
        # request. Recomputing that request need not perform the migration again.
        cleaned = {k: v for k, v in details.items() if k != "evidence_migration"}
        return dict(result, acquisition=cleaned) if onboard else cleaned

    origins = {"archive": provenance(document)}
    result = scientific_payload(document)
    if (
        document["schema_name"] == "homological-observability.onboard"
        and document.get("schema_version") == 1
    ):
        result = result.copy()
        for name, schemas in _ONBOARD_DOCUMENTS.items():
            child = result.get(name)
            if (
                isinstance(child, dict)
                and child.get("schema_name") in schemas
                and child.get("schema_version") == 1
            ):
                identity = provenance(child)
                origins[f"result.{name}"] = identity
                result[name] = {k: v for k, v in child.items() if k not in identity}
                result[name]["result"] = scientific_payload(child)
    return result, origins


_BRIDGE_DIAGNOSTIC = re.compile(
    r"result\.rows\[(\d+)\]\.(conditional_error_indicator|diagnostics\.(?:conditional_error_indicator|"
    r"roundoff_indicator|normalization_correction|imaginary_l1|raw_negative_mass|"
    r"characteristic_excess|transition_row_residual))"
)


def _table_coordinates(document, *, historical):
    """Verify a declared table and its optional display coordinates together."""
    request, result = document["request"], document["result"]
    mapping, rows = request.get("mapping"), request.get("rows")
    if (
        request.get("schema_version") != 1
        or request.get("adapter")
        or not isinstance(mapping, dict)
        or "time" not in mapping
        or not isinstance(rows, list)
        or not rows
    ):
        return None
    from .onboarding import _cell

    def time(value):
        return Fraction(str(value)) if historical else Fraction(value)

    try:
        coordinates = [time(_cell(row, mapping["time"])) for row in rows]
        if result.get("time_unit") != request["units"]["time"]:
            return None
        if [time(t) for t in result["window"]] != [coordinates[0], coordinates[-1]]:
            return None
        origin, basis = 0, "exact_absolute_strings"
        if "record_clock" in result:
            clock = result["record_clock"]
            if (
                set(clock) != {"absolute_coordinates", "times_basis", "origin", "unit"}
                or clock["unit"] != result["time_unit"]
                or [time(t) for t in clock["absolute_coordinates"]] != coordinates
                or time(clock["origin"]) != coordinates[0]
                or clock["times_basis"]
                not in ("elapsed_from_first_frame", "exact_absolute_strings")
            ):
                return None
            origin, basis = time(clock["origin"]), clock["times_basis"]
        # A record is emitted only for a mapped symbol column. Likelihood-only
        # and displacement tables have a clock but no outer symbol record.
        if ("symbol" in mapping) != ("record" in result):
            return None
        if "record" in result:
            times = [time(t) for t in result["record"]["times"]]
            if basis == "elapsed_from_first_frame":
                times = [origin + t for t in times]
            if times != coordinates:
                return None
        return coordinates
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def _historical_onboard_view(old, new):
    """Compare verified historical table and posterior clocks separately."""
    if not all(
        d.get("schema_name") == "homological-observability.onboard"
        and d.get("schema_version") == 1
        for d in (old, new)
    ) or not _legacy_clock_software(old):
        return old
    for document in (old, new):
        if _sha256(document.get("request")) != document.get("request_sha256"):
            raise ValueError("onboard request disagrees with its saved identity")
    previous, current = old["result"], new["result"]
    result = previous.copy()
    before, after = (r.get("posterior") for r in (previous, current))
    enclosed = all(
        isinstance(d, dict)
        and d.get("schema_name") == "homological-observability.enclosed-posterior"
        and d.get("schema_version") == 1
        for d in (before, after)
    )
    if enclosed and _legacy_enclosure(before):
        for child in (before, after):
            if _sha256(child.get("request")) != child.get("request_sha256"):
                raise ValueError(
                    "nested posterior request disagrees with its saved identity"
                )
        original, canonical = before["request"], after["request"]
        restored = _historical_enclosure_request(before, original)
        # A different finite experiment or backend retains its original fields.
        if _sha256(restored) == after["request_sha256"] and (
            original.get("schema_version") == canonical.get("schema_version")
        ):
            nested = dict(
                before, request=canonical, request_sha256=after["request_sha256"]
            )
            if original.get("schema_version") == 2:
                from .enclosure import named_enclosure_request

                numerical = named_enclosure_request(
                    {k: v for k, v in canonical.items() if k != "certification"},
                    canonical["certification"],
                )
                digest = _sha256(numerical)
                if (
                    numerical is None
                    or digest != after["certification"]["numerical_request_sha256"]
                ):
                    raise ValueError(
                        "nested numerical request disagrees with its saved identity"
                    )
                nested["certification"] = dict(
                    before["certification"], numerical_request_sha256=digest
                )
            result["posterior"] = nested
            if (
                _sha256(previous.get("posterior_request")) == before["request_sha256"]
                and _sha256(current.get("posterior_request")) == after["request_sha256"]
            ):
                result["posterior_request"] = canonical
            acq, new_acq = (
                previous.get("acquisition", {}),
                current.get("acquisition", {}),
            )
            if (
                "effective_times" in acq
                and "effective_times" in new_acq
                and [Fraction(str(t)) for t in acq["effective_times"]]
                == [Fraction(t) for t in new_acq["effective_times"]]
            ):
                result["acquisition"] = dict(
                    acq, effective_times=new_acq["effective_times"]
                )

    coordinates = _table_coordinates(old, historical=True)
    if (
        old["request"] == new["request"]
        and coordinates is not None
        and coordinates == _table_coordinates(new, historical=False)
    ):
        result["window"] = current["window"]
        if "record" in previous:
            result["record"] = dict(
                previous["record"], times=current["record"]["times"]
            )
        if "record_clock" in current:
            result["record_clock"] = current["record_clock"]
        else:
            result.pop("record_clock", None)
    return dict(old, result=result)


def _compare_science(old, new):
    """Compare a fixed request, separating numerical estimates from discrete conclusions."""
    differences, fields_changed, pmfs = [], [], []
    added_context = []
    method_changes = []
    maximum = 0.0
    largest_location = None
    abs_tol, rel_tol = 1e-14, 1e-10
    bridge_replay = (
        old["schema_name"]
        == new["schema_name"]
        == "homological-observability.recording-protocol-comparison"
    )
    diagnostics = {}
    enclosure_name = "homological-observability.enclosed-posterior"

    def enclosed_pair(a, b):
        return all(
            isinstance(d, dict)
            and d.get("schema_name") == enclosure_name
            and d.get("schema_version") == 1
            for d in (a, b)
        )

    enclosure_path = None
    enclosure_l1_distance = None
    if enclosed_pair(old, new):
        enclosure_path = "result"
    elif (
        old["schema_name"] == new["schema_name"] == "homological-observability.onboard"
    ):
        if enclosed_pair(
            old["result"].get("posterior"), new["result"].get("posterior")
        ):
            enclosure_path = "result.posterior.result"
    tolerance = (
        old.get("request", {}).get("limits", {}).get("tolerance", 1e-6)
        if bridge_replay
        else None
    )

    def compare(a, b, path, evidence=None, risk_scale=0.0):
        nonlocal maximum, largest_location, enclosure_l1_distance
        if enclosure_path and path == enclosure_path + ".BDF_steps":
            if type(a) is not int or type(b) is not int or min(a, b) < 0:
                differences.append(path)
            elif a != b:
                diagnostics[path] = {
                    "count": 1,
                    "maximum_absolute_difference": abs(a - b),
                }
            return
        if (
            path.endswith(".propagation_methods")
            and isinstance(a, list)
            and isinstance(b, list)
        ):
            if a != b:
                method_changes.append(dict(path=path, previous=a, current=b))
            return
        if isinstance(a, dict) and isinstance(b, dict):
            evidence = interval_evidence(a, b, evidence)
            if (
                evidence == "truncation"
                and "improvement_from_baseline" in a
                and "improvement_from_baseline" in b
            ):
                risk_scale = max(
                    float(v.get("mixture_risk") or 0)
                    + abs(v["improvement_from_baseline"])
                    for v in (a, b)
                )
            if a.keys() != b.keys():
                for key in sorted(a.keys() ^ b.keys()):
                    where = path + "." + key
                    if (
                        where == "result.source_evidence.can_adopt_numeric_weights"
                        and key in b
                    ):
                        added_context.append(where)
                    elif key in b and key in {
                        "improvement_status",
                        "comparison_arithmetic",
                        "equal_retained_loss_action",
                        "map_probability_lower",
                        "risk_identity",
                    }:
                        added_context.append(where)
                    else:
                        fields_changed.append(where)
            for k in sorted(a.keys() & b.keys()):
                compare(a[k], b[k], f"{path}.{k}", evidence, risk_scale)
        elif isinstance(a, list) and isinstance(b, list):
            if path.endswith((".pmf", ".target_pmf")) and (a or b):
                key = "target" if path.endswith(".target_pmf") else "value"
                if all(
                    isinstance(r, dict) and key in r and "probability" in r
                    for r in a + b
                ):
                    left, _ = _pmf_masses(a, key)
                    right, _ = _pmf_masses(b, key)
                    if left is None or right is None:
                        return

                    def small_atoms(rows):
                        return {
                            json.dumps(r[key], sort_keys=True): r["log_probability"]
                            for r in rows
                            if "log_probability" in r
                        }

                    old_logs, new_logs = small_atoms(a), small_atoms(b)
                    if old_logs.keys() != new_logs.keys() or any(
                        not math.isclose(v, new_logs[k], rel_tol=0, abs_tol=1e-8)
                        for k, v in old_logs.items()
                        if k in new_logs
                    ):
                        differences.append(path + ".log_probability")
                    gaps = {
                        z: abs(left.get(z, 0) - right.get(z, 0))
                        for z in left.keys() | right.keys()
                    }
                    if enclosure_path and path == enclosure_path + ".pmf":
                        # Certificate contact is an exact comparison of the reported
                        # binary64 masses. Only unequal atoms contribute to the sum.
                        enclosure_l1_distance = sum(
                            abs(Fraction(left.get(z, 0)) - Fraction(right.get(z, 0)))
                            for z, gap in gaps.items()
                            if gap
                        )
                    tv = math.fsum(gaps.values()) / 2
                    pmfs.append({"path": path, "total_variation_distance": tv})
                    label = max(gaps, key=gaps.get)
                    if gaps[label] > maximum:
                        maximum, largest_location = gaps[label], f"{path}[{label}]"
                    if tv > abs_tol + rel_tol or any(
                        not math.isclose(
                            left.get(z, 0),
                            right.get(z, 0),
                            rel_tol=rel_tol,
                            abs_tol=abs_tol,
                        )
                        for z in gaps
                    ):
                        differences.append(path)
                    return
            if (
                (
                    path.endswith(
                        (
                            "_analytic_range",
                            "_truncation_range",
                            ".record_evidence_interval",
                        )
                    )
                    or "_ranges_by_model." in path
                )
                and len(a) == len(b) == 2
                and all(type(v) in (int, float) for v in a + b)
            ):
                gap = max(a[0], b[0]) - min(a[1], b[1])
                rounding = (
                    32 * max(math.ulp(float(v)) for v in a + b)
                    if evidence == "truncation"
                    else 0.0
                )
                if evidence == "truncation" and "improvement" in path:
                    rounding = max(rounding, 32 * math.ulp(risk_scale))
                if gap > rounding:
                    differences.append(path)
            if len(a) != len(b):
                differences.append(path)
            else:
                for i, (x, y) in enumerate(zip(a, b)):
                    compare(x, y, f"{path}[{i}]", evidence, risk_scale)
        elif path.rsplit(".", 1)[-1].split("[")[0] in {
            "action",
            "map_actions",
            "map_candidate",
            "residue",
            "target",
            "value",
            "count",
            "units",
            "status",
        }:
            if type(a) is not type(b) or a != b:
                differences.append(path)
        elif (
            isinstance(a, float)
            and isinstance(b, (float, int))
            and not isinstance(b, bool)
            or isinstance(b, float)
            and type(a) is int
        ):
            diff = abs(a - b)
            if diff > maximum:
                maximum, largest_location = diff, path
            if path.endswith(".conditional_truncation_bound") and (a == 0) != (b == 0):
                differences.append(path)
                return
            match = _BRIDGE_DIAGNOSTIC.fullmatch(path) if bridge_replay else None
            if match and a != b:
                index, field = match.groups()
                rows = [doc["result"]["rows"][int(index)] for doc in (old, new)]
                # Only completed rows with the same decision and reliability budget
                # can differ in their estimated roundoff diagnostics. A 1% change
                # in an indicator or 64 unit-scale ulps covers small BLAS/FFT drift.
                accepted = (
                    all(row["status"] == "COMPLETE" for row in rows)
                    and rows[0]["map_candidates"] == rows[1]["map_candidates"]
                    and 0 <= min(a, b) <= max(a, b) < tolerance
                    and math.isclose(a, b, rel_tol=0.01, abs_tol=64 * math.ulp(1.0))
                )
                if accepted:
                    stats = diagnostics.setdefault(
                        field, {"count": 0, "maximum_absolute_difference": 0.0}
                    )
                    stats["count"] += 1
                    stats["maximum_absolute_difference"] = max(
                        stats["maximum_absolute_difference"], diff
                    )
                    return
                differences.append(path)
                return
            scale_only = any(
                key in path
                for key in ("risk", "loss_if_", "event_probability", "zero_probability")
            )
            if not math.isclose(
                a, b, rel_tol=rel_tol, abs_tol=0 if scale_only else abs_tol
            ):
                differences.append(path)
        elif a != b or type(a) is not type(b):
            differences.append(path)

    old_result, old_origins = _comparison_view(_historical_onboard_view(old, new))
    new_result, new_origins = _comparison_view(new)
    provenance_changes = {
        scope: {"archived": old_origins.get(scope), "current": new_origins.get(scope)}
        for scope in sorted(old_origins.keys() | new_origins.keys())
        if old_origins.get(scope) != new_origins.get(scope)
    }
    compare(old_result, new_result, "result")
    # A request identifies the experiment exactly, even when its numeric
    # parameters would agree within the tolerance for calculated outputs.
    for name in _ONBOARD_DOCUMENTS:
        scope = f"result.{name}"
        if scope in old_origins and scope in new_origins:
            if old_result[name].get("request") != new_result[name].get("request"):
                differences.append(f"{scope}.request")
    # The enclosed backend flattens the PMF of the sole calibrated model.
    if old["schema_name"].endswith(".marked-posterior") and new["schema_name"].endswith(
        ".enclosed-posterior"
    ):
        models = old["result"].get("models", [])
        if len(models) == 1 and "pmf" in models[0] and "pmf" in new["result"]:
            compare(models[0]["pmf"], new["result"]["pmf"], "result.pmf")
    for k in (
        "basis",
        "explanation",
        "explanation_status",
        "limit",
        "operation",
        "request",
        "request_sha256",
    ):
        if k in old or k in new:
            if old.get(k) != new.get(k):
                differences.append(k)
    if "certification" in old or "certification" in new:
        compare(old.get("certification"), new.get("certification"), "certification")
    if "qualification" in old and "qualification" in new:
        compare(old["qualification"], new["qualification"], "qualification")
    same_status = old["status"] == new["status"]
    exact_context = all(
        old.get(k) == new.get(k)
        for k in (
            "basis",
            "explanation",
            "explanation_status",
            "limit",
            "operation",
            "certification",
        )
    )
    exact = exact_context and old["result"] == new["result"]
    science_exact = (
        exact_context
        and old_result == new_result
        and old.get("qualification") == new.get("qualification")
    )
    compatible = None
    if enclosure_l1_distance is not None:
        pair = (old_result, new_result)
        if enclosure_path != "result":
            pair = tuple(r["posterior"]["result"] for r in pair)
        bounds = [r.get("total_variation_upper") for r in pair]
        if all(type(x) in (int, float) for x in bounds):
            compatible = all(math.isfinite(x) and x >= 0 for x in bounds) and (
                enclosure_l1_distance <= 2 * sum(map(Fraction, bounds))
            )
    invalid_old, old_actions = _replay_metadata(old["result"])
    invalid_new, new_actions = _replay_metadata(new["result"])
    action_changes = [
        {"path": key, "archived": old_actions.get(key), "current": new_actions.get(key)}
        for key in sorted(old_actions.keys() | new_actions.keys())
        if key not in old_actions
        or key not in new_actions
        or old_actions[key] != new_actions[key]
    ]
    same = (
        same_status
        and not invalid_old
        and not invalid_new
        and not differences
        and not fields_changed
        and compatible is not False
    )
    return {
        "same_scientific_result": same,
        "same_status": same_status,
        "exact_result_equal": exact,
        "run_provenance_changes": provenance_changes,
        "probability_validity": {
            "archived_errors": invalid_old,
            "current_errors": invalid_new,
        },
        "action_changes": action_changes,
        "qualification_changed": old.get("qualification") != new.get("qualification"),
        "assessment": (
            "archived_and_current_probability_invalid"
            if invalid_old and invalid_new
            else "current_probability_invalid"
            if invalid_new
            else "historical_probability_invalid"
            if invalid_old
            else "status_changed"
            if not same_status
            else "different_results"
            if differences or compatible is False
            else "result_fields_changed"
            if fields_changed
            else "identical"
            if science_exact
            else "consistent_with_comparison_tolerances"
        ),
        "numeric_comparison": {
            "absolute_tolerance": abs_tol,
            "relative_tolerance": rel_tol,
            "loss_and_event_absolute_tolerance": 0,
            "maximum_absolute_difference": maximum,
            "largest_difference_at": largest_location,
        },
        **({"solver_diagnostic_changes": diagnostics} if diagnostics else {}),
        "pmf_comparisons": pmfs,
        "within_combined_certificates": compatible,
        "differing_outputs": sorted(differences)[:32],
        "changed_fields": sorted(fields_changed)[:32],
        "propagation_method_changes": method_changes,
        "additional_evidence_fields": sorted(added_context)[:32],
    }


def _action_text(action):
    if isinstance(action, bool):
        return "report nonzero" if action else "report zero"
    return "unavailable" if action is None else str(action)


def render_replay(doc):
    item = doc["replay"]
    detail = ""
    structure = doc.get("result", {}).get("structure", doc)
    if isinstance(structure, dict) and structure.get("explanation_status") not in (
        None,
        "COMPLETE",
        "NOT_REQUESTED",
    ):
        detail += (
            f"\nStructural result: {structure['status']}. "
            f"Requested explanation: {structure['explanation_status']}. "
            f"Overall requested task: {requested_status(doc)}."
        )
    if migration := item.get("request_migration"):
        detail += f"\nRequest migrated ({migration['reason']}). Original and current request identities are recorded in replay.request_migration."
    if item.get("source_update_contract"):
        detail += (
            "\nSource updates use the archived rc12 full-task numerical method. "
            "Its scope is recorded in replay.source_update_contract; "
            "fresh continuations require the current weight qualification."
        )
    origins = item.get("run_provenance_changes", {})
    if origins:
        newly_recorded, changed = [], []
        for scope, versions in origins.items():
            before, after = versions["archived"], versions["current"]
            if isinstance(before, dict) and isinstance(after, dict):
                if "producer" not in before and "producer" in after:
                    newly_recorded.append(scope)
                    after = {
                        key: value for key, value in after.items() if key != "producer"
                    }
            if before != after:
                changed.append(scope)
        if newly_recorded:
            detail += (
                "\nProducer details first recorded at "
                + ", ".join(newly_recorded)
                + "."
            )
        if changed:
            detail += "\nRun provenance changed at " + ", ".join(changed) + "."
        detail += (
            " See replay.run_provenance_changes for archived and current identities."
        )
    if changes := item.get("solver_diagnostic_changes"):
        detail += f"\n{sum(v['count'] for v in changes.values())} numerical solver indicators varied within the replay criterion. See replay.solver_diagnostic_changes for counts and magnitudes."
    if item["pmf_comparisons"]:
        detail += (
            "\nMaximum PMF total variation "
            + format(
                max(row["total_variation_distance"] for row in item["pmf_comparisons"]),
                ".6g",
            )
            + "."
        )
    validity = item.get("probability_validity", {})
    if any(validity.values()):
        for side, key in (
            ("Archived", "archived_errors"),
            ("Current", "current_errors"),
        ):
            for error in validity.get(key, []):
                detail += f"\n{side} posterior invalid at {error['path']} ({error['reason']})."
        detail += "\nTV covers only comparable valid distributions."
        detail += (
            "\nScientific actions changed."
            if item["action_changes"]
            else "\nScientific actions agree."
        )
    decisions = [
        change
        for change in item["action_changes"]
        if change["path"].endswith(".action")
    ]
    for change in decisions:
        scope = f" at {change['path']}" if len(decisions) > 1 else ""
        detail += (
            f"\nDecision changed{scope}: archived {_action_text(change['archived'])}, "
            f"current {_action_text(change['current'])}."
        )
    if item["within_combined_certificates"] is not None:
        detail += f"\nCompatible with the two posterior certificates: {item['within_combined_certificates']}."
    if item["differing_outputs"] or item["changed_fields"]:
        detail += (
            "\nChanged outputs: "
            + ", ".join((item["differing_outputs"] + item["changed_fields"])[:8])
            + "."
        )
    if "conditional_decisions" in item:
        comparison = item["conditional_decisions"]
        detail += "\nArchived and current conditional actions " + (
            "agree." if comparison["same_actions"] else "differ."
        )
        for label in ("archived", "current"):
            decision = comparison[label]
            detail += f"\n{label.capitalize()}: MAP {decision['map_actions']} ({decision['map_status']}), event {decision['feasible_actions']} ({decision['event_status']}), evidence {decision['evidence']}."
    migrated = item["assessment"] == "certification_backend_changed"
    comparison_text = (
        "No directly comparable posterior distribution was available."
        if migrated and not item["pmf_comparisons"]
        else f"Maximum numerical difference {item['numeric_comparison']['maximum_absolute_difference']:.6g}."
    )
    return (
        f"Scientific replay comparison: {item['assessment']}.\nArchived file fingerprints: "
        f"{'verified' if item['archived_checksums_present'] else 'not recorded'}.\n"
        f"Original status {item['original_status']}, current status {doc['status']}.\n"
        + comparison_text
        + detail
    )


def _legacy_clock_software(old):
    software = old.get("software") or {}
    return software.get("name") == "homological-observability" and re.fullmatch(
        r"2\.3\.0(?:rc[1-8]|\.?dev[0-9]+)", str(software.get("version"))
    )


def _legacy_enclosure(old):
    return old[
        "schema_name"
    ] == "homological-observability.enclosed-posterior" and _legacy_clock_software(old)


def _historical_enclosure_request(old, request):
    """Recover the clock used by the pre-rc9 enclosure backend after identity checks."""
    from ._clock_io import clock_value

    if not _legacy_enclosure(old):
        return request

    def restore_mask_times(q):
        record = q["record"]
        times = [
            clock_value(Fraction(str(t)))
            if isinstance(t, float) and Fraction(t) != Fraction(str(t))
            else t
            for t in record["times"]
        ]
        return (
            q if times == record["times"] else dict(q, record=dict(record, times=times))
        )

    if request.get("schema_version") == 3:
        return restore_mask_times(request)
    if (
        request.get("schema_version") != 2
        or request.get("certification", {}).get("method") != "enclosure"
    ):
        return request
    from .enclosure import named_enclosure_request

    spec = request["certification"]

    def numerical(q):
        return named_enclosure_request(
            {k: v for k, v in q.items() if k != "certification"}, spec
        )

    original_backend = numerical(request)
    if original_backend is None or _sha256(original_backend) != old.get(
        "certification", {}
    ).get("numerical_request_sha256"):
        raise ValueError(
            "archived named enclosure disagrees with its numerical request identity"
        )
    restored = restore_mask_times(request)
    if restored is request:
        return request
    backend = restore_mask_times(original_backend)
    # A switch between the two historical clocks can change which segments
    # a named request admits. Reproduce the verified finite experiment itself.
    if numerical(restored) != backend:
        return backend
    return restored


# Producer identity of the distributed 2.3.0rc12 candidate, commit 3b6e994.
# This registry distinguishes that numerical method from later repairs which
# retained the same version string. It is an archive interpretation, not a proof.
_RC12_SOURCE_PRODUCER = (
    "0c4f9b3a1342b5973ee82ca9abd0ab3194ebb5cc9a99f99e7b864af5cf38f4cd"
)
_RC12_SOURCE_METHOD = "rc12_full_task_numeric_source_update_v1"


def _rc12_source_update_scope(old, request, name, *, checksums_present):
    """Recover only source-update dependencies bound into a verified archive.

    A saved replay label must describe the same dependency set; it cannot add a
    source. Neither fresh requests nor a self-declared rc12 version activate it.
    """
    marker = old.get("replay", {}).get("source_update_contract")
    producer = old.get("producer", {})
    original = (
        old.get("software", {}).get("version") == "2.3.0rc12"
        and producer.get("name") == "homological-observability"
        and producer.get("version") == "2.3.0rc12"
        and producer.get("code_sha256") == _RC12_SOURCE_PRODUCER
    )
    if not original and marker is None:
        return {}, None
    if name not in {"marked-posterior", "marked-protocol-comparison", "onboard"}:
        if marker is not None:
            raise ValueError("archived source-update method does not match the task")
        return {}, None

    sources = {}

    def dependencies(task, result=None):
        """Follow executable inheritance, never qualification-history snapshots."""
        if not isinstance(task, dict):
            return
        entry = task.get("weights", {}).get("inheritance")
        if entry is None:
            return
        if not isinstance(entry, dict):
            raise ValueError("invalid archived source-update inheritance")
        source = entry.get("source_request")
        if (
            entry.get("version") != 1
            or not isinstance(source, dict)
            or entry.get("source_request_sha256") != _sha256(source)
        ):
            raise ValueError("invalid archived source-update binding")
        if (
            entry.get("relation") == {"status": "source_update"}
            and source.get("weights", {}).get("basis") == "prior"
        ):
            digest = entry["source_request_sha256"]
            sources.setdefault(digest, None)
            weights = task["weights"]
            mixture = (result or {}).get("mixture") or {}
            observed = mixture.get("conditioned_weights") or {}
            if (
                weights.get("basis") == "prior"
                and "definition" not in weights
                and "log_values" not in weights
                and "prior_values" in observed
            ):
                if observed["prior_values"] != weights["values"] or observed.get(
                    "source"
                ) != weights.get("source"):
                    raise ValueError("inherited prior differs from archived result")
                sources[digest] = {
                    "values": observed["prior_values"],
                    "source": observed["source"],
                }
        dependencies(source)

    if name == "onboard":
        mechanism = request.get("mechanism", {})
        dependencies(mechanism)
        child = old.get("result", {}).get("posterior")
        child_request = old.get("result", {}).get("posterior_request")
        entry = (child_request or {}).get("weights", {}).get("inheritance", {})
        if entry.get("relation") == {"status": "source_update"}:
            # This is the finite named bridge emitted by independent acquisition
            # onboarding. Do not discover authority by walking arbitrary results.
            acquisition = (child_request or {}).get("acquisition", {})
            if (
                not isinstance(child, dict)
                or child.get("schema_name")
                != "homological-observability.marked-posterior"
                or child.get("schema_version") != 1
                or child.get("request") != child_request
                or child.get("request_sha256") != _sha256(child_request)
                or child.get("producer") != producer
                or request.get("conditioned_weights") != "prior_for_new_record"
                or entry.get("source_request") != mechanism
                or acquisition.get("id") != request.get("acquisition_id")
                or acquisition.get("independent_given_model_of")
                != mechanism.get("acquisition", {}).get("id")
                or acquisition.get("parent_request_sha256") != _sha256(mechanism)
            ):
                raise ValueError("invalid archived source-update onboard bridge")
            dependencies(child_request, child["result"])
    else:
        dependencies(request, old.get("result"))
    if not sources and marker is None:
        return {}, None
    if not checksums_present:
        raise ValueError(
            "archived source-update interpretation requires saved checksums"
        )
    expected = {
        "version": 1,
        "method": _RC12_SOURCE_METHOD,
        "producer_code_sha256": _RC12_SOURCE_PRODUCER,
        "source_request_sha256": sorted(sources),
    }
    if marker is not None and (not sources or marker != expected):
        raise ValueError("archived source-update scope or method changed")
    if old.get("replay", {}).get("weight_contract") == "through_rc11":
        raise ValueError("conflicting archived weight interpretations")
    return sources, expected


def replay_run(source, output):
    from .critical_recovery import render_recovery, run_critical_request
    from .onboarding import render_onboard, run_onboard
    from .posterior import infer_target_posterior
    from .protocols import compare_recording_protocols
    from .record_io import render_record_result
    from .target_io import render_target_text, run_target_request

    source = Path(source).resolve()
    output = Path(output).resolve()
    if output.is_relative_to(source):
        raise ValueError("replay output must be outside the original run directory")
    names = ("request.json", "result.json", "report.txt")
    raw = {name: (source / name).read_bytes() for name in names}
    sums = {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()}
    checks = source / "checksums.json"
    if checks.exists() and any(
        json.loads(checks.read_bytes()).get(k) != s for k, s in sums.items()
    ):
        raise ValueError("archived content does not match the saved checksums")
    old = json.loads(raw["result.json"])
    request = json.loads(raw["request.json"])
    digest = _sha256(request)
    if digest != old.get("request_sha256") or digest != _sha256(old.get("request")):
        raise ValueError("saved request and result identify different tasks")
    tasks = {
        "enclosed-posterior": (infer_target_posterior, render_record_result),
        "critical-recovery": (run_critical_request, render_recovery),
        "target-task": (run_target_request, render_target_text),
        "channel-target": (run_target_request, render_target_text),
        "posterior": (infer_target_posterior, render_record_result),
        "marked-posterior": (infer_target_posterior, render_record_result),
        "recording-protocol-comparison": (
            compare_recording_protocols,
            render_record_result,
        ),
        "marked-protocol-comparison": (
            compare_recording_protocols,
            render_record_result,
        ),
        "onboard": (run_onboard, render_onboard),
    }
    name = old.get("schema_name", "").removeprefix("homological-observability.")
    if (
        old.get("schema_name") != "homological-observability." + name
        or type(old.get("schema_version")) is not int
        or old["schema_version"] != 1
    ):
        raise ValueError("unsupported archived task identity or result schema version")
    if name not in tasks:
        raise ValueError("unknown archived task kind")
    run, render = tasks[name]
    archived_request = request
    request = _historical_enclosure_request(old, archived_request)
    # An archive records which contract interpreted an unlabelled model weight.
    # Keep this mode local to replay; a fresh continuation uses the current contract.
    from ._marked_experiment import historical_source_updates, historical_weights

    version = str(old.get("software", {}).get("version", ""))
    rc = re.fullmatch(r"2\.3\.0rc(\d+)", version)
    historical = name in {
        "marked-posterior",
        "marked-protocol-comparison",
        "onboard",
    } and (
        bool(rc and int(rc[1]) <= 11)
        or old.get("replay", {}).get("weight_contract") == "through_rc11"
    )
    source_scope, source_contract = _rc12_source_update_scope(
        old, request, name, checksums_present=checks.exists()
    )
    from ._marked_experiment import historical_precision

    old_precision = (
        historical
        or bool(rc and int(rc[1]) == 12)
        or old.get("replay", {}).get("precision_contract") == "through_rc12"
    )
    precision_token = historical_precision.set(old_precision)
    token = historical_weights.set(historical)
    source_token = historical_source_updates.set(source_scope)
    try:
        new = run(request)
    finally:
        historical_source_updates.reset(source_token)
        historical_weights.reset(token)
        historical_precision.reset(precision_token)
    upgraded = (
        name == "marked-posterior"
        and request.get("schema_version") == 2
        and request.get("certification", {}).get("method") == "enclosure"
        and old["status"] == "UNSUPPORTED_CERTIFICATION"
        and old.get("certification", {}).get("status") == "UNSUPPORTED"
        and new["schema_name"] == "homological-observability.enclosed-posterior"
        and new.get("certification", {}).get("method") == "enclosure"
    )
    if (old["schema_name"] != new["schema_name"] and not upgraded) or old[
        "schema_version"
    ] != new["schema_version"]:
        raise ValueError("archived task kind or version does not match its request")
    executed_digest = _sha256(request)
    if new["request_sha256"] != executed_digest:
        from ._marked_experiment import canonical_continuation

        expected = canonical_continuation(request, new)
        if new["request_sha256"] != _sha256(expected) or new["request"] != expected:
            raise ValueError("the replayed task changed its normalized input identity")
    if _sha256(new["request"]) != new["request_sha256"]:
        raise ValueError("the replayed task has an inconsistent request identity")
    comparable = old
    migration = None
    if new["request_sha256"] != digest:
        migration = {
            "original_request_sha256": digest,
            "canonical_request_sha256": new["request_sha256"],
            "reason": (
                "historical_enclosure_decimal_clock"
                if request is not archived_request
                else "verified_evidence_binding"
            ),
        }
        comparable = dict(
            old, request=new["request"], request_sha256=new["request_sha256"]
        )
        if (
            request is not archived_request
            and archived_request.get("schema_version") == 2
        ):
            if request.get("schema_version") == 3:
                migration.update(
                    reason="historical_named_enclosure_projection",
                    original_named_request=archived_request,
                    original_numerical_request_sha256=old["certification"][
                        "numerical_request_sha256"
                    ],
                )
                comparable.pop("certification", None)
            else:
                # Both numerical request fingerprints were checked or derived
                # from the same verified finite experiment.
                cert = dict(
                    old["certification"],
                    numerical_request_sha256=new["certification"][
                        "numerical_request_sha256"
                    ],
                )
                comparable = dict(comparable, certification=cert)
    from ._comparison_provenance import producer_identity

    new.setdefault("producer", producer_identity())
    new["replay"] = {
        "original_files_sha256": sums,
        "original_software": old.get("software"),
        "original_producer": old.get("producer"),
        "original_status": old["status"],
        **_compare_science(comparable, new),
        **({"request_migration": migration} if migration else {}),
        "archived_checksums_present": checks.exists(),
    }
    if (
        new["schema_name"] == "homological-observability.critical-recovery"
        and request.get("operation") == "condition"
    ):

        def decision_summary(document):
            result = document["result"]
            event = result.get("bounded_decision", {})
            return {
                "map_actions": result.get("map_actions"),
                "map_status": result.get("map_status"),
                "event_action": event.get("action"),
                "feasible_actions": event.get("feasible_actions"),
                "event_status": event.get("action_status"),
                "evidence": document.get("qualification", {}).get("evidence"),
            }

        before, after = decision_summary(old), decision_summary(new)
        new["replay"]["conditional_decisions"] = {
            "archived": before,
            "current": after,
            "same_actions": all(
                before[k] == after[k]
                for k in ("map_actions", "event_action", "feasible_actions")
            ),
        }
    if historical:
        new["replay"]["weight_contract"] = "through_rc11"
    if old_precision:
        new["replay"]["precision_contract"] = "through_rc12"
    if source_contract is not None:
        new["replay"]["source_update_contract"] = source_contract
        for digest, prior in source_scope.items():
            if prior and (gaps := prior.get("roundoff")):
                diagnostics = new["replay"].setdefault("solver_diagnostic_changes", {})
                diagnostics[f"source_update.{digest}.values"] = {
                    "count": len(gaps),
                    "maximum_absolute_difference": max(gaps.values()),
                }
    if upgraded and not any(new["replay"]["probability_validity"].values()):
        new["replay"].update(
            assessment="certification_backend_changed",
            original_result_schema=old["schema_name"],
            current_result_schema=new["schema_name"],
        )
    write_task_archive(
        output, new["request"], new, render(new).rstrip() + "\n\n" + render_replay(new)
    )
    return new
