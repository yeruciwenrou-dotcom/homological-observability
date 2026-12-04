# Homological Observability

**Homological observability is the recoverability of a system's accumulated
cycle history from observations with finite temporal resolution.**

A detector sees the same state one second apart on a symmetric three-state ring.
With each directed rate 1 s⁻¹, the posterior probability of nonzero winding is
15.83%, even at equilibrium. Use the observed states, available counters and a
calibrated detector to ask which histories fit and what another frame could resolve.

> **Paper:** Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026).
> *[Stochastic Histories at Finite Temporal Resolution: Homological Observability
> and Information Phase Diagrams in Markov Jump Processes](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)*

## Physical interpretation

The physical origin of homological observability lies in the tension between
a record’s finite temporal resolution and the cycle history a system accumulates
in continuous time.

Different paths can produce the same pair of snapshots. For example, a detector
on the three-state ring below records A and then B. Compare the direct jump
with the route through C.

![Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.](https://raw.githubusercontent.com/yeruciwenrou-dotcom/homological-observability/v2.2.0/docs/snapshot_ambiguity.svg)

Follow one path from A to B and return along the other. The loop shows how
the two possible histories differ by a whole turn. Even at exactly known
transition rates, both routes have positive probability given the same readings.

Longer observation gives you more snapshots, but it also extends the history
you want to recover. How fast must the sampling interval shrink to keep up?
The result assumes a known, fixed generator on finite, connected, simple support,
positive rates in both directions, stationary preparation, regular noiseless
snapshots and fixed exact integer counters. Under these assumptions, **the theory establishes an
information phase diagram and sharp sampling thresholds for recovering accumulated
cycle histories.** It describes how uncertainty grows, derives the conditional
laws at critical sampling scales and counts independent hidden cycle directions
at each scale. These transitions persist at equilibrium. Under detailed balance,
forward and reverse circulations cancel on average, while the winding of an
individual trajectory can remain uncertain.

In the [35-state critical experiment](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md) at θ = 1/2,
how much does each readout tell us about the joint winding and parity? Recovery
averaged over opportunities and readouts is 54.56% without an auxiliary readout,
55.87% with free winding alone and 97.66% with torsion parity alone.

**Version 2.3 release candidate**<br>
When two channels produce the same observed step, what actually moved? With
calibrated rates, preparation and detector response, estimate a net count from
one noisy record. Change the target or the cost of a missed event on those
same frames, then compare what an extra frame or counter would reveal on an
independent trajectory.

## Research tasks

- [Interpret a noisy detector record](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) and [revise the decision on the same frames](#python-api).
- [Plan the next measurement](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) under supplied candidate models. With complete or simulated event paths, [compare schedules on the same histories](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#compare-recording-protocols).
- [Analyze your own network](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#analyze-your-own-network) to find hidden cycle directions and their sampling thresholds. [Compare counter configurations](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md) or [test which supplied counters recover a chosen target](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md).
- [Import a trajectory table](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md) with its units and acquisition model. Replay the archived request.
- [Compare sensors on a two-contact island](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TWO_CONTACT.md) or [score an added frame on measured rotor trajectories](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings).
- [Evaluate scientific ML predictions](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md) on paired observations, with exact reconstruction and simple predictors as baselines.
- [Reproduce the paper's numerical results](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#reproduce-the-paper-evidence) or [construct a critical experiment](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md) from a graph and directed rates.

## Install

Use Python 3.11–3.13. Download the [candidate source](https://github.com/yeruciwenrou-dotcom/homological-observability/tree/release/2.3-candidate) using **Code → Download ZIP**.
Extract it, open the directory containing `pyproject.toml` and run these commands
in an activated virtual environment.

```sh
python -m pip install .
homological-observability --version
```

The candidate reports `2.3.0rc14`. For the preceding release, see the [2.2.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.2.0/README.md). To reproduce results from 2.1.0, follow its
[versioned guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.1.0/README.md#install). Earlier results have their
[2.0.0 reproduction guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md) and an
[input and output format guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md#reading-earlier-records).

## Try a finite record

What was the net electron count across the middle junction of a double quantum dot? The example uses 51
simulated frames, physical rates from Singh et al. and illustrative detector
calibrations. [Rate source](https://doi.org/10.1103/PhysRevLett.122.230602)

```sh
homological-observability posterior --example noisy-double-dot --output-dir dd-record
homological-observability compare-protocols --example noisy-double-dot --output-dir dd-study
```

The most probable net count is zero (52.77%). The probability of a nonzero net count
is 47.23%. With equal costs, report zero. If a miss costs five false alarms,
report nonzero. The planning command uses detector-model weights supplied with
its example. For a new, independent 20 ms trajectory, adding a frame at 5 ms
reduces predicted wrong-count risk from 25.20% to 23.85%. The CLI reports in
`dd-record` and `dd-study` give the integer estimate and the next-trajectory
comparison. Run the first [Python example](#python-api) to print both decisions
on the same 51 frames.

A measured [rotor example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings)
uses one training run and three held-out runs. The reference integer crossing counts are reconstructed from the 30 Hz angular recordings. A midpoint
frame reduces model error from 37.02% to 11.18%. A frequency decoder trained
on the same information improves from 32.75% to 8.08%. These are equal-run
averages across 50,575 scored windows. Both decoders favor the extra frame
against this reference. With predictions fixed, thinning the scoring reference
to 2 Hz reverses the midpoint's apparent benefit for the frequency decoder.

In a flashing ratchet, the total-turn counter (`W`) records the sum of the
signed turns made while the potential is ON and OFF. How well can you infer
their difference (`DeltaW`, ON minus OFF) from that total and a set of snapshots?

```sh
homological-observability posterior --example dfr --output-dir ratchet-record
homological-observability compare-protocols --example dfr --output-dir ratchet-study
```

In `ratchet-record/report.txt`, one trajectory has 50 snapshots and a total
turn count that allows only even values of `DeltaW`. Given this record and
the supplied rates, zero has probability 99.63%.

In `ratchet-study/report.txt`, each protocol uses the same 64 simulated paths
with eight snapshots per path. The mean conditional probability of a wrong
best guess is 39.95% with snapshots alone, 15.42% with total turns added,
and zero when ON turns (`W_ON`) are also recorded. The two counters give
`DeltaW = 2 W_ON − W` on every path.

For your own system, export an independent input with
`homological-observability posterior --example triangle --save-template my-ring.json`.
Edit `my-ring.json` to supply your labeled states, rates and measurements,
then run `homological-observability posterior my-ring.json --output-dir my-ring`.
Keep that run directory unchanged; a colleague can verify it with
`homological-observability replay my-ring --output-dir my-ring-replayed`.
For another question, edit the independent input and use a new output directory.
The [finite-record guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md) also gives a Python
example and explains the numerical precision reported with each result. A
[molecular-motor example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#a-mechanical-and-chemical-target)
uses mechanical and chemical counts to infer net ATP hydrolysis in the
six-state kinesin model of [Liepelt and Lipowsky (2007)](https://doi.org/10.1103/PhysRevLett.98.258102).

## Try target diagnosis and observation design

The discrete flashing ratchet example uses 50 snapshots per path on the same
64 trajectories. Which counters determine `DeltaW` for every history, and
how well can a predictor use the available measurements? The
[model and parameter sources](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md#model-and-data-provenance)
are documented in the scientific ML guide. Run the bundled CPU case:

```bash
python -m homological_observability.applications.dfr run --output-dir dfr-case
```

Read `dfr-case/report.txt`:

- Snapshots and W leave DeltaW unresolved.
- Adding W_ON or W_OFF determines DeltaW; one added scalar channel is the
  minimum within the supplied candidate pool.
- The `w-on` and `all` schemes each recover `DeltaW` exactly on all 64 bundled
  trajectories.
- With snapshots and W as the available inputs, the training-median baseline
  matches `DeltaW` on 7 of 13 held-out paths. A separate pair of paths tests
  what identical inputs can leave unresolved.

The diagnosis helps choose between adding a counter to future collection,
replaying complete event logs, or adapting the prediction target and evaluation
to the available records.

The [scientific ML tutorial](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md) explains the model's
sources, paired observation schemes and prediction interface. Users can train
models separately and submit point predictions for evaluation.

Use the [target guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md) to define your own graph,
fixed counters, targets and candidate channels. Saved requests, results and
reports support inspection and replay.

## Try a counter comparison

A four-state ring and a seven-state ring are connected by a bridge. You can
count signed crossings on either ring: which choice postpones the earliest
remaining cycle-history ambiguity?

```bash
homological-observability study-example bridge --output bridge-study.json
homological-observability compare bridge-study.json --output-dir bridge-results
```

Open `bridge-results/comparison.md`. The study completes all six candidates;
three of its results are:

| Configuration | First hidden layer | Remaining hidden rank |
| --- | ---: | ---: |
| Snapshots only | 2 | 2 |
| Counter x on the four-state ring | 4 | 1 |
| Counter y on the seven-state ring | 2 | 1 |

Counting the short ring postpones the first unresolved cycle direction to
layer four. Counting the long ring leaves the earlier ambiguity in place.
The two counters retain different information, even though each leaves one
hidden direction. The study also shows that a weighted counter can tie a
scalar objective without retaining the same information, and that a
proportional extra channel is redundant.

The [worked comparison](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md)
explains the hidden layers and the example's sampling law. `COMPLETE` records
the scope of the calculation; the report describes the remaining ambiguity.
The bundle contains structured results, exact witnesses, the input, and replay
instructions. Each run uses a new output directory.

## Reproduce the paper evidence

After installing the package above, run:

```bash
homological-observability reproduce --check --output-dir generated_results
```

This command regenerates the paper's finite-model calculations, compares them
with the packaged reference data, and writes `generated_results/REPORT.md`
and `generated_results/companion_summary.png`. Successful verification prints
`PASS: all calculation checks completed` and
`PASS: generated tables agree with frozen reference results`.
The output directory also contains the numerical CSV tables and a
[scalable version of the summary figure](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/results/companion_summary.svg).
For pinned dependencies
and the reader-side test suite, follow the
[reproduction guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#full-verification-from-source).

## Analyze your own network

For one observation scheme, prepare `my-model.json` with your graph, optional
counter rules, and any sampling parameters. The
[model input guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/MODEL_GUIDE.md)
explains the fields and includes a complete example. Run:

```bash
homological-observability analyze my-model.json
```

To compare several counter configurations, adapt the bridge study.
Save a copy of `bridge-study.json` as `my-study.json`. Update the study and
model names, research question, graph, and candidate counters. Replace the
example's `alpha: 0.375` with your own sampling exponent, or remove it for a
comparison of graph and counter information alone. Set `analysis.max_cycles`
in the study JSON to bound the default cycle enumeration, then run:

```bash
homological-observability compare my-study.json --output-dir my-results
```

The [study editing guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md#compare-your-own-configurations)
walks through these choices. The [input guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/MODEL_GUIDE.md)
describes signed edge increments, sampling units, validation, and resource
limits.

For dense graphs, both `analyze` and `compare` accept
`--backend generators --max-generators 1000` to compute the integer layers
from shortest-path cycle generators. On the complete eight-vertex graph,
56 generators recover the layers obtained from all 8,018 simple cycles.
The [integer backend guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CONVENTIONS.md#shortest-path-generators)
explains the output and work budgets. Each exported study also includes a
model file for every candidate.

## Exact sampling requests

Model and study format 2 accept `"alpha": "1/3"`.
This gives an exactly critical fourth layer. A JSON number such as
`0.3333333333333333` keeps its binary floating-point value and gives a slightly
positive exponent at that layer. Use the fraction when your intended law is
exactly one third. Phase classification uses the exact value supplied.

Reports follow the request: structure alone shows hidden information and
counter relations; an exponent adds phases and entropy contributions; a
finite observation time and interval add exposure scales with each hidden
graded quotient. Each result states which layers were computed.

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

Run this with the virtual environment's Python interpreter:

```python
import homological_observability as ho

study = ho.load_study_example("bridge")
comparison = ho.compare_configurations(study)
print(ho.render_comparison_text(comparison))
```

Use `ho.load_study("my-study.json")` for your own study. The
[output guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md)
describes structured results and renderers for single-configuration analysis
and rate-dependent critical experiments. Use `ho.infer_target_posterior(request)`
for a finite record and `ho.compare_recording_protocols(request)` for a paired
study. Both take the same dictionaries described in the
[finite-record guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md).

## Interpretation and further reading

Integer lattice calculations and finite catalogues are exact when complete.
Sampling thresholds, phase labels, and entropy coefficients describe long-time
asymptotic limits under the stated model assumptions. For a regular noiseless record
the software first determines which target values are compatible with its
endpoints and counters. Numerical probabilities for one scalar target are
supported at effective joint integer rank one or two. A target fixed by the
observations can also be decoded at higher rank. The finite marked-record solver
accepts directed parallel channels, explicit preparation, prescribed irregular
frames and calibrated detectors. A paired study reports
how the conditional error changes with the recording protocol. Its report
also identifies unresolved records and the resources used by each protocol.

- [Overview and first study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md)
- [Scientific assumptions and research uses](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_SCOPE.md)
- [Integer layers and sampling: a worked two-loop example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/END_TO_END_EXAMPLE.md)
- [Rate-dependent critical experiments](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md)
- [Changes by version](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md)
- [Report an issue](https://github.com/yeruciwenrou-dotcom/homological-observability/issues)

## Theory and citation

The [paper map](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/PAPER_MAP.md)
connects the software's calculations to the theoretical results and paper evidence.

Cite the paper for theoretical results and the software for computations.
When your work uses both, cite them separately. The
[citation guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#citation-and-license)
provides the full paper and software references and a copyable paper BibTeX entry.
For computations made with version 2.2.0, cite its
[version DOI](https://doi.org/10.5281/zenodo.24422331). The
[software series DOI](https://doi.org/10.5281/zenodo.23329442) identifies all releases.

Authors: HongZheng Liu, YiNuo Tian, Zhiyue Wu, and Jianqun Cheng.

The code is licensed under MIT. The bundled MINFLUX trace is licensed under CC BY 4.0, and the F₁ channel export includes MIT-licensed upstream material. See the third-party [notices](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/NOTICE). The archived paper is licensed under CC BY 4.0.
