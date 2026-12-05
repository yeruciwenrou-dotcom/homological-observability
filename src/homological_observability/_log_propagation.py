"""Positive propagation on a log scale for conditioned marked histories."""

from __future__ import annotations

import math

import numpy as np
from scipy.linalg import expm
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def log_mass(values):
    with np.errstate(divide="ignore"):
        return np.log(values)


def dense_exponential(process, scores, dt):
    """Log-sum action of a dense transition when every reachable entry survives."""
    from ._marked_process import PropagationLimit

    if scores.shape[0] > 160:
        raise PropagationLimit("dense_exponential_cell_limit")
    mu = process.nu * dt
    if not mu:
        if process.nu and dt:
            raise PropagationLimit("positive_jump_clock_outside_numeric_range")
        return scores
    # Repeated acquisitions with the same interval share this transition.
    if process.dense_log_key != dt:
        matrix = process.matrix.toarray()
        transition = expm(dt * process.generator.toarray())
        reachable = np.isfinite(
            shortest_path(csr_matrix(matrix > 0), directed=True, unweighted=True)
        )
        safe = (
            np.isfinite(transition).all()
            and np.all(transition[reachable] >= np.finfo(float).tiny)
            and np.max(transition.sum(axis=0)) <= 1 + 1e-8
        )
        process.dense_log_matrix = (
            log_mass(np.where(reachable, transition, 0)) if safe else None
        )
        process.dense_log_key = dt
    if process.dense_log_matrix is not None:
        if process.steps >= process.max_steps:
            raise PropagationLimit("matrix_exponential_budget")
        process.steps += 1
        process.methods.add("dense_matrix_exponential")
        if scores.ndim == 1:
            return np.logaddexp.reduce(process.dense_log_matrix + scores, axis=1)
        result = np.full_like(scores, -np.inf)
        for j, column in enumerate(process.dense_log_matrix.T):
            result = np.logaddexp(result, column[:, None] + scores[j])
        return result
    raise PropagationLimit("dense_transition_positive_support_unresolved")


def log_uniformization(process, scores, dt):
    """Sparse Poisson series with log-sum products and an explicit tail budget."""
    from ._marked_process import PropagationLimit, poisson_cutoff

    mu = process.nu * dt
    if not process.nu or not dt:
        return scores
    process.methods.add("log_positive_uniformization")
    chunks = max(1, math.ceil(mu / 16))
    mean = mu / chunks
    log_mean = (
        math.log(process.nu) + math.log(dt) - math.log(chunks)
        if mean < np.finfo(float).tiny
        else math.log(mean)
    )
    cutoff, log_tail = poisson_cutoff(
        math.nextafter(mean, math.inf), process.log_budget
    )
    if process.steps + chunks * cutoff > process.max_steps:
        raise PropagationLimit("uniformization_step_budget")
    if process.log_edges is None:
        matrix = process.matrix.tocoo()
        positive = matrix.data > 0
        process.log_edges = (
            matrix.row[positive],
            matrix.col[positive],
            log_mass(matrix.data[positive]),
        )
    rows, cols, multiplicities = process.log_edges
    if scores.ndim == 2:
        multiplicities = multiplicities[:, None]
    process.steps += chunks * cutoff
    process.log_step_tails.append(math.log(chunks) + log_tail)
    for _ in range(chunks):
        term = scores
        weight = -mean
        total = term + weight
        for n in range(1, cutoff + 1):
            next_term = np.full_like(scores, -np.inf)
            np.logaddexp.at(next_term, rows, multiplicities + term[cols])
            term = next_term
            weight += log_mean - math.log(n)
            total = np.logaddexp(total, term + weight)
        scores = total
    return scores


def propagate_log(process, scores, dt):
    from ._marked_process import PropagationLimit

    if process.nu * dt > 64 and scores.shape[0] <= 160:
        try:
            return dense_exponential(process, scores, dt)
        except PropagationLimit as error:
            if str(error) != "dense_transition_positive_support_unresolved":
                raise
    return log_uniformization(process, scores, dt)


PROPAGATORS = {
    "auto": propagate_log,
    "log_uniformization": log_uniformization,
    "dense_exponential": dense_exponential,
}
