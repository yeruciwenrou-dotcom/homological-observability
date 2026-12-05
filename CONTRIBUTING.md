# Contributing

Corrections, reproducible examples, and documentation improvements are welcome.
Use the [issue forms](https://github.com/yeruciwenrou-dotcom/homological-observability/issues/new/choose)
to report a problem, including the version or commit, a minimal input, and
the expected and observed results. For a research question or proposed
extension, open a regular issue describing the model and observation assumptions.

## Development environment

From a source checkout with Python 3.11–3.13, create a virtual environment
and install the pinned dependencies and development tools. On macOS or Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install -c requirements.txt -e '.[test]'
```

On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -c requirements.txt -e '.[test]'
```

This editable installation uses your working source files. In the checks
below, Windows users can replace `.venv/bin/python` with
`.venv\Scripts\python.exe` and `.venv/bin/ruff` with
`.venv\Scripts\ruff.exe`.

## Verification

Run the checks relevant to the change.

```bash
.venv/bin/python -W error -m unittest discover -s tests -t . -v
.venv/bin/python -W error reproduce_all.py
.venv/bin/python tests/validate_schema.py
.venv/bin/python tests/validate_graph_atlas.py
.venv/bin/python tests/validate_distribution.py --upgrade-from 2.2.0 --evidence-dir install-evidence
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

The distribution check builds a wheel and source archive, then installs and
exercises each in a separate environment outside the checkout. It needs
internet access for build tools and dependencies. CI runs these checks on
each pull request.

The [target-task assessment](docs/TARGET_VALIDATION.md) can be repeated with
`.venv/bin/python tools/assess_target_tasks.py --output-dir target-assessment` in this
environment. Use a new output directory for each run.

## Scientific changes

For a calculation fix, explain the mathematical or numerical reason and add
a regression that distinguishes the corrected result from the error. Closed forms,
independent calculations, and structural invariants are useful comparisons.
Update the input/output guides when a public contract changes.

Keep new calculations in a separate output directory. The committed CSV files
and their packaged copies are the paper's numerical references; changes to
them need an independently justified correction and a matching changelog entry.

Check the existing example reports with:

```bash
.venv/bin/python tools/freeze_examples.py --check
```

This compares their scientific fields with the current implementation while
preserving each reference's producing version. Regenerating the archived
examples requires the corresponding 1.1.0 environment. For a new model or
comparison study, save fresh results in a new directory and include the input,
software version, and checks that establish the expected result.

## Rebuild the technical PDF

The [technical PDF](docs/TARGET_THEORY.pdf) is generated from its
[Markdown source](docs/TARGET_THEORY.md) using
`docs/note-style.sty`. To rebuild it, install XeLaTeX from TeX Live or MacTeX
with the Latin Modern fonts, then run
`.venv/bin/python tools/build_target_note.py`. The script uses the Python
standard library and runs XeLaTeX twice for references and bookmarks.
Use `--tex-bin /path/to/texlive/bin` if XeLaTeX is not on PATH, and
`--ref <commit-or-tag>` to select the destination of relative documentation
links. TeX sources and logs are written to `build/target-note/`.
The repository and source archive include the finished PDF. Ordinary package
installation requires no TeX tools. Check the rendered pages after changes to
content, fonts or the TeX environment.

## Pull requests

Keep commit messages, pull-request titles and optional descriptions to one short
line each. For documentation changes, use `Update docs`. Add at most one detail
when it helps identify the change, for example `Update installation docs`.

Contributions use the repository's [MIT License](LICENSE).
