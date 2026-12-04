# Homological Observability

[![PyPI v2.2.0](https://img.shields.io/badge/PyPI-v2.2.0-007ec6?logo=pypi)](https://pypi.org/project/homological-observability/2.2.0/)
[![Software DOI: 10.5281/zenodo.24422331](docs/zenodo-doi.svg)](https://doi.org/10.5281/zenodo.24422331)
[![alphaXiv Paper](docs/alphaxiv-badge.svg)](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

**Homological observability is the recoverability of a system's accumulated
cycle history from observations with finite temporal resolution.**

Even at equilibrium, two snapshots can conceal a complete turn. On a symmetric
three-state ring with each directed rate 1 s⁻¹, observing the same state one
second apart leaves a **15.83% probability of nonzero winding**.
On [your own network](docs/MODEL_GUIDE.md#from-a-physical-model-to-an-input),
you can identify cycles that snapshots leave hidden. Given a record and a
calibrated model, you can assign probabilities to the possible windings of one
trajectory and compare measurement options for the next.

> **Paper:** Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026).<br>
> *Stochastic Histories at Finite Temporal Resolution: Homological Observability
> and Information Phase Diagrams in Markov Jump Processes*.<br>
> [Read and discuss the paper on alphaXiv](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

[Physical interpretation](#physical-interpretation) · [Install](#install) ·
[Quick start](#quick-start) · [Python API](#python-api) · [Documentation](#documentation-and-feedback)

**Version 2.3 release candidate** · [Changelog](CHANGELOG.md)<br>
Two physical channels can produce the same observed step. Given their rates
and a detector model, estimate a count on one channel from noisy frames.
Ask a different question of the same record, or change the cost of a missed
event. For the next independent trajectory, compare how much an extra frame
or counter would reduce the expected error across candidate models.

<a id="choose-a-task"></a>

## Research tasks

| Research question | Start here |
| --- | --- |
| What can snapshots hide about a trajectory? | [Physical interpretation](#physical-interpretation) |
| Which target values fit my record, and how likely is each? | [State snapshots](docs/FINITE_RECORDS.md#use-your-own-model) · [Noisy detector](docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) |
| Would another frame or counter reduce error? | [Plan the next experiment](docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) · [Score held-out spinner recordings](docs/FINITE_RECORDS.md#real-spinner-recordings) |
| Which cycles stay hidden as sampling changes? | [Analyze a network](#analyze-your-own-network) · [Sampling thresholds](docs/SCIENTIFIC_SCOPE.md#how-local-ambiguity-accumulates) |
| Do two counter schemes reveal the same information? | [Compare counters](#compare-counter-configurations) |
| What can an extra counter distinguish? | [Determine a graph target](docs/TARGET_TASKS.md#use-your-own-target) · [Separate parallel single events](docs/TARGET_TASKS.md#distinguish-parallel-physical-events) |
| Do my model’s inputs determine the target I want to predict? | [Scientific ML example](#target-analysis-and-scientific-ml) · [Test predictions](docs/SCIENTIFIC_ML.md#supply-your-models-predictions) |
| Which paths and winding or parity values fit a critical observation? | [Path weights and target recovery](docs/CRITICAL_EXPERIMENT.md) |
| How do I turn a measurement table into a replayable run? | [Import a table and replay](docs/AGENT_GUIDE.md) |
| Can I reproduce the paper’s calculations? | [Run the reproduction checks](#reproduce-the-paper-evidence) |

## Physical interpretation

The physical origin of homological observability lies in the tension between
a record’s finite temporal resolution and the cycle history a system accumulates
in continuous time.

Different paths can produce the same pair of snapshots. For example, a detector
on the three-state ring below records A and then B. Compare the direct jump
with the route through C.

![Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.](docs/snapshot_ambiguity.svg)

Follow one path from A to B and return along the other. The resulting loop
is the difference in cycle history that the two readings leave unresolved.
Even when the transition rates are known exactly, both routes have positive
probability given the same noiseless readings.

A longer observation supplies more snapshots and also lengthens the history
whose winding we want to recover. A detour that changes the winding may be
very unlikely in one short interval, yet a long run offers many opportunities
for such detours to accumulate. How fast must the sampling interval shrink
for the record to determine the accumulated winding of that single run?

The paper studies a finite, connected simple graph with a known, fixed
generator, positive rates both ways on each edge and a stationary initial
state. For regular noiseless snapshots and fixed exact integer readouts,
**the theory establishes an information phase diagram and sharp sampling
thresholds for recovering accumulated cycle histories.** When hidden cycle
directions are present, the number of snapshots must grow faster than the
observation time for the probability of exact recovery to approach one.

The phase diagram also reveals the network’s hidden cycle structure. Under
power-law sampling, plot the coefficient of logarithmic growth in the residual
entropy against the sampling exponent. Its changes of slope tell us how many
independent hidden cycle directions enter at each level. At a critical sampling
scale, the limiting posterior law describes the uncertainty that remains.

These information transitions persist at equilibrium under detailed balance.
Forward and reverse circulations then balance on average, and the steady-state
entropy production rate is zero. An individual trajectory can still accumulate
net turns between snapshots, as in the three-state example above.

Two other calculations illustrate what the integer structure records. In the
35-state [critical experiment](docs/CRITICAL_EXPERIMENT.md) at θ = 1/2,
averaging over opportunity counts and readouts gives joint recovery of 54.56%
with no auxiliary readout, 55.87% with free winding alone, and 97.66% with
torsion parity alone. The hidden integer lattices are free. Their successive
quotients can contain a finite-order factor that real rank misses. In the
[bridge and theta studies](docs/COMPARISON_GUIDE.md), counters can tie on a
scalar objective while each hides an integer cycle the other detects.

The software carries that same history-recovery question to finite records
from calibrated experiments. You can specify the
elementary physical channels, the preparation, and a calibrated noisy detector
or several candidate rate models. A noisy frame can then inform an accumulated
count even when it leaves individual jumps ambiguous, and the same model lets
you compare an extra frame, an extra counter, or better detector calibration
before collecting the next trajectory.

See [Scope and interpretation](#scope-and-interpretation) for result meanings
and the [scientific scope](docs/SCIENTIFIC_SCOPE.md) for the physical assumptions.

## Install

Download and unpack the [2.3 candidate source ZIP](https://github.com/yeruciwenrou-dotcom/homological-observability/archive/refs/heads/release/2.3-candidate.zip).
Open the directory containing `pyproject.toml`. With Python 3.11–3.13, create
and activate a virtual environment there.

**macOS or Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

From the 2.3 candidate source directory, install and check the version.

```sh
python -m pip install .
homological-observability --version
```

The candidate reports `2.3.0rc14`. Run the [quick start](#quick-start) from any
working directory. Examples that refer to files in `examples/` and the full
verification script require a [source checkout](#full-verification-from-source).

<details>
<summary>Install a downloaded wheel or source distribution on Windows</summary>

If you have downloaded the wheel, open PowerShell in the directory containing it.
With 64-bit Python 3.12 installed, use an isolated environment and call its executable directly.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .\homological_observability-2.3.0rc14-py3-none-any.whl
.\.venv\Scripts\homological-observability.exe --version
.\.venv\Scripts\homological-observability.exe posterior --example noisy-double-dot --output-dir dot-run
```

The source distribution installs with the same command using the local
`homological_observability-2.3.0rc14.tar.gz` in place of the wheel. pip resolves
the scientific dependencies for the chosen Python. The saved report uses UTF-8.

</details>

<a id="new-in-22"></a>

<details>
<summary>Using an earlier version</summary>

For the published [2.2.0 installation and examples](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.2.0/README.md), use the versioned guide.
Follow the [2.1.0 usage guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.1.0/README.md#install)
for an existing 2.1.0 installation. To reproduce work with version 2.0.0, install
`homological-observability==2.0.0` in a separate environment and follow its
[versioned guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md).
For upgrades from 1.x, see the [format and API changes](docs/OUTPUT_CONTRACT.md#reading-earlier-records).

</details>

## Quick start

A double quantum dot has a detector with a finite response time. Given its
record, what was the net electron count across the middle junction? This example simulates
51 frames with physical rates from Singh et al. and three illustrative detector
models. The first command estimates the net count on this record. The second
uses detector-model weights already calculated for the example to plan an
independent 20 ms recording. You can run either command on its own.
[Physical rate source](https://doi.org/10.1103/PhysRevLett.122.230602)

```sh
homological-observability posterior --example noisy-double-dot --output-dir dd-record
homological-observability compare-protocols --example noisy-double-dot --output-dir dd-study
```

| Question | What the calculation says |
|---|---|
| Net electrons in this record? | The best count is 0 (52.77%). All three detector models select 0. |
| If only a nonzero transfer matters? | A nonzero count has probability 47.23%. With equal costs, report zero. If missing a nonzero count costs five times as much as a false alarm, report nonzero on the same evidence. |
| How should the next 20 ms trajectory be recorded? | An extra frame at 5 ms reduces predicted wrong-count risk from 25.20% to 23.85%. |

Open `dd-record/report.txt` for the integer-count estimate and `dd-study/report.txt`
for the next-trajectory comparison. To see the two nonzero-event decisions on
the same 51 frames, run the first [Python API example](#python-api). You can
also [plan from your own record](docs/FINITE_RECORDS.md#using-a-numerical-posterior-for-planning)
or [verify a saved run](#use-your-own-measurements).

In a motor with parallel channels, the same observed step can be ATP-driven
or a thermal slip. These two commands use the allowed transitions and exact
counter definitions. The first finds competing histories. The second proves
that one ATP counter from the supplied pool separates the single-step alternatives.

```sh
homological-observability target --example parallel-channel --output-dir motor-check
homological-observability design --example parallel-channel --output-dir motor-design
```

The flashing ratchet illustrates how much a signed counter can resolve.
The target is the difference between ON and OFF turns. For 64 simulated paths
with eight snapshots each, the mean wrong-count risk is 39.95% with snapshots,
15.42% with total turns `W`, and zero with `W` and ON turns `W_ON`: on every
path, `DeltaW = 2 W_ON − W`. On one record with 50 snapshots and the total
count, the most probable difference is zero (99.63%).

```sh
homological-observability posterior --example dfr --output-dir my-record
homological-observability compare-protocols --example dfr --output-dir my-study
```

### Use your own measurements

For a CSV of detector readings, [map its time and observation columns and
supply the instrument calibration](docs/AGENT_GUIDE.md). To work directly
with state snapshots, export the three-state ring as an editable input file.

```sh
homological-observability posterior --example triangle --save-template my-ring.json
```

Edit `my-ring.json` to supply your states, directed rates, target and
observations. Run into a new directory to save the input, a human-readable
report and a machine-readable `result.json`, then verify that archive.

```sh
homological-observability posterior my-ring.json --output-dir my-ring
homological-observability replay my-ring --output-dir my-ring-replayed
```

Keep the files inside `my-ring` unchanged. To change the question or model,
edit the independent input file and run into another new output directory.

The [finite-record guide](docs/FINITE_RECORDS.md) explains the input fields,
numerical precision and how to import event trajectories for a comparison.
For a network with proposed counters, [compare their hidden cycle directions](#compare-counter-configurations).

### More worked examples

- In the [six-state kinesin model](docs/FINITE_RECORDS.md#a-mechanical-and-chemical-target) of [Liepelt and Lipowsky (2007)](https://doi.org/10.1103/PhysRevLett.98.258102), the example record starts in state 1, ends in state 4 and has zero net mechanical steps. An additional chemical edge count of zero fixes net hydrolysis at one ATP molecule.
- In the simulated [two-contact island](docs/TWO_CONTACT.md), all four rates are 1 s⁻¹. With ideal sensors, wrong net-transfer probability on a new trial falls from 16.58% with endpoint frames to 1.55% with gross source clicks and zero with a signed source current.
- In the [spinner study](docs/FINITE_RECORDS.md#real-spinner-recordings), one recording supplies training data and three are held out. Across 50,575 scored one-second windows, adding a midpoint frame lowers the model's crossing-count error from 37.02% to 11.18%. A training-frequency decoder using the same observations goes from 32.75% to 8.08%. These rates give each held-out recording equal weight. The scoring reference uses the 30 Hz angle record. With the same predictions scored against a 2 Hz reference, the apparent benefit of the midpoint reverses for the frequency decoder.

### Target analysis and scientific ML

Suppose you want to train a model to predict `DeltaW`. On the same 64 ratchet
trajectories, the ML example uses 50 snapshots per path. Can those snapshots
and total turns determine the target for every history? How accurately does
a predictor use that information on held-out paths?

Run the [six-state discrete flashing ratchet (DFR) example](docs/SCIENTIFIC_ML.md#model-and-data-provenance)
on a CPU:

```bash
python -m homological_observability.applications.dfr run --output-dir dfr-case
```

Open **`dfr-case/report.txt`**. It reports:

| Recorded information | Can it determine DeltaW? | Next step |
| --- | --- | --- |
| Snapshots and W | No: distinct histories can share the same record | Add a counter for W_ON or W_OFF |
| Snapshots, W and W_ON | Yes: DeltaW = 2 W_ON − W | Reconstruct from the recorded values |
| Snapshots, W and W_OFF | Yes: DeltaW = W − 2 W_OFF | An equally small alternative |

The search proves that **one extra scalar channel is sufficient and necessary
within the supplied pool**. The `w-on` and `all` schemes each recover
`DeltaW` exactly on all 64 bundled trajectories.
This diagnosis helps choose the next experiment: add the missing count to
future collection, replay available full event logs to obtain it, or choose a
prediction target and evaluation suited to the existing records.

The case saves the structural results in `case.json`. With snapshots and total
turns as the available inputs, the baseline predicts the training-set median
on every path. It matches `DeltaW` on 7 of 13 held-out paths. The
[scientific ML guide](docs/SCIENTIFIC_ML.md#run-the-complete-case) shows
how to replay the scores from `dfr-case/predictions.json` or
[evaluate your own predictions](docs/SCIENTIFIC_ML.md#supply-your-models-predictions)
on the same paths. A separate
constructed ambiguity pair tests what identical visible inputs can leave
unresolved; its scores are reported separately from naturally sampled data.

To run just the structural calculations from a [source checkout](#full-verification-from-source),
use the [target request](examples/dfr_target.json) and [design request](examples/dfr_design.json).

```bash
homological-observability target examples/dfr_target.json
homological-observability design examples/dfr_design.json --output-dir dfr-design
```

The [target guide](docs/TARGET_TASKS.md#use-your-own-target) shows how to use your
own graph, fixed records, targets and candidate channels. Each output directory
must be new so that earlier results remain available for comparison and replay.

## Compare counter configurations

Suppose your model has a four-state ring and a seven-state ring joined by a
bridge. State snapshots leave some circulation between observations unknown.
You can add a counter on either ring: **which choice postpones the earliest
remaining cycle ambiguity?**

Call the signed edge counter on the short ring $x$, and the one on the long
ring $y$. A forward crossing adds one and a reverse crossing subtracts one.
The built-in study compares these choices with snapshots alone and with
weighted combinations of the same counters.

### Run the bridge study

Create the study input, then run it into a new results directory:

```bash
homological-observability study-example bridge --output bridge-study.json
homological-observability compare bridge-study.json --output-dir bridge-results
```

The terminal output begins:

```text
Connected rings: select a counter and detect redundancy - COMPLETE
With one channel, which candidate delays the first hidden free layer?
```

Open **`bridge-results/comparison.md`** for the findings and their exact
witnesses. Start with these three configurations:

| Configuration | First hidden layer | Remaining hidden rank |
| --- | ---: | ---: |
| Snapshots only | 2 | 2 |
| Counter $x$ on the four-state ring | 4 | 1 |
| Counter $y$ on the seven-state ring | 2 | 1 |

The first hidden layer identifies the earliest short-time order at which a
free cycle-history direction remains unresolved. A layer $m$ has accumulated
scale $T\delta^{m-1}$, where $T$ is observation time and $\delta$ is the sampling
interval, both in fixed reference-rate units. For this task, counting the
short ring is useful: it moves that first unresolved direction from layer two
to layer four. Counting the long ring leaves the earlier ambiguity in place.

Both choices leave one hidden direction, but they hide different directions.
The full study also shows that a weighted counter $z=2x+y$ ties $x$ on the
first-hidden-layer objective while retaining different information; adding
$2z$ alongside $z$ is redundant. This is why the report compares exact
information relations as well as scalar summaries.

`COMPLETE` means all six configurations were analyzed over the full integer
cycle group. It describes the scope of the calculation; the remaining hidden
directions describe the unresolved history. The study uses the sampling law
$\delta=T^{-3/8}$. The [comparison guide](docs/COMPARISON_GUIDE.md) explains all
six choices and their sampling interpretation.

Keep the results directory to share or repeat the study. Its `README.md`
gives the replay command, `study.json` holds the input, and `comparison.json`
retains the full structured evidence. Each run uses a new output directory.

## Analyze your own network

Use `analyze` for a single observation scheme, or `compare` for a study of
several counter configurations. Both take a graph and optional counter rules;
sampling parameters are optional. For a specific trajectory target, use
[`target` and `design`](docs/TARGET_TASKS.md#use-your-own-target) with the same
graph and cochain conventions.

### Analyze one configuration

Prepare `my-model.json` using the [model input guide](docs/MODEL_GUIDE.md),
then run:

```bash
homological-observability analyze my-model.json
```

Each exported study also includes a model file for every candidate. For
example, you can use `bridge-results/models/config-x.json` with the same
command to inspect the short-ring counter on its own. The
[worked two-loop example](docs/END_TO_END_EXAMPLE.md) explains a single
analysis and its integer results.

### Compare your own configurations

Save a copy of `bridge-study.json` as `my-study.json` and adapt the same study:

1. Set the study `name`, its `question`, and `model.name` to describe your task.
2. Replace `model.vertices` and `model.edges` with your graph.
3. Give each candidate an `id` and a readable `label`, then define its counters
   in `readouts`. Each integer edge coefficient specifies a signed increment;
   an empty readout list represents snapshots alone.
4. Replace the example's `alpha: 0.375` with your own sampling exponent, or
   remove it to compare graph and counter information without a sampling law.
   For a finite-scale request, remove `alpha` and set both `observation_time`
   and `sampling_interval` in the stated reference-rate units.
5. Set `analysis.max_cycles` in the study JSON to bound the default cycle
   enumeration, then run into a new directory:

```bash
homological-observability compare my-study.json --output-dir my-results
```

The [input guide](docs/MODEL_GUIDE.md) explains how to translate a physical
model into graph and counter fields. The [comparison guide](docs/COMPARISON_GUIDE.md#compare-your-own-configurations)
walks through editing a study and checking its assumptions.

For dense graphs, both `analyze` and `compare` accept
`--backend generators --max-generators 1000` to compute each integer layer
from [shortest-path cycle generators](docs/CONVENTIONS.md#shortest-path-generators)
within the chosen budget. On the complete graph with eight vertices,
56 generators give the same layers as all 8,018 simple cycles.

`LIMIT_REACHED` identifies the exhausted limit. `PARTIAL_HORIZON` restricts
conclusions to the computed layers. The [status guide](docs/COMPARISON_GUIDE.md#check-completeness-and-recover-from-errors)
explains how to continue each calculation.

## Python API

Use a `ChannelExperiment` to keep the physical channels and calibration together.
Its `RecordStudy` retains this acquisition when you change the target or loss.
Here the integer estimate and both event decisions use exactly the same frames.

```python
from homological_observability import ChannelExperiment, RecordStudy
from homological_observability.record_io import print_record_result, recording_example

request = recording_example("posterior", "noisy-double-dot")
device = ChannelExperiment.from_request(request)
study: RecordStudy = device.record(
    "double-dot-51",
    request["record"],
    target=request["target"],
    query=request["query"],
    weights=request["weights"],
)
integer = study.run()
event = study.revise(query={"kind": "nonzero"}).run()
costly_miss = study.revise(query={"kind": "nonzero", "false_negative": 5}).run()
print_record_result(event)
print_record_result(costly_miss)
```

Run this example with `python` in the activated environment. The installed
package includes the bridge model.

```python
import homological_observability as ho

study = ho.load_study_example("bridge")
comparison = ho.compare_configurations(study)
print(ho.render_comparison_text(comparison))
```

In the report, counting the short ring moves the first hidden layer from 2
to 4. Counting the long ring leaves it at 2. The [bridge study](#compare-counter-configurations)
explains why two counters with the same remaining hidden rank give different results.

For your own structural study, use `ho.load_study("my-study.json")`. For
one configuration, load the graph and readouts with `ho.load_model(path)`.
These functions are available in the imported module `ho`.

| Structural task | Python functions |
| --- | --- |
| [Analyze a model](docs/MODEL_GUIDE.md) | `analyze_model` |
| [Compare counters](docs/COMPARISON_GUIDE.md) | `compare_configurations` |
| [Design a readout](docs/TARGET_TASKS.md#three-calculation-interfaces) | `analyze_target`, `design_readouts`, `evaluate_target` |
| [Critical limit](docs/CRITICAL_EXPERIMENT.md) | `analyze_critical_model` |

For **finite observations**, choose the input that matches your study.

- With [one measured record](docs/FINITE_RECORDS.md#use-your-own-model), call `ho.infer_target_posterior(request)`.
- To [compare protocols on the same event paths](docs/FINITE_RECORDS.md#compare-recording-protocols), supply complete histories or simulate them from a known model.
- To [plan an independent trajectory](docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time), pass the calibrated model and proposed protocols to `ho.compare_recording_protocols(request)`. Short schedules can be evaluated by enumerating the possible frame sequences.

For paired trajectory data and `dfr.evaluate_predictions`, see the
[scientific ML example in Python](docs/SCIENTIFIC_ML.md#supply-your-models-predictions).

The guides include editable inputs and result handling. The
[output guide](docs/OUTPUT_CONTRACT.md) describes the structured results and exit codes.
The [target guide](docs/TARGET_TASKS.md#json-and-replay) covers target requests,
results and replay.

## Scope and interpretation

The software computes exact integer cycle lattices, their visible images and
hidden directions. It retains finite-index information, such as parity,
that ordinary real rank can miss. Counter comparisons use these exact
relations on the reported scope.

The long-time thresholds and entropy coefficients assume a known, fixed generator
on a finite, connected simple graph, positive rates in both directions on each
edge, a stationary initial state, regular noiseless snapshots and fixed exact
integer readouts.

On a regular noiseless grid, `posterior` conditions on the first state and
estimates the distribution of one integer target at joint target-and-counter
rank one or two. A target already determined by the observations can also be
decoded at higher rank. For finite marked records, specify the directed physical
channels, initial preparation and detector model. Prescribed irregular frames,
frame likelihoods and several candidate rate models are supported. Unit marks
and ideal masks also admit a Fourier enclosure.
See the [scientific scope](docs/SCIENTIFIC_SCOPE.md) for the assumptions.
The [paper map](PAPER_MAP.md) connects implemented objects to the theoretical
results and the reproduced finite-model calculations.

### Exact sampling requests

In Python, use `Fraction("1/3")` for an exact sampling exponent. Model and
study format 2 accept `"alpha": "1/3"`.
This gives an exactly critical fourth layer. A JSON number such as
`0.3333333333333333` keeps its binary floating-point value and gives a slightly
positive exponent at that layer. Use the fraction when your intended law is
exactly one third. Phase classification uses the exact value supplied.

Reports follow the request: structure alone shows hidden information and
counter relations; an exponent adds phases and entropy contributions; a
finite observation time and interval add exposure scales with each hidden
graded quotient. Each result states which layers were computed.

## Reproduce the paper evidence

Start with [Install](#install) in a new working directory; the package includes
the models and reference data needed here. Then regenerate the finite-cycle
calculations and compare them with the packaged references:

```bash
homological-observability reproduce --check --output-dir generated_results
```

Successful verification prints:

```text
PASS: all calculation checks completed
PASS: generated tables agree with frozen reference results
```

Open `generated_results/REPORT.md` to read the results of your run. The table
below links to the repository’s reference copies.

| What to inspect | Reference files |
| --- | --- |
| Interpretation of the checks | [Computational report](results/REPORT.md) · [Data sources](docs/DATA_SOURCES.md) |
| Three numerical checks in one figure | [PNG preview](results/companion_summary.png) · [Scalable SVG](results/companion_summary.svg) |
| Numerical values | [Appendix checks](results/selected_appendix_checks.csv) · [Critical kernels](results/critical_kernel_results.csv) |

The calculations cover finite-cycle bridge posteriors, critical kernels, a Poisson-averaged MAP
identity, and reciprocal-lattice peak suppression. The
[reproduction output guide](docs/OUTPUT_CONTRACT.md#paper-reproduction)
explains the numerical tolerances and how to read the file checksums.

### Full verification from source

From the unpacked candidate source directory containing `quickstart.py`, use the same source revision for the tests and the paper reference calculations.

Run `python3 quickstart.py` on macOS or Linux, or `py -3.12 quickstart.py` on
Windows. To install the checkout in an existing activated environment for
interactive use, run `python -m pip install .` from the repository root.

The script installs pinned dependencies in the repository's `.venv`, runs
the reader-side test suite, and reproduces the frozen paper calculations.

<details>
<summary>Verification environment and earlier releases</summary>

`quickstart.py` reuses `.venv` for the same Python version and recreates it
when the interpreter's major or minor version changes. Keep any separately
managed environment in another directory. Installation needs internet access.
Fresh outputs are kept separate from the reference files in `results/`.

For historical reproduction, the
[2.0.0 source archive](https://zenodo.org/records/23618828) includes that
release's code, documentation, tests, dependency pins and reference results.
Unpack `homological-observability-2.0.0-source.zip` into a separate directory
and run the same script from its root.

</details>

### Finite-ring bridges

To inspect winding probabilities between opposite-vertex snapshots on a
symmetric four-state ring, run from the source directory:

```bash
.venv/bin/python explore_cycles.py --cycle 4 --residue 2 --delta 0.1
```

On Windows:

```powershell
.venv\Scripts\python.exe explore_cycles.py --cycle 4 --residue 2 --delta 0.1
```

The two shortest routes have equal weight. The table also reports the
probability mass covered by the displayed range.

## Documentation and feedback

| What you need | Guides and references |
| --- | --- |
| Prepare inputs and compare measurements | [Model inputs](docs/MODEL_GUIDE.md) · [Counter comparisons](docs/COMPARISON_GUIDE.md) · [Table import and replay](docs/AGENT_GUIDE.md) |
| Analyze observations or predictions | [Finite records and protocols](docs/FINITE_RECORDS.md) · [Target and readout design](docs/TARGET_TASKS.md) · [Two-contact example](docs/TWO_CONTACT.md) |
| Connect a calculation to the theory | [Paper map](PAPER_MAP.md) · [Scientific scope](docs/SCIENTIFIC_SCOPE.md) · [Critical experiments](docs/CRITICAL_EXPERIMENT.md) |
| Check a target derivation | [Technical note](docs/TARGET_THEORY.md) · [Printable PDF](docs/TARGET_THEORY.pdf) · [Validation results](docs/TARGET_VALIDATION.md) |
| Interpret an output or check a method | [Output fields and status codes](docs/OUTPUT_CONTRACT.md) · [Conventions](docs/CONVENTIONS.md) · [Numerical methods](docs/NUMERICS.md) |
| Verify paper results | [Reproduction commands](#reproduce-the-paper-evidence) · [Computational report](results/REPORT.md) · [Data sources](docs/DATA_SOURCES.md) |

For version history, see the [changelog](CHANGELOG.md). The
[contributing guide](CONTRIBUTING.md) explains how to propose changes.
Use [Issues](https://github.com/yeruciwenrou-dotcom/homological-observability/issues/new/choose)
to report a problem or discuss a research use.

## Citation and license

Cite the paper for theoretical results and the software for computations.
When your work uses both, cite them separately.

### Paper

<details>
<summary>Copy the paper citation as BibTeX</summary>

```bibtex
@misc{liu2026stochastic_histories,
  author = {Liu, HongZheng and Tian, YiNuo and Wu, Zhiyue and Cheng, Jianqun},
  title = {{Stochastic Histories at Finite Temporal Resolution:
            Homological Observability and Information Phase Diagrams
            in Markov Jump Processes}},
  year = {2026},
  howpublished = {Zenodo},
  doi = {10.5281/zenodo.23424849},
  url = {https://doi.org/10.5281/zenodo.23424849},
  note = {Preprint, version 1}
}
```

</details>

### Software

For work using this candidate, record the package version (`2.3.0rc14`) and
the Git commit used alongside the [software series DOI](https://doi.org/10.5281/zenodo.23329442).

For computations made with [version 2.2.0](https://github.com/yeruciwenrou-dotcom/homological-observability/releases/tag/v2.2.0), cite:

> Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026). *Homological Observability:
> Cycle Histories and Sampling Thresholds in Markov Jump Processes* (Version 2.2.0) [Computer
> software]. https://doi.org/10.5281/zenodo.24422331

GitHub's citation menu and
[`CITATION.cff`](CITATION.cff) provide the software citation.

Software authors: HongZheng Liu, YiNuo Tian, Zhiyue Wu, and Jianqun Cheng.

The code is licensed under MIT. The bundled MINFLUX trace is licensed under CC BY 4.0, and the F₁ channel export includes MIT-licensed upstream material. See the third-party [notices](NOTICE). The archived paper is licensed under CC BY 4.0.
