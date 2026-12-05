"""Map a measured trajectory or instrument symbols to an editable research task."""

from __future__ import annotations

import csv
import hashlib
import io
import math
from fractions import Fraction
from importlib import resources
from pathlib import Path

import numpy as np

from ._clock_io import clock_value, preserve_native_clocks, read_authored, same_schedule
from ._record_inputs import fields, marked_time, number, result_document, text
from ._task_contract import requested_status
from .model import _array


def _cell(row, column):
    try:
        return row[column]
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError(f"missing mapped column {column!r}") from error


def _measurement(value):
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError as error:
            raise ValueError(f"invalid measurement {value!r}") from error
    return number(value, "measurement")


_SECONDS = {
    "s": 1,
    "ms": Fraction(1, 1000),
    "us": Fraction(1, 10**6),
    "µs": Fraction(1, 10**6),
    "μs": Fraction(1, 10**6),
    "ns": Fraction(1, 10**9),
    "min": 60,
    "h": 3600,
}


def _tick(value):
    return marked_time(value, "acquisition time")


def _coordinate(value):
    return int(value) if value.denominator == 1 else float(value)


def _bound_times(exact, declared_origin):
    if not declared_origin and any(
        float(b) <= float(a) for a, b in zip(exact, exact[1:])
    ):
        return None
    return [clock_value(t) for t in exact]


