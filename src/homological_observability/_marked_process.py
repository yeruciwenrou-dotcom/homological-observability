"""Positive finite-window propagation for a directed, marked jump process."""

from __future__ import annotations

import math

import numpy as np
from scipy.linalg import expm
from scipy.sparse import coo_matrix

from ._integer_io import native_integer
from ._record_inputs import fields, number, text
from .channels import ChannelQuantity, ChannelSupport


class PropagationLimit(Exception):
    """A finite numerical budget could not resolve the requested law."""


def distribution(raw, keys, label):
    if not isinstance(raw, dict) or set(raw) - set(keys):
        raise ValueError(f"{label} contains unknown labels")
    values = np.array([number(raw.get(k, 0), label) for k in keys])
    if np.any(values < 0) or abs(math.fsum(values) - 1) > 1e-12:
        raise ValueError(f"{label} must be a probability distribution")
    return values / math.fsum(values)


def truncation_log_budget(request):
    query = request["query"]
    log_fp = math.log(query.get("false_positive", 1))
    log_fn = math.log(query.get("false_negative", 1))
    return -150 - abs(log_fp - log_fn)


def clock_upper(rate, duration):
    """Round a positive integrated clock upward, including below the subnormal range."""
    return math.nextafter(rate * duration, math.inf) if rate and duration else 0.0


def reachable_states(graph, initial, rates):
    neighbors = {state: [] for state in graph.states}
    for key, channel in graph.channels.items():
        if rates[key] > 0:
            neighbors[channel.source].append(channel.destination)
    reached = {state for state, p in zip(graph.states, initial) if p}
    queue = list(reached)
    while queue:
        for dest in neighbors[queue.pop()]:
            if dest not in reached:
                reached.add(dest)
                queue.append(dest)
    return reached


def poisson_cutoff(mean, log_tolerance):
    """P[N>k] <= exp(log_bound), using the Poisson Chernoff inequality."""
    if mean == 0:
        return 0, -math.inf

    def bound(k):
        n = k + 1
        return -mean + n * (1 + math.log(mean) - math.log(n))

    low = math.ceil(mean)
    high = max(2, low)
    while bound(high) > log_tolerance:
        high *= 2
    while low < high:
        mid = (low + high) // 2
        if bound(mid) > log_tolerance:
            low = mid + 1
        else:
            high = mid
    return low, bound(low)


