"""Canonical bytes and transactional scientific run archives."""

import hashlib
import json
from pathlib import Path
from typing import Any

from ._integer_io import check_output_integers


def _sha256(value: Any) -> str:
    canonical = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def target_json(document: dict) -> str:
    from ._clock_io import result_json_with_clocks

    check_output_integers(document)
    wire = result_json_with_clocks(document)
    if wire is not None:
        return wire
    return (
        json.dumps(
            document, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2
        )
        + "\n"
    )


def check_new_directory(output):
    """Ensure a new archive has a directory ancestor before running its task."""
    path = Path(output)
    for parent in (path, *path.parents):
        try:
            parent.lstat()
        except (FileNotFoundError, NotADirectoryError):
            continue
        if parent == path:
            raise FileExistsError(
                f"output directory already exists; choose a new directory: {path}"
            )
        if not parent.is_dir():
            raise NotADirectoryError(f"output parent is not a directory: {parent}")
        return


def write_task_archive(output, request, document, report):
    """Write one replay instruction after the entire report, including any nested task."""
    from ._clock_io import request_json

    footer = (
        "\n\nFull inputs: request.json. Numerical results: result.json.\n"
        "Verify from this directory, choosing a fresh output directory:\n"
        "homological-observability replay . --output-dir ../replayed-run\n"
    )
    write_bundle(
        output,
        {
            "request.json": request_json(request),
            "result.json": target_json(document),
            "report.txt": report.rstrip() + footer,
        },
    )


def write_bundle(output, files):
    directory = Path(output)
    fingerprint = {
        k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in files.items()
    }
    files = {**files, "checksums.json": target_json(fingerprint)}
    directory.mkdir(parents=True, exist_ok=False)
    created = []
    try:
        for name, data in files.items():
            path = directory / name
            with path.open("x", encoding="utf-8", newline="") as f:
                created.append(path)
                f.write(data)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        if not any(directory.iterdir()):
            directory.rmdir()
        raise
