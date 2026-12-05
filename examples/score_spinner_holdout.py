"""Calibrate a four-sector rotor model on recording 0185 and score three held-out recordings.

Usage: <python-with-homological-observability> -I score_spinner_holdout.py [--data folder] [--output folder] [--download]
If --download is selected the script fetches four records plus authors' timing/ID script, verifying the Zenodo MD5s.
Window target: signed net crossings of the fixed cut at angle 0, in the 30-Hz unwrapped reference.
"""

import argparse
import hashlib
import json
import math
import pathlib
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from importlib.metadata import version
from urllib.request import urlopen

import numpy as np
from scipy.io import loadmat
from scipy.stats import poisson, skellam

import homological_observability as ho

FPS = 30
REFERENCE_RATES = (30, 15, 10, 2)
N = 4
FILES = ["0185", "0186", "0194", "0195"]
TAU = 2 * np.pi


HASHES = {
    "0185": "3dc1e3a8b14d7e03272ce84085cc4c76",
    "0186": "533808ad8f8e7d37350954668efb3a5b",
    "0194": "008330feb61f6156f010d747e22ee84a",
    "0195": "61831b90ca07e5ca092b140bee408e58",
}


def angles(path):
    mat = loadmat(path)
    for color in ("B", "R"):
        for idx in mat["id" + color].ravel():
            yield color, int(idx), mat["theta" + color][int(idx) - 1]


