"""Editable examples, readable results and replay bundles for finite records."""

import json
import sysconfig
from importlib import resources
from pathlib import Path

from ._artifacts import target_json as target_json
from ._clock_io import preserve_native_clocks, read_authored, request_json
from .applications._dfr_data import dfr_model, load_dataset, rate_matrix
from .serialization import cochains_to_dict, model_to_dict

_INSTALLED_GUIDE = (
    Path(sysconfig.get_path("data"))
    / "share/homological-observability/docs/FINITE_RECORDS.md"
)
_CHECKOUT_GUIDE = Path(__file__).resolve().parents[2] / "docs/FINITE_RECORDS.md"
FINITE_RECORD_GUIDE = str(
    _INSTALLED_GUIDE if _INSTALLED_GUIDE.is_file() else _CHECKOUT_GUIDE
)


def recording_example(command, example):
    """Return an ordinary request suitable for editing and re-running."""
    contact = {
        ("posterior", "two-contact-gross"): "gross",
        ("posterior", "two-contact-signed"): "signed",
        ("compare-protocols", "two-contact"): "future",
    }
    if (command, example) in contact:
        filename = f"two_contact_{contact[command, example]}.json"
        return json.loads(
            resources.files("homological_observability")
            .joinpath("data", "examples", filename)
            .read_text(encoding="utf-8")
        )
    if example == "f1" and command == "posterior":
        data = json.loads(
            resources.files("homological_observability")
            .joinpath("data", "examples", "f1_channels.json")
            .read_text(encoding="utf-8")
        )
        return {
            "schema_version": 3,
            "source": data["model_source"]
            + " Quotient SHA-256 "
            + data["model_sha256"]
            + ".",
            "time_unit": "s",
            "target": "net hydrolysis minus synthesis",
            "initial": "uniform",
            "model": {
                "channels": data["channels"],
                "source_orbits": data["source_orbits"],
                "endpoint_potential": [-x for x in data["occupancy"]],
            },
            "record": {"times": data["times"], "state_masks": data["masks"]},
        }
    if example in ("noisy-double-dot", "double-dot"):
        from .applications.double_dot import example as double_dot_example

        return double_dot_example(command)
    if example == "kinesin" and command == "posterior":
        return json.loads(
            resources.files("homological_observability")
            .joinpath("data", "examples", "kinesin_record.json")
            .read_text(encoding="utf-8")
        )
    if example == "triangle":
        base = json.loads(
            resources.files("homological_observability")
            .joinpath("data", "examples", "triangle_record.json")
            .read_text(encoding="utf-8")
        )
        if command == "posterior":
            return base
        base.pop("record")
        base["model"]["readouts"] = [dict(base["target"], name="turn_counter")]
        base.update(
            horizon=1.0,
            protocols=[
                {"name": "endpoints", "snapshots": 2, "channels": []},
                {"name": "counted", "snapshots": 2, "channels": ["turn_counter"]},
            ],
            source={
                "kind": "simulate",
                "initial_distribution": {"a": 1, "b": 0, "c": 0},
                "trajectories": 32,
                "seed": 27,
            },
        )
        return base
    if example != "dfr":
        raise ValueError("example must be triangle or dfr")
    model, targets = dfr_model("w" if command == "posterior" else "w-on")
    q = rate_matrix()
    dataset = load_dataset()
    base = {
        "schema_version": 1,
        "model": model_to_dict(model),
        "target": cochains_to_dict(targets)[0],
        "time_unit": "model time",
        "target_unit": "turn",
        "rates": [
            {"from": u, "to": v, "rate": float(q[i, j])}
            for i, u in enumerate(model.vertices)
            for j, v in enumerate(model.vertices)
            if i != j and q[i, j] > 0
        ],
    }
    data = dataset["files"]
    if command == "posterior":
        row = data["natural-inputs-w.json"]["rows"][0]
        base["record"] = {
            "times": dataset["manifest"]["grid"],
            "states": row["snapshots"],
            "counts": row["readouts"],
        }
    else:
        base.update(
            horizon=dataset["manifest"]["grid"][-1],
            protocols=[
                {"name": name, "snapshots": 8, "channels": channels}
                for name, channels in [
                    ("snapshots", []),
                    ("with-W", ["W"]),
                    ("with-W-and-W_ON", ["W", "W_ON"]),
                ]
            ],
            source={
                "kind": "events",
                "name": "DFR natural " + dataset["manifest"]["dataset_id"],
                "trajectories": [
                    {k: p[k] for k in ("trajectory_id", "states", "times")}
                    for p in data["natural-events.json"]["rows"]
                ],
            },
        )
    return base


