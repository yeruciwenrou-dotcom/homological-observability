# Changelog

All user-visible software changes are recorded here. The project follows
semantic versioning for packaged interfaces. Schema versions are tracked
separately inside their JSON documents. Source archives are available from
[GitHub Releases](https://github.com/yeruciwenrou-dotcom/homological-observability/releases).

## 2.3.0 (release candidate)

While earlier releases analyzed idealized noiseless snapshots on fixed graphs,
**version 2.3 brings homological observability out of the minimal theoretical
model and directly into realistic, noisy experiments**—adding parallel physical
channels, calibrated noisy detectors, prospective measurement planning, and a
much lower barrier to modeling your own data.

- **Rate-free diagnosis of parallel physical channels (`target`, `design`).**
  Identify reachable single-event substitutions in directed parallel mechanisms
  (such as an ATP-driven motor step versus a thermal slip) and select a smallest
  separating sensor set from a supplied pool without knowing transition rates.
- **Realistic noisy-detector inference and same-record decision revision
  (`posterior`, `ChannelExperiment`, `RecordStudy`).** Infer accumulated counts
  from irregular or state-dependent missing frames, per-frame detector
  likelihoods, signed or finite-efficiency counters with Poisson dark counts,
  piecewise-constant rates, and candidate rate models. Keep one calibrated
  acquisition fixed in a [record study](docs/FINITE_RECORDS.md#reuse-one-calibrated-experiment)
  while switching between an integer count and a nonzero-count decision or
  changing the loss for missing a nonzero count.
- **Prospective measurement planning and multi-run weight provenance
  (`compare-protocols`, `qualify-weights`).** Predict how an extra frame,
  timing choice, or sensor reduces expected error on an independently prepared
  trajectory before collecting new data, while tracking which source record
  informed each set of model weights.
- **Lower modeling barrier: table onboarding, upstream model import, schema
  support, and replay (`onboard`, `replay`, `--save-template`).** Import raw
  CSV or NumPy tables with declared units, preparation origin, and exact
  decimal/rational clocks; even before rates or calibrations are available,
  `onboard` reports measured displacement and can fit plateaus. For a physical
  count it generates an editable `posterior_request` draft and a structured
  `missing_inputs` calibration checklist without fabricating unobserved channels. Import upstream
  fitted transition matrices or generators directly, pair 22 versioned JSON
  schemas and the [table import and agent guide](docs/AGENT_GUIDE.md) with
  manual or AI-assisted editing, and verify saved runs across machines with
  `replay` (separating scientific agreement from environment and provenance
  metadata). CLI help now groups commands by research task.
- **Critical torsion recovery and outward Fourier enclosures (`critical`,
  `--certify enclosure`).** Conditional recovery ranks joint free-winding and torsion targets using
  exact rational retained masses and a tail bound. Averaging over opportunity
  counts gives an interval for Poisson truncation alone, excluding floating-point
  rounding error. Supported single-model ideal-mask posteriors also offer
  certified outward Fourier enclosures.
- **Cross-domain benchmarks and real-data validation.** Bundled examples cover
  a simulated noisy double dot, a two-contact electron island showing
  target-dependent sensor inversion, a 35-state torsion critical experiment, a
  [held-out chiral-spinner study](docs/FINITE_RECORDS.md#real-spinner-recordings)
  (50,575 windows scored against 30 Hz reference labels alongside a
  same-information frequency baseline, including the 2 Hz label-thinning
  reversal), a measured MINFLUX kinesin localization trace, and a 972-state /
  8,856-channel F₁-ATPase mechanism export (source credits and licenses in
  [NOTICE](NOTICE)).
- **Preserved paper reproduction.** All frozen numerical references from the
  companion paper remain reproducible via `homological-observability reproduce
  --check` and the [paper map](PAPER_MAP.md).

## 2.2.0 — 2026-11-21

Version 2.1 determines when counters and endpoints fix an accumulated
target for every legal history. With 2.2 you can also ask how much uncertainty
remains in a particular measured record and how a different recording scheme
would change it.

- `posterior` takes a finite record of snapshots and signed counts. It checks
  which target values are compatible with the observations and recovers an
  exactly determined value. With known transition rates it can also estimate
  a distribution, the most likely values and their conditional error risk.
- `compare-protocols` compares snapshot schedules and counters on the same
  imported event paths or a seeded simulation. It reports paired risk
  differences, unresolved records and recording requirements.
- `analyze` and `compare` accept `--backend generators` for exact integer
  layers on dense graphs. Configurations in a study reuse the same graph
  calculation. The default backend retains its full simple-cycle catalogue.
- Explicit zero coefficients now give the same request hash in Python and
  on JSON replay. Embedded version-1 models enforce the original numeric
  sampling-exponent format.
- Waiting-time simulation preserves trajectories under extreme changes of
  time unit. Paper reproduction protects frozen reference tables when run
  from a separate package installation.

The [finite-record guide](docs/FINITE_RECORDS.md) includes editable ratchet,
ring and kinesin examples. The [integer backend guide](docs/CONVENTIONS.md#shortest-path-generators)
explains the generator count, budgets and output formats. Existing `analyze`
and `compare` calls keep their default output formats. If you opt into
generators and parse the JSON, use analysis format 4 or comparison format 3
as described in the [output guide](docs/OUTPUT_CONTRACT.md).

## 2.1.0 — 2026-11-09

Existing integer readouts can now be audited against a new target, augmented with
a minimum number of candidate scalar channels, and used to reconstruct legal
records with endpoint corrections. Adds `analyze_target`, `design_readouts`,
`evaluate_target`, the `target` / `design` commands, independent request/result
schemas and replay bundles. Search reports minimum proofs, tied enumeration,
returned certificates and output truncation separately.

The [target task guide](docs/TARGET_TASKS.md) contains runnable examples.
The [Scientific ML application](docs/SCIENTIFIC_ML.md)
adds DFR trajectories generated with documented rates, four paired observation schemes,
separate natural/pressure evaluation and a versioned user-prediction adapter.
Optional `explain=True` supplies target-image layers and entropy coefficients
with independent completion status. The [technical source](docs/TARGET_THEORY.md)
records the derivations.
The same-source [PDF](docs/TARGET_THEORY.pdf), DFR counter diagram and
[assessment](docs/TARGET_VALIDATION.md) cover reconstruction, comparison
baselines, record sizes and measured resource limits.

The quick start demonstrates target diagnosis and readout design, with
installation instructions for macOS, Linux and Windows.
Target and DFR reports explain unresolved targets, illegal records and
unfinished calculations, and identify saved reports for the next step.
Time budgets outside floating-point range return structured input errors.
Optional explanations check cycle-generator matrix sizes before allocation,
preserving completed core results when the explanation reaches its budget.

The existing network-analysis, comparison, critical-experiment and
paper-reproduction workflows retain their 2.0.0 interfaces and formats.
Target requests and results use independent version 1 schemas; the DFR
prediction interface has its own versioned format.

## 2.0.0 — 2026-10-24

- Preserve explicit `Fraction` alpha values in Python and accept integer
  fraction strings in model/study format 2. Numeric inputs retain binary-float
  semantics. This corrects critical-layer classification for exact thirds,
  fifths and other non-dyadic fractions.
- Record effective API sampling overrides in the returned model and digest,
  so exported models replay the calculation that actually ran.
- Normalize models/studies to format 2, analyses to format 3 and comparisons
  to format 2. Earlier numeric inputs remain readable; earlier schemas are
  selectable through the loaders' `version` argument. See
  [reading earlier records](docs/OUTPUT_CONTRACT.md#reading-earlier-records).
- Present structure, asymptotic phases or finite exposure scales according
  to the request, preserving graded torsion and incomplete-result boundaries.
- Exercise wheel/sdist installation against public dependency ranges and
  upgrades from 1.2.1, alongside the pinned scientific reproduction checks.

## 1.2.1 — 2026-10-24

### Security

- Upgrade the pinned quickstart Pillow dependency from 12.3.0 to 13.0.0,
  which fixes upstream security vulnerabilities including
  [GHSA-v9pv-5gc8-w2m6](https://github.com/python-pillow/Pillow/security/advisories/GHSA-v9pv-5gc8-w2m6).
  After updating a source checkout, rebuild its managed environment with
  `python -m venv --clear .venv`, then run `python quickstart.py`.
  Previously published source archives retain their original dependency pins.
- Require Pillow 13.0.0 or newer in the installable package so that installing
  or upgrading to this release also upgrades an older Pillow dependency.

### Documentation

- Point installation, source-verification, and software-citation instructions
  to the 1.2.1 release and its version-specific archive.

## 1.2.0 — 2026-10-24

### Added

- Comparison studies for named exact cumulative-counter configurations on a
  shared graph, with shared sampling parameters and resource budgets.
- Exact information-equivalence, refinement, and incomparability relations,
  including integer edge-chain witnesses and redundant-channel explanations.
- `study-example` and `compare` commands, editable bridge, theta, and two-loop
  studies, and structured comparison results with a Markdown report.
- Study exports containing inputs, individual analyses, environment identity,
  checksums, and instructions for rerunning the whole comparison.
- Per-candidate failure and completeness states; partial-horizon relations
  explicitly apply only to the computed exposure lattice.

### Compatibility

- The existing single-model analysis and critical-experiment interfaces remain
  available. Comparison studies use their own versioned input and output.
- `compare` exits with code 1 when any candidate is incomplete or has an error;
  the other candidates' results remain available. The existing `analyze`
  exit code for a completed restricted horizon remains 0.

### Startup

- Topology and comparison commands start without initializing a plotting font
  cache. Figure generation loads the plotting tools when needed.

## 1.1.0 — 2026-10-13

### Added

- Exact exposure, visible-image, and hidden integer filtrations for user-defined
  connected finite simple graphs.
- Smith/Hermite graded quotient invariants, including finite torsion factors.
- Versioned JSON Schemas for topology models and analyses, critical models and
  experiments, example catalogs, reproduction results, and controlled errors.
- Stable top-level Python API and deterministic JSON, text, and Markdown
  renderers.
- `examples`, `example`, `analyze`, `critical`, and `reproduce` CLI tasks with
  documented statuses and exit codes.
- Exact critical-layer path catalogues and theorem-derived marked-Poisson
  experiment specifications for known strictly positive directed edge rates.
- Exact decimal and rational parsing for critical rates and intensity, with
  atomic path, integer-digit, cycle, and output resource limits.
- Built-in wedge-of-C3-and-C5 demonstration with a staged exposure, index-two
  visible quotient, and hidden free direction.
- Rate-biased C4 end-to-end example with an exact nonreversible stationary law,
  conditional critical marks, and a generated machine-readable result.
- Wheel and sdist distributions with installed reference data.
- Python 3.11–3.13 support.

### Changed

- Analysis Schema version 2 separates completion of the requested horizon from
  certification that the natural filtration is complete.
- Analyses that complete a restricted horizon without exposing the full
  integral homology lattice now return `PARTIAL_HORIZON` rather than
  `COMPLETE`.
- `quickstart.py` now creates and manages its validation environment before
  running the reader-side tests and frozen-paper reproduction.
- Generated reports use `Visible` and `Hidden` consistently for the two
  readout sectors.
- Terminal tables align quotient values with their column headings.
- Critical resource controls distinguish an integer-digit preflight admission
  budget from exact digit and output-record ceilings.

### Compatibility

- The source-checkout commands `quickstart.py`, `reproduce_all.py`,
  `critical_kernel_checks.py`, `selected_appendix_checks.py`, and
  `explore_cycles.py` remain supported.

### Fixed

- Reproduction reports distinguish calculation checks from frozen-reference
  comparison, and failed or interrupted runs invalidate earlier success reports.
- Equivalent finite-ring endpoint and winding coordinates use the same bounded
  calculation. Oversized floating-point requests raise explicit range or budget
  errors before summation.
- Source builds require setuptools 77.0.3 or later, matching the SPDX license
  metadata used by the package.
- Software and companion paper metadata include the complete four-author list.
- The shared pinned verification dependencies include JSON Schema validation
  and its dependencies, so fresh quickstart environments and CI can run the
  reader-side tests. Existing quickstart environments refresh automatically.
- Path preflight stops at a certified resource refusal without constructing
  an oversized count. Uncomputed totals remain explicitly unavailable.
- Generated topology integers share one representation boundary across the
  Python API, JSON, text, and Markdown output.
- Maximum-value parentheses display correctly in the GitHub-rendered guides.
- Poisson-averaged MAP evaluation remains finite at large representable means.
- Small-window endpoint probabilities retain representable subnormal mass;
  unresolved positive probabilities raise explicit range errors. Rare bridges
  use stable series through a unit sampling window.
- Exact digit checks no longer format oversized integers before counting.
  Explicit decimal input/output bounds keep rejected requests and limited
  results reportable, including model hashes and command-line diagnostics.
- Direct public graph and readout construction validates integer coefficients,
  graph structure, and analysis settings before scientific computation.
- Phase regimes now follow the exact binary sampling input, including values
  adjacent to non-dyadic thresholds. Exposure and entropy calculations round
  after exact arithmetic and report unrepresentable results consistently.
- C3 and C4 count-TV diagnostics use outward-rounded probability recurrences,
  including arithmetic error and omitted tails in the returned intervals.
- Small-window cycle bridges cancel the rare-endpoint scale before division.
- Reproduction protects both committed and installed references, including
  symbolic and hard-link aliases with different output names.
- Critical digit limits include scientific integers, readout maps, marks and
  derived total intensities, with atomic rejection of oversized results.
- The diametric-chord C6 from Appendix F.4 has its own path-pair regression;
  the existing distance-two chord example remains separately identified.

### Scientific evidence

- The C3/C4 TV columns in the critical-kernel table are recalibrated against
  independent high-precision probabilities. The other reference values and
  existing comparison tolerances are retained. See [numerical methods](docs/NUMERICS.md).
- The exact integer kernel has been checked across all 996 connected graphs in
  the NetworkX graph atlas, including independent path-pair and integer-readout
  comparisons.

## 1.0.0

- Initial computational companion for the paper's exactly solvable finite-cycle
  examples, critical kernels, MAP identity, and reciprocal-lattice peak
  mechanism.
