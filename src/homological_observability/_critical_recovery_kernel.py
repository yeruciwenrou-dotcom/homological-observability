"""Critical recovery on free and finite abelian coordinates, from the project's
positive-convolution benchmark. Poisson bounds exclude floating-point roundoff.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import exp, expm1, fsum, inf, isfinite, log, log1p, nextafter, prod
from types import MappingProxyType
from typing import Callable, Mapping, Sequence

from scipy.stats import poisson

from ._scientific_result import outward_float

Element = tuple[int, ...]
Weights = dict[Element, float]


@dataclass(frozen=True)
class AbelianGroup:
    """Z**free_rank x product_j Z/moduli[j], free coordinates first."""

    free_rank: int = 0
    moduli: tuple[int, ...] = ()

    def __post_init__(self):
        if type(self.free_rank) is not int or self.free_rank < 0:
            raise ValueError("free_rank must be a nonnegative integer")
        if not isinstance(self.moduli, tuple):
            raise TypeError("moduli must be a tuple")
        if any(type(m) is not int or m < 2 for m in self.moduli):
            raise ValueError("finite moduli must be integers >= 2")

    @property
    def dimension(self) -> int:
        return self.free_rank + len(self.moduli)

    @property
    def zero(self) -> Element:
        return (0,) * self.dimension

    def canonical(self, value: Sequence[int]) -> Element:
        if len(value) != self.dimension:
            raise ValueError("wrong group-coordinate dimension")
        if any(type(v) is not int for v in value):
            raise TypeError("group coordinates must be exact Python integers")
        d = self.free_rank
        return tuple(value[:d]) + tuple(v % m for v, m in zip(value[d:], self.moduli))

    def add(self, a: Element, b: Element) -> Element:
        return self.canonical(tuple(x + y for x, y in zip(a, b)))

    def free_norm(self, a: Element) -> int:
        return sum(abs(x) for x in a[: self.free_rank])

    def as_dict(self) -> dict:
        return {"free_rank": self.free_rank, "finite_moduli": list(self.moduli)}


@dataclass(frozen=True)
class GroupMap:
    """Exact integer matrix representing a well-defined group homomorphism."""

    domain: AbelianGroup
    codomain: AbelianGroup
    matrix: tuple[tuple[int, ...], ...]

    def __post_init__(self):
        object.__setattr__(self, "matrix", tuple(tuple(row) for row in self.matrix))
        if len(self.matrix) != self.codomain.dimension:
            raise ValueError("matrix needs one row per output coordinate")
        if any(len(row) != self.domain.dimension for row in self.matrix):
            raise ValueError("wrong matrix input dimension")
        if any(type(x) is not int for row in self.matrix for x in row):
            raise TypeError("group-map entries must be exact integers")
        for j, modulus in enumerate(self.domain.moduli, self.domain.free_rank):
            relation = tuple(modulus * row[j] for row in self.matrix)
            if self.codomain.canonical(relation) != self.codomain.zero:
                raise ValueError("map does not respect an input torsion relation")

    def __call__(self, a: Element) -> Element:
        a = self.domain.canonical(a)
        return self.codomain.canonical(
            tuple(sum(x * y for x, y in zip(row, a)) for row in self.matrix)
        )

    @classmethod
    def identity(cls, group: AbelianGroup) -> GroupMap:
        n = group.dimension
        return cls(
            group, group, tuple(tuple(int(i == j) for j in range(n)) for i in range(n))
        )

    @classmethod
    def trivial(cls, group: AbelianGroup) -> GroupMap:
        return cls(group, AbelianGroup(), ())

    def as_dict(self) -> dict:
        return {
            "domain": self.domain.as_dict(),
            "codomain": self.codomain.as_dict(),
            "integer_matrix": [list(row) for row in self.matrix],
        }


def product_map(a: GroupMap, b: GroupMap) -> GroupMap:
    if a.domain != b.domain:
        raise ValueError("maps must have the same domain")
    da, db = a.codomain.free_rank, b.codomain.free_rank
    rows = a.matrix[:da] + b.matrix[:db] + a.matrix[da:] + b.matrix[db:]
    group = AbelianGroup(da + db, a.codomain.moduli + b.codomain.moduli)
    return GroupMap(a.domain, group, rows)


def _checked_weights(
    group: AbelianGroup, weights: Mapping[Element, float], probability: bool = False
) -> Weights:
    out: Weights = {}
    for mark, weight in weights.items():
        a, p = group.canonical(mark), float(weight)
        if not isfinite(p) or p < 0:
            raise ValueError("weights must be finite and nonnegative")
        if p:
            out[a] = out.get(a, 0.0) + p
    if probability and abs(fsum(out.values()) - 1.0) > 2e-13:
        raise ValueError("visible mark probabilities must sum to one")
    return out


@dataclass(frozen=True)
class VisibleType:
    name: str
    kappa: Weights
    rate: float
    source_ids: tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "kappa", MappingProxyType(dict(self.kappa)))
        object.__setattr__(self, "source_ids", tuple(self.source_ids))


@dataclass(frozen=True)
class KernelModel:
    group: AbelianGroup
    levy: Weights
    visible: tuple[VisibleType, ...] = ()

    def __post_init__(self):
        object.__setattr__(
            self, "levy", MappingProxyType(_checked_weights(self.group, self.levy))
        )
        object.__setattr__(
            self,
            "visible",
            tuple(
                VisibleType(
                    v.name,
                    _checked_weights(self.group, v.kappa, probability=True),
                    v.rate,
                    v.source_ids,
                )
                for v in self.visible
            ),
        )
        if self.group.zero in self.levy:
            raise ValueError("the invisible Levy measure must omit the zero mark")
        for item in self.visible:
            if not isfinite(item.rate) or item.rate < 0:
                raise ValueError("visible Poisson rates must be finite and nonnegative")
        if len({item.name for item in self.visible}) != len(self.visible):
            raise ValueError("visible type names must be unique")

    @property
    def invisible_rate(self) -> float:
        return fsum(self.levy.values())

    @property
    def visible_rate(self) -> float:
        return fsum(item.rate for item in self.visible)


def convolve(
    group: AbelianGroup, a: Mapping[Element, float], b: Mapping[Element, float]
) -> Weights:
    out: Weights = {}
    for x, px in a.items():
        for y, py in b.items():
            z = group.add(x, y)
            out[z] = out.get(z, 0.0) + px * py
    return {a: p for a, p in out.items() if p > 0.0}


def pushforward(
    weights: Mapping[Element, float], mapping: GroupMap, shift: Element | None = None
) -> Weights:
    shift = (
        mapping.codomain.zero if shift is None else mapping.codomain.canonical(shift)
    )
    out: Weights = {}
    for a, p in weights.items():
        z = mapping.codomain.add(mapping(a), shift)
        out[z] = out.get(z, 0.0) + p
    return out


def entropy(weights: Mapping[Element, float]) -> float:
    total = fsum(weights.values())
    if total <= 0:
        return 0.0
    return -fsum((p / total) * log(p / total) for p in weights.values() if p > 0)


def binary_entropy(p: float) -> float:
    if p <= 0 or p >= 1:
        return 0.0
    return -p * log(p) - (1 - p) * log1p(-p)


def _poisson_tail(cutoff, rate):
    if cutoff == 0:
        # P(N > 0) = -expm1(-rate) <= rate. The usual survival function
        # loses several ulps at tiny rates, even without an underflow.
        return min(rate, 1.0, nextafter(-expm1(-rate), inf))
    return float(poisson.sf(cutoff, rate))


def poisson_cutoff(rate: float, tail_budget: float) -> int:
    if not 0 < tail_budget < 1:
        raise ValueError("tail_budget must be in (0,1)")
    if rate == 0:
        return 0
    # isf is a starting point; the inequality is checked against the same sf
    # routine. This is still numerical evaluation, not directed rounding.
    value = float(poisson.isf(tail_budget, rate))
    if not isfinite(value):
        value = rate + 12 * (rate + 1) ** 0.5 + 32
    k = max(0, int(value))
    while _poisson_tail(k, rate) > tail_budget:
        k += 1
    while k and _poisson_tail(k - 1, rate) <= tail_budget:
        k -= 1
    return k


@dataclass
class TruncatedKernel:
    model: KernelModel
    counts: tuple[int, ...]
    event_cutoff: int
    weights: Weights
    poisson_tail: float
    poisson_tail_first_moment: float

    @property
    def retained_mass(self) -> float:
        return fsum(self.weights.values())

    def numerical_diagnostics(self) -> dict:
        expected = float(poisson.cdf(self.event_cutoff, self.model.invisible_rate))
        return {
            "arithmetic": "binary64 positive sums; no interval rounding certificate",
            "retained_mass": self.retained_mass,
            "analytic_retained_mass_evaluated_in_float": expected,
            "mass_residual": self.retained_mass - expected,
            "minimum_retained_coefficient": min(self.weights.values(), default=0.0),
            "retained_atoms": len(self.weights),
        }


def invisible_subkernel(model: KernelModel, event_cutoff: int) -> Weights:
    if type(event_cutoff) is not int or event_cutoff < 0:
        raise ValueError("event_cutoff must be a nonnegative integer")
    lam, group = model.invisible_rate, model.group
    if lam == 0:
        return {group.zero: 1.0}
    pn = exp(-lam)
    if pn == 0.0:
        raise ArithmeticError(
            "Poisson origin underflow: use another positive summation scheme"
        )
    jump = {a: v / lam for a, v in model.levy.items()}
    power: Weights = {group.zero: 1.0}
    out: Weights = {}
    for n in range(event_cutoff + 1):
        for a, p in power.items():
            out[a] = out.get(a, 0.0) + pn * p
        if n < event_cutoff:
            power = convolve(group, power, jump)
            pn *= lam / (n + 1)
    return out


def validate_environment(model, counts):
    """A conditional opportunity law exists only on the model's support."""
    if len(counts) != len(model.visible) or any(
        type(m) is not int or m < 0 for m in counts
    ):
        raise ValueError("one nonnegative integer count is required per visible type")
    if any(count > 0 and item.rate == 0 for item, count in zip(model.visible, counts)):
        raise ValueError(
            "positive visible count has zero probability at the declared rate"
        )


