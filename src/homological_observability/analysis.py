"""Single-entry orchestration for the topology-only research kernel."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from math import ceil
from typing import cast

from sympy import ImmutableMatrix, eye

from ._sampling import Alpha
from ._short_generators import GeneratorLimitExceeded, generator_exposure
from ._task_contract import native_task
from .filtration import (
    CycleLimitExceeded,
    FiltrationAnalysis,
    exposure_filtration,
    project_exposure,
)
from .homology import HomologyBasis, build_homology_basis, readout_matrix
from .model import GraphModel, validate_sampling_parameters
from .phase import PhasePrediction, predict_phase


class AnalysisStatus(str, Enum):
    """Machine-readable completion state for one requested analysis."""

    COMPLETE = "COMPLETE"
    PARTIAL_HORIZON = "PARTIAL_HORIZON"
    LIMIT_REACHED = "LIMIT_REACHED"


@dataclass(frozen=True)
class AnalysisLimit:
    """Resource boundary that prevented a complete scientific result."""

    resource: str
    limit: int
    complete_components: tuple[str, ...]
    incomplete_components: tuple[str, ...]


@dataclass(frozen=True)
class TopologyAnalysis:
    """Immutable topology result with explicit completion status."""

    status: AnalysisStatus
    model: GraphModel
    basis: HomologyBasis
    readout: ImmutableMatrix
    requested_max_layer: int
    natural_max_layer: int
    requested_horizon_complete: bool
    natural_filtration_complete: bool
    filtration: FiltrationAnalysis | None
    phase: PhasePrediction | None
    limit: AnalysisLimit | None

    backend: str = "cycles"
    max_generators: int | None = None
    reverse_tree_order: bool = False

    @property
    def is_complete(self) -> bool:
        """Whether the natural filtration, not only the request, is complete."""

        return self.status is AnalysisStatus.COMPLETE


_UNSET = object()


@dataclass(frozen=True)
class _Exposure:
    basis: HomologyBasis
    catalogue: tuple
    layers: tuple
    limit: AnalysisLimit | None


def _shared_exposure(model, reverse, backend, max_generators):
    if backend not in ("cycles", "generators"):
        raise ValueError("backend must be cycles or generators")
    if max_generators is not None and (
        backend != "generators" or type(max_generators) is not int or max_generators < 1
    ):
        raise ValueError(
            "max_generators requires the generators backend and a positive integer"
        )
    horizon = model.max_layer or ceil(len(model.vertices) / 2)
    basis = build_homology_basis(model, reverse_tree_order=reverse)
    try:
        if backend == "generators":
            catalogue, layers = generator_exposure(basis, horizon, max_generators)
        else:
            catalogue, layers = exposure_filtration(
                basis, max_layer=horizon, max_cycles=model.max_cycles
            )
    except (CycleLimitExceeded, GeneratorLimitExceeded) as error:
        limit = AnalysisLimit(
            resource="simple_cycles"
            if backend == "cycles"
            else "short_cycle_generators",
            limit=error.limit,
            complete_components=("model", "homology_basis", "readout"),
            incomplete_components=("filtration", "phase"),
        )
        return _Exposure(basis, (), (), limit)
    return _Exposure(basis, catalogue, layers, None)


@native_task("integer-structure", "global integer relations")
def analyze_model(
    model: GraphModel,
    *,
    reverse_tree_order: bool = False,
    backend: str = "cycles",
    max_generators: int | None = None,
    alpha: Alpha | None | object = _UNSET,
    observation_time: float | None | object = _UNSET,
    sampling_interval: float | None | object = _UNSET,
) -> TopologyAnalysis:
    """Compute an exact result within the public decimal representation bound."""
    from .serialization import analysis_to_dict

    result = _analyze_topology(
        model,
        backend=backend,
        max_generators=max_generators,
        reverse_tree_order=reverse_tree_order,
        alpha=alpha,
        observation_time=observation_time,
        sampling_interval=sampling_interval,
    )
    analysis_to_dict(result)
    return result


def _analyze_topology(
    model: GraphModel,
    *,
    reverse_tree_order: bool = False,
    shared: _Exposure | None = None,
    backend: str = "cycles",
    max_generators: int | None = None,
    alpha: Alpha | None | object = _UNSET,
    observation_time: float | None | object = _UNSET,
    sampling_interval: float | None | object = _UNSET,
) -> TopologyAnalysis:
    """Compute one exact result object from one validated model."""

    override_sampling = any(
        value is not _UNSET for value in (alpha, observation_time, sampling_interval)
    )
    if override_sampling:
        effective_alpha = None if alpha is _UNSET else alpha
        effective_observation_time = (
            None if observation_time is _UNSET else observation_time
        )
        effective_sampling_interval = (
            None if sampling_interval is _UNSET else sampling_interval
        )
    else:
        effective_alpha = model.alpha
        effective_observation_time = model.observation_time
        effective_sampling_interval = model.sampling_interval
    (
        effective_alpha,
        effective_observation_time,
        effective_sampling_interval,
    ) = validate_sampling_parameters(
        alpha=cast(Alpha | None, effective_alpha),
        observation_time=cast(float | None, effective_observation_time),
        sampling_interval=cast(float | None, effective_sampling_interval),
    )

    # Every result, including a resource-limited one, records the request used.
    # A replacement leaves the caller's immutable model untouched.
    if override_sampling:
        model = replace(
            model,
            alpha=effective_alpha,
            observation_time=effective_observation_time,
            sampling_interval=effective_sampling_interval,
        )

    shared = shared or _shared_exposure(
        model, reverse_tree_order, backend, max_generators
    )
    basis = shared.basis
    readout = readout_matrix(basis, model.readouts)
    natural_max_layer = ceil(len(model.vertices) / 2)
    requested_max_layer = model.max_layer or natural_max_layer
    if shared.limit is not None:
        return TopologyAnalysis(
            status=AnalysisStatus.LIMIT_REACHED,
            model=model,
            basis=basis,
            readout=readout,
            requested_max_layer=requested_max_layer,
            natural_max_layer=natural_max_layer,
            requested_horizon_complete=False,
            natural_filtration_complete=False,
            filtration=None,
            phase=None,
            limit=shared.limit,
            backend=backend,
            max_generators=max_generators,
            reverse_tree_order=reverse_tree_order,
        )
    filtration = project_exposure(
        basis,
        readout,
        shared.layers,
        cycles=shared.catalogue if backend == "cycles" else None,
        generators=shared.catalogue if backend == "generators" else None,
    )

    natural_filtration_complete = filtration.layers[-1].exposure == ImmutableMatrix(
        eye(basis.rank)
    )
    if requested_max_layer >= natural_max_layer and not natural_filtration_complete:
        raise AssertionError(
            "the filtration must span full graph homology at its natural horizon"
        )

    phase = predict_phase(
        filtration,
        alpha=effective_alpha,
        observation_time=effective_observation_time,
        sampling_interval=effective_sampling_interval,
    )
    return TopologyAnalysis(
        status=(
            AnalysisStatus.COMPLETE
            if natural_filtration_complete
            else AnalysisStatus.PARTIAL_HORIZON
        ),
        model=model,
        basis=basis,
        readout=readout,
        requested_max_layer=requested_max_layer,
        natural_max_layer=natural_max_layer,
        requested_horizon_complete=True,
        natural_filtration_complete=natural_filtration_complete,
        filtration=filtration,
        phase=phase,
        limit=None,
        backend=backend,
        max_generators=max_generators,
        reverse_tree_order=reverse_tree_order,
    )
