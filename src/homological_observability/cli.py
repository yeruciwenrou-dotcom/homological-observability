"""Command-line interface for observability analysis and comparison."""

from __future__ import annotations

import argparse
import json
import sys
import sysconfig
from importlib import metadata, resources
from pathlib import Path
from typing import Any

from ._artifacts import check_new_directory
from ._console import write_console as _write
from ._task_contract import requested_status
from .analysis import AnalysisStatus, analyze_model
from .comparison import compare_configurations, load_study
from .comparison_reporting import (
    load_study_example,
    render_comparison_text,
    write_comparison_bundle,
)
from .critical_experiment import (
    CriticalStatus,
    analyze_critical_model,
    load_critical_model,
    render_critical_json,
    render_critical_text,
)
from .examples import examples_to_dict, load_example
from .model import load_model
from .record_io import FINITE_RECORD_GUIDE
from .reproduction import ReproductionMismatch, run_reproduction
from .serialization import ArtifactRole, render_json, render_text
from .target_io import (
    load_target_request,
    render_target_text,
    run_target_request,
    target_json,
    write_target_bundle,
)
from .version import __version__

EXIT_SUCCESS = 0
EXIT_INCOMPLETE = 1
EXIT_ERROR = 2


def _add_format(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="output format (default: text)",
    )