def recovery_collision(fibers, counts):
    """Two positive target masses at one observed residue rule out perfect recovery."""
    for residue, law in sorted(fibers.items()):
        labels = sorted(z for z, weight in law.items() if weight > 0)
        if len(labels) >= 2:
            return {
                "counts": list(counts),
                "readout": list(residue),
                "targets": [list(labels[0]), list(labels[1])],
            }
    return None


def partition_decision(fibers, accumulate=fsum):
    """Return retained correct and incorrect mass, preserving small errors."""
    from ._scientific_result import map_masses

    correct, errors = [], []
    for fiber in fibers.values():
        _, success, risk = map_masses(fiber, accumulate)
        correct.append(success)
        errors.append(risk)
    return accumulate(correct), accumulate(errors)


def recovery_ranges(success, risk, omitted):
    """Extend the smaller retained mass by the omitted tail, then take its complement."""
    # A retained success can round to one while the independently accumulated
    # risk is still positive. Keep the complement exact until outward conversion.
    lower = max(0, min(1, Fraction(min(success, risk))))
    upper = min(1, lower + Fraction(omitted))
    small = [outward_float(lower, False), outward_float(upper, True)]
    large = [outward_float(1 - upper, False), outward_float(1 - lower, True)]
    return (small, large) if success <= risk else (large, small)