def _bind_record(request, mechanism, ticks, unit, result, missing):
    model_unit = mechanism.get("time_unit")
    if model_unit is None and mechanism:
        missing.append("time unit of the calibrated mechanism")
    model_unit = model_unit or unit
    origin = marked_time(request.get("preparation_origin", 0), "preparation origin")
    scale = Fraction(1)
    if model_unit != unit:
        if unit not in _SECONDS or model_unit not in _SECONDS:
            missing.append(
                "conversion from the table clock to the calibrated mechanism clock"
            )
            scale = None
        else:
            scale = Fraction(_SECONDS[unit]) / _SECONDS[model_unit]
    draft = dict(mechanism, schema_version=2, time_unit=model_unit)
    if "destination" in request:
        if request.get("conditioned_weights") != "prior_for_new_record":
            raise ValueError(
                "a destination preparation requires an independent observation"
            )
        destination = fields(
            request["destination"], ("initial", "target", "query"), (), "new experiment"
        )
        draft.update(destination)
    draft.setdefault("source", request["source"])
    previous = draft.pop("record", {})
    observed = fields(
        request.get("observations", {}),
        ("counter", "exact_readout", "likelihoods"),
        (),
        "observations on the imported trajectory",
    )
    binding = request.get("template_observations")
    if binding not in (None, "reuse", "discard"):
        raise ValueError("template_observations must be reuse or discard")
    inherited = {
        k: v
        for k, v in previous.items()
        if k in ("counter", "exact_readout", "likelihoods")
    }
    if inherited and binding is None and inherited.keys() - observed.keys():
        missing.append(
            "bind earlier counts or likelihoods to this trajectory, or explicitly discard them"
        )
    record = dict(inherited) if binding == "reuse" else {}
    record.update(observed)
    if scale is not None:
        exact = [(t - origin) * scale for t in ticks]
        if exact[0] < 0:
            raise ValueError("observation precedes declared preparation")
        effective = _bound_times(exact, "preparation_origin" in request)
        if effective is None:
            missing.append(
                "a preparation origin allowing relative frame times to be resolved"
            )
        else:
            record["times"] = effective
        if (
            binding == "reuse"
            and "likelihoods" in inherited
            and "likelihoods" not in observed
            and not same_schedule(previous.get("times"), effective)
        ):
            missing.append(
                "frame likelihoods calibrated for the new observation schedule"
            )
    if "record" in result and "likelihoods" not in record:
        record["symbols"] = result["record"]["symbols"]
    if "symbols" not in record and "likelihoods" not in record:
        missing.append(
            "instrument symbol or calibrated observation model for the measured positions"
        )
    prior = draft.get("weights", {})
    weight_binding = request.get("conditioned_weights")
    if weight_binding not in (None, "same_record", "prior_for_new_record"):
        raise ValueError(
            "conditioned_weights must identify this record or a new independent record"
        )
    result["acquisition"] = {
        "table_source": request["source"],
        "model_source": mechanism.get("source"),
        "table_time_unit": unit,
        "model_time_unit": model_unit,
        "preparation_origin": request.get("preparation_origin", 0),
        "effective_times": record.get("times"),
        "used_observations": sorted(set(record) - {"times"}),
        "template_observations": binding,
        "conditioned_weights": weight_binding,
    }

    from ._artifacts import _sha256
    from ._marked_experiment import (
        UnresolvedSource,
        evidence_identity,
        extends_record,
        independent_acquisition,
        inherit_record_knowledge,
        model_prior,
        verified_identity,
    )

    identity = mechanism.get("acquisition", {})
    if not isinstance(identity, dict):
        raise ValueError("mechanism.acquisition must be a named acquisition object")
    previous_id = identity.get("id")
    new_id = (
        text(request["acquisition_id"], "acquisition_id")
        if "acquisition_id" in request
        else None
    )
    if previous_id is not None and weight_binding == "prior_for_new_record":
        if new_id is None or new_id == previous_id:
            missing.append(
                f"acquisition_id for this independent table, distinct from {previous_id!r}; set it on the onboard request"
            )
            return None
        draft["acquisition"] = independent_acquisition(
            new_id, previous_id, _sha256(mechanism)
        )
    elif new_id is not None and new_id != previous_id:
        if previous_id is not None and weight_binding == "same_record":
            missing.append(
                f"acquisition_id {previous_id!r} for same_record, or declare an independent acquisition"
            )
            return None
        if (
            previous_id is not None
            and prior.get("basis") == "conditioned_on_current_record"
        ):
            missing.append(
                "bind the conditioned model weights with prior_for_new_record before changing acquisition_id"
            )
            return None
        draft["acquisition"] = {"id": new_id}
    if weight_binding == "prior_for_new_record":
        source = dict(mechanism, schema_version=2, time_unit=model_unit)
        source.setdefault("source", request["source"])
        required = {"model", "initial", "target", "candidates", "query", "record"}
        if "likelihoods" not in previous:
            required.add("emissions")
        if (
            required - source.keys()
            or "times" not in previous
            or not {"likelihoods", "symbols"}.intersection(previous)
        ):
            missing.append("the complete source record and its calibrated mechanism")
            return None
        try:
            migration = inherit_record_knowledge(source, draft)
        except UnresolvedSource as error:
            result["source_evidence"] = {
                "status": error.status,
                "reason": error.reason,
                **error.details,
            }
            if error.status != "LIMIT_REACHED":
                missing.append(
                    "source observations and model knowledge consistent with each other"
                )
            return None
        if migration:
            result["acquisition"]["evidence_migration"] = migration.copy()
            if previous_id is not None:
                canonical_source = dict(
                    mechanism,
                    weights=dict(prior, evidence_sha256=migration["canonical_sha256"]),
                )
                draft["acquisition"]["parent_request_sha256"] = _sha256(
                    canonical_source
                )
    elif prior.get("basis") == "conditioned_on_current_record":
        if weight_binding is None:
            missing.append(
                "identify whether the calibrated model weights already use this trajectory"
            )
        else:
            if "qualification" in prior:
                from .weight_knowledge import (
                    knowledge_identity,
                    qualify_current_weights,
                )

                source = mechanism
                earlier = prior.get("source_record")
                if (
                    isinstance(earlier, dict)
                    and "times" in earlier
                    and earlier != previous
                    and extends_record(earlier, previous)
                ):
                    source = dict(mechanism, record=earlier)
                verdict = qualify_current_weights(source, transfer=False)
                if verdict["status"] not in ("VALID", "QUALIFIED"):
                    result["source_evidence"] = {
                        "status": verdict["status"],
                        "reason": verdict["reason"],
                    }
                    if verdict["status"] != "LIMIT_REACHED":
                        missing.append(
                            "source observations and model knowledge consistent with each other"
                        )
                    return None
                # The original signature remains bound to its archived payload;
                # candidate display order is handled by the qualified identity.
                if knowledge_identity(source) == knowledge_identity(
                    dict(draft, record=record)
                ):
                    draft["weights"] = dict(prior)
                    draft["record"] = record
                    return draft
                if extends_record(source["record"], record):
                    draft["weights"] = dict(prior, source_record=source["record"])
                    draft["record"] = record
                    return draft
            current = evidence_identity(draft, record)
            signature = prior.get("evidence_sha256")
            if signature:
                bound = (
                    verified_identity(mechanism, previous, signature)
                    if previous
                    else verified_identity(draft, record, signature)
                )
            else:
                bound = evidence_identity(mechanism, previous) if previous else None
            if bound == current and signature:
                draft["weights"] = dict(prior, evidence_sha256=current)
                if signature != current:
                    result["acquisition"]["evidence_migration"] = {
                        "original_sha256": signature,
                        "canonical_sha256": current,
                        "clock_interpretation": "exact-native-v1",
                    }
            if bound != current:
                if "prior_values" in prior:
                    import sys

                    if "prior_log_values" not in prior and any(
                        0 < w < sys.float_info.min
                        for w in prior["prior_values"].values()
                    ):
                        missing.append(
                            "original log model prior for the changed evidence"
                        )
                    else:
                        draft["weights"] = model_prior(
                            prior, prior["source"], original=True
                        )
                else:
                    source_record = prior.get("source_record", previous)
                    if (
                        signature
                        and isinstance(source_record, dict)
                        and "times" in record
                        and verified_identity(mechanism, source_record, signature)
                        and extends_record(source_record, record)
                    ):
                        draft["weights"] = dict(prior, source_record=source_record)
                    else:
                        missing.append(
                            "original model prior for the changed frame or counter evidence"
                        )

    draft["record"] = record
    return draft