def windows(theta):
    # Full reference alignment using the principal change each native frame; NaNs never interpolated.
    for j in range(0, len(theta) - FPS, FPS):
        y = theta[j : j + FPS + 1]
        if not np.all(np.isfinite(y)):
            continue
        d = np.angle(np.exp(1j * np.diff(y)))
        unwrapped = y[0] % TAU + np.r_[0, np.cumsum(d)]
        phase = np.floor((y % TAU) * N / TAU).astype(int) % N
        # Derive lifted sector numbers from local principal angular increments; endpoint identity is maintained
        # even if the real source contains a value exactly at a sector boundary.
        offsets = np.rint((unwrapped - y % TAU) / TAU).astype(int)
        delta = np.diff(phase + offsets * N)
        winding = int(offsets[-1] - offsets[0])
        reference_labels = [winding]
        wrapped = y % TAU
        for hz in REFERENCE_RATES[1:]:
            steps = np.diff(wrapped[:: FPS // hz])
            reference_labels.append(int((steps < -np.pi).sum() - (steps > np.pi).sum()))
        yield (
            tuple(phase[[0, FPS // 2, -1]].tolist()),
            winding,
            delta,
            float(np.max(np.abs(d))),
            reference_labels,
        )


def request(color, start, observed, rates):
    channels = []
    inc = {}
    r = {}
    for i in range(N):
        for sign, name in [(1, "cw"), (-1, "ccw")]:
            edge = f"{i}_{name}"
            channels.append(
                dict(id=edge, **{"from": str(i), "to": str((i + sign) % N)})
            )
            inc[edge] = (i + sign) // N
            r[edge] = rates[color][(sign == -1)]
    states = [str(i) for i in range(N)]
    return {
        "schema_version": 2,
        "source": "Li (2024) 10.5281/zenodo.10899899; quadrant-CTMC fitted only to IMG_0185, color "
        + color,
        "time_unit": "s",
        "model": {"states": states, "channels": channels},
        "initial": {str(start): 1},
        "emissions": {s: {s: 1} for s in states},
        "weights": {
            "basis": "prior",
            "values": {"calibration": 1},
            "source": "training run IMG_0185",
        },
        "candidates": [{"name": "calibration", "rates": r}],
        "target": {
            "name": "signed net crossings of the zero-angle cut",
            "increments": inc,
        },
        "query": {"kind": "nonzero", "false_positive": 1, "false_negative": 1},
        "record": {
            "times": ([1.0] if len(observed) == 1 else [0.5, 1.0]),
            "symbols": list(map(str, observed)),
        },
    }


def download(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name in [*(f"IMG_{n}_traj_v5.mat" for n in FILES), "evaluation.m"]:
        path = folder / name
        if not path.exists():
            url = f"https://zenodo.org/records/10899899/files/{name}?download=1"
            with urlopen(url, timeout=120) as response:
                data = response.read()
            if (
                name == "evaluation.m"
                and hashlib.md5(data).hexdigest() != "312714645c8c4eb2c51bb644a8af435c"
            ):
                raise ValueError("Unexpected evaluation.m digest")
            if (
                name.endswith(".mat")
                and hashlib.md5(data).hexdigest() != HASHES[name.split("_")[1]]
            ):
                raise ValueError(f"Unexpected input digest for {name}")
            path.write_bytes(data)


def main(data, out):
    out.mkdir(parents=True, exist_ok=True)
    for name, expected in HASHES.items():
        if (
            hashlib.md5((data / f"IMG_{name}_traj_v5.mat").read_bytes()).hexdigest()
            != expected
        ):
            raise ValueError(f"Unexpected input digest for IMG_{name}")
    samples = {
        n: [
            (c, i, *window)
            for c, i, a in angles(data / f"IMG_{n}_traj_v5.mat")
            for window in windows(a)
        ]
        for n in FILES
    }
    # Only clean training windows. Changing the label quality limit is also separately scored on held-out files.
    train = [x for x in samples["0185"] if x[5] < np.pi / 2]
    rates = {}
    baseline = defaultdict(Counter)
    for c in ("B", "R"):
        ds = np.array([x[4] for x in train if x[0] == c])
        rates[c] = [
            float(np.maximum(ds, 0).sum() / len(ds)),
            float(np.maximum(-ds, 0).sum() / len(ds)),
        ]
    for c, i, z, t, d, m, labels in train:
        for obs in ((z[0], z[-1]), z):
            baseline[c, obs][t] += 1
    oracle_checks = []

    # Independent numerical reference under this explicit model: forward and reverse
    # sector clocks are independent Poisson processes. Signed steps on each time
    # segment are Skellam distributed; retain steps [-60,60] and condition on sectors.
    @lru_cache(None)
    def skellam_model(c, obs):
        nseg = len(obs) - 1
        dt = 1 / nseg
        k = np.arange(-60, 61)
        probs = skellam.pmf(k, rates[c][0] * dt, rates[c][1] * dt)
        counts = {0: 1.0}
        for i in range(nseg):
            valid = (obs[i] + k) % N == obs[i + 1]
            update = defaultdict(float)
            for n, weight in counts.items():
                for nk, pk in zip(k[valid], probs[valid]):
                    update[n + int(nk)] += weight * pk
            counts = update
        mass = sum(counts.values())
        ref = defaultdict(float)
        for n, p in counts.items():
            ref[(obs[0] + n) // N] += p / mass
        uncond_tail_bound = nseg * float(poisson.sf(60, sum(rates[c]) * dt))
        return ref, uncond_tail_bound / mass

    @lru_cache(None)
    def solve(c, obs):
        q = request(c, obs[0], obs[1:], rates)
        doc = ho.infer_target_posterior(q)
        assert doc["status"] == "COMPLETE", doc["status"]
        mix = doc["result"]["mixture"]
        pmf = {p["value"]: p["probability"] for p in mix["pmf"]}
        ref, omitted = skellam_model(c, obs)
        tv = 0.5 * sum(abs(ref.get(k, 0) - pmf.get(k, 0)) for k in set(pmf) | set(ref))
        oracle_checks.append((tv, omitted))
        return (
            max(pmf, key=pmf.get),
            mix["decision"]["event_probability"],
            mix["decision"]["action"],
        )

    @lru_cache(None)
    def frequency_prediction(color, obs):
        counts = baseline[color, obs]
        return counts.most_common(1)[0][0] if counts else 0

    def score(rows, rule, reference_errors=None):
        used = [x for x in rows if x[5] < rule]
        out = {}
        for tag in ("end", "mid_end"):
            err = eventerr = brier = predrisk = empr = zero = 0
            for c, i, z, t, d, m, labels in used:
                obs = (z[0], z[-1]) if tag == "end" else z
                best, p, act = solve(c, obs)
                err += best != t
                eventerr += act != (t != 0)
                brier += (p - (t != 0)) ** 2
                predrisk += min(p, 1 - p)
                emp = frequency_prediction(c, obs)
                empr += emp != t
                zero += t != 0
                if reference_errors is not None:
                    for hz, label in zip(REFERENCE_RATES, labels, strict=True):
                        counts = reference_errors[hz]
                        if tag == "end":
                            counts["changed_labels"] += label != t
                        counts[tag]["model"] += best != label
                        counts[tag]["frequency_baseline"] += emp != label
            out[tag] = {
                "windows": len(used),
                "integer_MAP_errors": int(err),
                "integer_error_rate": err / len(used),
                "nonzero_action_errors": int(eventerr),
                "action_error_rate": eventerr / len(used),
                "mean_reported_conditional_risk": predrisk / len(used),
                "brier": brier / len(used),
                "empirical_training_frequency_MAP_errors": int(empr),
                "always_zero_errors": int(zero),
                "empirical_training_frequency_MAP_error_rate": empr / len(used),
                "model_minus_observed_event_risk": (predrisk - eventerr) / len(used),
            }
        return out

    result = {
        "software": version("homological-observability"),
        "DOI": "10.5281/zenodo.10899899",
        "model": "four-sector CTMC with color-specific clockwise and counterclockwise rates estimated on recording 0185",
        "risk_scope": "mean_reported_conditional_risk is the fitted model's mean wrong-action probability for the binary nonzero event on the supplied observations. action_error_rate scores the same decision against the 30 Hz reference. integer_error_rate scores the full signed count.",
        "reference": "signed net crossings of the zero-angle cut in each one-second window, inferred from all finite 30 Hz angles by principal-increment unwrapping. Only the decoder input is masked. The clean subset requires every observed adjacent angle change to be below pi/2.",
        "baseline": "integer MAP from training frequencies by color and the same observed sectors; never uses held-out labels",
        "evaluation": "previously examined recordings, rerun as regression. primary_endpoint.passed requires a positive integer-error reduction in each clean recording and an equal-recording mean reduction of at least five percentage points.",
        "sectors": N,
        "fps": FPS,
        "window_seconds": 1,
        "training_run": "0185",
        "holdout_runs": FILES[1:],
        "training_windows": len(train),
        "sector_rates": rates,
        "runs": {},
    }
    reference_runs = {}
    for name in FILES[1:]:
        r = samples[name]
        tracks = {f"{x[0]}{x[1]}" for x in r}
        reference_runs[name] = {
            hz: {
                "changed_labels": 0,
                "end": {"model": 0, "frequency_baseline": 0},
                "mid_end": {"model": 0, "frequency_baseline": 0},
            }
            for hz in REFERENCE_RATES
        }
        result["runs"][name] = {
            "tracks": len(tracks),
            "possible_windows": sum(
                (len(theta) - 1) // FPS
                for _, _, theta in angles(data / f"IMG_{name}_traj_v5.mat")
            ),
            "finite_windows": len(r),
            "clean": score(r, np.pi / 2, reference_runs[name]),
            "all_finite": score(r, np.inf),
        }
    test = [x for n in FILES[1:] for x in samples[n]]
    result["heldout_clean"] = score(test, np.pi / 2)
    result["heldout_all_finite"] = score(test, np.inf)
    result["coverage"] = {
        "possible_windows": sum(
            row["possible_windows"] for row in result["runs"].values()
        ),
        "finite_windows": len(test),
        "reference_qualified_windows": result["heldout_clean"]["end"]["windows"],
    }
    window_counts = {
        name: row["clean"]["end"]["windows"] for name, row in result["runs"].items()
    }
    by_hz = {}
    for hz in REFERENCE_RATES:
        by_run = {name: errors[hz] for name, errors in reference_runs.items()}
        by_hz[str(hz)] = {
            "changed_labels": sum(run["changed_labels"] for run in by_run.values()),
            "per_run_counts": by_run,
            "equal_run_integer_error_rate": {
                tag: {
                    decoder: math.fsum(
                        run[tag][decoder] / window_counts[name]
                        for name, run in by_run.items()
                    )
                    / len(by_run)
                    for decoder in ("model", "frequency_baseline")
                }
                for tag in ("end", "mid_end")
            },
        }
    result["reference_thinning"] = {
        "phase": "first native frame of each one-second window",
        "original_reference_hz": FPS,
        "qualified_windows": sum(window_counts.values()),
        "qualified_windows_by_run": window_counts,
        "by_hz": by_hz,
    }
    result["n_unique_product_calls"] = solve.cache_info().currsize
    result["solver_reference"] = {
        "method": "independent Skellam-per-segment reference, condition observed sectors and sum over lifts",
        "max_pmf_tv": max(v[0] for v in oracle_checks),
        "max_conditional_step_omission_upper": max(v[1] for v in oracle_checks),
    }
    # Future protocol risks use only the frequency of the initial sector/color in training.
    start_distribution = Counter((c, z[0]) for c, i, z, t, d, m, labels in train)
    prospective = {}
    for query in ("nonzero", "integer"):
        by_protocol = defaultdict(float)
        for (c, s0), cnt in start_distribution.items():
            q = request(c, s0, [s0], rates)
            q.pop("record")
            q["protocols"] = [
                {"name": "end", "times": [1.0]},
                {"name": "mid_end", "times": [0.5, 1.0]},
            ]
            if query == "integer":
                q["query"] = {"kind": "integer"}
            doc = ho.compare_recording_protocols(q)
            assert doc["status"] == "COMPLETE", doc["status"]
            for row in doc["result"]["protocols"]:
                by_protocol[row["name"]] += row["mixture_risk"] * cnt / len(train)
        prospective[query] = dict(by_protocol)
    result["training_only_prospective_risk"] = prospective
    result["source_md5"] = {
        f.name: hashlib.md5(f.read_bytes()).hexdigest()
        for f in [data / f"IMG_{n}_traj_v5.mat" for n in FILES]
    }
    gains = {}
    for run, entry in result["runs"].items():
        e, m = (entry["clean"][method] for method in ("end", "mid_end"))
        gains[run] = e["integer_error_rate"] - m["integer_error_rate"]
    average = math.fsum(gains.values()) / len(gains)
    result["equal_run_clean"] = {
        method: {
            metric: math.fsum(
                row["clean"][method][metric] for row in result["runs"].values()
            )
            / len(gains)
            for metric in (
                "integer_error_rate",
                "empirical_training_frequency_MAP_error_rate",
                "action_error_rate",
                "mean_reported_conditional_risk",
            )
        }
        for method in ("end", "mid_end")
    }
    result["aggregation"] = {
        "equal_run_clean": "arithmetic mean of the three clean recording-level rates",
        "heldout_clean": "pooled quality-qualified windows",
    }
    result["primary_endpoint"] = dict(
        per_run_error_reduction=gains,
        equal_run_mean=average,
        threshold=0.05,
        passed=bool(average >= 0.05 and min(gains.values()) > 0),
    )
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    equal = result["equal_run_clean"]
    print(
        "Integer crossing errors against the 30 Hz reference, averaged equally "
        "across the three held-out recordings (endpoints vs. added midpoint):",
        file=sys.stderr,
    )
    for label, metric in (
        ("Model", "integer_error_rate"),
        ("Training-frequency baseline", "empirical_training_frequency_MAP_error_rate"),
    ):
        print(
            f"  {label}: {equal['end'][metric]:.2%} vs. {equal['mid_end'][metric]:.2%}",
            file=sys.stderr,
        )
    print(
        f"The fitted model predicts {prospective['integer']['end']:.2%} and "
        f"{prospective['integer']['mid_end']:.2%} wrong integer counts on new windows "
        "drawn from the training preparation. The rates above score observed windows "
        "against the 30 Hz reference.",
        file=sys.stderr,
    )
    coarse = by_hz["2"]
    coarse_rates = coarse["equal_run_integer_error_rate"]
    print(
        f"With only the scoring reference thinned to 2 Hz, "
        f"{coarse['changed_labels']:,} of {sum(window_counts.values()):,} labels change. "
        f"Training-frequency errors: {coarse_rates['end']['frequency_baseline']:.2%} "
        f"vs. {coarse_rates['mid_end']['frequency_baseline']:.2%}.",
        file=sys.stderr,
    )
    print(
        f"Standard output pools {result['coverage']['reference_qualified_windows']:,} "
        f"qualified one-second windows. Both summaries are in {out / 'summary.json'}.",
        file=sys.stderr,
    )
    print(json.dumps(result["heldout_clean"], indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(
        description="Score the value of a midpoint frame on held-out rotor recordings."
    )
    p.add_argument(
        "--data",
        type=pathlib.Path,
        default=pathlib.Path(__file__).parent,
        help="folder containing the four rotor MAT files",
    )
    p.add_argument(
        "--output",
        type=pathlib.Path,
        default=pathlib.Path(__file__).parent,
        help="folder for summary.json",
    )
    p.add_argument(
        "--download",
        action="store_true",
        help="download the archived inputs into the data folder",
    )
    a = p.parse_args()
    if a.download:
        download(a.data)
    main(a.data, a.output)