def load_record_request(path):
    return read_authored(Path(path).read_bytes())


def write_record_request(path, request):
    """Save an editable finite-record request with its exact acquisition clock."""
    native = preserve_native_clocks(request)
    Path(path).write_text(request_json(native), encoding="utf-8")


def _example_data_note(request):
    # Saved requests have no example flag. Match the observations themselves so
    # an edited trajectory cannot inherit the provenance of a bundled example.
    from .model import parse_model

    model_name = request["model"]["name"]
    key = "record" if "record" in request else "source"
    if model_name == "Six-state kinesin topology" and key == "record":
        reference = recording_example("posterior", "kinesin")
        note = "The endpoint states and cumulative M and A counts match the constructed six-state kinesin example."
    elif model_name == "DFR known-Q research application":
        command = "posterior" if key == "record" else "compare-protocols"
        reference = recording_example(command, "dfr")
        note = "These observations match the bundled simulated flashing-ratchet data."
        if request["target"] == reference["target"]:
            note += (
                " DeltaW counts signed crossings of a fixed cut with the potential ON minus "
                "those with it OFF. W sums the two counts."
            )
    else:
        return None
    if (
        request[key] == reference[key]
        and request["time_unit"] == reference["time_unit"]
        and request["model"] == model_to_dict(parse_model(reference["model"]))
    ):
        return note
    return None


def _graph_probability_text(value, indicator):
    if indicator > 0:
        if value <= indicator:
            return "near 0 (magnitude unresolved at this precision)"
        if 1.0 - value <= indicator:
            return "near 1 (remaining mass unresolved at this precision)"
    rendered = f"{value:.8g}"
    if value < 1 and rendered == "1":
        return f"1 minus {1 - value:.3g}"
    return rendered