def _assemble(
    model: KernelModel,
    counts: tuple[int, ...],
    event_cutoff: int,
    base: Weights,
    powers: Sequence[Sequence[Weights]] | None = None,
) -> TruncatedKernel:
    validate_environment(model, counts)
    out = dict(base)
    for i, (item, count) in enumerate(zip(model.visible, counts)):
        if powers is not None:
            out = convolve(model.group, out, powers[i][count])
        else:
            for _ in range(count):
                out = convolve(model.group, out, item.kappa)
    lam = model.invisible_rate
    tail = _poisson_tail(event_cutoff, lam)
    if lam and tail == 0:
        raise ArithmeticError("positive_poisson_tail_unresolved_in_binary64_evaluation")
    moment = float(lam * poisson.sf(event_cutoff - 1, lam)) if lam else 0.0
    return TruncatedKernel(model, counts, event_cutoff, out, tail, moment)


def evaluate_kernel(
    model: KernelModel,
    counts: Sequence[int],
    *,
    event_cutoff: int | None = None,
    tail_budget: float = 1e-12,
) -> TruncatedKernel:
    cutoff = (
        poisson_cutoff(model.invisible_rate, tail_budget)
        if event_cutoff is None
        else event_cutoff
    )
    return _assemble(model, tuple(counts), cutoff, invisible_subkernel(model, cutoff))


