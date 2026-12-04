"""A double quantum dot with independent finite-response bit detectors."""

from __future__ import annotations

import json
from importlib import resources
from itertools import product

# Singh et al., Phys. Rev. Lett. 122, 230602 (2019), Fig. 2(a).
PHYSICAL_RATES = (
    ("00", "01", 644, 131),
    ("00", "10", 52, 39),
    ("01", "11", 41, 43),
    ("10", "11", 167, 53),
    ("01", "10", 25, 30),
)


def example(command):
    bits = ("00", "01", "10", "11")
    states = [f"{x}/{d}" for x, d in product(bits, repeat=2)]
    channels, increments, physical, detector = [], {}, {}, []
    for a, b, forward, reverse in PHYSICAL_RATES:
        for u, v, rate in ((a, b, forward), (b, a, reverse)):
            for d in bits:
                name = f"{u}>{v}/{d}"
                channels.append({"id": name, "from": f"{u}/{d}", "to": f"{v}/{d}"})
                physical[name] = rate
                if (a, b) == ("01", "10"):
                    increments[name] = 1 if u == a else -1
    for x, d in product(bits, repeat=2):
        for j in range(2):
            if x[j] != d[j]:
                updated = d[:j] + x[j] + d[j + 1 :]
                name = f"{x}/{d}>{updated}"
                channels.append(
                    {"id": name, "from": f"{x}/{d}", "to": f"{x}/{updated}"}
                )
                detector.append(name)
    emissions = {}
    for state in states:
        d = state.split("/")[1]
        emissions[state] = {
            y: (0.02 ** sum(a != b for a, b in zip(d, y)))
            * (0.98 ** sum(a == b for a, b in zip(d, y)))
            for y in bits
        }
    candidates = [
        {"name": str(k), "rates": physical | dict.fromkeys(detector, k)}
        for k in (200, 2000, 4000)
    ]
    request = {
        "schema_version": 2,
        "model": {"states": states, "initial_states": ["01/01"], "channels": channels},
        "target": {
            "name": "net electrons across the middle junction",
            "unit": "electrons",
            "increments": increments,
        },
        "initial": {"01/01": 1},
        "time_unit": "s",
        "emissions": emissions,
        "query": {"kind": "integer"},
        "candidates": candidates,
        "weights": {
            "basis": "prior",
            "source": "illustrative instrument prior",
            "values": {"200": 0.2, "2000": 0.4, "4000": 0.4},
        },
    }
    source = "Physical rates from Singh et al., DOI 10.1103/PhysRevLett.122.230602, Fig. 2(a). Preparation, detector rates and independent 2% bit errors are illustrative."
    if command == "posterior":
        frames = json.loads(
            resources.files("homological_observability")
            .joinpath("data", "examples", "double_dot_frames.json")
            .read_text(encoding="utf-8")
        )
        request["source"] = (
            source + " " + frames["identity"] + ". " + frames["record_id"]
        )
        request["record"] = {"times": frames["times_s"], "symbols": frames["symbols"]}
    else:
        request["source"] = (
            source + " Future independent 20 ms experiment with the same preparation."
        )
        request["weights"] = {
            "basis": "conditioned_on_current_record",
            "source": "Posterior candidate weights from the bundled 51-frame noisy-double-dot simulation; the new trajectory is independently prepared",
            "values": {
                "200": 0.0002492040360395245,
                "2000": 0.5040008644102502,
                "4000": 0.49574993155370795,
            },
        }
        request["protocols"] = [
            {"name": "baseline", "times": [0.01, 0.02]},
            {"name": "add 5 ms frame", "times": [0.005, 0.01, 0.02]},
        ]
    return request