def _agent_guide_path() -> Path:
    guide = Path("docs/AGENT_GUIDE.md")
    source_root = Path(__file__).resolve().parents[1]
    checkout = source_root.parent / guide
    if source_root.name == "src" and checkout.is_file():
        return checkout

    shared = Path("share/homological-observability") / guide
    try:
        files = metadata.files("homological-observability") or ()
    except metadata.PackageNotFoundError:
        files = ()
    for entry in files:
        if entry.match(shared.as_posix()):
            installed = Path(entry.locate()).resolve()
            if installed.is_file():
                return installed

    installed = Path(sysconfig.get_path("data")) / shared
    return installed if installed.is_file() else guide


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="homological-observability",
        usage="%(prog)s [-h] [--version] COMMAND ...",
        description=(
            "Recover accumulated histories from finite observations of Markov jump processes."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Choose a research task\n"
            "  target, design          Diagnose hidden alternatives or choose extra sensors.\n"
            "  posterior               Infer a count or event from one measured record.\n"
            "  compare-protocols       Compare recording protocols on event paths or for a new experiment.\n"
            "  critical                Compare group readouts or condition on one observation.\n"
            "\nData and reproducibility\n"
            "  onboard                 Map measured columns, units and calibration.\n"
            "  qualify-weights         Declare, adopt or verify current model weights.\n"
            "  replay, reproduce       Recompute an archive or the frozen paper results.\n"
            "\nNetworks and counters\n"
            "  analyze, compare        Analyze a network or compare counter configurations.\n"
            "  examples, example, study-example   Explore built-in networks and studies.\n"
            "\nRun a command with --help for inputs and options.\n\n"
            "The request and result formats are designed for researchers who delegate "
            "calculations to AI agents.\n"
            f"Agent guide: {_agent_guide_path()}"
        ),
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(
        dest="command",
        required=True,
        prog=parser.prog,
        metavar="COMMAND",
        help=argparse.SUPPRESS,
    )

    examples_parser = commands.add_parser(
        "examples", help="list built-in analysis examples"
    )
    _add_format(examples_parser)

    example_parser = commands.add_parser(
        "example", help="run one built-in analysis example"
    )
    example_parser.add_argument("name", help="example registry name")
    _add_format(example_parser)

    analyze_parser = commands.add_parser(
        "analyze", help="analyze a user-supplied JSON model"
    )
    analyze_parser.add_argument("model", type=Path, help="path to a model JSON file")
    analyze_parser.add_argument(
        "--reverse-tree-order",
        action="store_true",
        help="use the alternate deterministic spanning tree (for coordinate checks)",
    )
    _add_format(analyze_parser)

    for command, help_text in (
        ("target", "diagnose target sufficiency or decode one exact record"),
        ("design", "find minimum additional scalar readouts for a target"),
    ):
        target_parser = commands.add_parser(
            command,
            help=help_text,
            description=help_text.capitalize()
            + ". Accepts integer graph counters and directed parallel-channel targets.",
            epilog=(
                "Guide: docs/TARGET_TASKS.md. "
                f"From a source checkout: homological-observability {command} "
                f"examples/dfr_{command}.json --output-dir {command}-results"
            ),
        )
        source = target_parser.add_mutually_exclusive_group(required=True)
        source.add_argument(
            "request", nargs="?", type=Path, help="path to a target-task request JSON"
        )
        source.add_argument("--example", choices=("parallel-channel", "two-contact"))
        target_parser.add_argument(
            "--backend",
            choices=("generators", "cycles"),
            help="compute an exposure explanation for an integer cochain task",
        )
        target_parser.add_argument(
            "--save-template", type=Path, help="save the editable request"
        )

        target_parser.add_argument(
            "--output-dir",
            type=Path,
            help="save input, result and report in a new directory",
        )
        _add_format(target_parser)

    for command, help_text in (
        ("posterior", "infer an integer target from one finite record"),
        (
            "compare-protocols",
            "compare recording protocols on matched event paths or for a new experiment",
        ),
    ):
        task = commands.add_parser(
            command,
            help=help_text,
            description=help_text.capitalize() + ".",
            epilog=(
                "Try the three-state ring:\n"
                "  homological-observability posterior --example triangle\n"
                f"Installed finite-record guide: {FINITE_RECORD_GUIDE}\n"
                "Online section: https://github.com/yeruciwenrou-dotcom/homological-observability/blob/main/docs/FINITE_RECORDS.md#use-your-own-model"
                if command == "posterior"
                else None
            ),
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        source = task.add_mutually_exclusive_group(required=True)
        source.add_argument(
            "request", nargs="?", type=Path, help="versioned JSON request"
        )
        source.add_argument(
            "--example",
            choices=(
                "triangle",
                "dfr",
                "kinesin",
                "double-dot",
                "noisy-double-dot",
                "f1",
                "two-contact-gross",
                "two-contact-signed",
            )
            if command == "posterior"
            else ("triangle", "dfr", "double-dot", "noisy-double-dot", "two-contact"),
            help="run a bundled editable example",
        )
        task.add_argument(
            "--output-dir",
            type=Path,
            help="write request.json, result.json and report.txt to a new directory",
        )
        task.add_argument(
            "--save-template",
            type=Path,
            help="export the editable request without solving",
        )
        if command == "posterior":
            task.add_argument("--certify", choices=("enclosure",))
            task.add_argument("--budget-seconds", type=float)
        _add_format(task)

    study_parser = commands.add_parser(
        "study-example",
        help="print or save an editable configuration study",
        description=(
            "Choose a starting point:\n"
            "  bridge   Compare counters on two connected rings and detect redundancy.\n"
            "  theta    Compare counters whose summary scores tie.\n"
            "  minimal  Edit a small two-loop template for your own study."
        ),
        epilog=(
            "Try: homological-observability study-example bridge --output study.json\n"
            "Then: homological-observability compare study.json --output-dir results"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    study_parser.add_argument("name", choices=("bridge", "theta", "minimal"))
    study_parser.add_argument("--output", type=Path, help="save JSON to a new file")
    study_parser.set_defaults(format="text")

    compare_parser = commands.add_parser(
        "compare", help="compare exact counter configurations on one shared model"
    )
    compare_parser.add_argument("study", type=Path, help="path to a study JSON file")
    compare_parser.add_argument(
        "--reverse-tree-order",
        action="store_true",
        help="use the alternate deterministic spanning tree and record it for replay",
    )
    compare_parser.add_argument(
        "--output-dir",
        type=Path,
        help="write report, results and replay inputs into a new directory",
    )
    _add_format(compare_parser)

    for task in (analyze_parser, compare_parser):
        task.add_argument(
            "--backend",
            choices=("cycles", "generators"),
            default="cycles",
            help="exact integer exposure algorithm",
        )
        task.add_argument(
            "--max-generators",
            type=int,
            help="budget for distinct shortest-path generators",
        )

    onboard = commands.add_parser(
        "onboard", help="map observations to a measurement or a physical-count request"
    )
    inputs = onboard.add_mutually_exclusive_group(required=True)
    inputs.add_argument("data", nargs="?", type=Path)
    inputs.add_argument("--example", choices=("minflux",))
    onboard.add_argument(
        "--settings",
        type=Path,
        help="column mapping, units, source and goal for a data file",
    )
    onboard.add_argument(
        "--save-template", type=Path, help="export the editable request"
    )
    onboard.add_argument("--output-dir", type=Path)
    _add_format(onboard)
    knowledge = commands.add_parser(
        "qualify-weights",
        help="declare, adopt or verify the weights of a marked record",
    )
    knowledge.set_defaults(format="text")
    knowledge.add_argument("operation", choices=("declare", "adopt", "verify"))
    knowledge.add_argument(
        "request", type=Path, help="marked record with its bound current distribution"
    )
    knowledge.add_argument(
        "--note", help="record the input assumption (required for declare or adopt)"
    )
    replay = commands.add_parser(
        "replay", help="verify an archived task and recalculate in a new directory"
    )
    replay.add_argument("run_dir", type=Path)
    replay.add_argument("--output-dir", type=Path, required=True)
    _add_format(replay)

    critical_parser = commands.add_parser(
        "critical", help="construct a critical-limit experiment from a rate model"
    )
    modes = critical_parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("model", nargs="?", type=Path, help="critical-model JSON file")
    modes.add_argument(
        "--request",
        type=Path,
        help="recover an affine group target or compare its readouts",
    )
    modes.add_argument("--example", choices=("winding-parity", "two-opportunities"))
    critical_parser.add_argument(
        "--output-dir", type=Path, help="save a recovery request and its result"
    )
    critical_parser.add_argument(
        "--save-template", type=Path, help="export an editable recovery request"
    )
    _add_format(critical_parser)

    reproduce_parser = commands.add_parser(
        "reproduce", help="regenerate the finite-cycle paper evidence"
    )
    reproduce_parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "generated_results",
        help="destination for generated tables, report, and figures",
    )
    reproduce_parser.add_argument(
        "--check",
        action="store_true",
        help="compare generated tables with the packaged frozen references",
    )
    _add_format(reproduce_parser)
    return parser


def _line(value: str, *, file=None, flush=False):
    stream = sys.stdout if file is None else file
    _write(value + "\n", file=stream)
    if flush:
        stream.flush()


def _emit_error(message: str, *, output_format: str) -> int:
    if output_format == "json":
        payload: dict[str, Any] = {
            "schema_name": "homological-observability.error",
            "schema_version": 1,
            "status": "ERROR",
            "message": message,
        }
        _line(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    else:
        _line(f"error: {message}", file=sys.stderr)
    return EXIT_ERROR


def _run_examples(output_format: str) -> int:
    document = examples_to_dict()
    if output_format == "json":
        _line(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for example in document["examples"]:
            _line(f"{example['name']} [{example['category']}]: {example['title']}")
            _line(f"  {example['description']}")
        _line("Research tasks (COMMAND --example NAME):")
        _line("  design --example two-contact; posterior --example two-contact-gross")
        _line(
            "  compare-protocols --example two-contact; posterior --example f1 (972 states, multi-minute stiff integration)"
        )
        _line("  critical --example winding-parity; onboard --example minflux")

    return EXIT_SUCCESS


def _run_analysis(
    model,
    *,
    role: ArtifactRole,
    output_format: str,
    reverse_tree_order: bool = False,
    backend="cycles",
    max_generators=None,
) -> int:
    result = analyze_model(
        model,
        reverse_tree_order=reverse_tree_order,
        backend=backend,
        max_generators=max_generators,
    )
    if output_format == "json":
        _write(render_json(result, artifact_role=role))
    else:
        _write(render_text(result, artifact_role=role))
    return (
        EXIT_INCOMPLETE
        if result.status is AnalysisStatus.LIMIT_REACHED
        else EXIT_SUCCESS
    )


def _run_reproduction(arguments: argparse.Namespace) -> int:
    try:
        result = run_reproduction(arguments.output_dir, check=arguments.check)
    except ReproductionMismatch as error:
        if arguments.format == "json":
            _line(
                json.dumps(
                    {
                        "schema_name": "homological-observability.reproduction",
                        "schema_version": 1,
                        "artifact_role": "canonical-paper-evidence",
                        "status": "FAIL",
                        "message": str(error),
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                )
            )
        else:
            _line(f"FAIL: {error}", file=sys.stderr)
        return EXIT_INCOMPLETE
    if arguments.format == "json":
        _line(
            json.dumps(
                result.to_dict(),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
    else:
        _line("PASS: all calculation checks completed")
        if result.checked:
            _line("PASS: generated tables agree with frozen reference results")
        _line(f"output directory: {result.output_dir}")
    return EXIT_SUCCESS


def _run_critical(model, *, output_format: str) -> int:
    result = analyze_critical_model(model)
    if output_format == "json":
        _write(render_critical_json(result))
    else:
        _write(render_critical_text(result))
    return (
        EXIT_INCOMPLETE
        if result.status is CriticalStatus.LIMIT_REACHED
        else EXIT_SUCCESS
    )


def _save_template(path, request):
    from ._clock_io import request_json

    with path.open("x", encoding="utf-8") as stream:
        stream.write(request_json(request))
    return EXIT_SUCCESS


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return its documented process exit code."""

    parser = _build_parser()
    arguments = parser.parse_args(argv)
    try:
        if (
            getattr(arguments, "output_dir", None) is not None
            and arguments.command not in {"replay", "reproduce"}
            and not getattr(arguments, "save_template", None)
        ):
            check_new_directory(arguments.output_dir)
        if arguments.command == "qualify-weights":
            from ._clock_io import read_authored, request_json
            from .weight_knowledge import (
                adopt_current_weights,
                declare_current_weights,
                qualify_current_weights,
                verify_current_weights,
            )

            source = read_authored(arguments.request.read_bytes())
            if not isinstance(source, dict) or not isinstance(
                source.get("weights"), dict
            ):
                raise ValueError(
                    "provide the marked-record request with its current model weights. "
                    "For an onboarding document, use its mechanism object."
                )
            if arguments.operation == "verify":
                source = verify_current_weights(source)
            else:
                operation = (
                    declare_current_weights
                    if arguments.operation == "declare"
                    else adopt_current_weights
                )
                source = operation(source, note=arguments.note)
            verdict = qualify_current_weights(source)
            if verdict["status"] != "QUALIFIED":
                _write(target_json(verdict))
                return EXIT_INCOMPLETE
            _write(request_json(source))
            return EXIT_SUCCESS
        if arguments.command == "onboard":
            from ._artifacts import write_task_archive
            from ._clock_io import read_authored
            from .onboarding import (
                minflux_request,
                onboard_file,
                render_onboard,
                run_onboard,
            )

            if arguments.example:
                if arguments.settings:
                    raise ValueError("use --settings with a data file")
                req = minflux_request()
                if arguments.save_template:
                    return _save_template(arguments.save_template, req)
                doc = run_onboard(req)
            elif arguments.settings:
                settings = read_authored(arguments.settings.read_bytes(), onboard=True)
                doc = onboard_file(arguments.data, settings)
            else:
                doc = run_onboard(
                    read_authored(arguments.data.read_bytes(), onboard=True)
                )
            if arguments.save_template:
                return _save_template(arguments.save_template, doc["request"])
            report = render_onboard(doc)
            if arguments.output_dir:
                write_task_archive(arguments.output_dir, doc["request"], doc, report)
            _write(target_json(doc) if arguments.format == "json" else report)
            return EXIT_SUCCESS if doc["status"] == "COMPLETE" else EXIT_INCOMPLETE
        if arguments.command == "replay":
            from .replay import render_replay, replay_run

            doc = replay_run(arguments.run_dir, arguments.output_dir)
            _write(
                target_json(doc)
                if arguments.format == "json"
                else render_replay(doc)
                + f"\nReport: {arguments.output_dir / 'report.txt'}\n"
            )
            return (
                EXIT_SUCCESS if requested_status(doc) == "COMPLETE" else EXIT_INCOMPLETE
            )
        if arguments.command == "examples":
            return _run_examples(arguments.format)
        if arguments.command in ("posterior", "compare-protocols"):
            from .posterior import infer_target_posterior
            from .protocols import compare_recording_protocols
            from .record_io import (
                load_record_request,
                recording_example,
                render_record_result,
                write_record_bundle,
            )

            request = (
                recording_example(arguments.command, arguments.example)
                if arguments.example
                else load_record_request(arguments.request)
            )
            run = (
                infer_target_posterior
                if arguments.command == "posterior"
                else compare_recording_protocols
            )
            if arguments.command == "posterior" and (
                arguments.certify or arguments.budget_seconds is not None
            ):
                if request.get("schema_version") != 3:
                    if not arguments.certify:
                        raise ValueError(
                            "budget-seconds on this request requires an enclosure method"
                        )
                    request = dict(
                        request,
                        certification={
                            "method": arguments.certify,
                            "budget_seconds": arguments.budget_seconds,
                        },
                    )
                else:
                    options = dict(request.get("numerics", {}))
                    if arguments.certify:
                        options["mode"] = arguments.certify
                    if arguments.budget_seconds is not None:
                        options["budget_seconds"] = arguments.budget_seconds
                    request = dict(request, numerics=options)
            if arguments.save_template:
                return _save_template(arguments.save_template, request)
            if (
                arguments.command == "posterior"
                and arguments.format == "text"
                and request.get("schema_version") == 3
                and sys.stderr.isatty()
            ):
                from .enclosure import _frequency_progress

                def show_frequency(done, total):
                    _line(
                        f"[{done}/{total} frequencies] Fourier propagation",
                        file=sys.stderr,
                        flush=True,
                    )

                token = _frequency_progress.set(show_frequency)
                try:
                    document = run(request)
                finally:
                    _frequency_progress.reset(token)
            else:
                document = run(request)
            if arguments.output_dir is not None:
                write_record_bundle(document, arguments.output_dir, arguments.command)
            _write(
                target_json(document)
                if arguments.format == "json"
                else render_record_result(document)
            )
            return EXIT_SUCCESS if document["status"] == "COMPLETE" else EXIT_INCOMPLETE
        if arguments.command in ("target", "design"):
            if arguments.example:
                request = json.loads(
                    resources.files("homological_observability")
                    .joinpath(
                        "data",
                        "examples",
                        "two_contact_design.json"
                        if arguments.example == "two-contact"
                        else "parallel_channel.json",
                    )
                    .read_text(encoding="utf-8")
                )
                request["operation"] = (
                    "design" if arguments.command == "design" else "analyze"
                )
            else:
                request = load_target_request(arguments.request)
            if arguments.backend:
                if (
                    request.get("schema_version") != 1
                    or request.get("operation") == "evaluate"
                ):
                    raise ValueError(
                        "an exposure backend requires an integer cochain analyze or design request"
                    )
                request = dict(
                    request, explain=True, explanation_backend=arguments.backend
                )
            if arguments.save_template:
                return _save_template(arguments.save_template, request)
            is_design = request.get("operation") == "design"
            if is_design != (arguments.command == "design"):
                raise ValueError(
                    "use design for design requests and target for analyze/evaluate requests"
                )
            document = run_target_request(request)
            if arguments.output_dir is not None:
                write_target_bundle(document, arguments.output_dir)
            _write(
                target_json(document)
                if arguments.format == "json"
                else render_target_text(document)
            )
            if arguments.format == "text" and arguments.output_dir is not None:
                _line(f"Report: {arguments.output_dir / 'report.txt'}")
            return (
                EXIT_SUCCESS
                if requested_status(document) == "COMPLETE"
                else EXIT_INCOMPLETE
            )
        if arguments.command == "example":
            return _run_analysis(
                load_example(arguments.name),
                role=ArtifactRole.BUILTIN_EXAMPLE,
                output_format=arguments.format,
            )
        if arguments.command == "analyze":
            return _run_analysis(
                load_model(arguments.model),
                role=ArtifactRole.FRESH_ANALYSIS,
                output_format=arguments.format,
                reverse_tree_order=arguments.reverse_tree_order,
                backend=arguments.backend,
                max_generators=arguments.max_generators,
            )
        if arguments.command == "study-example":
            study = load_study_example(arguments.name)
            text = (
                json.dumps(study, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
            )
            if arguments.output is None:
                _write(text)
            else:
                with arguments.output.open("x", encoding="utf-8") as stream:
                    stream.write(text)
                _line(f"Saved study to {arguments.output}", file=sys.stderr)
            return EXIT_SUCCESS
        if arguments.command == "compare":
            study = load_study(arguments.study)
            document = compare_configurations(
                study,
                reverse_tree_order=arguments.reverse_tree_order,
                backend=arguments.backend,
                max_generators=arguments.max_generators,
            )
            if arguments.output_dir is not None:
                write_comparison_bundle(document, arguments.output_dir)
            if arguments.format == "json":
                _line(
                    json.dumps(
                        document,
                        ensure_ascii=False,
                        allow_nan=False,
                        sort_keys=True,
                        indent=2,
                    )
                )
            else:
                _write(render_comparison_text(document))
                if arguments.output_dir is not None:
                    _line(f"Report: {arguments.output_dir / 'comparison.md'}")
            return EXIT_SUCCESS if document["status"] == "COMPLETE" else EXIT_INCOMPLETE
        if arguments.command == "critical":
            if arguments.model and arguments.save_template:
                raise ValueError(
                    "use --save-template with a recovery example or request"
                )
            if arguments.request or arguments.example:
                from ._artifacts import write_task_archive
                from .critical_recovery import (
                    critical_example,
                    render_recovery,
                    run_critical_request,
                )

                req = (
                    critical_example(arguments.example)
                    if arguments.example
                    else json.loads(arguments.request.read_text(encoding="utf-8"))
                )
                if arguments.save_template:
                    return _save_template(arguments.save_template, req)
                doc = run_critical_request(req)
                report = render_recovery(doc)
                if arguments.output_dir:
                    write_task_archive(arguments.output_dir, req, doc, report)
                _write(target_json(doc) if arguments.format == "json" else report)
                return EXIT_SUCCESS if doc["status"] == "COMPLETE" else EXIT_INCOMPLETE
            if arguments.output_dir:
                raise ValueError("--output-dir saves a critical recovery request")
            return _run_critical(
                load_critical_model(arguments.model),
                output_format=arguments.format,
            )
        if arguments.command == "reproduce":
            return _run_reproduction(arguments)
    except (OSError, TypeError, ValueError) as error:
        return _emit_error(str(error), output_format=arguments.format)
    except (ArithmeticError, AssertionError) as error:
        if arguments.command != "critical":
            raise
        return _emit_error(
            f"critical experiment exactness check failed: {error}",
            output_format=arguments.format,
        )
    raise AssertionError(f"unhandled command: {arguments.command}")


if __name__ == "__main__":
    raise SystemExit(main())