def _onboard_result(request, status, result):
    if (
        "structure" in result
        and requested_status(result["structure"]) == "LIMIT_REACHED"
    ) or result.get("plateau_fit_status", {}).get("status") == "LIMIT_REACHED":
        status = "LIMIT_REACHED"
    return result_document("onboard", request, status, result)


def _structure_summary(result):
    if "structure" not in result:
        return []
    from .target_io import render_target_text

    task = result["structure"]
    return [
        "",
        f"Requested structural {task['operation']}: {task['status']}.",
        render_target_text(task).strip(),
    ]


def run_onboard(request):
    from .tasks import execute_request

    return execute_request("onboard", request)


def _measure(request):
    """Compute only what the mapped observations support and retain the input."""
    if isinstance(request, dict) and "model_input" in request:
        from ._upstream_model import onboard_matrix

        return onboard_matrix(request)
    fields(
        request,
        (
            "schema_version",
            "rows",
            "mapping",
            "adapter",
            "units",
            "source",
            "source_sha256",
            "preparation_origin",
            "template_observations",
            "destination",
            "conditioned_weights",
            "acquisition_id",
            "observations",
            "goal",
            "mechanism",
            "structure",
            "fit",
        ),
        ("schema_version", "rows", "mapping", "units", "source", "goal"),
        "onboard",
    )
    if type(request["schema_version"]) is not int or request["schema_version"] != 1:
        raise ValueError("onboard requests use schema_version 1")
    text(request["source"], "source and selection")
    goal = request["goal"]
    if goal not in ("displacement", "physical_count", "instrument_record"):
        raise ValueError("choose displacement, physical_count or instrument_record")
    mapping = fields(
        request["mapping"], ("time", "position", "symbol"), ("time",), "column mapping"
    )
    if any(
        isinstance(k, bool)
        or not isinstance(k, (str, int))
        or (isinstance(k, int) and k < 0)
        for k in mapping.values()
    ):
        raise ValueError("map fields to column names or nonnegative column indices")
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("map each field to its own column")
    units = fields(request["units"], ("time", "position"), ("time",), "units")
    time_unit = text(units["time"], "time unit")
    rows = _array(request["rows"], label="data rows")
    if not rows:
        raise ValueError("the input contains no observations")
    processing = None
    if "adapter" in request:
        if (
            request["adapter"] != "minflux_k28c"
            or mapping != {"time": 0, "position": 1}
            or units != {"time": "s", "position": "nm"}
        ):
            raise ValueError(
                "the MINFLUX K28C adapter returns time column 0 in seconds and position column 1 in nm"
            )
        from .applications.minflux import localizations

        rows, processing = localizations(rows)
    ticks = [_tick(_cell(row, mapping["time"])) for row in rows]
    if any(b <= a for a, b in zip(ticks, ticks[1:])):
        raise ValueError("each trajectory needs strictly increasing acquisition times")
    result = {
        "rows": len(rows),
        "time_unit": time_unit,
        "window": [_coordinate(ticks[0]), _coordinate(ticks[-1])],
        "elapsed": _coordinate(ticks[-1] - ticks[0]),
        "source": request["source"],
    }
    times = [_coordinate(t) for t in ticks]
    if any(
        marked_time(v, "time") != t or ("symbol" in mapping and Fraction(str(v)) != t)
        for v, t in zip(times, ticks)
    ):
        cells = [_cell(row, mapping["time"]) for row in rows]
        raw_ticks = [v if isinstance(v, str) else str(t) for v, t in zip(cells, ticks)]
        result["window"] = [raw_ticks[0], raw_ticks[-1]]
        result["record_clock"] = {
            "unit": time_unit,
            "origin": raw_ticks[0],
            "absolute_coordinates": raw_ticks,
            "times_basis": "elapsed_from_first_frame",
        }
        times = [clock_value(t - ticks[0]) for t in ticks]
    if processing is not None:
        result["processing"] = processing
    if "position" in mapping:
        pos_unit = text(units.get("position"), "position unit")
        raw_positions = [_cell(row, mapping["position"]) for row in rows]
        missing_positions = [
            i for i, v in enumerate(raw_positions) if v is None or v == ""
        ]
        if missing_positions:
            result["missing_position_rows"] = missing_positions
        pos = [None if v is None or v == "" else _measurement(v) for v in raw_positions]
        if pos[0] is not None and pos[-1] is not None:
            delta = pos[-1] - pos[0]
            if not math.isfinite(delta):
                raise ValueError("displacement exceeds the numeric range")
            result["measured_displacement"] = {
                "value": delta,
                "unit": pos_unit,
                "definition": "last minus first observed position",
            }
        if "fit" in request:
            _plateau_settings(request["fit"])
        if "fit" in request and not missing_positions:
            try:
                result["plateau_fit"] = _plateaus(
                    pos, request["fit"], pos_unit, author_method=processing is not None
                )
            except _PlateauFitUnavailable as exc:
                result["plateau_fit_status"] = exc.detail
            else:
                spacing = [b - a for a, b in zip(ticks, ticks[1:])]
                result["plateau_fit"]["frame_spacing_range"] = [
                    _coordinate(min(spacing)),
                    _coordinate(max(spacing)),
                ]
    elif "fit" in request or goal == "displacement":
        raise ValueError("a displacement or plateau fit requires a position column")
    if "symbol" in mapping:
        result["record"] = {
            "times": times,
            "symbols": [
                text(_cell(r, mapping["symbol"]), "instrument symbol") for r in rows
            ],
        }
    if "structure" in request:
        from .target_io import run_target_request

        result["structure"] = run_target_request(request["structure"])
    missing = []
    if goal == "displacement" and "measured_displacement" not in result:
        missing.append("both observed endpoint positions for the requested window")
    if "fit" in request and "plateau_fit" not in result:
        fit_status = result.get("plateau_fit_status", {})
        if fit_status.get("reason") == "insufficient_frames":
            missing.append(
                "at least three position samples for the requested plateau fit"
            )
        elif fit_status.get("status") != "LIMIT_REACHED":
            missing.append("complete position samples for the requested plateau fit")
    if goal in ("instrument_record", "physical_count"):
        mechanism = request.get("mechanism", {})
        if not isinstance(mechanism, dict):
            raise ValueError("mechanism must be a posterior request template")
        count_missing = []
        draft = _bind_record(
            request,
            mechanism,
            [marked_time(_cell(r, mapping["time"]), "frame time") for r in rows],
            time_unit,
            result,
            count_missing,
        )
        if draft is None:
            result["missing_inputs"] = missing + count_missing
            status = (
                "LIMIT_REACHED"
                if result.get("source_evidence", {}).get("status") == "LIMIT_REACHED"
                else "INPUTS_REQUIRED"
            )
            return _onboard_result(request, status, result)
        required = {
            "model": "directed physical event channels",
            "target": "physical target increments and units",
            "initial": "state preparation",
            "candidates": "candidate channel rates",
            "emissions": "instrument emission probabilities",
            "query": "target decision and loss",
        }
        if "likelihoods" in draft["record"]:
            required.pop("emissions")
        count_missing.extend(label for k, label in required.items() if k not in draft)
        result["posterior_request"] = draft
        if not count_missing:
            from .posterior import infer_target_posterior

            inferred = infer_target_posterior(draft)
            result["posterior"] = inferred
            status = inferred["status"]
            if missing:
                result["missing_inputs"] = missing
                if status == "COMPLETE":
                    status = "INPUTS_REQUIRED"
            return _onboard_result(request, status, result)
        missing.extend(count_missing)
    result["missing_inputs"] = missing
    return _onboard_result(
        request, "INPUTS_REQUIRED" if missing else "COMPLETE", result
    )


