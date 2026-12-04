"""Access to versioned machine-readable package schemas."""

from __future__ import annotations

import json
from importlib import resources
from typing import Any


def _load_schema(name: str) -> dict[str, Any]:
    resource = resources.files("homological_observability").joinpath("schemas", name)
    payload = json.loads(resource.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise AssertionError(f"the bundled {name} schema must be a JSON object")
    return payload


def _versioned_schema(
    name: str, version: int | None, latest: int, previous: int
) -> dict[str, Any]:
    if version is None:
        version = latest
    if type(version) is not int or version not in (previous, latest):
        raise ValueError(f"{name} schema version must be {previous} or {latest}")
    suffix = "" if version == latest else f"-v{version}"
    return _load_schema(f"{name}{suffix}.schema.json")


def load_analysis_schema(*, version: int | None = None) -> dict[str, Any]:
    """Load a fresh copy of the bundled analysis-result JSON Schema."""

    if type(version) is int and version == 4:
        return _load_schema("analysis-generators.schema.json")
    return _versioned_schema("analysis", version, latest=3, previous=2)


def load_model_schema(*, version: int | None = None) -> dict[str, Any]:
    """Load a fresh copy of the bundled model-input JSON Schema."""

    return _versioned_schema("model", version, latest=2, previous=1)


def load_examples_schema() -> dict[str, Any]:
    """Load a fresh copy of the bundled example-registry JSON Schema."""

    return _load_schema("examples.schema.json")


def load_reproduction_schema() -> dict[str, Any]:
    """Load a fresh copy of the bundled reproduction-result JSON Schema."""

    return _load_schema("reproduction.schema.json")


def load_error_schema() -> dict[str, Any]:
    """Load a fresh copy of the bundled controlled-error JSON Schema."""

    return _load_schema("error.schema.json")


def load_critical_model_schema() -> dict[str, Any]:
    """Load a fresh copy of the bundled critical-model JSON Schema."""

    return _load_schema("critical-model.schema.json")


def load_critical_experiment_schema() -> dict[str, Any]:
    """Load a fresh copy of the bundled critical-experiment JSON Schema."""

    return _load_schema("critical-experiment.schema.json")


def load_study_schema(*, version: int | None = None) -> dict[str, Any]:
    """Load the authored configuration-study JSON Schema."""

    return _versioned_schema("study", version, latest=2, previous=1)


def load_comparison_schema(*, version: int | None = None) -> dict[str, Any]:
    """Load the configuration-comparison result JSON Schema."""

    if type(version) is int and version == 3:
        return _load_schema("comparison-generators.schema.json")
    return _versioned_schema("comparison", version, latest=2, previous=1)


def load_target_request_schema() -> dict[str, Any]:
    """Load the target-task request v1 schema."""
    return _load_schema("target-request.schema.json")


def load_target_task_schema() -> dict[str, Any]:
    """Load the target-task result v1 schema."""
    return _load_schema("target-task.schema.json")


def load_posterior_request_schema() -> dict[str, Any]:
    """Load the standalone posterior-request v1 JSON Schema."""
    return _load_schema("posterior-request.schema.json")


def load_posterior_schema() -> dict[str, Any]:
    """Load the standalone posterior v1 JSON Schema."""
    return _load_schema("posterior.schema.json")


def load_protocol_request_schema() -> dict[str, Any]:
    """Load the standalone protocol-request v1 JSON Schema."""
    return _load_schema("protocol-request.schema.json")


def load_protocol_comparison_schema() -> dict[str, Any]:
    """Load the standalone protocol-comparison v1 JSON Schema."""
    return _load_schema("protocol-comparison.schema.json")


def load_task_schema(task: str, *, document: str = "result") -> dict[str, Any]:
    """Load a standalone Draft 2020-12 request or result schema for a 2.3 task."""
    schemas = _load_schema("research-tasks.schema.json")
    key = f"{task}-{document}"
    if key not in schemas["$defs"] or document not in ("request", "result"):
        raise ValueError("unknown task or schema document")
    return {
        "$schema": schemas["$schema"],
        **schemas["$defs"][key],
        "$defs": {
            k: v
            for k, v in schemas["$defs"].items()
            if k.endswith("-request")
            or k
            in (
                "consistent-execution",
                "exact-conditional-interval",
                "task-replay",
                "marked-weights",
                "weight-definition",
                "inherited-weights",
                "current-weight-qualification",
            )
        },
    }
