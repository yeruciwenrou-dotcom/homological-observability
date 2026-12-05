"""Scientific role metadata for tasks with native Python inputs or outputs."""

from dataclasses import dataclass
from functools import wraps
from importlib import import_module


@dataclass(frozen=True)
class TaskBackend:
    family: str
    implementation: object
    scope: str

    def execute(self, *args, **options):
        solve = self.implementation
        if isinstance(solve, str):
            module, name = solve.split(":")
            solve = getattr(import_module("." + module, __package__), name)
        return solve(*args, **options)


def requested_status(document):
    """Include an explicitly requested explanation in the task's completion state."""
    status = document["status"]
    if status == "COMPLETE" and document.get(
        "explanation_status", "NOT_REQUESTED"
    ) not in ("COMPLETE", "NOT_REQUESTED"):
        return "LIMIT_REACHED"
    return status


def native_task(family, evidence):
    """Preserve the native API and supply the same executable task to composition."""

    def bind(function):
        task = TaskBackend(family, function, evidence)

        @wraps(function)
        def execute(*args, **kwargs):
            return task.execute(*args, **kwargs)

        execute.scientific_task = task
        return execute

    return bind