class _PlateauFitUnavailable(ValueError):
    """Valid fit request whose data or budget cannot support the optional fit."""

    def __init__(self, status, reason, frames, max_frames):
        self.detail = dict(
            status=status, reason=reason, frames=frames, max_frames=max_frames
        )
        super().__init__(reason)


def _plateau_settings(settings):
    fields(
        settings,
        ("penalty_factor", "min_step", "median_width", "max_frames"),
        (),
        "plateau fit",
    )
    limit = settings.get("max_frames", 4000)
    width = settings.get("median_width", 9)
    if (
        type(limit) is not int
        or limit < 1
        or type(width) is not int
        or width < 1
        or width % 2 != 1
    ):
        raise ValueError("invalid plateau frame budget or median width")
    factor = number(settings.get("penalty_factor", 12), "penalty factor")
    minimum = number(settings.get("min_step", 2), "minimum step in position units")
    if factor <= 0 or minimum < 0:
        raise ValueError("invalid plateau-fit thresholds")
    return limit, width, factor, minimum


def _plateaus(pos, settings, unit, *, author_method=False):
    limit, width, factor, minimum = _plateau_settings(settings)
    n = len(pos)
    if n < 3:
        raise _PlateauFitUnavailable("INPUTS_REQUIRED", "insufficient_frames", n, limit)
    if n > limit:
        raise _PlateauFitUnavailable("LIMIT_REACHED", "max_frames_exceeded", n, limit)
    # Translation removes loss of precision from a large absolute position origin.
    x = np.asarray(pos) - pos[0]
    penalty = factor * float(np.var(np.diff(x), ddof=1)) / 2
    sums = np.r_[0.0, np.cumsum(x)]
    squares = np.r_[0.0, np.cumsum(x * x)]
    best = np.full(n + 1, np.inf)
    best[0] = -penalty
    parent = np.zeros(n + 1, dtype=int)
    for j in range(1, n + 1):
        i = np.arange(j)
        sse = squares[j] - squares[i] - (sums[j] - sums[i]) ** 2 / (j - i)
        costs = best[:j] + np.maximum(0, sse) + penalty
        parent[j] = np.argmin(costs)
        best[j] = costs[parent[j]]
    levels = np.empty(n)
    end = n
    while end:
        start = parent[end]
        levels[start:end] = np.mean(x[start:end])
        end = start
    smoothed = levels.copy()
    for i in range(width, n - width):
        smoothed[i] = np.median(levels[i - width // 2 : i + width // 2 + 1])
    if author_method:
        # Preserve the deposited K28C analysis, including its global level merging.
        _, first = np.unique(smoothed, return_index=True)
        values = smoothed[np.sort(first)].copy()
        for i in np.flatnonzero(np.abs(np.diff(values)) < minimum):
            keep = (smoothed == values[i]) | (smoothed == values[i + 1])
            smoothed[keep] = np.mean(smoothed[keep])
            values[i : i + 2] = smoothed[keep][0]
    else:
        # Compare adjacent dwells in time; a later return to the same level is
        # a different dwell. Pool until every remaining step meets the cutoff.
        starts = np.r_[0, np.flatnonzero(np.diff(smoothed)) + 1]
        blocks = []
        for left, right in zip(starts, [*starts[1:], n]):
            blocks.append((left, right, smoothed[left]))
            while len(blocks) >= 2 and abs(blocks[-1][2] - blocks[-2][2]) < minimum:
                mid, end, b = blocks.pop()
                start, _, a = blocks.pop()
                blocks.append(
                    (start, end, (a * (mid - start) + b * (end - mid)) / (end - start))
                )
        for left, right, value in blocks:
            smoothed[left:right] = value
    jumps = np.diff(smoothed)
    return {
        "unit": unit,
        "median_width_frames": width,
        "minimum_step": minimum,
        "penalty_factor": factor,
        "net_fitted_displacement": float(smoothed[-1] - smoothed[0]),
        "positive_changes": int(np.sum(jumps > 0)),
        "negative_changes": int(np.sum(jumps < 0)),
        "change_frame_indices": (np.flatnonzero(jumps) + 1).tolist(),
    }


def onboard_file(path, settings):
    path = Path(path)
    data = path.read_bytes()
    if path.suffix.lower() == ".csv":
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
            raise ValueError("CSV column names must be distinct")
        rows = list(reader)
    elif path.suffix.lower() == ".npy":
        array = np.load(io.BytesIO(data), allow_pickle=False)
        if array.ndim != 2:
            raise ValueError("expected a two-dimensional NumPy array")
        rows = array.tolist()
    elif path.suffix.lower() == ".json":
        rows = read_authored(data, table_settings=settings)
    else:
        raise ValueError("supply CSV, JSON rows or a two-dimensional .npy array")
    return run_onboard(
        dict(settings, rows=rows, source_sha256=hashlib.sha256(data).hexdigest())
    )


def minflux_request():
    data = (
        resources.files("homological_observability")
        .joinpath("data", "examples", "minflux_k28c.npz")
        .read_bytes()
    )
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        rows = archive["raw"].tolist()
    return {
        "schema_version": 1,
        "source": "Jan Otto Wirth (2024), Zenodo v1, DOI 10.5281/zenodo.10718784, CC BY 4.0. First deposited K28C trace at 50 μM ATP. The measured axis is oriented along the net observed movement.",
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "adapter": "minflux_k28c",
        "rows": rows,
        "mapping": {"time": 0, "position": 1},
        "units": {"time": "s", "position": "nm"},
        "goal": "displacement",
        "fit": {"median_width": 9, "min_step": 2, "penalty_factor": 12},
    }


def render_onboard(doc):
    result = doc["result"]
    if "model_kind" in result:
        lines = [
            "Task: import model",
            f"Status: {doc['status']}",
            "Verdict: " + result["meaning"],
            result["source"],
        ]
        if "sampling_interval" in result:
            lines.append(
                f"Sampling interval: {result['sampling_interval']} {result['time_unit']}"
            )
        if "structure" in result:
            lines.append(
                "The structural calculation below uses the separately supplied event model and readouts. "
                "Only their state labels were matched to the matrix."
            )
        lines.extend(_structure_summary(result))
        if result["missing_inputs"]:
            lines.append("Supply " + ", ".join(result["missing_inputs"]) + ".")
        return "\n".join(lines) + "\n"

    def time_text(value):
        if isinstance(value, str) and "/" in value:
            return format(float(Fraction(value)), ".8g")
        return str(value) if isinstance(value, (int, str)) else format(value, ".8g")

    start, stop = map(time_text, result["window"])
    if start == stop and result["window"][0] != result["window"][1]:
        start, stop = map(str, result["window"])
    lines = [
        "Task: trajectory record",
        f"Status: {doc['status']}",
    ]
    minflux = doc["request"].get("adapter") == "minflux_k28c" and "processing" in result
    source = result.get("source_evidence")
    if source:
        if source["reason"] == "unresolved_source_model_weights":
            lines.append(
                "Verdict: The source calculation leaves the relative model weights "
                "unresolved for this independent acquisition."
            )
        elif source["reason"] == "derived_numeric_not_transfer_qualified":
            lines.append(
                "Verdict: The source weights are numerical estimates. Independent transfer requires a verified Bayes relation or a declared input assumption."
            )
        elif source["reason"] == "legacy_current_weights_unqualified":
            lines.append(
                "Verdict: Declare the origin of these archived weights or verify them against the original prior."
            )
        elif source["reason"] == "source_prior_bayes_relation_contradicted":
            lines.append(
                "Verdict: The supplied prior and source observation imply different posterior weights."
            )
        elif source["reason"] == "source_weight_consistency_not_certified":
            lines.append(
                "Verdict: The available witness cannot establish the supplied prior and posterior relation."
            )
        elif source["status"] == "LIMIT_REACHED":
            lines.append(
                "Verdict: The source analysis reached its numerical limit. Resolve the source posterior before using it for this acquisition."
            )
        elif source["reason"].startswith("impossible"):
            lines.append(
                "Verdict: The calibrated source models give the source observation zero probability."
            )
        else:
            lines.append(
                "Verdict: The model weights could not be bound to the current source observation."
            )
        if source["reason"] == "derived_numeric_not_transfer_qualified" or source.get(
            "can_adopt_numeric_weights"
        ):
            from ._marked_experiment import WEIGHT_ADOPTION_HINT

            lines.append(WEIGHT_ADOPTION_HINT)
        lines.append(f"Source evidence: {source['reason']}.")
    if "measured_displacement" in result:
        d = result["measured_displacement"]
        if minflux:
            label = "Displacement between the first and last retained localizations on the fitted motion axis"
        else:
            label = (
                "Change in the supplied position coordinate (last reading minus first)"
            )
        verdict = f"{label}: {d['value']:.8g} {d['unit']}."
        if (
            doc["request"].get("goal") == "physical_count"
            and "posterior" not in result
            and not source
        ):
            verdict += (
                " Inferring the requested physical count requires additional inputs."
            )
        lines.append("Verdict: " + verdict)
    elif "posterior" not in result and not source:
        lines.append("Verdict: The requested inference requires additional inputs.")
    if minflux:
        sample = f"Retained {result['rows']} localizations from {result['processing']['raw_rows']} input rows"
    else:
        unit = "frame" if result["rows"] == 1 else "frames"
        sample = f"Input record: {result['rows']} {unit}"
    lines.append(f"{sample}, window [{start}, {stop}] {result['time_unit']}.")
    if clock := result.get("record_clock"):
        lines.append(
            f"Elapsed {result['elapsed']} {clock['unit']}. Exact table coordinates are in record_clock.absolute_coordinates. "
            + (
                f"Exported frame times are relative to the first frame at {clock['origin']} {clock['unit']}; calibrated inference uses the declared preparation origin."
                if clock["times_basis"] == "elapsed_from_first_frame"
                else "Exact absolute strings require a resolvable preparation clock for inference."
            )
        )
    lines.extend(_structure_summary(result))
    if fit_status := result.get("plateau_fit_status"):
        if fit_status["reason"] == "insufficient_frames":
            detail = "At least three position samples are required."
        else:
            detail = (
                f"The {fit_status['frames']} position samples exceed max_frames="
                f"{fit_status['max_frames']}. Increase the fit budget to process this window."
            )
        lines.append(f"Requested plateau fit: {fit_status['status']}. {detail}")
    if "plateau_fit" in result:
        f = result["plateau_fit"]
        positive, negative = f["positive_changes"], f["negative_changes"]
        steps = f"{positive} forward step{'s' if positive != 1 else ''}, {negative} reverse step{'s' if negative != 1 else ''}"
        lines.append(
            f"Net displacement between the first and last fitted plateaus: {f['net_fitted_displacement']:.8g} {f['unit']} ({steps}, along the measured axis)."
        )
        if "frame_spacing_range" in f:
            lo, hi = map(time_text, f["frame_spacing_range"])
            unit = result["time_unit"]
            if lo == hi:
                spacing = f"Frame spacing at report precision: {lo} {unit}"
                if unit == "s":
                    spacing += f" ({float(lo) * 1000:.8g} ms)"
            else:
                spacing = f"Frame spacing {lo} to {hi} {unit}"
            lines.append(
                f"{spacing}. Median width "
                f"{f['median_width_frames']} frames, minimum fitted step {f['minimum_step']:g} "
                f"{f['unit']}, penalty factor {f['penalty_factor']:g}."
            )
            if f["negative_changes"] == 0:
                lines.append(
                    "No reverse step was resolved at this sampling and fit resolution."
                )
    if "posterior" in result:
        from .record_io import render_record_result

        if result.get("missing_inputs") or result.get("plateau_fit_status"):
            lines.append(
                f"Overall status: {doc['status']}. Physical count results follow."
            )
        lines.append(render_record_result(result["posterior"]).strip())
        info = result["acquisition"]
        lines.append(
            f"Observations used: {', '.join(info['used_observations'])}. Mechanism clock: {info['model_time_unit']}."
        )
    if result.get("missing_inputs"):
        if (
            doc["request"].get("goal") == "physical_count"
            and "posterior" not in result
            and "measured_displacement" in result
            and "instrument emission probabilities" in result["missing_inputs"]
        ):
            lines.append(
                "Positions measure displacement. To infer the requested physical count, supply the channel rates, target increments and calibration linking hidden states to these observations."
            )
        lines.append("Supply " + ", ".join(result["missing_inputs"]) + ".")
    if (
        "posterior_request" in result
        and "posterior" not in result
        and result.get("missing_inputs")
    ):
        lines.append(
            "Edit the original onboard request or CSV settings and run onboard again. "
            "Set preparation_origin there to bind the frames to the physical preparation. "
            "The calibrated posterior draft is in result.posterior_request."
            if "a preparation origin allowing relative frame times to be resolved"
            in result["missing_inputs"]
            else "Supply the missing calibration or observation bindings in the original onboard request or CSV settings, then run onboard again. Copy result.posterior_request to inspect the current posterior draft."
        )
    if (
        minflux
        and doc["request"].get("goal") == "displacement"
        and "measured_displacement" in result
    ):
        lines.append(
            "These localizations measure mechanical motion. Inferring ATP turnover on this trajectory "
            "also requires a chemical channel model and observations calibrated for that count."
        )
    lines.append(result["source"])
    return "\n".join(lines) + "\n"


def onboard_data(data, *, mapping, units, source, goal="displacement", **options):
    """Map in-memory rows, parallel named columns, or a two-dimensional NumPy array."""
    if isinstance(data, np.ndarray):
        if data.ndim != 2:
            raise ValueError("expected a two-dimensional data array")
        data = data.tolist()
    elif isinstance(data, dict):
        keys = list(data)
        if not keys or len({len(v) for v in data.values()}) != 1:
            raise ValueError("named columns must have equal length")
        data = [dict(zip(keys, values)) for values in zip(*(data[k] for k in keys))]
    from .channels import native_request

    return run_onboard(
        native_request(
            preserve_native_clocks(
                {
                    "schema_version": 1,
                    "rows": list(data),
                    "mapping": mapping,
                    "units": units,
                    "source": source,
                    "goal": goal,
                    **options,
                },
                onboard=True,
            )
        )
    )
