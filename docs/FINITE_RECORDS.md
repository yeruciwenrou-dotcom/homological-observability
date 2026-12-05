# Inferring a target from a finite record

Which integer counts fit one recorded trajectory? Would a different measurement
reduce the risk of reporting the wrong count on the next run? The
[two-contact island derivation](NOISY_RECORDS_AND_MEASUREMENT_DESIGN.md)
shows how the joint law of the count and the readings answers both questions.
Select the example that matches what you can observe.

| Research question | Example result |
| --- | --- |
| [What do my state snapshots and counters determine?](#use-your-own-model) | For a flashing ratchet, the supplied 50 snapshots and total count W = 0 allow only even values of `DeltaW`. At the supplied rates, zero has probability 99.63%. |
| [What can a noisy detector tell me about this run?](#observe-a-detector-and-infer-a-physical-channel-count) | In 51 simulated double-dot frames the net count is nonzero with probability 47.23%. Increasing the cost of a miss changes the action. |
| [Which extra frame or sensor should I use next?](#choose-a-sensor-or-acquisition-time) | For a new double-dot run, adding a frame at 5 ms reduces the predicted wrong-count risk from 25.20% to 23.85%. |
| [Does a finer schedule help on measured trajectories?](#real-spinner-recordings) | Test a midpoint frame on three held-out spinner recordings against a 30 Hz reference and a frequency decoder. |

For ideal state masks and a requested error bound, see [Certify an ideal-mask observation](#certify-an-ideal-mask-observation).

The flashing-ratchet example uses the six-state model [1] with rates from Seifner and Sánchez [2]. The two commands below compare inference on one record with
[re-observing the same 64 paths under different counter schemes](#compare-recording-protocols).
The target `DeltaW` is the signed crossings of the marked cut while the potential is ON minus those while it is OFF. After [installation](../README.md#install), run each
command in the activated environment and choose a fresh output directory.

```sh
homological-observability posterior --example dfr --output-dir dfr-record
```

Open `dfr-record/report.txt` for the probabilities from the single record.

```sh
homological-observability compare-protocols --example dfr --output-dir dfr-protocols
```

Open `dfr-protocols/report.txt` for the comparison across the 64 paths.

Each directory includes `result.json` and the `request.json` used for that
calculation. Keep the archived files unchanged. To verify the saved run, use
`homological-observability replay RUN_DIR --output-dir NEW_REPLAY_DIR`.
The replay report gives the archive checksum check and the scientific comparison.
When the software or environment changes, `replay.run_provenance_changes` in
`result.json` records the archived and current identities, including those of
posterior and structure calculations embedded in an import. An identical scientific
result can therefore be reproduced on a different machine.
For a revised calculation, copy its request to an independent input file and
write the new result into a new output directory.
The Python functions `infer_target_posterior(request)` and
`compare_recording_protocols(request)` accept the same dictionaries as the CLI.

## Use your own model

The [installed package](../README.md#install) includes a three-state ring example.
To use it as a template for your own model, export an independent input file
named `ring.json`.

```sh
homological-observability posterior --example triangle --save-template ring.json
```

In `ring.json`, replace the state labels and support edges with those of your model.
The graph follows the existing [model format](MODEL_GUIDE.md). Its `readouts`
are observed counters. The `target` field is a single integer edge cochain in
the same format. A coefficient on `["c","a"]` counts forward crossings
positively and reverse crossings negatively. Use `target_unit` for the
physical unit. To estimate probabilities from known rates, supply one positive
finite rate in each direction of every support edge, labeled by its `from`
and `to` states in inverse units of `time_unit`. The diagonal follows from
zero row sums. Omit `rates` to check which target values fit the record.

Give `record.times` and `record.states` on a regular grid and supply one
whole-record signed integer per channel in `record.counts`. The model assumes
a time-homogeneous finite-state jump process, fully observed noiseless snapshot
states and exact net counters. The posterior conditions on the first state. A
single snapshot spans zero time, so all counters and the target must be zero
on that empty path. After editing the independent request, save a new run and
verify it:

```sh
homological-observability posterior ring.json --output-dir ring
homological-observability replay ring --output-dir ring-replayed
```

Open `ring/report.txt` to read the result. For the next revision, edit
`ring.json` and choose another new output directory; keep the previous run intact.

If your instrument records integer ticks, keep them as JSON integers, including
for absolute timestamps in nanoseconds. The solver takes exact differences
before converting the interval to floating point. All snapshots must fit one
start time and one sampling interval. Integer timestamps fix their coordinates
exactly. A floating timestamp allows half the spacing to its neighbor on each
side, or $5\times10^{-11}$ of the mean interval if larger, to accommodate
rounding when constructing a grid. If successive times round to the same
value, use the original ticks or compute relative times before conversion.

In the bundled ring, `turn` counts net crossings from c to a. Both endpoint
snapshots show a. Each directed rate is one per second and the elapsed time is
one second. The most probable result is zero with probability 0.8417122018.
The optimal conditional error probability under 0–1 loss is 0.1582877982.
In this example the full reference law is proportional to
$I_{3|z|}(2)$ for integer $z$.

Starting from the bundled ring, try two changes to the same input.

1. Add a readout named `double` with coefficient 2 on `["c","a"]`, and set
   `record.counts` to `{"double": 6}`. The target is exactly 3. Rates are
   optional for this determination.
2. Change the observed count to 5. The result gives `IMPOSSIBLE_RECORD` and
   the failed divisibility test on the endpoint-corrected count.

An optional `target_sets` array accepts named inclusive integer intervals.
For example, `[{"name":"nonpositive","max":0}]` gives the probability of a
nonpositive target. Omit one bound for a one-sided interval.

### Python example

The same calculation on your own state labels can be run directly in Python.

```python
from homological_observability import infer_target_posterior

edges = [["free", "bound"], ["bound", "primed"], ["primed", "free"]]
result = infer_target_posterior(
    {
        "schema_version": 1,
        "time_unit": "s",
        "target_unit": "turn",
        "model": {
            "schema_version": 2,
            "name": "Three-state cycle",
            "vertices": ["free", "bound", "primed"],
            "edges": edges,
        },
        "target": {
            "name": "net turns",
            "coefficients": [{"edge": ["primed", "free"], "coefficient": 1}],
        },
        "rates": [
            {"from": u, "to": v, "rate": 1.0}
            for a, b in edges
            for u, v in ((a, b), (b, a))
        ],
        "record": {"times": [0, 1], "states": ["free", "free"], "counts": {}},
    }
)
assert result["result"]["map_candidates"] == [0]
```

## Interpreting a posterior

Read the `result` object in `result.json` in this order.

- **Compatibility.** `legal_record` says whether the integer path counts are
  compatible with the record. `target_support` gives the possible target
  values as an offset plus any integer multiple of a step. Step zero fixes
  the target exactly.
- **Probabilities.** `pmf` gives the estimated distribution on the retained
  domain. `map_candidates` lists possible maximizers at the achieved
  precision. `map_risk` is one minus the largest probability. An exact
  answer has probability one and zero risk.
- **Coordinates.** `endpoint_offset` lists contributions from the known endpoints,
  first for the target, then for the counters in model order. `corrected_counts`
  gives the observed counter totals after subtracting those offsets. `coordinates`
  records the tree, chords and integer image basis for converting back to the
  declared observables.
- **Numerical diagnostics.** `diagnostics` records grid sizes, the estimated
  conditional wrap tail, pre-clipping negative mass, imaginary residual,
  normalization correction, row-sum drift and the precision indicator. Its
  `log_record_probability` field gives the log probability of the subsequent
  snapshots and cumulative counts conditional on the first state. The
  probability of the counts given the snapshots is recorded separately.

The numerical calculation supports effective joint integer image rank one or
two. Redundant and scaled counters retain their integer-image constraints.
An exactly determined target can be decoded at higher rank. A result
with `RATES_REQUIRED` or `UNSUPPORTED_RANK` includes its exact support. A
legal record with insufficient numerical precision has status
`NUMERICALLY_UNRESOLVED`. A grid or exact-algebra budget reports
`LIMIT_REACHED`. The CLI exits with 0 for a completed scientific decision,
including an incompatible measurement, 1 for incomplete inference, and 2 for
invalid input. JSON output is available with `--format json`.

### Numerical precision

Each regular window uses matrix exponentials of the row generator tilted by
the integer chord increments. Its endpoint characteristic function is
normalized by the corresponding transition probability. Window factors are
multiplied before Fourier inversion and conditioning on the observed total.
Positive and negative real tilts estimate a Chernoff tail for each coordinate.
The union of these tails controls wrapping in exact arithmetic. The
floating-point calculation also checks mass loss, negative mass, imaginary
parts and amplification by rare endpoints and rare observed counts. The
reported error indicator combines truncation and measured or estimated
roundoff. It is a numerical diagnostic. Independent closed forms and positive
uniformization recursions provide small-model reference calculations.

The default tolerance is `1e-6`, with at most 65,536 grid points and 4,000,000
complex kernel entries. Set `limits.tolerance`, `limits.max_grid_points` and
`limits.max_matrix_entries` in the request to change these settings. Very
stiff windows above one million maximum-exit-rate time units return an
unresolved numerical status. The shared exact target calculations retain
their own matrix, integer-size and cooperative time budgets.

## Compare recording protocols

The paired DFR example uses the same 64 complete, independently identified
paths in every row of the comparison. Each path spans 2.5 model time units.
For 8 snapshots the fixed-sample means are as follows.

| Available observations | Mean conditional 0–1 risk | Difference from snapshots | Mean encoded bytes per path |
| --- | ---: | ---: | ---: |
| Snapshots | 39.9526% | 0 | 56.0 |
| Snapshots and total signed cut crossings W | 15.4173% | −24.535 percentage points | 61.2 |
| Snapshots, W and signed ON cut crossings | 0% | −39.953 percentage points | 70.3 |

On these paths, adding W reduces mean risk by 24.535 percentage points
at the same sampling frequency. The byte counts measure the package's compact
encoding of states and counts. The physical cost of a new measurement depends
on the instrument.

To adapt the study, edit its graph, target, horizon and protocols. Each
protocol specifies a name, a snapshot count including both endpoints, and
a list of channel names taken from the model readouts. The first protocol is
the baseline. To compare nested grids with $n$ and $m$ snapshot points,
choose $m-1$ divisible by $n-1$. Both protocols read the same state at every
shared time. If a jump occurs at that time, both read the new state.
Additional information reduces risk in expectation. A particular realized
record can have higher conditional risk.

Use `source.kind = "events"` to import complete trajectories. Give the source
a name and supply an array of `trajectory_id`, `times` and `states` records.
The time-zero entry names the initial state. Later times increase strictly
and lie below the horizon. For single-record inference, supply the observed
snapshots and net counters. Reprojecting to a new schedule requires the full
event history.

Use `source.kind = "simulate"` with rates, an explicitly labeled
`initial_distribution`, the number of trajectories and a nonnegative seed.
To export a complete simulation request for editing, run
`homological-observability compare-protocols --example triangle --save-template plans.json`.
The seeded generator is NumPy PCG64. The same simulated paths supply every
candidate. The report gives a 95% Hoeffding interval for the expected paired
risk difference across independent paths, with per-comparison sampling coverage conditional on the numerical risk estimates.
Fixed imported sets report descriptive paired differences. Numerical
precision is accounted for through the diagnostics of each resolved record.

Every path retains its ID and remains in the denominator. Unresolved risks
occupy the full 0–1 range in the sample bounds. To compare protocols against
a 20% mean risk limit, add `"risk_threshold": 0.2` to the request. In the
text report, `MET` means the upper sample bound is at or below the limit,
`EXCEEDED` means the lower bound is above it, and `UNRESOLVED` means the
bounds leave both possibilities open.

Resource columns count snapshots, declared
scalar counters and bytes for the compact UTF-8 JSON representation of the
visible state sequence and counts. Assess instrument costs separately for your setup.

The producer record identifies the installed code and numerical environment.
The request and result schemas are available through
`load_posterior_request_schema()`, `load_posterior_schema()`,
`load_protocol_request_schema()` and `load_protocol_comparison_schema()`.
The [validation example](OUTPUT_CONTRACT.md#validate-a-replayed-result) reads
both the original and replayed `result.json` with the same loader.

## A mechanical and chemical target

Which measurements determine net ATP hydrolysis in a model of the kinesin motor?
This worked example uses the six-state network of Liepelt and Lipowsky [3, Fig. 1c].
In this model, $2\to5$ is a forward mechanical step. ATP hydrolysis and
phosphate release are combined in the chemical transitions $6\to1$ and
$3\to4$ [3, Supplemental Material, Fig. 4].
In our example, $M$ counts net forward steps, while $A$ and $B$ count net
transitions along those two chemical edges. The target $F=A+B$ is the net
number of ATP molecules hydrolyzed.

```sh
homological-observability posterior --example kinesin --output-dir motor
```

The record constructed for this example starts in state 1, ends in state 4 and has $M=A=0$.
It determines $F=1$ exactly. To see why, assign $h=0$ to states 1, 2 and 3
and $h=1$ to states 4, 5 and 6. The counts obey $F=2A-M+\Delta h$,
and the observed endpoints give $\Delta h=1$.

Copy `motor/request.json` to an independent `motor-mechanical.json`, remove
channel `A` and its count from that copy, then run
`homological-observability posterior motor-mechanical.json --output-dir motor-mechanical`.
The original `motor` archive stays intact. With the mechanical
count and endpoints alone, every odd value of $F$ is possible. The report
gives this exact support with status `RATES_REQUIRED` because assigning
probabilities to the odd values requires transition rates. To use a measured
trace, match its snapshot labels and counters to these chemical states and
transitions.

## Observe a detector and infer a physical channel count

Use the noisy double-dot example to estimate net electron transfer in one record and compare frame times for a newly prepared trial.

```bash
homological-observability posterior --example noisy-double-dot --output-dir observed
homological-observability compare-protocols --example noisy-double-dot --output-dir future
```

The first command reads 51 simulated two-bit frames over 20 ms. Its target
counts physical electron transfers across the middle junction, with opposite
signs for opposite directions. Each hidden state consists of the physical
charge state and the current detector state. The ten nominal physical rates
come from Singh et al. [4, Fig. 2(a)]. The preparation, response rates, 2% bit
error and candidate weights define this simulated experiment.

Zero transfers **net** has posterior probability 0.527723. To ask whether
the net count is nonzero, edit a copy of `observed/request.json` and set
`query` to `{"kind":"nonzero"}`. With equal error costs the conditional risk
is 0.472277. Learning which of the three response rates applies would lower
it to 0.447815 on this record. Specify positive `false_positive` and
`false_negative` costs to change the decision.

The second command reads a separate example for an independently prepared
trajectory. Its request already includes model weights calculated for the
51-frame example. With observations at 10 and 20 ms the predicted wrong-count
risk is 0.251969. Adding a frame at 5 ms lowers it to 0.238532. The software
averages over 16 possible future frame sequences for the baseline and 64 with
the extra frame. To carry estimates from your own named record into planning,
follow [Using a numerical posterior for planning](#using-a-numerical-posterior-for-planning).

Use the saved JSON as a template. State preparation precedes the first
observation. Each emission row gives the probability of each instrument symbol
conditioned on a hidden state. Acquisition times may be irregular and are fixed
in advance. A scheduled missing frame with state-dependent probability can
have its own symbol. Candidates share the emission law and carry directed
channel rates, including physical self events. Omit `weights` for separate
candidate results. Supply their source and whether they already condition on
the current record when combining them.

The positive propagation engine bounds omitted Poisson paths and count-window
escapes. The conditional truncation bound excludes floating-point roundoff
and uncertainty about the physical model. A budget failure identifies the
limiting resource in the result.

For an exact signed counter on a noisy instrument trajectory, use
`record.exact_readout` with a physical channel `quantity` and its observed
integer `value`. To compare that sensor before the next run, add a protocol
with the same horizon and put the quantity itself in `protocols[i].exact_readout`.
The calculation averages over the joint future frames and counter values.
Each protocol reports its frame count and extra sensor. The counter and the
target can have different increments and endpoint corrections.

The instrument record may instead supply a `likelihoods` array with a
state-to-probability map per scheduled frame. For an independent detection
counter, add `counter` to `record` with `value`, `efficiencies` for every
channel and a `dark_mean` for the entire acquisition. The count likelihood
includes missed events and independent Poisson dark counts. A candidate can
replace its initial rates at prescribed times using `segments`, an array of
`{"start": time, "rates": {...}}` records.

Replaying a run verifies calculation and decisions for the declared observations, rates and preparation. Trace rates back to their calibration data and identify independent recording sessions before validating prediction error. Windows cut from one acquisition share its recording identity.

## Certify an ideal-mask observation

The F₁ example propagates a stiff 972-state mechanism. Allow several minutes even for an estimate. In an interactive text terminal each completed Fourier frequency is counted. A bounded run reports its completed work if the time limit is reached.

```bash
homological-observability posterior --example f1 --certify enclosure --budget-seconds 900 --output-dir f1-enclosed
```

This example uses a 972-state marked quotient of the 2,916-state F₁ mechanism of Chen and Grubmüller [5],
a uniform preparation and three hypothetical orbit-constant observations over
1 ms. Its target is net hydrolysis minus synthesis. The package includes a
numeric export derived from the first FINAL parameter row in Yixin Chen’s MarkovianF1 archive [6], evaluated at 1 µM ATP and 1 nM ADP.

The editable schema 3 request represents each directed event as source index,
destination index, rate and signed unit clock increment. Its target adds the
terminal potential and subtracts the initial potential. A uniformly prepared
finite model with ideal masks can change rates, potentials and acquisition
times and request a fresh enclosure. The Fourier calculation bounds residuals
on BDF steps and carries them through mask conditioning, inverse transform,
nonnegative normalization and a marked-event tail. Read the achieved total
variation bound and the MAP margin separately from the scientific recovery
threshold. Execution time depends on the process and hardware. A short time
budget records how many frequencies completed.

A Poisson clock with rate 0.5/s observed for 1 s illustrates the distinction. On a three-point grid the estimated zero residue has mass 0.61918 (counts 0, 3, 6, …). The most probable integer is already certified as 0 with probability at least 0.52897, above a requested 50% threshold. The full posterior TV bound is about 0.09021, above the requested 0.0001. With fifteen grid points the estimated probability of zero is 0.60653 and the TV bound is below 0.000001.

The Fourier posterior in estimate mode checks the conditional probability of integer aliasing before it assigns an integer label. A locked grid can return a residue distribution and an unresolved integer. Enclosure mode additionally bounds total variation for the full posterior. For a requested recovery threshold, `true`, `false` and `null` mean reached, below and unresolved at the attained precision.

## Choose a sensor or acquisition time

The [two-contact dot](TWO_CONTACT.md) follows the same transport target from a channel ambiguity through a simulated record to a prospective sensor comparison. In the noisy double-dot example, an extra frame can also depend on the relative cost of a missed nonzero count. The built-in protocol comparison asks for the **entire integer count**: adding a 5 ms frame to the 10 and 20 ms readings lowers its predicted error from 25.20% to 23.85%. Here the question changes to **whether the net count is nonzero**. Keep the model, the weights, and the two existing frames; choose one additional time among six candidates.

```python
from homological_observability import compare_recording_protocols
from homological_observability.record_io import recording_example

request = recording_example("compare-protocols", "noisy-double-dot")
request["protocols"] = [{"name": "baseline", "times": [0.010, 0.020]}]
for ms in (2, 5, 8, 12, 15, 18):
    request["protocols"].append(
        {"name": f"{ms} ms", "times": sorted([ms / 1000, 0.010, 0.020])}
    )
for cost in (0.5, 1, 5):
    request["query"] = {"kind": "nonzero", "false_positive": 1, "false_negative": cost}
    doc = compare_recording_protocols(request)
    rows = doc["result"]["protocols"]
    print("Missed nonzero-count cost", cost, "status", doc["status"])
    for row in rows:
        comparison = row.get("improvement_status") or row.get(
            "paired_improvement_interval"
        )
        print(row["name"], row.get("mixture_risk"), comparison)
```

Each enumerated row gives the estimated loss and the direction of change relative to the two-frame baseline. Sampled comparisons show a paired improvement interval. An unresolved difference does not establish a loss improvement. Two improvements over the baseline can also be indistinguishable from one another. To compare those alternatives directly, place one first in the protocol list and rerun.

| Missed nonzero-count cost | Two-frame expected loss | Added frame with lowest estimated loss | Expected loss |
| ---: | ---: | ---: | ---: |
| 0.5 | 0.128153 | 2 ms | 0.126262 |
| 1 | 0.245880 | 5 ms | 0.229510 |
| 5 | 0.604501 | 15 ms | 0.570046 |

Short protocols enumerate the frame sequences. For an exact counter, the reported number of records is the number of combinations inside the stated retained count window. The tail bound covers omitted mass. For long noisy protocols, add `"sampling": {"pairs": 200, "seed": 17, "confidence": 0.95}` to the same future request. Each independent replicate simulates one new path per candidate and shares that path and its detector draws across schedules. The intervals bound the sampling uncertainty of the resulting decision rule separately for each risk or paired improvement. An interval spanning zero leaves the direction of improvement open. Floating-point inference has its own numerical limits.

## Reuse one calibrated experiment

To resume a named acquisition already represented as a Python request, use
`study = RecordStudy.from_request(request)`. This carries the acquisition ID,
original model weights and evidence fingerprint into an amendment. Use `replay`
to recompute a historical archive under its saved clock and evidence
interpretation. For a new
acquisition with the same calibration, use the constructor below. For independent
runs sharing a model, use `study.next_experiment(...)` to carry its posterior
model weights forward. A tied event decision on the first run can still leave
usable model weights. For example, two mechanisms can exchange the rates of
parallel channels while giving the same likelihood to every observed state.
Then the source record preserves their prior odds even if the channels give
different predictions for the next acquisition.

An exact signed count can also distinguish mechanisms outright. If a detector
records +1 and a candidate allows only negative increments throughout the
record, its endpoint contribution sets the largest count it can produce.
A reading above that limit rules out the candidate. A positive reverse rate,
however small, still contributes to the possible histories.

<a id="reuse-one-calibration"></a>

A directed channel definition can serve a structure question, an observed
trajectory and a future acquisition. Export the `two-contact-gross` posterior
template as `record.json` and the `two-contact` protocol comparison template
as `designs.json` with `--save-template`. The two examples share the physical
mechanism. This script uses the calibration in the first file throughout.

```python
from homological_observability import ChannelExperiment
from homological_observability.record_io import load_record_request

q = load_record_request("record.json")
design_request = load_record_request("designs.json")
record_id = q.get("acquisition", {}).get("id", "sample-01")
next_id = design_request.get("acquisition", {}).get("id", f"{record_id}-next")
device = ChannelExperiment.from_request(q)
target = q["target"]
structure = device.structure(target)
observed = device.record(
    record_id, q["record"], target=target, query=q["query"], weights=q.get("weights")
)
current = observed.run()
print(current["request"]["target"]["name"], current["request"]["acquisition"]["id"])
event = observed.revise(query={"kind": "nonzero", "false_negative": 5}).run()
next_trial = observed.next_experiment(next_id, design_request["protocols"])
```

Use this loader for your own JSON requests as well. It preserves decimal clock
coordinates before they enter the experiment. A Python float supplied directly
keeps its actual binary value. Rational strings and integer ticks remain exact.

### Using a numerical posterior for planning

Try `next_experiment` or `next_record` directly first. For example, models with
the same observation law can carry their prior odds into the next acquisition.
When exact transfer stops and the source run provides numerical model weights,
you can choose to treat that estimate as a new planning assumption. Use the
conditioned weights from the source result and record why you adopted them.
This independent example starts with a named measurement from the bundled
double-dot model. Substitute your own completed multi-model study for `study`.

```python
from homological_observability import (
    ChannelExperiment,
    RecordStudy,
    adopt_current_weights,
)
from homological_observability.record_io import (
    recording_example,
    write_record_request,
)

q = recording_example("posterior", "noisy-double-dot")
study = ChannelExperiment.from_request(q).record(
    "detector-51",
    q["record"],
    target=q["target"],
    query=q["query"],
    weights=q["weights"],
)
result = study.run()
current_request = dict(
    study.request(), weights=result["result"]["mixture"]["conditioned_weights"]
)
write_record_request("source.json", current_request)
adopted = adopt_current_weights(
    current_request, note="Use this estimate for planning the next acquisition"
)
planned = RecordStudy.from_request(adopted).next_experiment(
    "independent-2", [{"name": "endpoint", "times": [0.005]}]
)
```

To change the loss on a saved binary-event request and reuse it from the CLI,
write the revised copy with the matching request writer:

```python
from homological_observability.record_io import (
    load_record_request,
    write_record_request,
)

q = load_record_request("record.json")
q["query"] = {"kind": "nonzero", "false_positive": 3}
write_record_request("new-loss.json", q)
```

```sh
homological-observability posterior new-loss.json --output-dir new-loss-run
```

If an exported template has no acquisition ID, replace the example IDs with the labels for your two samples.
Use `revise(record=...)` with the complete amended record to add observations
on the same trajectory. A revision retains its acquisition identity and refers
to its parent request. An independent trial uses the preceding posterior model
weights as its new prior and the declared preparation. The experimenter supplies
the conditional independence assumption. Whole-record inference requires rates
and preparation. Channel structure uses the directed support and exact target
increments, and identifies reachable one-event substitutions.

<a id="real-spinner-recordings"></a>

## Test an observation schedule on experimental trajectories

The [spinner example](../examples/score_spinner_holdout.py) fits sector-transition
rates on one 36-spinner recording and scores integer cut crossings on three
separate recordings. Run it with the installed package from the source archive:

```sh
python examples/score_spinner_holdout.py --download --data spinner-input --output spinner-score
```

With a wheel installation, the scoring script is at `share/homological-observability/examples/score_spinner_holdout.py` under the environment’s data prefix (`python -c "import sysconfig; print(sysconfig.get_path('data'))"`). Li et al. describe the experiment [7]. The four original MAT files come from Shengkai Li’s trajectory dataset [8], available under CC BY 4.0. See [data sources](DATA_SOURCES.md) for the recording identifiers.

Each one-second window has two observation schedules: known start and terminal
sector, or the same endpoints plus the middle sector. The 30 Hz trajectory
supplies a finite-resolution reference. The report includes integer error,
a frequency decoder trained with the same observations, nonzero-event Brier
scores, exclusions and a comparison with a Skellam calculation under the fitted
model. Runs receive equal weight in the primary comparison.

With that weighting, the observed integer decoding error for endpoints versus endpoints plus midpoint
is 37.02% versus 11.18% for the fitted model, and 32.75% versus 8.08% for
training frequencies using the same information. Pooling all qualified windows
gives 32.73% versus 8.07% for the frequency baseline. The JSON keeps these
aggregations separate. In `summary.json`, read `equal_run_clean` for the equal-run comparison. For the binary nonzero event, mean predicted loss and
observed action error are compared on that event. The integer error rate uses
the integer crossing count reconstructed from the 30 Hz angular reference.

Both decoders rank the extra frame first, although the same-information training frequencies give lower error. Unlabelled observations alone cannot establish whether the hidden crossing-count error has changed.

To test how the scoring reference itself resolves winding, hold the 50,575 qualified windows, predictions and observations fixed and thin only the angular reference at a fixed phase. At 15 Hz and 10 Hz the crossing labels agree with 30 Hz in these three recordings. At 2 Hz, 14,027 labels change (27.74%); the training-frequency decoder then scores 24.56% error with endpoints and 25.70% with an added midpoint. Thus the reported 30 Hz result measures crossings resolvable by that reference.

The `reference_thinning` entry in `summary.json` gives the sampling phase, the changed-label counts at each reference frequency, and the two decoders' errors for each observation schedule.

## Carrying current weights to an independent acquisition

A numerical posterior records its truncation bound and floating-point qualification in
`result.mixture.conditioned_weights.qualification`. To reuse a current distribution,
attach those weights to the complete marked request that produced them. Then choose
the operation appropriate to the scientific input.

For a protocol comparison, call `RecordStudy.from_request(source).next_experiment(...)` on the qualified source record. Its returned `request` includes the transferred prior and can be passed directly to `compare-protocols`.

| Python function | Meaning |
| --- | --- |
| `declare_current_weights(request, note=...)` | Supply externally obtained, bound current weights as an explicit input assumption. |
| `verify_current_weights(request)` | Request fresh verification against the original prior. The public inference and transfer paths recompute the witness. |
| `adopt_current_weights(request, note=...)` | Make the represented values a new input assumption, retaining the parent record, original prior, logs, and evidence binding. |

The CLI writes a reusable qualified request to standard output. Starting from a saved marked request `source.json` (for instance, a copy of `dd-record/request.json` from `posterior --example noisy-double-dot --output-dir dd-record` updated with conditioned weights as shown above), run:

```sh
homological-observability qualify-weights adopt source.json --note "Use this estimate for planning the next acquisition" > qualified.json
```

Use `qualify-weights verify source.json > qualified.json` when an exact witness is supported, or `qualify-weights declare source.json --note "..." > qualified.json` for externally supplied current weights.
The same request can be used as the mechanism in an independent table import, or
passed to `RecordStudy.from_request(...).next_experiment(...)`. The destination
prior and its archive retain the source. A new posterior update creates a new
numerical estimate. A legacy unlabelled current distribution needs an explicit
operation for a new independent experiment. Historical replay retains the contract
under which the archived study was executed.

The exact witness covers single-step absorbing channels with a common total exit
rate and a terminal indicator observation. The common time factor cancels from
Bayes' rule. If an input declares both a prior and a posterior, their relation must
be supported. A contradiction returns `INPUTS_REQUIRED`; an unproved relation
returns `LIMIT_REACHED`. Editing the source description cannot establish that
relation. Additional frames from one acquisition continue through the joint-record
update. The source action and its loss do not establish model-weight validity.

### Continuing a calibrated experiment

Use `study.next_record("B", record, initial=..., target=..., query=...)` to
prepare an independent trajectory of the same candidate mechanisms. A table
with `conditioned_weights="prior_for_new_record"` accepts the same overrides
in its `destination` object. The source record retains its own preparation.
The returned study can be run, revised, or saved as a marked-posterior request.

A finite source proof can produce normalized rational or rational-exponential
model weights. The weight document records its exact definition, named support
and input interpretation. The displayed probabilities are binary64 projections.
For a supported one-frame absorption observation, the result gives bounds on
the joint event mass divided by a positive observation probability. An exact
decision tie selects False and records that both actions minimize the loss.
An unproved likelihood ratio returns a limit. To explicitly use a computed
point as a new assumption, call `adopt_current_weights` and supply a note.

When revisiting numerical weights on the same observation, the solver
recomputes their formation and reports the original weight error alongside
the fresh conditional errors in `result.error_ledger`. The combined bound
covers ideal nonnegative truncation. Floating-point propagation remains
unenclosed. A tighter budget can therefore leave the decision unresolved.

### Advanced numerical and provenance notes

The writer preserves native clock values at frame and rate-switch coordinates,
including source observations bound to model weights. General JSON writers
may shorten a binary clock to a different authored decimal time. Use this
reader and writer together when editing numerical requests.

For a calibrated experiment, the structure query uses the prepared states with positive initial probability. An explicit `model.initial_states` declaration selects the declared support by default. Pass `preparation_scope="prepared"` or `preparation_scope="allowed"` to choose the question; the saved result and report list the starting states. The latter choice covers every allowed start even if it has zero probability in this preparation.

When resuming an archived study, changing a name or a loss preserves the evidence already used. A legacy conditional model distribution without a verifiable link to the observations can be recomputed from its original prior. If neither is available, the result requests the missing model knowledge.

A marked record accepts `propagation="log_uniformization"` or
`propagation="dense_exponential"` through `device.infer(...)` or the JSON
`propagation` field. Sparse log uniformization keeps intermediate path weights
on a logarithmic scale. Dense propagation supports at most 160 augmented cells
and checks representable transitions before evaluating observations. The default
selects an applicable method. Both provide floating-point estimates.

An external posterior declared on the original record can be reused when only
the target or loss changes. For additional observations on the same acquisition,
the study uses the original prior or the ratio of the complete new and old record
likelihoods for each model. Removing evidence can restore a previously excluded
model and requires the original prior. A source record and its identity travel
with a revision so that a saved JSON request recomputes the same update.

A single homogeneous channel model with uniform preparation, unit marks, an
integer query, and ideal state masks at positive times can request a full
posterior enclosure using `"certification": {"method": "enclosure"}`. The saved
request retains the named states, channels, measurement times and acquisition.

## References

1. É. Roldán and J. M. R. Parrondo. **Estimating Dissipation from Single Stationary Trajectories.** *Physical Review Letters* **105**, 150607 (2010). [doi:10.1103/PhysRevLett.105.150607](https://doi.org/10.1103/PhysRevLett.105.150607).
2. P. Seifner and R. J. Sánchez. **Neural Markov Jump Processes.** *Proceedings of the 40th International Conference on Machine Learning*, PMLR **202**, 30523–30552 (2023), Appendix J. [Paper and PDF](https://proceedings.mlr.press/v202/seifner23a.html).
3. S. Liepelt and R. Lipowsky. **Kinesin’s Network of Chemomechanical Motor Cycles.** *Physical Review Letters* **98**, 258102 (2007). [doi:10.1103/PhysRevLett.98.258102](https://doi.org/10.1103/PhysRevLett.98.258102). [Supplemental Material](https://www.mpikg.mpg.de/rl/P/archive/257sup.pdf).
4. S. Singh et al. **Universal First-Passage-Time Distribution of Non-Gaussian Currents.** *Physical Review Letters* **122**, 230602 (2019). [doi:10.1103/PhysRevLett.122.230602](https://doi.org/10.1103/PhysRevLett.122.230602).
5. Y. Chen and H. Grubmüller. **A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase.** *Nature Communications* **17**, 5310 (2026). [doi:10.1038/s41467-026-73844-0](https://doi.org/10.1038/s41467-026-73844-0).
6. Yixin Chen. **MarkovianF1: Custom codes for “A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase”.** Software, Zenodo, v1.0 (2026). [doi:10.5281/zenodo.19133448](https://doi.org/10.5281/zenodo.19133448).
7. S. Li et al. **Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners.** *Communications Physics* **7**, 136 (2024). [doi:10.1038/s42005-024-01619-4](https://doi.org/10.1038/s42005-024-01619-4).
8. Shengkai Li. **Data for “Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners”.** Trajectory dataset, Zenodo, v1 (2024). [doi:10.5281/zenodo.10899899](https://doi.org/10.5281/zenodo.10899899).
