"""Public scientific tasks and their built-in, domain-specific backends."""

from __future__ import annotations

import json
from dataclasses import dataclass

from ._integer_io import parse_json_integer
from ._task_contract import TaskBackend


@dataclass(frozen=True)
class PreparedTask:
    """Immutable public request and its domain-specific execution plan."""

    backend: TaskBackend
    _encoded: str

    def request(self):
        return json.loads(self._encoded, parse_int=parse_json_integer)

    def run(self):
        return self.backend.execute(self.request())


# Format versions select an adapter here. Each backend validates scientific
# support and resource limits in its own domain before returning a result.
TASKS = {
    ("structure", 1): TaskBackend(
        "integer structure", "target_io:_integer_target", "global integer cochains"
    ),
    ("structure", 2): TaskBackend(
        "channel structure",
        "channels:run_channel_target",
        "reachable one-event substitutions",
    ),
    ("posterior", 1): TaskBackend(
        "finite record",
        "posterior:_lattice_posterior",
        "regular snapshots and signed readouts",
    ),
    ("posterior", 2): TaskBackend(
        "marked record",
        "marked_records:infer_marked_record",
        "finite directed channel processes",
    ),
    ("posterior", 3): TaskBackend(
        "Fourier posterior",
        "enclosure:solve_enclosure_request",
        "unit marks and ideal masks",
    ),
    ("compare", 1): TaskBackend(
        "protocol study",
        "protocols:_lattice_protocols",
        "recorded paths or simulated ensemble",
    ),
    ("compare", 2): TaskBackend(
        "marked protocols",
        "marked_records:compare_marked_protocols",
        "independently prepared future paths",
    ),
    ("critical", 1): TaskBackend(
        "critical recovery",
        "critical_recovery:_solve_critical",
        "explicit Abelian kernel and observed opportunities",
    ),
    ("onboard", 1): TaskBackend(
        "measurement", "onboarding:_measure", "declared input mapping and calibration"
    ),
}


def prepare_task(task, request):
    """Prepare a versioned request. Call the returned object's run() method to compute the result."""
    if not isinstance(request, dict):
        raise ValueError("a scientific request must be an object")
    version = request.get("schema_version")
    if isinstance(version, bool):
        raise ValueError("schema_version must be an integer")
    entry = TASKS.get((task, version))
    if entry is None:
        raise ValueError(f"unsupported {task} request schema_version {version!r}")
    if task == "posterior" and "certification" in request:
        entry = TaskBackend(
            "requested certification",
            "posterior:_requested_certification",
            "a finite estimate plus explicit certification assessment",
        )
    from fractions import Fraction
    from numbers import Integral

    from numpy import floating

    def scalar(value):
        if isinstance(value, Integral):
            return int(value)
        if isinstance(value, Fraction) and task == "critical":
            return str(value)
        if isinstance(value, floating):
            return float(value)
        raise TypeError("scientific requests must contain JSON values")

    def validate_keys(value):
        if isinstance(value, dict):
            if not all(isinstance(k, str) for k in value):
                raise ValueError(
                    "scientific request field names and labels must be strings"
                )
            for item in value.values():
                validate_keys(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                validate_keys(item)

    validate_keys(request)
    return PreparedTask(
        entry, json.dumps(request, ensure_ascii=False, allow_nan=False, default=scalar)
    )


def execute_request(task, request):
    return prepare_task(task, request).run()


def analyze_structure(request):
    """Run an integer or channel structure problem."""
    return execute_request("structure", request)


def infer_history(request):
    """Infer a history under the supplied model and evidence."""
    from .posterior import infer_target_posterior

    return infer_target_posterior(request)


def compare_observations(request):
    """Compare protocols on matched paths or plan observations on a new trajectory."""
    return execute_request("compare", request)


def recover_critical(request):
    """Recover a group-valued target in its critical environment."""
    return execute_request("critical", request)