def render_record_result(doc):
    from ._record_reports import _clock_text
    from ._scientific_result import bound_text, confidence_percent

    if doc.get("certification", {}).get("status") == "UNSUPPORTED":
        estimate = dict(doc)
        certification = estimate.pop("certification")
        estimate["status"] = certification["estimate_status"]
        lines = render_record_result(estimate).splitlines()
        for index, line in enumerate(lines):
            if line.startswith("Status: "):
                lines[index] = f"Status: {doc['status']}"
                if index + 1 < len(lines) and lines[index + 1].startswith("Verdict: "):
                    lines[index + 1] = "Estimate verdict: " + lines[index + 1][9:]
                lines[index + 1 : index + 1] = [
                    f"Enclosure unavailable: {certification['reason']}.",
                    f"Estimate status: {estimate['status']}.",
                ]
                break
        return "\n".join(lines) + "\n"
    r = doc["result"]
    if doc["schema_name"] == "homological-observability.enclosed-posterior":
        lines = [f"{r['target']} | {doc['status']}"]
        frames = doc["request"].get("record", {}).get("times", [])
        if frames:
            lines.append(
                f"Record through {_clock_text(frames[-1])} {doc['request']['time_unit']}."
            )
        masks = doc["request"].get("record", {}).get("state_masks")
        if (
            masks
            and "record_evidence_midpoint" in r
            and all(all(value == 1 for value in mask) for mask in masks)
        ):
            lines.append(
                "Every frame admits every state. The count probabilities therefore "
                "come from the model, preparation and elapsed time."
            )
        certified = r.get("unique_map_certified")
        if certified and "map_candidate" in r:
            decision = f"Certified most probable integer: {r['map_candidate']}."
            if r.get("map_probability_lower") is not None:
                lower = bound_text(r["map_probability_lower"], 8, upper=False)
                decision += f" Its probability is at least {lower}."
            lines.append(decision)
        if r.get("confidence_threshold_met") is not None:
            verdict = "met" if r["confidence_threshold_met"] else "not met"
            lines.append(
                f"The requested {confidence_percent(r['confidence'])} posterior probability "
                f"threshold for the leading count on this record is {verdict}."
            )
        elif r.get("total_variation_upper") is not None:
            lines.append(
                f"The bounds do not settle whether the leading count on this record "
                f"reaches the requested {confidence_percent(r['confidence'])} posterior probability."
            )
        if "map_probability" in r:
            value = r["map_candidate"]
            if "residue_pmf" in r:
                modulus = r["fourier_grid_size"]
                lines.append(
                    f"Estimated probability of residue {value % modulus} modulo {modulus}: {_graph_probability_text(r['map_probability'], 0)}. This class includes all counts congruent to {value}."
                )
            else:
                lines.append(
                    f"Fourier-grid estimate for integer {value}: probability {_graph_probability_text(r['map_probability'], 0)}."
                )
        if r.get("total_variation_upper") is not None:
            tv = f"Full posterior TV upper bound {bound_text(r['total_variation_upper'], 8)}"
            if r.get("requested_tv") is not None:
                tv += f", requested tolerance {r['requested_tv']:.8g}"
            lines.append(tv + ".")
        elif "conditional_alias_tv_upper" in r:
            lines.append(
                f"Conditional Fourier aliasing bound {bound_text(r['conditional_alias_tv_upper'], 6)}. Propagation is a floating-point estimate."
            )
        if "residue_pmf" in r:
            if certified:
                lines.append(
                    "The bounds identify which integer has the largest conditional "
                    "probability. Increase the Fourier grid to resolve the full "
                    "integer distribution at the requested precision."
                )
            else:
                lines.append(
                    f"The reported distribution is over residues modulo {r['fourier_grid_size']}. Increase the Fourier grid to distinguish integer counts."
                )
        if "reason" in r and r["reason"] != "integer_unresolved_on_fourier_grid":
            reasons = {
                "no_positive_rate_path_through_observations": "No positive-rate path in the supplied model fits all the observations.",
                "insufficient_record_evidence": "The calculation could not bound the record probability away from zero. "
                "Its compatibility with the model remains unresolved at this precision.",
                "time_budget_exhausted": "The time budget expired before the calculation finished.",
                "grid_too_small_for_endpoint_span": "The Fourier grid is too small for the range of endpoint contributions.",
                "marked_matrix_or_frequency_budget": "The model or Fourier grid exceeds the solver's size limits.",
                "requested_posterior_accuracy_not_reached": "The full conditional distribution has yet to meet the requested accuracy.",
                "exact_uniform_preparation_required": "This calculation requires a uniform initial distribution.",
                "ideal_zero_one_likelihoods_required": "This calculation requires observations that exactly admit or exclude each state.",
                "one_unit_clock_marks_required": "This calculation requires each channel to contribute -1, 0, or +1 to the clock.",
                "observation_breaks_quotient_symmetry_original_process_required": "The observed states distinguish members of a symmetry group merged by this model. "
                "Use the original states to condition on these readings.",
            }
            lines.append(reasons.get(r["reason"], r["reason"].replace("_", " ")))
        lines.append(doc["request"]["source"])
        return "\n".join(lines) + "\n"
    if doc["schema_name"] in (
        "homological-observability.marked-posterior",
        "homological-observability.marked-protocol-comparison",
    ):
        from ._record_reports import render_marked

        return render_marked(doc)
    unit = doc["request"]["target_unit"]
    target_name = r["target"]
    label = target_name if target_name == unit else f"{target_name} ({unit})"
    lines = [f"Target: {label}", f"Status: {doc['status']}"]
    if "outcome" in r:
        record = doc["request"]["record"]
        states, times = record["states"], record["times"]
        clock_unit = doc["request"]["time_unit"]
        if len(times) == 1:
            lines.append(
                f"One noiseless state reading: {states[0]} at {_clock_text(times[0])} {clock_unit}."
            )
        else:
            lines.append(
                f"{len(states)} noiseless state readings, from {states[0]} at {_clock_text(times[0])} {clock_unit} "
                f"to {states[-1]} at {_clock_text(times[-1])} {clock_unit}."
            )
            if 2 < len(states) <= 6:
                readings = ", ".join(
                    f"{state} at {_clock_text(t)}"
                    for state, t in zip(states, times, strict=True)
                )
                lines.append(f"Recorded states and times ({clock_unit}): {readings}.")
        if record["counts"]:
            counts = ", ".join(
                f"{name}={value}" for name, value in record["counts"].items()
            )
            lines.append(f"Exact cumulative counts: {counts}.")
        else:
            lines.append("No cumulative counter was read.")
        meaning = {
            "NUMERICAL_POSTERIOR": "Probabilities estimated from the rates and the observed record.",
            "EXACT": (
                "A single snapshot spans zero time, so no net crossings accumulated over the recorded interval."
                if len(times) == 1
                else "The endpoints and recorded counts determine the target exactly, independently of rates."
            ),
        }
        lines.append(
            meaning.get(
                r["outcome"], "Record: " + r["outcome"].replace("_", " ").lower()
            )
        )
        support = r["target_support"]
        if support and support["step"] != 0:
            lines.append(f"Integer support: {support['offset']} + {support['step']} Z")
            if support["step"] == 1:
                lines.append("Every integer count is compatible with these readings.")
            elif support["step"] == 2:
                parity = "even" if support["offset"] == 0 else "odd"
                lines.append(
                    f"Only {parity} integer counts are compatible with these readings."
                )
        if r["map_risk"] is not None:
            candidates = ", ".join(str(v) for v in r["map_candidates"])
            if r["outcome"] == "EXACT":
                label = "Exact target"
            elif len(r["map_candidates"]) > 1:
                label = "Possible most-probable targets at this precision"
            else:
                label = "Most probable target"
            lines.append(f"{label}: {candidates} {unit}")
            indicator = r["diagnostics"].get("conditional_error_indicator", 0.0)
            risk_label = "Estimated minimum" if indicator else "Minimum"
            lines.append(
                f"{risk_label} probability of a wrong integer given this record: "
                + _graph_probability_text(r["map_risk"], indicator)
                + "."
            )
            if r["outcome"] == "NUMERICAL_POSTERIOR":
                top = sorted(r["pmf"], key=lambda item: -item["probability"])[:5]
                resolved = [item for item in top if item["probability"] > indicator]
                if resolved:
                    lines.append(
                        "Leading probabilities: "
                        + ", ".join(
                            f"P({item['value']})={_graph_probability_text(item['probability'], indicator)}"
                            for item in resolved
                        )
                    )
                if len(resolved) < len(top):
                    lines.append(
                        "Smaller estimated probabilities lie within the numerical error indicator. Their ordering is unresolved."
                    )
            for name, value in r["set_probabilities"].items():
                lines.append(f"P({name}) = {_graph_probability_text(value, indicator)}")
            if indicator:
                lines.append(
                    f"Absolute numerical error indicator for these probabilities: {indicator:.3g} "
                    "(floating-point diagnostic)."
                )
        reason = r["diagnostics"].get("reason")
        # Rates and rank have their own instructions below.
        if reason and doc["status"] not in ("RATES_REQUIRED", "UNSUPPORTED_RANK"):
            reason_text = {
                "fourier_grid_budget": "The Fourier grid exceeds a size limit. Check limits.max_grid_points and limits.max_matrix_entries in the request.",
                "rate_matrix_budget": "The rate matrix exceeds limits.max_matrix_entries.",
                "nonzero_count_at_zero_duration": "A record with zero duration has a nonzero count. Check the observation times and the recorded counts.",
                "record_outside_integer_image": "The recorded counts fall outside the integer image of the model's readouts.",
                "matrix_exponential_failed": "The matrix exponential calculation failed for this sampling interval.",
                "nonfinite_matrix_exponential": "The matrix exponential produced nonfinite entries.",
                "stiff_window_exceeds_numerical_range": "The rates and sampling interval place this window outside the solver's numerical range.",
                "snapshot_endpoint_mass_unresolved": "The probability of the observed endpoint pair is unresolved at this precision.",
                "tilted_endpoint_mass_unresolved": "The tilted transition calculation could not resolve the endpoint weight.",
                "snapshot_conditioning_below_precision": "The probability of the observed snapshots falls below the working precision.",
                "bridge_characteristic_precision": "The conditional Fourier calculation reached its precision limit.",
                "nonfinite_probability_mass": "The computed probability mass has a nonfinite value.",
                "posterior_error_budget_exceeded": "The numerical error indicator exceeds the requested posterior precision.",
                "cumulative_count_below_precision": "The probability of the recorded counts falls below the working precision.",
                "cooperative_seconds": "The exact integer calculation reached its time limit.",
                "integer_bits": "The exact integer calculation reached its bit-length limit.",
                "matrix_entries": "The exact integer calculation reached its matrix-size limit.",
            }
            lines.append(reason_text.get(reason, "Reason: " + reason.replace("_", " ")))
        if doc["status"] in ("RATES_REQUIRED", "UNSUPPORTED_RANK"):
            lines.append(
                "This record satisfies the integer constraints. "
                "Use the integer support above to identify its possible target values."
            )
            if doc["status"] == "RATES_REQUIRED":
                lines.extend(
                    [
                        "To estimate probabilities, supply a finite positive rate for "
                        "each direction of every support edge.",
                        "In 'rates', use the model's state labels for 'from' and 'to'. "
                        f"Give each 'rate' in inverse units of {doc['request']['time_unit']!r}.",
                    ]
                )
                section = "use-your-own-model"
            else:
                lines.append(
                    "The target and all observed counters have effective joint rank "
                    f"{r['joint_rank']}. The numerical solver supports rank up to 2."
                )
                section = "interpreting-a-posterior"
            lines.append(f"Finite-record guide: {FINITE_RECORD_GUIDE}#{section}")
        if "failed_count_constraint" in r:
            failed = r["failed_count_constraint"]
            rule = f"a multiple of {failed['modulus']}" if failed["modulus"] else "zero"
            lines.append(
                f"Integer constraint on corrected counts: weights {failed['weights']} give {failed['observed']}; expected {rule}."
            )

    else:
        lines.extend(
            [
                f"Paired trajectories: {len(r['trajectory_ids'])} ({r['sample_kind']})",
                "Each risk averages the model's conditional probability of a wrong integer "
                "over the records produced by this protocol.",
                f"Risk differences use protocol minus baseline ({r['baseline']}).",
            ]
        )
        if r["sample_kind"] == "independent_simulation":
            lines.append(
                "Sampling coverage is per comparison, conditional on the numerical risk estimates."
            )
        else:
            lines.append("Risk differences describe this fixed set of event paths.")
        threshold = doc["request"].get("risk_threshold")
        if threshold is not None:
            lines.append(f"Threshold for the sample mean risk: {threshold}")
        if doc["status"] == "PARTIAL":
            lines.append(
                "The sample mean risk bounds include all trajectories, with [0, 1] "
                "for each unresolved risk."
            )
        for p in r["protocols"]:
            risk = p["mean_risk"]
            diff = p["mean_risk_difference"]
            mean = (
                f"{risk:.4%}"
                if risk is not None
                else f"bounds {json.dumps(p['mean_risk_bounds'])}"
            )
            if risk is not None and 0 < risk < 1e-6:
                mean = f"{100 * risk:.4g}%"
            if (
                risk is not None
                and p["mean_risk_bounds"][0] == 0 < p["mean_risk_bounds"][1]
            ):
                mean = f"unresolved from zero within the numerical range {json.dumps(p['mean_risk_bounds'])} (probability units)"
            baseline = p["name"] == r["baseline"]
            label = p["name"] + (" (baseline)" if baseline else "")
            description = ""
            if not baseline:
                bounds = p["paired_difference_bounds"]
                if diff is None or (
                    bounds[0] <= 0 <= bounds[1] and bounds[0] < bounds[1]
                ):
                    description = f", risk difference unresolved within bounds {json.dumps(bounds)}"
                elif diff == 0:
                    description = ", equal mean risk on these paths"
                else:
                    direction = "reduced" if diff < 0 else "increased"
                    magnitude = 100 * abs(diff)
                    points = (
                        f"{magnitude:.3g}" if magnitude < 0.001 else f"{magnitude:.3f}"
                    )
                    description = f", risk {direction} by {points} percentage points on these paths"
            n = p["counters_per_record"]
            snaps = p["snapshots_per_record"]
            lines.append(
                f"{label}: risk {mean}{description}, {snaps} snapshot{'s' if snaps != 1 else ''}, "
                f"{n} counter{'s' if n != 1 else ''}, {p['mean_encoded_bytes']:.1f} mean bytes, "
                f"conditional risk computed on {p['resolved']}/{p['trajectories']} paths"
            )
            interval = p.get("expected_difference_interval_95")
            if interval is not None:
                lines.append(
                    "  95% Hoeffding sampling interval for the expected risk difference "
                    f"(risk units): {json.dumps(interval)}"
                )
            threshold_status = p.get("sample_risk_threshold_status")
            if threshold_status is not None:
                lines.append(
                    f"  Sample mean risk bounds {json.dumps(p['mean_risk_bounds'])}: {threshold_status}"
                )
    if note := _example_data_note(doc["request"]):
        lines.append(note)
    lines.append(f"Replay request SHA-256: {doc['request_sha256']}")
    return "\n".join(lines) + "\n"


def print_record_result(doc, *, file=None):
    """Print a record report, escaping characters a redirected stream cannot encode."""
    from ._console import write_console

    write_console(render_record_result(doc), file=file)


def write_record_bundle(doc, output, command):
    from ._artifacts import write_task_archive

    write_task_archive(output, doc["request"], doc, render_record_result(doc))
