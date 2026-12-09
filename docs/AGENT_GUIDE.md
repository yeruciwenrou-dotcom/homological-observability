<a id="run-change-and-verify-a-task"></a>

# Import measurement tables, revise tasks, and replay runs

Choose the example that fits your data and run it yourself or hand it to your agent. The input specifications are designed so AI agents can prepare inputs and run calculations on your behalf.

After [installing version 2.3](../README.md#install), keep the request, report and result of each run together. If a physical count requires additional calibration, the software tells you which inputs to supply rather than guessing unobserved channels.

| Materials in hand | First command or Python function | Read first |
| --- | --- | --- |
| Directed mechanisms, a target and candidate counters | `homological-observability target --example parallel-channel --output-dir motor` | The two realizable histories and their different ATP counts |
| A mechanism and actual instrument symbols | `homological-observability posterior --example noisy-double-dot --output-dir electron` | Candidate evidence, the combined integer posterior and decision |
| Time and position measurements | `homological-observability onboard --example minflux --output-dir motion` | Endpoint and plateau displacements, units and source |
| A critical catalogue | `critical_request_from_catalogue(catalogue)` in Python | Named group coordinates, original endpoint types and the readout map |

For example, running `homological-observability onboard --example minflux --output-dir motion` retains 331 localizations from the 1,202-row K28C trace deposited by Jan Otto Wirth [1] for the MINFLUX experiment [2] and writes endpoint and fitted plateau displacements into `motion/report.txt`. Inferring ATP turnover also requires a chemical channel model and observations calibrated for that count.

## Import your own measurement table

For a CSV with columns `t` and `x`, put the following
in `mapping.json`. Supply the actual provenance, time unit, position unit and
column names from the experiment.

```json
{
  "schema_version": 1,
  "goal": "displacement",
  "mapping": {
    "time": "t",
    "position": "x"
  },
  "units": {
    "time": "s",
    "position": "nm"
  },
  "source": "trajectory 1, instrument export"
}
```

For position traces, an optional `"fit": {"median_width": 9, "min_step": 2, "penalty_factor": 12}` sets the median window in frames, the minimum plateau step in position units and the dimensionless fitting penalty.

Run `homological-observability onboard trace.csv --settings mapping.json --output-dir trace-run`.
Two-dimensional NumPy arrays use zero-based column numbers. In Python,
`onboard_data(rows, mapping=..., units=..., source=...)` accepts rows or a
dictionary of named columns. For a physical count, set the goal to
`physical_count`. The report lists missing calibration and channel information.
Supply an existing structure request in `structure` for a rate-free diagnosis.
Supply a posterior template in `mechanism` with a measured symbol column for
numerical inference. Preserve identities, orientation, units and observation
semantics when importing an upstream model.

## Import a table with an existing calibration

Preserve the mechanism's time unit. The importer converts table times into that unit after subtracting `preparation_origin` in the table's units (default zero). Enter an explicit physical preparation origin in the original settings when absolute frame timestamps exceed the available clock resolution. The importer retains exact elapsed coordinates through unit conversion, inference and export. In Python, use `homological_observability.record_io.load_record_request` to read an authored posterior or protocol JSON file with its decimal clock coordinates, as in [the calibrated experiment example](FINITE_RECORDS.md#reuse-one-calibrated-experiment). Use `replay` to rerun an archived request under the current rules and compare the result with the saved run.

- **This trajectory’s observations.** Put measured `exact_readout`, noisy `counter`, or per-frame `likelihoods` in `observations`. A supplied likelihood vector gives the complete frame likelihood. If the template carries older observations, replace them or set `template_observations` to `reuse` or `discard`.
- **Another question on the same table.** Keep the acquisition ID and select `conditioned_weights: "same_record"`. An anonymous mechanism can also be used with an anonymous table.
- **An independent sample.** In B’s onboarding settings, set `"acquisition_id": "run-B"` and `"conditioned_weights": "prior_for_new_record"`. Keep A’s ID in the template. B’s result records A as predecessor, the template digest and the source of the weights. Give each independent sample its own ID even when the observed symbols are identical. [Using a numerical posterior for planning](FINITE_RECORDS.md#using-a-numerical-posterior-for-planning).

Symbol-based counts and position-based fits have separate input requirements. If an interior position is missing, the report can return a completed count and the raw endpoint displacement while listing the samples needed for the plateau fit. A missing calibration is reported with the count request.

## Import an upstream transition matrix or generator

For a fitted transition matrix, include the interval between observations. The following `matrix.json` describes three states sampled 0.1 s apart.

```json
{
  "schema_version": 1,
  "source": "upstream kinetic fit",
  "model_input": {
    "kind": "transition_matrix",
    "states": ["A", "B", "C"],
    "matrix": [[0.8, 0.1, 0.1], [0.1, 0.8, 0.1], [0.1, 0.1, 0.8]],
    "time_unit": "s",
    "sampling_interval": 0.1
  }
}
```

Run `homological-observability onboard matrix.json --output-dir matrix-run`. The report records the sampling interval and identifies what the state matrix leaves unresolved: the physical channels and their target and observed increments. To continue directly into a rate-free diagnosis, attach a matching `structure` request whose state labels agree with `model_input.states`: for instance, export `homological-observability target --example parallel-channel --save-template motor.json`, embed its contents under `"structure"` alongside a two-state transition matrix over `["0", "1"]`, and rerun `onboard` to obtain the two competing histories (net ATP counts 1 and 0) for the same visible 0→1 step. For a continuous-time row generator, use `row_generator`, supply rates in inverse time units, and omit `sampling_interval`.

## Revise a saved task and replay

Use `--save-template PATH` with a bundled example to export the editable
input. For instance, `homological-observability posterior --example f1 --save-template f1.json`
writes the numerical mechanism and observation masks before any solver runs.

**Change the question on the same record.** Save a copy of
`electron/request.json` as `event.json`. Change only `query` to
`{"kind":"nonzero"}`. Run
`homological-observability posterior event.json --output-dir electron-event`.
The integer and event reports identify different decisions on the same
51 simulated frames. The combined nonzero probability is 0.472277. With equal losses the slower two detector candidates favor reporting the event, while the fastest candidate and the mixture favor silence. With false-negative loss 5 all three candidates and the mixture report it.

**Check an action on a critical record.** Run
`homological-observability critical --example two-opportunities --save-template critical.json`.
Set `operation` to `"condition"`. For an observed even parity, add `"readout": "parity"`
and `"residue": [0]`. Keep the example’s `counts` and `target_shift` for the two observed
opportunities and zero absolute offset.
Run `homological-observability critical --request critical.json --output-dir critical-run`.
To ask whether the first target coordinate is nonzero, add
`"event": {"nonzero_coordinate": 0, "false_positive": 1, "false_negative": 2}`.
Save under a new name and use a new output directory. Read the two action risks
and the signed difference in `result.bounded_decision.certificate`. A full-law tie
or an open decision can leave both actions feasible. The report explains which occurred.
Replay the saved directory to compare archived and current actions.

**Replay.** Run
`homological-observability replay electron --output-dir electron-recomputed`.
The new result records the previous producer, source file hashes, task
identity and equality of the scientific result. The original directory is
read-only. To move a run to another machine, ZIP the complete directory, or
configure Git to preserve its file bytes. Automatic line-ending conversion
changes the checksums. Legacy runs without checksums are identified in the replay record.
A changed physical question belongs in its own edited request. To reproduce
the published paper tables, use `homological-observability reproduce --check`.

**Read the status with the number.** A state sequence can hide distinct
physical channels. A finite numerical PMF describes a specified model,
preparation and acquisition. Check the distinction between an analytic
truncation bound, a complete posterior error bound and the probability of the
most likely value. [Critical experiments](CRITICAL_EXPERIMENT.md) ·
[Finite records](FINITE_RECORDS.md) · [Target tasks](TARGET_TASKS.md)

## Validate the saved inputs and results

Use `load_task_schema(task, document="request")` or `load_task_schema(task)` from the Python package for the versioned request and result contracts. The six task names are `channel-target`, `marked-posterior`, `marked-protocol-comparison`, `enclosed-posterior`, `critical-recovery` and `onboard`.

For a study that changes the target or adds a measurement on one instrument,
start with [Reuse one calibrated experiment](FINITE_RECORDS.md#reuse-one-calibrated-experiment).

## References

1. Jan Otto Wirth. **Uncovering kinesin dynamics in neurites with MINFLUX – Repository.** Dataset and analysis code, Zenodo, v1 (2024). [doi:10.5281/zenodo.10718784](https://doi.org/10.5281/zenodo.10718784).
2. J. O. Wirth et al. **Uncovering kinesin dynamics in neurites with MINFLUX.** *Communications Biology* **7**, 661 (2024). [doi:10.1038/s42003-024-06358-4](https://doi.org/10.1038/s42003-024-06358-4).
