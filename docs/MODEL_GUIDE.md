# Model guide

The phase diagram uses a bidirectional simple graph and regular noiseless
vertex observations. On directed channels, `target` checks whether two
reachable events with the same state record can differ in their target
increment. A marked `posterior` request adds rates, frame times and a detector
calibration to infer a count from one record. Unit-mark models with ideal
observation masks can also request a Fourier enclosure.

Choose the input format for the question you want to answer:

| Task | Command | Input |
| --- | --- | --- |
| Check or reconstruct a specific target | `target` | [Target request, with an optional individual record](TARGET_TASKS.md#use-your-own-target) |
| Minimize additional counters for one or more targets | `design` | [Fixed readouts, targets and candidate scalar channels](TARGET_TASKS.md#use-your-own-target) |
| Estimate one integer target from a measured record | `posterior` | [Graph, target, whole-record counts, snapshots and directed rates](FINITE_RECORDS.md#use-your-own-model) |
| Compare sampling schedules and counters on the same paths | `compare-protocols` | [Recording protocols and complete or simulated event histories](FINITE_RECORDS.md#compare-recording-protocols) |
| Distinguish parallel physical events or choose a sensor for them | `target` / `design` | [Directed channels, permitted initial states and integer increments](TARGET_TASKS.md#distinguish-parallel-physical-events) |
| Infer a physical count from noisy detector frames | `posterior` | [Candidate mechanisms, calibration and observed frames](FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) |
| Choose a future sensor or frame before recording | `compare-protocols` | [Candidate protocols and a calibrated model](FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) |
| Import a table with units and calibration | `onboard` | [Tabular measurements](AGENT_GUIDE.md) |
| Verify a saved run | `replay` | [Request, result and checksums](OUTPUT_CONTRACT.md) |
| Analyze one observation configuration | `analyze` | [Graph, readouts, and analysis settings](#topology-analysis-model) |
| Compare candidate counter configurations | `compare` | [A study with shared conditions and named candidates](#configuration-study) |
| Construct a rate-dependent critical catalogue | `critical MODEL` | [Graph, readouts, exact directed rates, and critical settings](#critical-experiment-model) |
| Recover a target in the critical limit | `critical --request` | [Group-valued marks, opportunity counts or intensities, and readout](CRITICAL_EXPERIMENT.md#recover-a-target-from-known-opportunities-and-readouts) |

See the [installation instructions](../README.md#install) to set up the commands.
The [scientific ML guide](SCIENTIFIC_ML.md) describes the separate paired-data
and prediction-file formats used by the DFR application.

The graph conventions below apply to topology, configuration studies and
critical catalogues. Directed-channel requests assign increments to individual
events, so two transitions between the same states can carry different marks.

## From a physical model to an input

Choose vertices for the states resolved by the snapshot detector and edges
for the allowed bidirectional transitions. A cyclic state sequence represents
a possible circulation of the system. The graph should describe the effective
Markov jump model on the timescale of interest.

An extra counter is represented by its signed increment on each oriented edge:
coefficient `1` adds one on a forward crossing and subtracts one on the reverse
crossing; coefficient `0` leaves the counter unchanged. Integer weights allow
several transitions to contribute to one cumulative reading. For open paths,
a known endpoint correction relates this edge reading to the cycle readout.
The `readouts` field specifies what a counter measures, not a measured value
or a time series. An empty list means that only the vertex snapshots are used.

For finite-scale interpretation, choose a fixed reference rate $q_0$.
If the physical observation time is $T_{\mathrm{phys}}$ and the physical
sampling interval is $\Delta_{\mathrm{phys}}$, enter the dimensionless values
$T=q_0T_{\mathrm{phys}}$ as `observation_time` and
$\delta=q_0\Delta_{\mathrm{phys}}$ as `sampling_interval`. Inputs already in
these normalized units need no further conversion.

For a critical model, divide each physical transition rate by the same $q_0$
and specify $\theta$ as the limit of $T\delta^{m-1}$ in these normalized units.
For topology and critical-experiment requests, enter the normalized values
directly. A [finite-record request](FINITE_RECORDS.md#use-your-own-model) uses
its own `time_unit` for snapshot times and inverse-time rates.
The graph-only filtration needs rate support, whereas the critical path
weights also need the rate magnitudes.

The [wedge example](END_TO_END_EXAMPLE.md) explains a single configuration's
filtration. The [comparison guide](COMPARISON_GUIDE.md) follows several counter
choices on one network; the [critical example](CRITICAL_EXPERIMENT.md) shows
how to add exact rates.

## Topology analysis model

The `analyze` command reads a UTF-8 JSON document with
`schema_version: 2`. The bundled machine-readable schema is available through
`homological_observability.load_model_schema()` and at
[`src/homological_observability/schemas/model.schema.json`](../src/homological_observability/schemas/model.schema.json).

### Minimal model

```json
{
  "schema_version": 2,
  "name": "triangle",
  "vertices": ["a", "b", "c"],
  "edges": [["a", "b"], ["b", "c"], ["a", "c"]]
}
```

Save this example as `triangle.json` and run
`homological-observability analyze triangle.json` from the same directory.
The report shows which cycle directions are hidden with state snapshots alone.

The graph must be finite, connected, undirected, and simple. Vertices are
nonempty unique strings. Every edge contains exactly two known, distinct
vertices. Repeating an undirected edge in either orientation is an error.

For the paper's continuous-time Markov interpretation [1], an undirected edge
means that both directed transition rates are positive. Their numerical values
are unnecessary for the exact filtration and therefore are not accepted by
this model. A one-way or zero-rate edge requires a different,
dynamics-aware support contract.

The parser reports unknown fields as input errors.

### Complete structure

```json
{
  "schema_version": 2,
  "name": "wedge-c3-c5-visible-index-two",
  "vertices": ["o", "a1", "a2", "b1", "b2", "b3", "b4"],
  "edges": [
    ["o", "a1"],
    ["a1", "a2"],
    ["a2", "o"],
    ["o", "b1"],
    ["b1", "b2"],
    ["b2", "b3"],
    ["b3", "b4"],
    ["b4", "o"]
  ],
  "readouts": [
    {
      "name": "pi",
      "coefficients": [
        {"edge": ["a1", "a2"], "coefficient": 2},
        {"edge": ["b1", "b2"], "coefficient": 1}
      ]
    }
  ],
  "analysis": {
    "max_layer": 3,
    "max_cycles": 100000,
    "alpha": 0.5
  }
}
```

The repository copy retains the earlier numeric input format, which remains readable:
[`examples/wedge_c3_c5.json`](../examples/wedge_c3_c5.json).

### Field reference

| Field | Required | Meaning |
| --- | --- | --- |
| `schema_version` | yes | Input contract version; use `2`; version `1` numeric inputs remain readable |
| `name` | yes | Nonempty model label propagated into results |
| `vertices` | yes | Unique nonempty string identifiers |
| `edges` | yes | Undirected simple edges, each written as two vertex strings |
| `readouts` | no | Named integer edge 1-cochains; default is none |
| `analysis` | no | Resource and sampling settings; default is `{}` |

### Readouts

Each readout has a unique nonempty name and a list of edge coefficients. Only
nonzero coefficients need to be supplied. Coefficients are integers; booleans,
floats, numeric strings, and automatic rounding are rejected. Public
`IntegerReadout` and `GraphModel` constructors enforce these invariants as
well. Direct construction requires canonical immutable tuples; use
`IntegerReadout.from_mapping` and `GraphModel.create` to normalize input
orientations and ordering.

An input edge is oriented. Internally, every undirected edge is oriented from
the lexicographically smaller vertex name to the larger one. If a coefficient
is supplied in the reverse direction, its sign is reversed during
normalization. The same undirected edge may occur at most once within a
readout.

Several readouts produce a map into $\mathbb Z^q$, with one output coordinate per
readout in the listed order.

### Analysis settings

| Setting | Constraint | Effect |
| --- | --- | --- |
| `max_layer` | positive integer | Highest requested filtration layer |
| `max_cycles` | positive integer | Maximum simple-cycle catalogue size for the default backend |
| `alpha` | nonnegative number or integer fraction string such as `"1/3"` | Evaluate asymptotic regimes under $\delta=T^{-\alpha}$ |
| `observation_time` | finite positive number | Set $T$ for finite-scale $\lambda_m$ values |
| `sampling_interval` | finite positive number | Set $\delta$ for finite-scale $\lambda_m$ values |

`observation_time` and `sampling_interval` must appear together. The pair is
mutually exclusive with `alpha` because the two requests have different
interpretations.

`max_layer` bounds the path-exposure calculation; it does not set the
detector's time resolution. Sampling information is supplied separately by
`alpha` or the time/interval pair.

For an exact threshold, use `"alpha": "1/3"` in model format 2. Numerator
and denominator must be unsigned decimal integers and the denominator must
be positive. Values normalize to reduced fractions: `"2/6"` becomes `"1/3"`,
and zero becomes `"0/1"`. Each component is limited to 4,300 digits, or the
interpreter's smaller active limit. Decimal strings, spaces, scientific
notation and signed fractions are not accepted for this field.

A JSON number still becomes a binary `float`. Phase classification uses the
exact supplied value in $1-(m-1)\alpha$, with equality reserved for zero.
Python's `1/3` is slightly below the exact layer-four threshold: its phase is
`DENSE`, while `Fraction(1, 3)` gives `CRITICAL`. At layer six, float `1/5`
gives `SPARSE`, while `Fraction(1, 5)` gives `CRITICAL`. Values on either
side retain their sign; no near-zero tolerance changes the result.

The Python constructors, `analyze_model` overrides and `predict_phase` accept
`fractions.Fraction` for exact alpha. Other real numeric inputs keep float
conversion. Time and interval inputs continue to use binary floats.

```python
from fractions import Fraction
import homological_observability as ho

model = ho.load_example("wedge-c3-c5")
result = ho.analyze_model(model, alpha=Fraction(1, 3))
assert result.model.alpha == Fraction(1, 3)
assert ho.model_to_dict(result.model)["analysis"]["alpha"] == "1/3"
```

Supplying any sampling override replaces the entire sampling request; omitted
sampling arguments become `None`. Explicit `alpha=None` clears the request.
The result's model and digest record the effective parameters, including when
a resource limit is reached. The caller's original model is unchanged.

For `alpha=0`, the sampling grid is fixed in the chosen rate units. With a
complete filtration, the summed leading entropy coefficient is
$\mathrm{rank}(\ker\pi)/2$, as in the paper's fixed-grid result
(Proposition 5.3). Positive `alpha` describes the shrinking-grid phase law.

Finite-scale exposure is evaluated from the binary inputs before rounding the
result to float, so intermediate overflow or underflow does not lose an
otherwise representable value. A nonzero result outside the float range raises
`ValueError` in Python and exits with code 2 in either CLI output format.

If `max_layer` is absent, the kernel computes through $\lceil |V|/2\rceil$.
For the default backend, set `analysis.max_cycles` in the model or study JSON
to bound simple-cycle enumeration. For the [generator backend](CONVENTIONS.md#shortest-path-generators),
pass `--backend generators --max-generators 1000` to `analyze` or `compare`,
adjusting the budget as needed. Omitting the budget leaves the chosen catalogue
unbounded by the application.

A smaller `max_layer` limits the scientific horizon. The result is
`PARTIAL_HORIZON` unless the computed exposure lattice already equals all of
$H_1(G;\mathbb Z)$. In that state the requested layers are exact, but higher
layers may still expose additional directions. To obtain a full-network
result, remove this setting or raise it and rerun. Changing the sampling
parameters does not extend the computed horizon.

### Run and inspect a model

The input file [`examples/wedge_c3_c5.json`](../examples/wedge_c3_c5.json)
comes with the [source checkout](../README.md#full-verification-from-source).
After [installation](../README.md#install), activate the environment and run
these commands from the repository root. For the archived 2.0.0 source, use its [versioned installation guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md#install).

```sh
homological-observability analyze examples/wedge_c3_c5.json
homological-observability analyze examples/wedge_c3_c5.json --format json
```

The first command displays the layers in the terminal. Use `--format json`
to process the same results in another program. The
[analysis output guide](OUTPUT_CONTRACT.md#analysis-document) describes the fields.

The Python API equivalent is:

```python
import homological_observability as ho

model = ho.load_model("examples/wedge_c3_c5.json")
result = ho.analyze_model(model)
payload = ho.analysis_to_dict(result)

assert payload["schema_name"] == "homological-observability.analysis"
assert payload["status"] == "COMPLETE"
assert payload["summary"]["natural_filtration_complete"] is True
```

### Validation layers

The JSON Schema checks document shape, primitive types, required pairs, and
mutual exclusion of sampling modes. Runtime validation additionally checks
graph and readout properties, including
connectivity, edge endpoints, undirected duplicates, unique readout names, and
unknown readout edges.

Invalid JSON or an invalid model exits with code 2 and a concise error without
a traceback. A completed restricted horizon emits `PARTIAL_HORIZON` and exits
with code 0. Exceeding `max_cycles` is different: it is a valid request that
could not be completed within the resource budget, so the command emits
`LIMIT_REACHED` and exits with code 1.

### Normalization and provenance

Results include the normalized model and its SHA-256 digest. The digest is
computed from canonical JSON after sorting vertices and edges, normalizing edge
orientations and readout signs, and validating numeric settings. It is
independent of input whitespace and file location.

Two syntactically different files that normalize to the same model therefore
receive the same digest. The original input bytes are not embedded in the
result.

## Configuration study

A study compares counter choices on one graph with the same sampling settings
and computation limits. Create an editable study and run it with:

```bash
homological-observability study-example minimal --output my-study.json
homological-observability compare my-study.json --output-dir my-results
```

Both destinations must be new. These commands run the template unchanged.
Before using it for your own research, update the study and model names,
question, graph, and counters, and choose or remove its preset `alpha`.
The [comparison guide](COMPARISON_GUIDE.md#compare-your-own-configurations)
walks through those edits and the resulting report.

| Field | Required | Meaning |
| --- | --- | --- |
| `schema_version` | yes | Study format version; use `2` with shared model version `2`; version `1` studies remain readable |
| `name` | yes | Nonempty study title |
| `question` | no | Descriptive text; default is an empty string |
| `model` | yes | Shared `schema_version`, `name`, `vertices`, and `edges` |
| `analysis` | no | Shared [analysis settings](#analysis-settings); default is `{}` |
| `configurations` | yes | From 1 to 64 named counter configurations |

Each configuration has a unique `id`, an optional nonempty `label` that defaults
to its ID, and a required `readouts` list using the [readout format](#readouts).
An empty list selects snapshots alone. IDs contain 1–64 lowercase letters,
digits, underscores, or hyphens and begin with a letter or digit.

The shared `model` contains topology only: put `readouts` inside each
configuration and `analysis` at the study's top level. The same horizon,
sampling parameters, and chosen backend budget apply to every candidate.
`question` labels the study; it does not select an optimization objective or
change the calculation.

In Python, `load_study(path)` reads a JSON study and `parse_study(document)`
validates and normalizes a dictionary. `compare_configurations(study)` accepts
either result and checks the input again before analysis. The authoring schema
is available through `load_study_schema()` and
[`study.schema.json`](../src/homological_observability/schemas/study.schema.json).

Invalid shared topology, analysis settings, configuration identities, or
document structure reject the whole study. Invalid readout contents are
isolated during comparison: that candidate receives `ERROR`, while the others
can still be analyzed. The authoring schema describes valid readouts; a saved
comparison can retain malformed candidate input to explain an error. See the
[comparison output contract](OUTPUT_CONTRACT.md#configuration-comparison-document)
for statuses, scopes, and exact evidence.

## Critical experiment model

The catalogue command `critical MODEL` reads a JSON document with `schema_version: 1` under a separate schema:
[`critical-model.schema.json`](../src/homological_observability/schemas/critical-model.schema.json).
It is available in Python through `load_critical_model_schema()`.

The complete example is
[`examples/biased_c4_critical.json`](../examples/biased_c4_critical.json). Its
top-level fields are:

| Field | Required | Meaning |
| --- | --- | --- |
| `schema_version` | yes | Critical input contract version; must be `1` |
| `name` | yes | Nonempty model label propagated into the result |
| `vertices`, `edges` | yes | The same connected undirected simple support accepted by `analyze` |
| `readouts` | yes | Integer edge cochains; use an empty array when none are present |
| `rates` | yes | One strictly positive exact rate for each direction of every support edge |
| `critical` | yes | Layer, intensity, resource limits, and path-audit choice |

Every undirected support edge requires two directed rate records. Missing,
extra, duplicated, zero, or negative rates are rejected. This allows
nonreversible dynamics while preserving the bidirectional positive-support
assumption.

### Exact scalar values

In a JSON file, rates and `critical.theta` may be integer or decimal numeric
tokens, canonical decimal strings, or rational strings such as `"5/8"`.
Decimals are parsed without converting them through binary floating point, and
normalized results serialize all exact scalars as reduced rational strings.

Direct Python construction accepts `int`, `Decimal`, `Fraction`, or canonical
exact strings. To specify one half, use `Fraction(1, 2)`, `Decimal("0.5")`,
or `"1/2"`. Passing a Python `float` raises an input error.

### Critical settings

| Setting | Constraint | Effect |
| --- | --- | --- |
| `layer` | integer at least 2 | Selects $L_m/L_{m-1}$ and the directed path catalogue at length $m$ |
| `theta` | positive exact scalar | Sets the limit intensity for $T\delta^{m-1}\to\theta$ |
| `audit_paths` | boolean | Includes every individual path record when `true`; otherwise emits aggregated weights only |
| `limits.max_paths` | positive integer | Bounds the exact number of directed walks of length $m$ |
| `limits.max_estimated_integer_digits` | positive integer | Admission budget for the deterministic preflight estimate of rational digit growth |
| `limits.max_integer_digits` | positive integer | Exact ceiling for numerator and denominator digits in the public inputs and result |
| `limits.max_output_records` | positive integer | Exact ceiling for the public catalogue and limit-experiment record count |
| `limits.max_cycles` | positive integer | Bounds the topology simple-cycle catalogue used at the selected layer |

All five limits are required in JSON so a critical request always carries an
explicit resource policy. The preflight digit estimate may reject a request
before exact construction even when its eventual public values would satisfy
the exact ceiling; it is separate from `max_integer_digits`, which is checked
against observed exact values.
The exact digit count includes integer readouts, group invariants and orders,
induced maps, path and visible marks, scientific counts, rational weights and
total intensities. Resource-policy values, hashes and other provenance metadata
are excluded. Oversized inputs can be rejected before constructing the experiment.

Exact model integers and rational components must fit a decimal record of at
most 4300 digits (or the active Python conversion limit when lower).
`max_integer_digits` cannot exceed this representation ceiling. Out-of-range
model values are rejected at construction as input errors; accepted values
that exceed a computational budget produce atomic `LIMIT_REACHED` results.
For decimal inputs, the reduced decimal exponent is bounded before conversion
to a fraction; a rational string's two components are bounded before parsing.
See [numerical boundaries](NUMERICS.md#sampling-and-exact-resource-values).
`max_output_records` is also checked against the observed result rather than a
preflight estimate. `audit_paths: false` is recommended unless individual
walk-level reconstruction is needed.

### Run and inspect a critical model

Use the [source directory and environment prepared above](#run-and-inspect-a-model).
The critical input is `examples/biased_c4_critical.json` in the same checkout.

```sh
homological-observability critical examples/biased_c4_critical.json
homological-observability critical examples/biased_c4_critical.json --format json
```

The Python API equivalent is:

```python
import homological_observability as ho

model = ho.load_critical_model("examples/biased_c4_critical.json")
result = ho.analyze_critical_model(model)
payload = ho.critical_experiment_to_dict(result)

assert payload["schema_name"] == "homological-observability.critical-experiment"
assert payload["status"] == "COMPLETE"
assert payload["summary"]["critical_total_intensity"] == "5/2"
```

`COMPLETE` means the requested layer and its full critical experiment were
constructed. Read `topology.natural_filtration_complete` for the separate
question of whether the graph's exposure filtration has reached full homology.
A resource ceiling produces `LIMIT_REACHED`, a null catalogue and limit
experiment, and exit code 1. Invalid input produces the controlled error
contract and exit code 2.

The [rate-dependent critical guide](CRITICAL_EXPERIMENT.md) explains how the
example's exact path weights become its conditional mark laws and Poisson
intensities.

## References

1. H. Liu, Y. Tian, Z. Wu and J. Cheng. **Stochastic Histories at Finite Temporal Resolution: Homological Observability and Information Phase Diagrams in Markov Jump Processes.** Zenodo, preprint v1 (2026). [doi:10.5281/zenodo.23424849](https://doi.org/10.5281/zenodo.23424849).
