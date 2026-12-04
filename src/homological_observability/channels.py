"""Directed physical channel identities and first-order ambiguities of a state record."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import combinations
from numbers import Real
from types import MappingProxyType

from ._integer_io import is_integer, native_integer
from ._record_inputs import fields, result_document, text
from .model import _array


@dataclass(frozen=True)
class Channel:
    name: str
    source: str
    destination: str


@dataclass(frozen=True)
class ChannelSupport:
    states: tuple[str, ...]
    channels: Mapping[str, Channel]
    starts: tuple[str, ...]

    def __post_init__(self):
        states, starts = tuple(self.states), tuple(self.starts)
        channels = dict(self.channels)
        if (
            not states
            or not starts
            or len(set(states)) != len(states)
            or len(set(starts)) != len(starts)
            or not set(starts) <= set(states)
        ):
            raise ValueError(
                "channel support requires unique states and declared initial states"
            )
        for key, channel in channels.items():
            if (
                key != channel.name
                or channel.source not in states
                or channel.destination not in states
            ):
                raise ValueError(
                    "channel IDs and endpoints must agree with the support"
                )
        object.__setattr__(self, "channels", MappingProxyType(channels))
        object.__setattr__(self, "states", states)
        object.__setattr__(self, "starts", starts)

    @classmethod
    def parse(cls, raw):
        fields(
            raw,
            ("states", "channels", "initial_states"),
            ("states", "channels"),
            "channel graph",
        )
        states = _names(raw["states"], "states")
        starts = _names(raw.get("initial_states", list(states)), "initial states")
        if not set(starts) <= set(states):
            raise ValueError("initial states must belong to the graph")
        channels = {}
        if not isinstance(raw["channels"], list):
            raise ValueError("channels must be a list of directed events")
        known = set(states)
        for row in raw["channels"]:
            fields(row, ("id", "from", "to"), ("id", "from", "to"), "channel")
            name = text(row["id"], "channel ID")
            source, destination = text(row["from"], "from"), text(row["to"], "to")
            if name in channels or source not in known or destination not in known:
                raise ValueError(
                    "each channel needs a unique ID and declared endpoints"
                )
            channels[name] = Channel(name, source, destination)
        return cls(states, channels, starts)

    def alternatives(self):
        """Compare events after a common reachable prefix; a self event also competes with waiting."""
        parents = dict.fromkeys(self.starts)
        queue = list(self.starts)
        outgoing = defaultdict(list)
        for ch in self.channels.values():
            outgoing[ch.source].append(ch)
        for state in queue:
            for ch in outgoing[state]:
                if ch.destination not in parents:
                    parents[ch.destination] = ch
                    queue.append(ch.destination)
        for state in queue:
            groups = defaultdict(list)
            for ch in outgoing[state]:
                groups[ch.destination].append(ch.name)
            for end, events in groups.items():
                if end == state:
                    events = [None, *events]
                if len(events) < 2:
                    continue
                prefix = []
                start = state
                while parents[start] is not None:
                    ch = parents[start]
                    prefix.append(ch.name)
                    start = ch.source
                for a, b in combinations(events, 2):
                    yield start, list(reversed(prefix)), state, end, a, b


def _names(values, label):
    if not isinstance(values, list) or not values:
        raise ValueError(f"{label} must be a nonempty list")
    names = tuple(text(v, label) for v in values)
    if len(set(names)) != len(names):
        raise ValueError(f"{label} must be unique")
    return names


@dataclass(frozen=True)
class ChannelQuantity:
    name: str
    increments: dict[str, int]
    offsets: dict[str, int]
    unit: str | None = None

    def __post_init__(self):
        for field in ("increments", "offsets"):
            values = {
                key: native_integer(v, "quantity coefficient")
                for key, v in getattr(self, field).items()
            }
            object.__setattr__(self, field, MappingProxyType(values))

    @classmethod
    def parse(cls, row, support):
        fields(
            row,
            ("name", "increments", "endpoint_potential", "unit"),
            ("name", "increments"),
            "channel quantity",
        )

        def integers(values, known):
            if not isinstance(values, Mapping) or not values.keys() <= set(known):
                raise ValueError(
                    "increments and endpoint potentials must use declared IDs"
                )
            return {
                key: native_integer(v, "quantity coefficient")
                for key, v in values.items()
            }

        if "unit" in row:
            text(row["unit"], "quantity unit")
        return cls(
            text(row["name"], "quantity name"),
            integers(row["increments"], support.channels),
            integers(row.get("endpoint_potential", {}), support.states),
            row.get("unit"),
        )

    def step(self, event_id):
        return self.increments.get(event_id, 0)

    def value(self, history, start, end):
        return (
            sum(self.step(k) for k in history)
            + self.offsets.get(end, 0)
            - self.offsets.get(start, 0)
        )


def native_request(value):
    """Convert validated scientific integer scalars before JSON hashing."""
    if is_integer(value):
        return int(value)
    if isinstance(value, Real) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, Mapping):
        return {k: native_request(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [native_request(v) for v in value]
    return value


def run_channel_target(request):
    """Diagnose one-event substitutions under the declared state and counter observations."""
    fields(
        request,
        (
            "schema_version",
            "operation",
            "model",
            "target",
            "readouts",
            "source",
            "preparation_scope",
            "candidates",
            "limits",
        ),
        ("schema_version", "operation", "model", "target"),
        "channel target request",
    )
    if native_integer(request["schema_version"], "schema_version") != 2 or request[
        "operation"
    ] not in (
        "analyze",
        "design",
    ):
        raise ValueError(
            "channel target tasks use schema_version 2 and analyze or design"
        )
    if "source" in request:
        text(request["source"], "source")
    scope = request.get("preparation_scope", "allowed")
    if scope not in ("allowed", "prepared") or (
        scope == "prepared" and "initial_states" not in request["model"]
    ):
        raise ValueError("prepared scope requires explicit initial_states")
    graph = ChannelSupport.parse(request["model"])
    target = ChannelQuantity.parse(request["target"], graph)
    existing = [
        ChannelQuantity.parse(r, graph)
        for r in _array(request.get("readouts", []), label="readouts")
    ]
    candidates = [
        ChannelQuantity.parse(r, graph)
        for r in _array(request.get("candidates", []), label="candidates")
    ]
    names = [r.name for r in existing + candidates]
    if len(set(names)) != len(names):
        raise ValueError("sensor names must be unique")
    limits = fields(
        request.get("limits", {}),
        ("max_subsets", "max_pairs", "max_solutions"),
        (),
        "channel limits",
    )
    subset_limit, pair_limit, solution_limit = [
        native_integer(limits.get(k, d), k)
        for k, d in (
            ("max_subsets", 10000),
            ("max_pairs", 10000),
            ("max_solutions", 128),
        )
    ]
    if min(subset_limit, pair_limit, solution_limit) < 1:
        raise ValueError("channel search limits must be positive")
    witnesses = []
    masks = []
    status = "COMPLETE"
    for count, (start, prefix, u, v, a, b) in enumerate(graph.alternatives(), 1):
        if count > pair_limit:
            status = "LIMIT_REACHED"
            break
        if target.step(a) == target.step(b) or any(
            r.step(a) != r.step(b) for r in existing
        ):
            continue
        paths = [prefix + ([e] if e is not None else []) for e in (a, b)]
        witnesses.append(
            {
                "start": start,
                "transition": [u, v],
                "channels": [a, b],
                "histories": paths,
                "target_values": [target.value(p, start, v) for p in paths],
                "observed_counts": {
                    r.name: r.value(paths[0], start, v) for r in existing
                },
            }
        )
        masks.append({j for j, r in enumerate(candidates) if r.step(a) != r.step(b)})
    result = {
        "scope": "one_event_substitutions_with_a_common_state_record",
        "target": target.name,
        "witnesses": witnesses,
        "complete_pair_search": status == "COMPLETE",
    }
    if request["operation"] == "design":
        solutions = []
        checked = 0
        minimum = None
        complete = False
        if status == "COMPLETE" and all(masks):
            for size in range(len(candidates) + 1):
                for selected in combinations(range(len(candidates)), size):
                    if checked >= subset_limit:
                        status = "LIMIT_REACHED"
                        break
                    checked += 1
                    if all(mask.intersection(selected) for mask in masks):
                        minimum = size
                        if len(solutions) >= solution_limit:
                            status = "LIMIT_REACHED"
                            break
                        solutions.append([candidates[i].name for i in selected])
                if status != "COMPLETE" or solutions:
                    break
            complete = status == "COMPLETE"
        elif not all(masks):
            # An empty distinguisher set is a counterexample for every subset,
            # even if the pair budget prevented exhaustive witness enumeration.
            complete = True
            result["uncurable_witness_index"] = masks.index(set())
        result.update(
            minimum_added=minimum,
            minimum_designs=solutions,
            complete_minimum_list=complete,
            subsets_checked=checked,
        )
    if "preparation_scope" in request:
        result["preparation_scope"] = scope
        result["initial_states"] = [s for s in graph.states if s in graph.starts]
    document = result_document(
        "channel-target", native_request(request), status, result
    )
    document.update(operation=request["operation"], explanation_status="NOT_REQUESTED")
    return document


def render_channel_target(document):
    result = document["result"]
    target = result["target"]
    witnesses = result["witnesses"]
    count = len(witnesses)
    if count:
        verdict = (
            f"Current observations do not determine {target}. Found {count} reachable single-step "
            + ("ambiguity." if count == 1 else "ambiguities.")
        )
    elif result["complete_pair_search"]:
        verdict = f"The counters separate each reachable single-step alternative with a different {target}."
    else:
        verdict = "The pair search stopped before sufficiency could be determined."
    if document["operation"] == "design":
        minimum = result["minimum_added"]
        if minimum is not None:
            verdict += f" Minimum additional sensors for these single-step alternatives: {minimum} (from the supplied pool)."
            if not result["complete_minimum_list"]:
                verdict += " This minimum is proved. The list of equally small designs is incomplete."
        elif result["complete_minimum_list"]:
            verdict += " Even the full candidate pool leaves an ambiguity."
        else:
            verdict += " The minimum number of sensors is still unknown."
    lines = [
        f"Target: {target}",
        f"Status: {document['status']}",
        f"Verdict: {verdict}",
    ]
    for design in result.get("minimum_designs", []):
        if design:
            lines.append("  Add: " + ", ".join(design) + ".")
    if witnesses:
        lines.extend(["", "Witnesses with the same measured endpoints and counts"])
    for w in witnesses:
        a, b = (v if v is not None else "no event" for v in w["channels"])
        lines.append(f"  {' → '.join(w['transition'])}: {a} or {b}.")
        for history, value in zip(w["histories"], w["target_values"]):
            lines.append(
                f"    From {w['start']}: {' → '.join(history) or 'wait'} gives cumulative target {value}."
            )
    lines.extend(
        [
            "",
            "Scope: reachable single-step channel substitutions. Several steps can still form a hidden loop.",
        ]
    )
    if "preparation_scope" in result:
        lines.append(
            f"Starting states ({result['preparation_scope']}): {', '.join(result['initial_states'])}."
        )
    return "\n".join(lines) + "\n"