class MarkedProcess:
    """State by accumulated integer; paths escaping the window are killed."""

    def __init__(self, request, candidate, horizon, window_rates=None):
        fields(candidate, ("name", "rates"), ("name", "rates"), "candidate")
        self.name = text(candidate["name"], "candidate name")
        self.graph = graph = ChannelSupport.parse(request["model"])
        self.target = target = ChannelQuantity.parse(request["target"], graph)
        self.states = states = graph.states
        initial = distribution(request["initial"], states, "preparation")
        if any(p and s not in graph.starts for s, p in zip(states, initial)):
            raise ValueError("preparation includes a state outside initial_states")
        emissions = request["emissions"]
        if not isinstance(emissions, dict) or set(emissions) != set(states):
            raise ValueError("emissions must cover every state")
        if any(not isinstance(row, dict) for row in emissions.values()):
            raise ValueError("each emission row must map symbols to probabilities")
        self.symbols = tuple(
            sorted(
                {text(k, "emission symbol") for row in emissions.values() for k in row}
            )
        )
        self.emission = np.stack(
            [distribution(emissions[s], self.symbols, "emissions") for s in states]
        ).T
        rates = candidate["rates"]
        if not isinstance(rates, dict) or rates.keys() != graph.channels.keys():
            raise ValueError("supply one nonnegative rate per declared channel")
        index = {s: i for i, s in enumerate(states)}
        # A disconnected, unprepared fast clock cannot set the numerical scale
        # of this experiment. Use the union of active segment supports.
        reached = reachable_states(graph, initial, window_rates or rates)
        totals = [0.0] * len(states)
        marked = [0.0] * len(states)
        transitions = []
        biggest = 0
        for key, channel in graph.channels.items():
            u, v = index[channel.source], index[channel.destination]
            rate = number(rates[key], "channel rate")
            if rate < 0:
                raise ValueError("channel rates must be nonnegative")
            if channel.source not in reached:
                continue
            step = target.step(key)
            possible = rate if window_rates is None else window_rates[key]
            if step and possible:
                marked[u] += possible
                biggest = max(biggest, abs(step))
            if not rate:
                continue
            if u == v and not step:
                continue
            totals[u] += rate
            transitions.append((u, v, step, rate))
        self.adjacent = [[] for _ in states]
        for u, v, step, rate in transitions:
            self.adjacent[u].append(v)
        self.nu = float(max(totals))
        if (
            not math.isfinite(self.nu)
            or not math.isfinite(self.nu * horizon)
            or self.nu * horizon > 1e7
        ):
            raise PropagationLimit("jump_rate_budget")
        limits = fields(
            request.get("limits", {}),
            ("max_cells", "max_steps", "tolerance", "max_records"),
            (),
            "propagation limits",
        )
        max_cells = native_integer(limits.get("max_cells", 200000), "max_cells")
        self.max_steps = native_integer(limits.get("max_steps", 100000), "max_steps")
        self.tolerance = number(limits.get("tolerance", 1e-7), "tolerance")
        if min(max_cells, self.max_steps) < 1 or not 0 < self.tolerance < 1:
            raise ValueError("limits must be positive and tolerance below one")
        marked_load = clock_upper(max(marked), horizon)
        if not math.isfinite(marked_load) or marked_load > 1e7:
            raise PropagationLimit("marked_clock_budget")
        self.log_budget = truncation_log_budget(request)
        cutoff, log_tail = poisson_cutoff(marked_load, self.log_budget)
        potentials = [target.offsets.get(s, 0) for s in states]
        # An arbitrary common potential is a gauge. Subtract it before sizing the lattice.
        self.offsets = [x - potentials[0] for x in potentials]
        starts = [-v for v, p in zip(self.offsets, initial) if p]
        self.low = min(starts) - biggest * cutoff
        width = max(starts) + biggest * cutoff - self.low + 1
        self.shape = width, len(states)
        cells = width * len(states)
        if (
            cells > max_cells
            or width * (len(transitions) + len(states)) > max_cells * 16
        ):
            raise PropagationLimit("marked_state_budget")
        self.initial = np.zeros(self.shape)
        for i, (p, offset) in enumerate(zip(initial, self.offsets)):
            if p:
                self.initial[-offset - self.low, i] = p
        self.log_escape_bound = log_tail
        self.steps = 0
        self.methods = set()
        self.log_step_tails = []
        self.dense_log_key = self.dense_log_matrix = self.log_edges = None
        self.matrix = None
        if self.nu:
            indices = np.arange(cells).reshape(self.shape)
            rows = [indices.ravel()]
            cols = [indices.ravel()]
            data = [np.tile(1 - np.asarray(totals) / self.nu, width)]
            generator_data = [-np.tile(totals, width)]
            for u, v, step, rate in transitions:
                if abs(step) >= width:
                    continue
                start = max(0, -step)
                stop = min(width, width - step)
                rows.append(indices[start + step : stop + step, v])
                cols.append(indices[start:stop, u])
                if rate / self.nu < np.finfo(float).tiny:
                    raise PropagationLimit("positive_jump_ratio_outside_numeric_range")
                data.append(np.full(stop - start, rate / self.nu))
                generator_data.append(np.full(stop - start, rate))
            self.generator = coo_matrix(
                (
                    np.concatenate(generator_data),
                    (np.concatenate(rows), np.concatenate(cols)),
                ),
                shape=(cells, cells),
            ).tocsr()
            self.matrix = coo_matrix(
                (np.concatenate(data), (np.concatenate(rows), np.concatenate(cols))),
                shape=(cells, cells),
            ).tocsr()

    def propagate(self, array, dt):
        """Columns may represent mutually exclusive observation histories."""
        mu = self.nu * dt
        if not mu:
            if self.nu and dt:
                raise PropagationLimit("positive_jump_clock_outside_numeric_range")
            return array
        if mu > 64 and self.matrix.shape[0] <= 160:
            if self.steps >= self.max_steps:
                raise PropagationLimit("matrix_exponential_budget")
            self.steps += 1
            self.methods.add("dense_matrix_exponential")
            transition = expm(dt * self.generator.toarray())
            if (
                not np.all(np.isfinite(transition))
                or transition.min() < -1e-10
                or np.max(transition.sum(axis=0)) > 1 + 1e-8
            ):
                raise PropagationLimit("matrix_exponential_failed_probability_checks")
            return np.maximum(transition, 0.0) @ array
        self.methods.add("positive_uniformization")
        chunks = max(1, math.ceil(mu / 16))
        mean = mu / chunks
        cutoff, log_tail = poisson_cutoff(mean, self.log_budget)
        work = chunks * cutoff
        if self.steps + work > self.max_steps:
            raise PropagationLimit("uniformization_step_budget")
        self.steps += work
        self.log_step_tails.append(math.log(chunks) + log_tail)
        for _ in range(chunks):
            term = array
            weight = math.exp(-mean)
            result = weight * array
            for n in range(1, cutoff + 1):
                term = self.matrix @ term
                weight *= mean / n
                result += weight * term
            array = result
        return array

    def readout(self, symbol):
        if symbol not in self.symbols:
            raise ValueError(f"unknown observation symbol {symbol!r}")
        return np.tile(self.emission[self.symbols.index(symbol)], self.shape[0])

    def integer_law(self, array):
        law = {}
        for i, offset in enumerate(self.offsets):
            for j, row in enumerate(array[i :: len(self.states)]):
                z = self.low + j + offset
                if z in law:
                    law[z] += row
                else:
                    law[z] = row.copy()
        return law
