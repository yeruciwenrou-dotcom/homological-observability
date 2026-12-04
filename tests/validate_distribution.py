#!/usr/bin/env python3
"""Build and smoke-test wheel and sdist outside the repository tree."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import venv
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


def environment_python(environment: Path) -> Path:
    if os.name == "nt":
        return environment / "Scripts" / "python.exe"
    return environment / "bin" / "python"


def check_installed_guides(share: Path) -> int:
    """Walk the installed reading paths and check each target against this revision."""
    if not (share / "PAPER_MAP.md").is_file():
        raise AssertionError(f"missing installed paper map in {share}")
    checked = 0
    for page in sorted(share.rglob("*.md")):
        for target in re.findall(
            r"!?\[[^]]*\]\(([^)]+)\)", page.read_text(encoding="utf-8")
        ):
            if "://" in target or target.startswith(("#", "mailto:")):
                continue
            path = (page.parent / target.partition("#")[0]).resolve()
            expected = ROOT / path.relative_to(share.resolve())
            if not path.exists() or (
                path.is_file() and path.read_bytes() != expected.read_bytes()
            ):
                raise AssertionError(
                    f"missing or changed target in {page.name}: {target}"
                )
            checked += 1
    return checked


def check_biased_ring(finite, run_directory: Path) -> None:
    """Check an installed CLI on a user-defined ring against independent Poisson counts."""
    states = ["rest", "load", "turn", "release", "reset"]
    edges = list(zip(states, states[1:] + states[:1]))
    forward, backward, duration = 3.0, 1.0, 1.25
    request = {
        "schema_version": 1,
        "time_unit": "s",
        "target_unit": "turn",
        "model": {
            "schema_version": 2,
            "name": "Biased five-state ring",
            "vertices": states,
            "edges": edges,
        },
        "rates": [
            {"from": u, "to": v, "rate": rate}
            for a, b in edges
            for u, v, rate in ((a, b, forward), (b, a, backward))
        ],
        "target": {
            "name": "net turns",
            "coefficients": [{"edge": [states[-1], states[0]], "coefficient": 1}],
        },
        "record": {
            "times": [0, duration],
            "states": [states[3], states[1]],
            "counts": {},
        },
    }
    path = run_directory / "biased-ring.json"
    path.write_text(json.dumps(request), encoding="utf-8")
    result = finite("posterior", path.name)["result"]

    def poisson_masses(mean):
        # At the larger mean (3.75), the omitted upper tail is below 1e-35.
        return [math.exp(-mean) * mean**k / math.factorial(k) for k in range(48)]

    # The net displacement joining these endpoints is -2 + 5 * seam crossings.
    counts = {}
    plus = poisson_masses(forward * duration)
    minus = poisson_masses(backward * duration)
    for f, p in enumerate(plus):
        for b, q in enumerate(minus):
            wraps, remainder = divmod(f - b + 2, len(states))
            if remainder == 0:
                counts[wraps] = counts.get(wraps, 0.0) + p * q
    endpoint_probability = math.fsum(counts.values())
    reference = {z: p / endpoint_probability for z, p in counts.items()}
    observed = {row["value"]: row["probability"] for row in result["pmf"]}
    error = math.fsum(
        abs(observed.get(z, 0.0) - reference.get(z, 0.0))
        for z in observed.keys() | reference.keys()
    )
    if error > 1e-9 or result["map_candidates"] != [1]:
        raise AssertionError(
            "installed posterior disagrees with the biased-ring winding law"
        )
    if abs(result["map_risk"] - (1 - reference[1])) > 1e-9:
        raise AssertionError(
            "installed biased-ring MAP risk differs from the Poisson reference"
        )
    record_probability = math.exp(result["diagnostics"]["log_record_probability"])
    if abs(record_probability - endpoint_probability) > 1e-10:
        raise AssertionError(
            "installed biased-ring endpoint probability differs from the reference"
        )


def smoke_artifact(
    artifact: Path,
    workspace: Path,
    *,
    dependency_mode: str,
    evidence_dir: Path | None,
    upgrade_from: str | None = None,
) -> None:
    label = "wheel" if artifact.suffix == ".whl" else "sdist"
    environment = workspace / f"{label}-environment"
    run_directory = workspace / f"{label}-run"
    output_directory = run_directory / "evidence"
    run_directory.mkdir()
    venv.EnvBuilder(with_pip=True).create(environment)
    python = environment_python(environment)
    constraints = (
        ["--constraint", str(ROOT / "requirements.txt")]
        if dependency_mode == "locked"
        else []
    )
    old_result = None
    if upgrade_from is not None:
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                *constraints,
                f"homological-observability=={upgrade_from}",
            ],
            check=True,
            cwd=run_directory,
        )
        previous = subprocess.run(
            [
                str(python),
                "-c",
                "import json; import homological_observability as h; "
                "print(json.dumps(h.analysis_to_dict(h.analyze_model(h.load_example('wedge-c3-c5')))))",
            ],
            check=True,
            cwd=run_directory,
            capture_output=True,
            text=True,
        )
        old_result = json.loads(previous.stdout)
        if old_result["software"]["version"] != upgrade_from:
            raise AssertionError("upgrade baseline imported the wrong software")
        (run_directory / "old-model.json").write_text(
            json.dumps(old_result["model"]), encoding="utf-8"
        )
    subprocess.run(
        [str(python), "-m", "pip", "install", "--upgrade", *constraints, str(artifact)],
        check=True,
        cwd=run_directory,
    )
    subprocess.run([str(python), "-m", "pip", "check"], check=True, cwd=run_directory)
    check_installed_guides(environment / "share" / "homological-observability")
    identity = subprocess.run(
        [
            str(python),
            "-c",
            "import json, platform; from importlib import metadata; import homological_observability as h; "
            "versions=[d.version for d in metadata.distributions() if d.metadata['Name']=='homological-observability']; "
            "assert versions == [h.__version__], versions; "
            "print(json.dumps({'version':h.__version__, 'python':platform.python_version(), 'platform':platform.platform(), 'import_path':h.__file__}))",
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    identity = json.loads(identity.stdout)
    expected_version = tomllib.loads(
        (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]["version"]
    if identity["version"] != expected_version:
        raise AssertionError("installed candidate version differs from source metadata")
    resolved = subprocess.run(
        [str(python), "-m", "pip", "freeze", "--all"],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    ).stdout
    if old_result is not None:
        current = subprocess.run(
            [
                str(python),
                "-m",
                "homological_observability.cli",
                "analyze",
                "old-model.json",
                "--format",
                "json",
            ],
            check=True,
            cwd=run_directory,
            capture_output=True,
            text=True,
        )
        current = json.loads(current.stdout)
        for record in (old_result, current):
            canonical = json.dumps(
                record["model"],
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            if (
                record.pop("normalized_model_sha256")
                != hashlib.sha256(canonical).hexdigest()
            ):
                raise AssertionError("upgrade replay has an inconsistent model digest")
            record["software"].pop("version")
            # Compare scientific results across revisions of report prose.
            record["phase"].pop("boundary_note")
        old_analysis_schema = 2 if upgrade_from == "1.2.1" else 3
        old_model_schema = 1 if upgrade_from == "1.2.1" else 2
        if (
            old_result["schema_version"] != old_analysis_schema
            or current["schema_version"] != 3
        ):
            raise AssertionError("unexpected upgrade output format")
        if (
            old_result["model"]["schema_version"] != old_model_schema
            or current["model"]["schema_version"] != 2
        ):
            raise AssertionError("unexpected upgrade model format")
        old_result["schema_version"] = 3
        old_result["model"]["schema_version"] = 2
        if old_result != current:
            raise AssertionError(
                "upgrade changed a scientific result for the old numeric input"
            )

    location = subprocess.run(
        [
            str(python),
            "-c",
            "import homological_observability as h; print(h.__file__)",
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if str(ROOT) in location:
        raise AssertionError(f"{label} imported from the repository: {location}")

    # Use the installed console script from the consumer's directory. Change a
    # counter in an exported request and replay through the same public entry.
    cli = python.parent / (
        "homological-observability.exe"
        if os.name == "nt"
        else "homological-observability"
    )

    # Exercise redirected output for each installed artifact, including the
    # native .exe launcher when the distribution matrix runs on Windows.
    legacy_env = {**os.environ, "PYTHONIOENCODING": "cp1252:strict"}
    for output_format in ("text", "json"):
        folder = run_directory / f"redirected-{output_format}"
        completed = subprocess.run(
            [
                str(cli),
                "posterior",
                "--example",
                "noisy-double-dot",
                "--output-dir",
                str(folder),
                "--format",
                output_format,
            ],
            cwd=run_directory,
            env=legacy_env,
            capture_output=True,
            check=True,
        )
        captured = completed.stdout.decode("cp1252")
        saved = json.loads((folder / "result.json").read_bytes())
        assert saved["status"] == "COMPLETE"
        if output_format == "json":
            assert json.loads(captured) == saved
        else:
            assert "52.77%" in captured and "→" in (folder / "report.txt").read_text(
                encoding="utf-8"
            )

    def finite(*args):
        completed = subprocess.run(
            [str(cli), *args, "--format", "json"],
            cwd=run_directory,
            capture_output=True,
            text=True,
            check=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        return json.loads(completed.stdout)

    triangle = finite("posterior", "--example", "triangle", "--output-dir", "triangle")
    if abs(triangle["result"]["map_risk"] - 0.1582877982119598) > 1e-11:
        raise AssertionError("installed posterior failed the analytic triangle")
    edited = json.loads(
        (run_directory / "triangle" / "request.json").read_text(encoding="utf-8")
    )
    edited["model"]["readouts"] = [{**edited["target"], "name": "turn_counter"}]
    edited["record"]["counts"] = {"turn_counter": 3}
    (run_directory / "own-record.json").write_text(json.dumps(edited), encoding="utf-8")
    if finite("posterior", "own-record.json")["result"]["map_candidates"] != [3]:
        raise AssertionError("installed posterior failed the edited model")
    check_biased_ring(finite, run_directory)
    study = finite("compare-protocols", "--example", "dfr")
    protocols = study["result"]["protocols"]
    if (
        study["status"] != "COMPLETE"
        or protocols[2]["mean_risk"] != 0
        or abs(protocols[1]["mean_risk_difference"] + 0.24535) > 1e-4
    ):
        raise AssertionError("installed paired DFR study failed")
    if finite("posterior", "--example", "kinesin")["result"]["map_candidates"] != [1]:
        raise AssertionError("installed kinesin endpoint correction failed")

    motor = finite("design", "--example", "parallel-channel")
    if motor["result"]["minimum_designs"] != [["ATP counter"]]:
        raise AssertionError("installed design lost the physical channel identity")
    measured = finite("onboard", "--example", "minflux", "--output-dir", "motion")[
        "result"
    ]
    if (
        measured["rows"] != 331
        or abs(measured["measured_displacement"]["value"] - 76.10456247535) > 1e-7
    ):
        raise AssertionError("installed MINFLUX data or calibration changed")
    if abs(measured["plateau_fit"]["net_fitted_displacement"] - 94.50103001934) > 1e-7:
        raise AssertionError("installed MINFLUX step fit changed")
    recovered = finite("critical", "--example", "two-opportunities")["result"]
    if recovered["schemes"]["parity"]["map_success_retained_submeasure"] != 0.75:
        raise AssertionError("installed conditional critical recovery changed")
    electron = finite("posterior", "--example", "noisy-double-dot")["result"]
    if abs(electron["mixture"]["decision"]["risk"] - 0.47227661082289) > 1e-10:
        raise AssertionError("installed 51-frame posterior changed")
    future = finite("compare-protocols", "--example", "noisy-double-dot")["result"][
        "protocols"
    ]
    if abs(future[1]["mixture_risk"] - 0.2385319) > 1e-7:
        raise AssertionError("installed 5 ms sampling proposal changed")

    # The installed application must carry its fixed data and optional target
    # explanation modules. Exercise it outside the checkout for both artifacts.
    dfr_directory = run_directory / "dfr-case"
    subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.applications.dfr",
            "run",
            "--output-dir",
            str(dfr_directory),
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    dfr_case = json.loads((dfr_directory / "case.json").read_text(encoding="utf-8"))
    for scheme in ("w-on", "all"):
        record = dfr_case["paired_reconstruction"][scheme]
        if record["count"] != 64 or record["mismatches"] != 0:
            raise AssertionError(f"{label} packaged DFR reconstruction failed")
    if dfr_case["design"]["result"]["minimum_added"] != 1:
        raise AssertionError(f"{label} packaged DFR design failed")
    prediction_evaluation = run_directory / "dfr-evaluation.json"
    subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.applications.dfr",
            "evaluate",
            str(dfr_directory / "predictions.json"),
            "--output",
            str(prediction_evaluation),
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    if (
        json.loads(prediction_evaluation.read_text(encoding="utf-8"))
        != dfr_case["natural_prediction_evaluation"]
    ):
        raise AssertionError(f"{label} installed prediction replay changed its result")
    installed_target_schema = subprocess.run(
        [
            str(python),
            "-c",
            "import json; import homological_observability as h; print(json.dumps(h.load_target_task_schema()))",
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    target_validator = Draft202012Validator(json.loads(installed_target_schema.stdout))
    for result in (*dfr_case["audits"].values(), dfr_case["design"]):
        target_validator.validate(result)

    # Exercise protection in the installed package, where no checkout results/
    # directory exists. A failed guard must be caught before reference writes.
    subprocess.run(
        [
            str(python),
            "-c",
            "from pathlib import Path\n"
            "import homological_observability as h\n"
            "from homological_observability.reproduction import run_reproduction\n"
            "root = Path(h.__file__).parent / 'data' / 'reference'\n"
            "before = {p.name: p.read_bytes() for p in root.iterdir()}\n"
            "try:\n"
            "    run_reproduction(root, check=True)\n"
            "except ValueError:\n"
            "    pass\n"
            "else:\n"
            "    raise AssertionError('installed references were writable outputs')\n"
            "import tempfile, os\n"
            "with tempfile.TemporaryDirectory() as directory:\n"
            "    target = Path(directory)\n"
            "    reference = root / 'critical_kernel_results.csv'\n"
            "    for link in (os.symlink, os.link):\n"
            "        alias = target / 'selected_appendix_checks.csv'\n"
            "        link(reference, alias)\n"
            "        try:\n"
            "            run_reproduction(target, check=True)\n"
            "        except ValueError:\n"
            "            pass\n"
            "        else:\n"
            "            raise AssertionError('installed reference alias was writable')\n"
            "        alias.unlink()\n"
            "assert before == {p.name: p.read_bytes() for p in root.iterdir()}\n"
            "assert 0 < h.poisson_averaged_binomial_map_bessel(1e10) < 1\n"
            "assert h.residue_probability(4, 2, 1e-160) == 1e-320\n"
            "assert h.ring_bridge_probability(1000, 500, 0, 0.3) == 0.5\n"
            "try:\n"
            "    h.IntegerReadout('h', ((('a', 'b'), 0.5),))\n"
            "except TypeError:\n"
            "    pass\n"
            "else:\n"
            "    raise AssertionError('installed constructor accepted a fraction')\n",
        ],
        check=True,
        cwd=run_directory,
    )

    example = subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.cli",
            "example",
            "wedge-c3-c5",
            "--format",
            "json",
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    document = json.loads(example.stdout)
    if document["status"] != "COMPLETE":
        raise AssertionError(f"{label} example did not complete")

    # Exercise the independent comparison product from each installed artifact.
    # This also catches missing study templates or schemas in wheel/sdist data.
    installed_contract = subprocess.run(
        [
            str(python),
            "-c",
            "import json; import homological_observability as h; "
            "study = h.load_study_example('bridge'); study['analysis']['alpha'] = '1/3'; "
            "print(json.dumps({'study': study, 'result': h.compare_configurations(study), "
            "'study_schema': h.load_study_schema(), "
            "'comparison_schema': h.load_comparison_schema()}))",
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    contract = json.loads(installed_contract.stdout)
    Draft202012Validator(contract["study_schema"]).validate(contract["study"])
    Draft202012Validator(contract["comparison_schema"]).validate(contract["result"])
    study_path = run_directory / "study.json"
    subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.cli",
            "study-example",
            "bridge",
            "--output",
            str(study_path),
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    edited = json.loads(study_path.read_text(encoding="utf-8"))
    edited["analysis"]["alpha"] = "1/3"
    study_path.write_text(json.dumps(edited), encoding="utf-8")
    bundle = run_directory / "comparison"
    comparison = subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.cli",
            "compare",
            str(study_path),
            "--format",
            "json",
            "--output-dir",
            str(bundle),
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    if json.loads(comparison.stdout) != contract["result"]:
        raise AssertionError(f"{label} comparison CLI differs from the installed API")
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    if manifest["bundle_status"] != "COMPLETE":
        raise AssertionError(f"{label} comparison export did not finish")
    subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.cli",
            "compare",
            "study.json",
            "--output-dir",
            "replay",
            "--format",
            "json",
        ],
        check=True,
        cwd=bundle,
        capture_output=True,
        text=True,
    )
    if (bundle / "comparison.json").read_bytes() != (
        bundle / "replay/comparison.json"
    ).read_bytes():
        raise AssertionError(f"{label} installed group replay changed its result")
    individual = subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.cli",
            "analyze",
            "models/config-mixed.json",
            "--format",
            "json",
        ],
        check=True,
        cwd=bundle,
        capture_output=True,
        text=True,
    )
    if json.loads(individual.stdout) != contract["result"]["results"]["mixed"]:
        raise AssertionError(f"{label} installed individual replay changed its result")

    critical_model = {
        "schema_version": 1,
        "name": "c3-installed-smoke",
        "vertices": ["v0", "v1", "v2"],
        "edges": [["v0", "v1"], ["v1", "v2"], ["v2", "v0"]],
        "readouts": [],
        "rates": [
            {"edge": [start, end], "rate": "1"}
            for start, end in (
                ("v0", "v1"),
                ("v1", "v0"),
                ("v1", "v2"),
                ("v2", "v1"),
                ("v2", "v0"),
                ("v0", "v2"),
            )
        ],
        "critical": {
            "layer": 2,
            "theta": "1",
            "limits": {
                "max_paths": 1000,
                "max_estimated_integer_digits": 1000,
                "max_integer_digits": 1000,
                "max_output_records": 1000,
                "max_cycles": 1000,
            },
            "audit_paths": False,
        },
    }
    critical_model_path = run_directory / "critical.json"
    critical_model_path.write_text(json.dumps(critical_model), encoding="utf-8")
    critical = subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.cli",
            "critical",
            str(critical_model_path),
            "--format",
            "json",
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    critical_document = json.loads(critical.stdout)
    if critical_document["status"] != "COMPLETE":
        raise AssertionError(f"{label} critical experiment did not complete")
    if critical_document["summary"]["common_total_intensity"] != "1":
        raise AssertionError(f"{label} critical experiment changed its exact weight")

    reproduction = subprocess.run(
        [
            str(python),
            "-m",
            "homological_observability.cli",
            "reproduce",
            "--check",
            "--output-dir",
            str(output_directory),
            "--format",
            "json",
        ],
        check=True,
        cwd=run_directory,
        capture_output=True,
        text=True,
    )
    reproduction_document = json.loads(reproduction.stdout)
    if reproduction_document["status"] != "PASS":
        raise AssertionError(f"{label} reference check did not pass")
    if evidence_dir is not None:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        name = label + (f"-upgrade-{upgrade_from}" if upgrade_from else "-fresh")
        report = {
            **identity,
            "artifact": artifact.name,
            "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
            "dependency_mode": dependency_mode,
            "upgrade_from": upgrade_from,
            "pip_check": "PASS",
            "resolved_packages": resolved.splitlines(),
            "analysis_comparison_export_replay_reproduction": "PASS",
            "dfr_data_target_design_reconstruction_prediction_replay": "PASS",
            "posterior_edited_input_kinesin_and_paired_protocols": "PASS",
            "biased_ring_user_model_against_poisson_walk": "PASS",
            "channel_design_raw_minflux_critical_and_noisy_record_tasks": "PASS",
        }
        (evidence_dir / (name + ".json")).write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dist-dir",
        type=Path,
        help="test existing wheel and sdist files without rebuilding",
    )
    parser.add_argument(
        "--dependency-mode",
        choices=("locked", "public"),
        default="locked",
        help="use the reproduction pins or resolve declared public ranges",
    )
    parser.add_argument(
        "--upgrade-from",
        choices=("1.2.1", "2.0.0", "2.1.0", "2.2.0"),
        help="also verify an in-place wheel upgrade",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        help="retain resolved versions and validation records",
    )
    arguments = parser.parse_args()
    evidence_dir = arguments.evidence_dir.resolve() if arguments.evidence_dir else None
    with tempfile.TemporaryDirectory() as directory:
        workspace = Path(directory)
        distribution = (
            arguments.dist_dir.resolve() if arguments.dist_dir else workspace / "dist"
        )
        if arguments.dist_dir is None:
            subprocess.run(
                [sys.executable, "-m", "build", "--outdir", str(distribution)],
                check=True,
                cwd=ROOT,
            )
        artifacts = sorted(distribution.iterdir())
        wheels = [path for path in artifacts if path.suffix == ".whl"]
        sdists = [path for path in artifacts if path.name.endswith(".tar.gz")]
        if len(artifacts) != 2 or len(wheels) != 1 or len(sdists) != 1:
            raise AssertionError(f"unexpected distribution artifacts: {artifacts!r}")
        for artifact in (wheels[0], sdists[0]):
            smoke_artifact(
                artifact,
                workspace,
                dependency_mode=arguments.dependency_mode,
                evidence_dir=evidence_dir,
            )
        if arguments.upgrade_from:
            upgrade_workspace = workspace / "upgrade"
            upgrade_workspace.mkdir()
            smoke_artifact(
                wheels[0],
                upgrade_workspace,
                dependency_mode=arguments.dependency_mode,
                evidence_dir=evidence_dir,
                upgrade_from=arguments.upgrade_from,
            )
    print("PASS: wheel and sdist work outside the repository")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
