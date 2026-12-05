# Homological Observability

> **Homological observability** is the recoverability of a system's accumulated cycle history from observations at finite temporal resolution. Its physical origin is that evolution unfolds continuously in time while every real measurement is finite, so a detector can read the same state twice and still miss a complete turn between readings. See [Physical interpretation](#physical-interpretation) for the physical picture.

This package provides an open-source, **general-purpose research toolkit for homological observability**. With your own network, fitted model, or measured records, you can identify which loops and net counts (such as ATP hydrolyzed, electrons transferred, or turns completed) your measurements hide, test whether your sensors or machine-learning features determine a target, infer counts from noisy data, and compare measurement schemes before the next experiment.

The theoretical framework was introduced by Liu, Tian, Wu, and Cheng in *[Stochastic Histories at Finite Temporal Resolution: Homological Observability and Information Phase Diagrams in Markov Jump Processes](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)* (2026). The toolkit reproduces the paper's finite-model calculations and extends computational analysis to parallel physical channels, calibrated noisy detectors, and prospective measurement design.

---

**[Install & try a finite record](#install)** · Infer a noisy count and plan the next frame in two commands.  
[Use your own data](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md) · [Research tasks](#research-tasks) · [Worked examples](#worked-examples-across-domains) · [Python API](#python-api) · [Paper](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

- **Residual history uncertainty, even at zero-dissipation equilibrium.** Finite sampling still hides integer loops and discrete parities missed by real linear rank; find exact sampling thresholds, locate hidden cycle directions, and compare counters (see the [bridged-ring study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#compare-counter-configurations) and [35-state critical example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md#recover-a-target-from-known-opportunities-and-readouts)).
- **Rate-free identifiability for targets and parallel steps.** From structure alone, prove whether readouts fix a target, separate identical-looking parallel steps (ATP step vs. thermal slip), and select minimum candidate sensors for those single-step alternatives (see the [parallel-channel example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#distinguish-parallel-physical-events)).
- **Noisy-record inference and certified error bounds.** From irregular, noisy frames with calibrated detectors, compute count posteriors and error risk, test decision-cost sensitivity on the same record, and certify numerical bounds on supported ideal-mask models (see the [double quantum dot](#try-a-finite-record) and [F₁-ATPase example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation)).
- **Predict wrong-count risk before acquisition.** Given a system and detector model, estimate how changing the sampling times or adding a counter affects the probability of a wrong count (see the [double quantum dot example](#try-a-finite-record) and the [held-out chiral-spinner study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#does-one-more-frame-help-on-real-rotor-recordings)).
- **Scientific ML feature audits and exact coset projection.** Before training, the toolkit determines whether the input features uniquely specify the target count. It can show two trajectories with identical features but different target counts. It also projects model predictions onto the integer values compatible with each record (see the [flashing-ratchet example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#target-analysis-and-scientific-ml)).
- **Import your own data tables and fitted models.** Read displacement from CSV/NumPy position traces, such as the [MINFLUX kinesin trace](#worked-examples-across-domains). For physical counts, supply a calibrated model or use the report to identify missing inputs. Import [upstream transition matrices](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#import-an-upstream-transition-matrix-or-generator), delegate tasks to AI agents via versioned schemas, and verify saved runs with `replay`. See the [import and agent guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md).

<a id="choose-a-task"></a>
<a id="what-you-can-do"></a>
<a id="research-questions"></a>

## Research tasks

| Research task | Start here |
| --- | --- |
| **Analyze hidden cycles and asymptotic sampling thresholds** | [Analyze a network](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#analyze-your-own-network) · [Model guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/MODEL_GUIDE.md) |
| **Compare counter configurations for containment, incomparability, and redundancy** | [Bridge study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#compare-counter-configurations) · [Comparison guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md) |
| **Build a critical-limit experiment and compute conditional group recovery** `extended in 2.3` | [Critical experiments](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md) · [35-state recovery](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md#recover-a-target-from-known-opportunities-and-readouts) |
| **Test if readouts fix a target, decode counts, or separate parallel steps** `extended in 2.3` | [Graph targets](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#use-your-own-target) · [Parallel events](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#distinguish-parallel-physical-events) |
| **Infer counts from noisy records and revise queries or decision costs** `new in 2.3` | [Try a finite record](#try-a-finite-record) · [Noisy records](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) · [Revise a record](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#reuse-one-calibrated-experiment) |
| **Certify a posterior with a rigorous numerical error enclosure** `new in 2.3` | [Fourier enclosure (F₁-ATPase)](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation) · [Enclosure methods](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/NUMERICS.md#fourier-enclosure-for-ideal-observation-masks) |
| **Compare recording protocols and plan the next measurement** `extended in 2.3` | [Compare protocols](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#compare-recording-protocols) · [Plan a measurement](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) · [Rotor study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings) |
| **Audit ML features, project onto legal integer cosets, and score models** `extended in 2.3` | [Scientific ML example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#target-analysis-and-scientific-ml) · [Evaluate predictions](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md#supply-your-models-predictions) · [Legal coset action](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md#choose-an-action-in-the-observed-integer-coset) |
| **Import your own table or fitted model, qualify weights, and replay runs** `new in 2.3` | [Import table](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#import-your-own-measurement-table) · [Import model](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#import-an-upstream-transition-matrix-or-generator) · [Qualify weights](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#carrying-current-weights-to-an-independent-acquisition) · [Replay](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#revise-a-saved-task-and-replay) |
| **Reproduce the paper's frozen reference calculations** | [Reproduce evidence](#reproduce-the-paper-evidence) · [Paper-to-code map](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/PAPER_MAP.md) |

<a id="new-in-23"></a>
<a id="user-content-new-in-23"></a>
<a id="new-in-23-release-candidate"></a>
<a id="user-content-new-in-23-release-candidate"></a>

Running the `2.3` release candidate? See the [full changelog](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md) for all user-visible updates.

## Physical interpretation

**Knowing the dynamical law does not make the realized history transparent.** An unresolved local back-and-forth leaves net transport unchanged, whereas an unresolved winding shifts the net cycle count by an integer that accumulates under time concatenation. This mechanism already appears on the simplest cycle, a three-state ring: the direct jump A→B and the two-step detour A→C→B produce identical snapshots while differing by one closed loop. “Time accumulates the history, while finite access organizes its distinguishable structure” [[1, Sec. VIII]](https://zenodo.org/records/23424849/preview/Homological_Observability.pdf#page=26).

![Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.](https://raw.githubusercontent.com/yeruciwenrou-dotcom/homological-observability/release/2.3-candidate/docs/snapshot_ambiguity.svg)

### Temporal resolution must race a growing history

Across concatenated observation windows, unresolved cycle differences add as integers and are organized naturally by first integer homology. Extending the observation duration *T* brings more snapshots, yet it also lengthens the history to recover and multiplies the windows (roughly *T*/δ) in which rare detours pass undetected. On the paper's minimal ideal model [1] (a finite connected simple graph with known positive bidirectional rates, stationary preparation, regular noiseless snapshots, and exact integer counters), whenever hidden cycles remain, the earliest hidden layer *m* accumulates on the exposure scale λ<sub>*m*</sub> = *T*δ<sup>*m*−1</sup>. The graph topology is fixed; the distinguishability boundary is set jointly by the system and the recording protocol. Recovering the complete integer history as *T* grows requires a superlinear snapshot budget (*N*<sub>*T*</sub> / *T*<sup>*m*/(*m*−1)</sup> → ∞). This threshold marks an information phase transition. At the critical scale, distinct histories compatible with the same record can retain nonzero limiting probabilities. Under coarser power-law sampling, unresolved free cycle directions contribute a term proportional to log *T* to the residual entropy.

### Even at zero-dissipation equilibrium, exact history recovery can still fail

**Even under detailed balance with zero mean current and zero trajectory entropy production, this observability boundary persists.** Entropy production reads time-reversal asymmetry, whereas history recovery reads differences between path branches compatible with the same record. Even on this simplest symmetric three-state ring with unit rates (1 s⁻¹ in each direction), two readings of state A one second apart still leave a **15.83%** chance of nonzero net winding. Even when a record tracks macroscopic transport fluctuations accurately on the √*T* scale, the optimal probability of recovering the exact integer cycle count can still vanish as *T* grows. Likewise, two readouts with the same hidden free rank and leading entropy slope can still achieve strictly different critical recovery once discrete integer parity (finite torsion) is retained.

### From recovery hierarchies to instrument design

The short-time occurrence laws and concatenation relations of unresolved path substitutions organize identifiable history information into a hierarchy of recovery scales. Practically, this shifts measurement design from brute-force faster sampling to targeted observation: adding a counter that resolves all hidden directions in the earliest remaining layer lowers the required snapshot scaling. Real experiments also introduce parallel physical channels (such as an electron entering a two-contact island from either lead, or an ATP step versus a thermal slip, which denser vertex snapshots alone cannot separate) and detector noise. This toolkit combines the paper's exact ideal-model calculations with quantitative inference and measurement design for calibrated noisy instruments. For full assumptions and derivations, see [Physical interpretation and scientific scope](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_SCOPE.md) and the paper [1].

## Install

Use Python 3.11–3.13. Download the [candidate source](https://github.com/yeruciwenrou-dotcom/homological-observability/tree/release/2.3-candidate) using **Code → Download ZIP**, open the directory containing `pyproject.toml`, and install in an activated virtual environment:

```sh
python -m pip install .
homological-observability --version
```

The candidate reports `2.3.0rc14`. For earlier releases, see the [2.2.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.2.0/README.md), [2.1.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.1.0/README.md#install), [2.0.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md), and [format history](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md#reading-earlier-records).

## Try a finite record

Estimate the net electron count across the middle junction of a double quantum dot (51 simulated frames, physical rates from Singh et al. [2], three illustrative detector models), then compare adding a frame on a newly prepared 20 ms trajectory using precomputed detector weights:

```sh
homological-observability posterior --example noisy-double-dot --output-dir dd-record
homological-observability compare-protocols --example noisy-double-dot --output-dir dd-study
```

The best integer count is **0** (52.77%), leaving a **47.23%** chance of a wrong integer call; nonzero probability is 47.23% (report zero under equal costs, or nonzero on the same 51 frames when missing a nonzero count costs five false alarms; run the first [Python example](#python-api) to inspect both decisions). Adding a 5 ms frame on a new 20 ms run lowers predicted wrong-count risk from **25.20%** to **23.85%**.

For your own model, import a raw table with `onboard` (use the `physical_count` goal for an editable request draft and calibration checklist), qualify model weights with `qualify-weights`, or export a template with `homological-observability posterior --example triangle --save-template my-ring.json`, edit it, run `homological-observability posterior my-ring.json --output-dir my-ring`, and verify with `homological-observability replay my-ring --output-dir my-ring-replayed`. We designed these interfaces so researchers can delegate calculations to AI agents, with versioned JSON schemas for requests, checklists for missing inputs, and `replay` for verifying saved runs (see the [import and agent guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md)).

## Worked examples across domains

The package applies to any finite-state Markov jump network with cumulative integer targets; bundled cases span active matter, mesoscopic transport, single-molecule biophysics, and scientific machine learning ([full provenance and licenses](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/DATA_SOURCES.md)):

- **Air-table chiral spinners** (experiment [3], trajectories [4], 50,575 held-out 1 s windows at 30 Hz): adding a midpoint frame reduces integer crossing error from 37.02% to 11.18% for the fitted model (prospective estimate: 20.56% → 9.98%) and from 32.75% to 8.08% for a same-information frequency baseline; thinning only the scoring reference to 2 Hz changes 14,027 labels (27.74%) and reverses the apparent gain for the baseline ([spinner study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings)).
- **Double dot and two-contact island.** The double dot uses published rates [2] and simulated detector frames. The [island](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TWO_CONTACT.md) is an illustrative unit-rate model with ideal charge readout: for net drain transfer the signed source counter gives zero expected error, while for total crossings source clicks give the lowest error (1.08%).
- **MINFLUX kinesin & six-state motor** (MINFLUX experiment [5], K28C trace [6]): [import the measured trace](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md) to examine mechanical displacement (331 localizations from 1,202 source rows). Liepelt and Lipowsky proposed the six-state motor model [7]. For our [constructed record](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#a-mechanical-and-chemical-target), the toolkit recovers a net ATP hydrolysis count of one from the endpoints (state 1 to state 4), zero net mechanical steps and zero net count on one chemical edge.
- **F₁-ATPase rotary catalysis.** The example combines the mechanism of Chen and Grubmüller [8] and Chen’s archived parameters [9] (972 reduced states, 8,856 channels) with hypothetical observation masks. The most probable net hydrolysis count is certified as zero (`--certify enclosure`). Its posterior probability is about 45.88%, below the 95% recovery threshold. The certified total-variation error for the full posterior is below 0.000075 ([Fourier enclosure](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation)).
- **Flashing ratchet (DFR, scientific machine learning).** With the ratchet model [10] and published rates [11], diagnose target sufficiency for `DeltaW = W_ON − W_OFF` (where `W_ON` and `W_OFF` count signed crossings of fixed cuts while ON and OFF), check integer-coset legality and optional coset projection, evaluate external ML predictions (7/13 natural held-out baseline, constructed ambiguity pair, 64/64 exact recovery with `W` and `W_ON`), and compare 8-snapshot protocols (39.95% → 15.42% → 0% mean risk) ([scientific ML guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md)).

## Try a counter comparison

Compare signed edge counters on a four-state ring and a seven-state ring joined by a bridge:

```bash
homological-observability study-example bridge --output bridge-study.json
homological-observability compare bridge-study.json --output-dir bridge-results
```

| Configuration | First hidden layer | Remaining hidden rank |
| --- | ---: | ---: |
| Snapshots only | 2 | 2 |
| Counter x on the four-state ring | 4 | 1 |
| Counter y on the seven-state ring | 2 | 1 |

Counting the short ring postpones the first unresolved cycle direction to layer four; the full study also exhibits a weighted counter that ties on scalar metrics while retaining incomparable information, plus channel redundancy ([comparison guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md)).

## Analyze your own network and exact sampling requests

Use `homological-observability analyze my-model.json` or adapt `bridge-study.json` with `compare` ([model guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/MODEL_GUIDE.md)); for dense graphs, pass `--backend generators --max-generators 1000` ([shortest-path generators](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CONVENTIONS.md#shortest-path-generators)). Model and study format 2 accept exact fraction strings such as `"alpha": "1/3"` for exact critical-layer classification.

## Python API

Use `ChannelExperiment` and `RecordStudy` to keep the acquisition fixed while revising the query or missed nonzero-count cost:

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

Run the bundled bridge comparison directly in Python:

```python
import homological_observability as ho

study = ho.load_study_example("bridge")
comparison = ho.compare_configurations(study)
print(ho.render_comparison_text(comparison))
```

## Reproduce the paper evidence

```bash
homological-observability reproduce --check --output-dir generated_results
```

Successful verification prints `PASS: all calculation checks completed` and `PASS: generated tables agree with frozen reference results` ([full verification guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#full-verification-from-source)).

<a id="documentation-theory-and-citation"></a>

## Documentation

- [Overview and README](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md)
- [Paper map](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/PAPER_MAP.md) · [Scientific scope](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_SCOPE.md) · [Count inference and measurement design](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/NOISY_RECORDS_AND_MEASUREMENT_DESIGN.md) · [Data sources](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/DATA_SOURCES.md)
- [Output contract](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md) · [Changelog](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md) · [Issues](https://github.com/yeruciwenrou-dotcom/homological-observability/issues)

## References

1. H. Liu, Y. Tian, Z. Wu and J. Cheng. **Stochastic Histories at Finite Temporal Resolution: Homological Observability and Information Phase Diagrams in Markov Jump Processes.** Zenodo, preprint v1 (2026). [doi:10.5281/zenodo.23424849](https://doi.org/10.5281/zenodo.23424849).
2. S. Singh et al. **Universal First-Passage-Time Distribution of Non-Gaussian Currents.** *Physical Review Letters* **122**, 230602 (2019). [doi:10.1103/PhysRevLett.122.230602](https://doi.org/10.1103/PhysRevLett.122.230602).
3. S. Li et al. **Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners.** *Communications Physics* **7**, 136 (2024). [doi:10.1038/s42005-024-01619-4](https://doi.org/10.1038/s42005-024-01619-4).
4. Shengkai Li. **Data for “Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners”.** Trajectory dataset, Zenodo, v1 (2024). [doi:10.5281/zenodo.10899899](https://doi.org/10.5281/zenodo.10899899).
5. J. O. Wirth et al. **Uncovering kinesin dynamics in neurites with MINFLUX.** *Communications Biology* **7**, 661 (2024). [doi:10.1038/s42003-024-06358-4](https://doi.org/10.1038/s42003-024-06358-4).
6. Jan Otto Wirth. **Uncovering kinesin dynamics in neurites with MINFLUX – Repository.** Dataset and analysis code, Zenodo, v1 (2024). [doi:10.5281/zenodo.10718784](https://doi.org/10.5281/zenodo.10718784).
7. S. Liepelt and R. Lipowsky. **Kinesin’s Network of Chemomechanical Motor Cycles.** *Physical Review Letters* **98**, 258102 (2007). [doi:10.1103/PhysRevLett.98.258102](https://doi.org/10.1103/PhysRevLett.98.258102).
8. Y. Chen and H. Grubmüller. **A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase.** *Nature Communications* **17**, 5310 (2026). [doi:10.1038/s41467-026-73844-0](https://doi.org/10.1038/s41467-026-73844-0).
9. Yixin Chen. **MarkovianF1: Custom codes for “A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase”.** Software, Zenodo, v1.0 (2026). [doi:10.5281/zenodo.19133448](https://doi.org/10.5281/zenodo.19133448).
10. É. Roldán and J. M. R. Parrondo. **Estimating Dissipation from Single Stationary Trajectories.** *Physical Review Letters* **105**, 150607 (2010). [doi:10.1103/PhysRevLett.105.150607](https://doi.org/10.1103/PhysRevLett.105.150607).
11. P. Seifner and R. J. Sánchez. **Neural Markov Jump Processes.** *Proceedings of the 40th International Conference on Machine Learning*, PMLR **202**, 30523–30552 (2023), Appendix J. [Paper and PDF](https://proceedings.mlr.press/v202/seifner23a.html).

## How to cite this project

Cite the paper [1] for theoretical results and the software for computations. For full references and BibTeX, see the [citation guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#citation-and-license). For work with this candidate, record version `2.3.0rc14` and the Git commit alongside the [software series DOI](https://doi.org/10.5281/zenodo.23329442). For computations with version 2.2.0, cite its [version DOI](https://doi.org/10.5281/zenodo.24422331).

Authors: HongZheng Liu, YiNuo Tian, Zhiyue Wu, and Jianqun Cheng. Code licensed under MIT; bundled MINFLUX trace under CC BY 4.0 and F₁ channel export includes MIT-licensed upstream material ([NOTICE](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/NOTICE)). Paper licensed under CC BY 4.0.