def entropy_tail_budget(
    kernel: TruncatedKernel,
    mapping: GroupMap,
    retained_target: Weights,
    retained_evidence: float,
    *,
    shift: Element | None = None,
    reference_s: float = 1.0,
) -> dict:
    """C9 for a conditional fiber, including overlapping retained/tail atoms.

    The analytic statement is valid in exact arithmetic. All reported numerical
    quantities, including Poisson sf, are ordinary floating-point evaluations.
    """
    if mapping.domain != kernel.model.group or retained_evidence <= 0:
        raise ValueError("a compatible map and positive retained evidence are required")
    if reference_s <= 0 or not isfinite(reference_s):
        raise ValueError("reference_s must be finite and positive")
    eps, t = kernel.poisson_tail, retained_evidence
    delta = eps / (t + eps)
    codomain = mapping.codomain
    shift = codomain.zero if shift is None else codomain.canonical(shift)
    b0 = max((codomain.free_norm(mapping(a)) for a in kernel.model.levy), default=0)
    cm = codomain.free_norm(shift)
    for item, count in zip(kernel.model.visible, kernel.counts):
        cm += count * max(codomain.free_norm(mapping(a)) for a in item.kappa)
    omitted_moment = b0 * kernel.poisson_tail_first_moment + cm * eps
    v_bound = omitted_moment / t
    finite_order = prod(codomain.moduli)
    es = exp(-reference_s)
    log_partition = log(finite_order) + codomain.free_rank * (log1p(es) - log1p(-es))
    support_size = max(1, len(retained_target))
    h_delta = binary_entropy(min(delta, 0.5))
    bound = (
        h_delta
        + delta * log(support_size)
        + reference_s * v_bound
        + delta * log_partition
    )
    return {
        "absolute_entropy_error_bound_nats": bound,
        "conditional_omitted_probability_upper": delta,
        "conditional_omitted_free_first_moment_upper": v_bound,
        "retained_target_support_size": support_size,
        "reference_s": reference_s,
        "log_reference_partition": log_partition,
        "formula": "h2_sup(delta)+delta*log(D)+s*v+delta*log(Zs)",
        "scope": "analytic truncation only; numerical evaluation not interval certified",
    }


def condition_on_readout(
    kernel: TruncatedKernel,
    readout: GroupMap,
    residue: Sequence[int],
    *,
    target: GroupMap | None = None,
    target_shift: Element | None = None,
    actions: Sequence | None = None,
    loss: Callable | None = None,
    loss_bound: float | None = None,
) -> dict:
    """Conditional PMF/MAP and optional finite-action bounded decision problem."""
    if readout.domain != kernel.model.group:
        raise ValueError("readout domain mismatch")
    target = GroupMap.identity(kernel.model.group) if target is None else target
    if target.domain != kernel.model.group:
        raise ValueError("target domain mismatch")
    residue = readout.codomain.canonical(residue)
    selected = {a: p for a, p in kernel.weights.items() if readout(a) == residue}
    t, eps = fsum(selected.values()), kernel.poisson_tail
    common = {
        "visible_counts": list(kernel.counts),
        "residue": list(residue),
        "retained_evidence": t,
        "evidence_analytic_range": [t, min(1.0, t + eps)],
        "unconditional_poisson_omission": eps,
        "floating_point_certified": False,
    }
    if t <= 0:
        return dict(
            common,
            status="unresolved_zero_retained_evidence",
            explanation="No retained mass is not a proof of a zero critical fiber.",
        )
    raw = pushforward(selected, target, target_shift)
    pmf = {a: p / t for a, p in raw.items()}
    delta = eps / (t + eps)
    best = max(pmf.values())
    maximizers = sorted(a for a, p in pmf.items() if p == best)
    # An absolute error bound, not a claim that the truncated maximizer is the
    # exact maximizer of an infinite-support posterior.
    result = dict(
        common,
        status="positive_retained_evidence",
        conditional_tv_analytic_bound=delta,
        target_pmf=[
            {"target": list(a), "probability": p} for a, p in sorted(pmf.items())
        ],
        map_actions=[list(a) for a in maximizers],
        map_success=best,
        map_success_analytic_range=[max(0.0, best - delta), min(1.0, best + delta)],
        map_risk=fsum(p for z, p in pmf.items() if z != maximizers[0]),
        entropy_nats=entropy(raw),
        entropy_tail=entropy_tail_budget(kernel, target, raw, t, shift=target_shift),
        numerical_diagnostics=kernel.numerical_diagnostics(),
    )
    if actions is not None or loss is not None or loss_bound is not None:
        if (
            not actions
            or loss is None
            or loss_bound is None
            or not isfinite(loss_bound)
            or loss_bound < 0
        ):
            raise ValueError(
                "bounded decisions require finite actions, loss, and nonnegative bound"
            )
        risks = []
        for action in actions:
            terms = []
            for z, p in pmf.items():
                value = float(loss(action, z))
                if not isfinite(value) or not 0 <= value <= loss_bound:
                    raise ValueError("loss violates its declared [0,L] bound")
                terms.append(value * p)
            risks.append(fsum(terms))
        index = min(range(len(risks)), key=risks.__getitem__)
        result["bounded_decision"] = {
            "action": actions[index],
            "risk": risks[index],
            "loss_bound": loss_bound,
            "risk_analytic_range": [
                max(0.0, risks[index] - loss_bound * delta),
                min(loss_bound, risks[index] + loss_bound * delta),
            ],
            "qualification": "Bayes optimum within the declared finite action set; [0,L] is assumed globally, checked only on retained atoms",
        }
    return result


