"""Preserve the acquisition clock and identify the information available in a state matrix."""

import math

from ._record_inputs import fields, number, text
from .channels import ChannelSupport
from .target_io import run_target_request


def onboard_matrix(request):
    fields(
        request,
        ("schema_version", "source", "model_input", "structure"),
        ("schema_version", "source", "model_input"),
        "matrix intake",
    )
    source = text(request["source"], "matrix provenance")
    if type(request["schema_version"]) is not int or request["schema_version"] != 1:
        raise ValueError("matrix intake uses schema_version 1")
    m = fields(
        request["model_input"],
        ("kind", "states", "matrix", "time_unit", "sampling_interval"),
        ("kind", "states", "matrix", "time_unit"),
        "upstream state matrix",
    )
    kind = m["kind"]
    states = m["states"]
    unit = text(m["time_unit"], "time unit")
    if kind not in ("transition_matrix", "row_generator"):
        raise ValueError("declare transition_matrix or row_generator")
    if (
        not isinstance(states, list)
        or not states
        or len(set(states)) != len(states)
        or any(not isinstance(s, str) or not s for s in states)
    ):
        raise ValueError("declare distinct state labels")
    matrix = m["matrix"]
    if not isinstance(matrix, list) or len(matrix) != len(states):
        raise ValueError("supply one matrix row per state")
    for i, row in enumerate(matrix):
        if not isinstance(row, list) or len(row) != len(states):
            raise ValueError("the state matrix must be square")
        values = [number(p, "matrix entry") for p in row]
        if kind == "transition_matrix":
            valid = min(values) >= 0 and math.isclose(
                math.fsum(values), 1, rel_tol=0, abs_tol=1e-12
            )
        else:
            valid = (
                all(p >= 0 for j, p in enumerate(values) if i != j)
                and values[i] <= 0
                and abs(math.fsum(values)) <= 1e-12 * max(1, -values[i])
            )
        if not valid:
            raise ValueError(
                "matrix row violates the declared probability or rate convention"
            )
    r = {
        "source": source,
        "model_kind": kind,
        "states": states,
        "time_unit": unit,
        "missing_inputs": [],
    }
    if kind == "transition_matrix":
        dt = number(m.get("sampling_interval"), "sampling interval")
        if dt <= 0:
            raise ValueError(
                "provide the positive sampling interval belonging to the transition matrix"
            )
        r["sampling_interval"] = dt
        r["meaning"] = "Transition probabilities between scheduled observations."
    elif "sampling_interval" in m:
        raise ValueError("a continuous-time generator uses inverse time units")
    else:
        r["meaning"] = "Aggregate directed state rates."
    if "structure" in request:
        task = request["structure"]
        if task.get("schema_version") == 2:
            graph = ChannelSupport.parse(task["model"])
            if set(graph.states) != set(states):
                raise ValueError(
                    "state labels of the supplied channel support differ from the matrix"
                )
        else:
            if set(task.get("model", {}).get("vertices", [])) != set(states):
                raise ValueError("structural task uses different state labels")
        r["structure"] = run_target_request(task)
    else:
        r["missing_inputs"].extend(
            [
                "physical channel identities and their source",
                "target and observed increments",
            ]
        )
    from .onboarding import _onboard_result

    return _onboard_result(
        request, "COMPLETE" if "structure" in r else "INPUTS_REQUIRED", r
    )
