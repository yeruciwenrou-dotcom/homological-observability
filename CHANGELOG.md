# Changelog

All user-visible software changes are recorded here. The project follows
semantic versioning for packaged interfaces. Schema versions are tracked
separately inside their JSON documents. Source archives are available from
[GitHub Releases](https://github.com/yeruciwenrou-dotcom/homological-observability/releases).

## 2.3.0 (release candidate)

Version 2.3 extends homological observability from regular noiseless state
snapshots to directed parallel physical channels, calibrated noisy detectors,
multi-model decision analysis, and critical group recovery, while preserving
all 2.2 interfaces and the frozen paper reproduction checks.

- **Directed parallel channels and sensor design.** `target` and `design`
  now support directed parallel mechanisms with explicit allowed preparations,
  identifying reachable single-event substitutions and finding the smallest
  set of supplied sensors that separates them (such as ATP hydrolysis versus thermal slip on the same step).
- **Noisy detectors, multi-model inference and decision revision.** `posterior`
  now accepts irregular noisy detector frames or per-frame likelihoods, noisy
  and exact signed counters, piecewise-constant rate segments, and multiple
  candidate rate models. Both integer counts and asymmetric-loss nonzero-event
  decisions are supported, preserving rare-event probability mass even when the
  complementary probability rounds to one.
- **Calibrated workflows and prospective measurement design.** Adds immutable
  `ChannelExperiment` and `RecordStudy` Python interfaces to revise targets,
  losses or records on the same acquisition and compare future frames or
  sensors on an independent trajectory. Model-weight provenance can be
  declared, verified or explicitly adopted via `qualify-weights` and
  `declare_current_weights` / `verify_current_weights` / `adopt_current_weights`.
- **Table import, exact clocks and cross-platform replay.** Adds `onboard` to
  import CSV or array trajectory tables with declared units, preparation origin
  and optional plateau fitting, and `replay` to verify saved archives across
  machines and versions while separating environment/provenance changes from
  scientific results. A verified archived prior can survive a roundoff-sized
  difference on reanalysis. Changes in adaptive solver step counts are reported
  alongside checks of the decisions and posterior certificates. JSON and CSV clock coordinates retain exact decimal or
  rational values through import, export and replay, and replayed `v1` results
  validate against the same bundled schemas.
- **Critical group recovery and certified enclosures.** `critical` now solves
  conditioned and averaged recovery for combined free-winding and finite-order
  torsion targets using exact rational conditional masses and shared omitted-tail
  bounds, ranking candidate readouts honestly across unique winners, exact ties
  and unresolved ranges. Ideal-mask single-model posteriors also support
  optional outward Fourier total-variation enclosures (`--certify enclosure`)
  with interactive terminal progress reporting.
- **New worked examples, real-data benchmarks and third-party notices.** Adds
  the noisy double quantum dot, two-contact electron island, 35-state
  winding-and-parity critical model, bundled MINFLUX kinesin displacement trace
  (CC BY 4.0), 972-state F₁-ATPase mechanism export (MIT), and the held-out
  chiral-spinner scoring script (`examples/score_spinner_holdout.py`), together
  with composite licensing (`MIT AND CC-BY-4.0`) and `NOTICE`.
- **Clearer reports and command organization.** Reorganizes `homological-observability --help`
  by research task and simplifies generated text reports so the physical
  verdict, candidate evidence and next replay command appear up front without
  changing structured JSON fields.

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