def _count_vectors(length: int, maximum_total: int):
    if length == 0:
        yield ()
    else:
        for first in range(maximum_total + 1):
            for rest in _count_vectors(length - 1, maximum_total - first):
                yield (first,) + rest


def _partition(
    weights: Weights, readout: GroupMap, target: GroupMap
) -> dict[Element, Weights]:
    out: dict[Element, Weights] = {}
    for a, p in weights.items():
        r, z = readout(a), target(a)
        fiber = out.setdefault(r, {})
        fiber[z] = fiber.get(z, 0.0) + p
    return out


def average_over_environments(
    model: KernelModel,
    readouts: Mapping[str, GroupMap],
    *,
    target: GroupMap | None = None,
    tail_budget: float = 1e-12,
    event_cutoff: int | None = None,
    environment_cutoff: int | None = None,
) -> dict:
    """Same-target MAP and conditional entropy; keep P(M), never average kappa.

    Every count vector with sum M <= J is retained with its original independent
    Poisson probability. Expected conditional entropy uses normalized inner
    kernels but original outer weights; its separate entropy budgets account
    for the two operations. MAP success uses the unnormalized joint submeasure.
    """
    target = GroupMap.identity(model.group) if target is None else target
    if target.domain != model.group or any(
        r.domain != model.group for r in readouts.values()
    ):
        raise ValueError("group-map domain mismatch")
    ncut = (
        poisson_cutoff(model.invisible_rate, tail_budget)
        if event_cutoff is None
        else event_cutoff
    )
    mcut = (
        poisson_cutoff(model.visible_rate, tail_budget)
        if environment_cutoff is None
        else environment_cutoff
    )
    if type(mcut) is not int or mcut < 0:
        raise ValueError("environment_cutoff must be a nonnegative integer")
    base = invisible_subkernel(model, ncut)
    powers = []
    for item in model.visible:
        sequence = [{model.group.zero: 1.0}]
        for _ in range(mcut):
            sequence.append(convolve(model.group, sequence[-1], item.kappa))
        powers.append(sequence)
    poisson_weights = [
        [float(poisson.pmf(m, item.rate)) for m in range(mcut + 1)]
        for item in model.visible
    ]
    stats = {
        name: {"success": [], "risk": [], "entropy": [], "entropy_inner_error": []}
        for name in readouts
    }
    projected_maps = {
        name: (
            target
            if target == GroupMap.identity(model.group)
            else product_map(target, readout)
        )
        for name, readout in readouts.items()
    }
    collisions = {}
    masses, env_masses, max_residual, max_atoms, count = [], [], 0.0, 0, 0
    for counts in _count_vectors(len(model.visible), mcut):
        weight = prod(poisson_weights[i][m] for i, m in enumerate(counts))
        if weight == 0.0:
            continue
        kernel = _assemble(model, counts, ncut, base, powers)
        total = kernel.retained_mass
        masses.append(weight * total)
        env_masses.append(weight)
        max_residual = max(
            max_residual, abs(kernel.numerical_diagnostics()["mass_residual"])
        )
        max_atoms = max(max_atoms, len(kernel.weights))
        count += 1
        for name, readout in readouts.items():
            fibers = _partition(kernel.weights, readout, target)
            success, risk = partition_decision(fibers)
            if risk > 0 and name not in collisions:
                collisions[name] = recovery_collision(fibers, counts)
            h_cond = fsum(
                fsum(fiber.values()) / total * entropy(fiber)
                for fiber in fibers.values()
            )
            joint_map = projected_maps[name]
            joint_raw = pushforward(kernel.weights, joint_map)
            readout_raw = {r: fsum(fiber.values()) for r, fiber in fibers.items()}
            h_error = (
                entropy_tail_budget(kernel, joint_map, joint_raw, total)[
                    "absolute_entropy_error_bound_nats"
                ]
                + entropy_tail_budget(kernel, readout, readout_raw, total)[
                    "absolute_entropy_error_bound_nats"
                ]
            )
            stats[name]["success"].append(weight * success)
            stats[name]["risk"].append(weight * risk)
            stats[name]["entropy"].append(weight * h_cond)
            stats[name]["entropy_inner_error"].append(weight * h_error)
    eps_n = _poisson_tail(ncut, model.invisible_rate)
    eps_m = _poisson_tail(mcut, model.visible_rate)
    if (model.invisible_rate and eps_n == 0) or (model.visible_rate and eps_m == 0):
        raise ArithmeticError("positive_poisson_tail_unresolved_in_binary64_evaluation")
    eps_total = outward_float(1 - (1 - Fraction(eps_n)) * (1 - Fraction(eps_m)), True)
    lam = model.invisible_rate
    h_poisson = (1 + lam) * log1p(lam) - lam * log(lam) if lam else 0.0
    c0 = h_poisson + (lam * log(len(model.levy)) if lam else 0.0)
    bmax = max((len(item.kappa) for item in model.visible), default=1)
    env_moment = (
        float(model.visible_rate * poisson.sf(mcut - 1, model.visible_rate))
        if model.visible_rate
        else 0.0
    )
    outer_entropy_error = c0 * eps_m + log(bmax) * env_moment
    results = {}
    for name, values in stats.items():
        success = min(1.0, fsum(values["success"]))
        risk = max(0.0, min(1.0, fsum(values["risk"])))
        success_range, risk_range = recovery_ranges(success, risk, eps_total)
        h, hi = fsum(values["entropy"]), fsum(values["entropy_inner_error"])
        results[name] = {
            "map_success_retained_submeasure": success,
            "map_success_analytic_range": success_range,
            "map_risk_retained_submeasure": risk,
            "map_risk_analytic_range": risk_range,
            "mean_conditional_entropy_nats": h,
            "entropy_inner_analytic_error": hi,
            "entropy_outer_analytic_error": outer_entropy_error,
            "entropy_analytic_range_nats": [
                max(0.0, h - hi),
                h + hi + outer_entropy_error,
            ],
        }
    for name, witness in collisions.items():
        results[name]["positive_support_collision"] = witness
    retained = fsum(masses)
    return {
        "schemes": results,
        "event_cutoff": ncut,
        "environment_total_cutoff": mcut,
        "environment_count_vectors_evaluated": count,
        "original_environment_mass_retained": fsum(env_masses),
        "joint_mass_retained": retained,
        "invisible_poisson_tail": eps_n,
        "environment_poisson_tail": eps_m,
        "combined_probability_analytic_bound": eps_total,
        "entropy_outer_analytic_bound_nats": outer_entropy_error,
        "maximum_kernel_atoms": max_atoms,
        "maximum_kernel_mass_residual": max_residual,
        "joint_mass_residual": retained - (1 - eps_total),
        "floating_point_certified": False,
        "error_scope": "analytic truncation bounds evaluated in float; roundoff is assessed separately",
    }
