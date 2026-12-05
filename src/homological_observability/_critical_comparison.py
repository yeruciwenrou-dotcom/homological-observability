"""Evidence for comparing full-law MAP recovery on a common critical experiment."""

from fractions import Fraction
from math import comb

from ._conditional_mass import (
    Budget,
    ResourceLimit,
    add_weight,
    convolve,
    exact_number,
    poisson_scaled_tail,
    rational_sum,
)
from ._critical_recovery_kernel import _count_vectors
from ._scientific_result import outward_float


def recovery_identity(readout, target):
    """Determine whether the readout determines the target on the entire group."""
    if readout.codomain == target.codomain and all(
        target.codomain.canonical(a) == target.codomain.canonical(b)
        for a, b in zip(zip(*readout.matrix), zip(*target.matrix))
    ):
        return "readout_equals_target_map"
    from sympy import Matrix, zeros

    from .integer_lattice import integer_kernel

    d = readout.domain.dimension
    rows = readout.codomain.dimension
    moduli = readout.codomain.moduli
    if (
        max(rows, d + len(moduli)) > 16
        or any(m.bit_length() > 128 for m in moduli)
        or any(abs(v).bit_length() > 128 for row in readout.matrix for v in row)
    ):
        return None
    # R x is zero in its codomain iff R x = (0, diag(moduli) y).
    relations = zeros(rows, len(moduli))
    for i, modulus in enumerate(moduli, readout.codomain.free_rank):
        relations[i, i - readout.codomain.free_rank] = -modulus
    matrix = Matrix(rows, d, [v for row in readout.matrix for v in row])
    kernel = integer_kernel(matrix.row_join(relations))
    if all(
        target(tuple(map(int, v[:d]))) == target.codomain.zero
        for v in (kernel[:, j] for j in range(kernel.cols))
    ):
        return "target_factors_through_readout"
    return None


def _poisson_terms(rate, cutoff, budget):
    if cutoff >= budget.max_scalar_terms:
        raise ResourceLimit("comparison_scalar_terms_budget")
    weights = [Fraction(1)]
    for n in range(1, cutoff + 1):
        weights.append(budget.scalar(weights[-1] * rate / n))
    return weights


def _scaled_scores(request, group, target, maps, counts, ncut, mcut, budget):
    """Unnormalized successes share one exponential, including across environments."""
    identity = {group.zero: Fraction(1)}
    levy = {
        group.canonical(row["mark"]): budget.scalar(exact_number(row["intensity"]))
        for row in request["levy"]
    }
    lam = rational_sum(levy.values(), budget)
    invisible = {}
    term = identity
    for n in range((ncut if lam else 0) + 1):
        for x, weight in term.items():
            add_weight(invisible, x, weight, budget)
        if n < ncut and lam:
            term = {
                x: budget.scalar(w / (n + 1))
                for x, w in convolve(group, term, levy, budget).items()
            }

    average = request["operation"] == "average"
    opportunities = request["opportunities"]
    if (
        average
        and comb(mcut + len(opportunities), len(opportunities)) > budget.max_states
    ):
        raise ResourceLimit("comparison_environment_budget")
    powers, poisson = [], []
    rates = []
    for i, opportunity in enumerate(opportunities):
        rate = budget.scalar(exact_number(opportunity["rate"]))
        rates.append(rate)
        count = mcut if average else counts[i]
        atoms = {
            group.canonical(a["mark"]): budget.scalar(exact_number(a["probability"]))
            for a in opportunity["law"]
            if exact_number(a["probability"])
        }
        total = rational_sum(atoms.values(), budget)
        atoms = {x: budget.scalar(w / total) for x, w in atoms.items()}
        sequence = [identity]
        for _ in range(count):
            sequence.append(convolve(group, sequence[-1], atoms, budget))
        powers.append(sequence)
        if average:
            poisson.append(_poisson_terms(rate, count, budget))

    scores = dict.fromkeys(maps, Fraction(0))
    for env in _count_vectors(len(rates), mcut) if average else [counts]:
        weight = Fraction(1)
        law = invisible
        for i, count in enumerate(env):
            if average:
                weight = budget.scalar(weight * poisson[i][count])
            if count and weight:
                law = convolve(group, law, powers[i][count], budget)
        if not weight:
            continue
        budget.multiplication(len(law) * len(maps))
        for name, readout in maps.items():
            fibers = {}
            for x, mass in law.items():
                add_weight(fibers.setdefault(readout(x), {}), target(x), mass, budget)
            success = rational_sum((max(f.values()) for f in fibers.values()), budget)
            scores[name] = budget.scalar(scores[name] + weight * success)
    inner = rational_sum(invisible.values(), budget)
    inner_tail = poisson_scaled_tail(lam, ncut, budget)
    outer_rate = rational_sum(rates, budget) if average else Fraction(0)
    outer = rational_sum(
        _poisson_terms(outer_rate, mcut if average else 0, budget), budget
    )
    outer_tail = poisson_scaled_tail(outer_rate, mcut, budget) if average else 0
    retained = budget.scalar(inner * outer)
    omitted = budget.scalar(inner_tail * outer + (inner + inner_tail) * outer_tail)
    denominator = budget.scalar(retained + omitted)
    return {
        k: (v / denominator, (v + omitted) / denominator) for k, v in scores.items()
    }


def compare_readouts(
    request, group, target, maps, schemes, counts, ncut, mcut, exact_scores
):
    perfect = {
        name: (Fraction(1), Fraction(1))
        for name, row in schemes.items()
        if row.get("full_law_identity")
    }
    bounds = dict.fromkeys(maps, (Fraction(0), Fraction(1)))
    basis = "exact_readout_maps"
    if exact_scores:
        bounds.update({k: (v, v) for k, v in exact_scores.items()})
        basis = "exact_finite_distribution"
    elif perfect and all(
        k in perfect or row.get("positive_support_collision")
        for k, row in schemes.items()
    ):
        basis = "exact_readout_maps_and_positive_support"
    elif len(perfect) != len(maps):
        # This extra calculation only qualifies the ranking. A limited proof
        # leaves full-law competitors in play and keeps each numerical estimate.
        budget = Budget(max_products=50_000, max_states=4096, max_rational_bits=4096)
        try:
            bounds.update(
                _scaled_scores(request, group, target, maps, counts, ncut, mcut, budget)
            )
            basis = "rational_retained_mass_and_poisson_tail"
        except ResourceLimit:
            basis = "comparison_arithmetic_budget"
    bounds.update(perfect)
    lower = max(lo for lo, _ in bounds.values())
    possible = sorted(
        k
        for k, (_, hi) in bounds.items()
        if hi >= lower
        and not (perfect and schemes[k].get("positive_support_collision"))
    )
    if len(possible) == 1:
        verdict = "unique_best"
    elif all(bounds[k] == (lower, lower) for k in possible):
        verdict = "exact_tie"
    elif basis == "comparison_arithmetic_budget":
        verdict = "unresolved_arithmetic"
    else:
        verdict = "unresolved_truncation"
    comparison = {
        "possible_best": possible,
        "proven_perfect": sorted(perfect),
        "verdict": verdict,
        "basis": basis,
        "success_bounds": {
            k: [outward_float(lo, False), outward_float(hi, True)]
            for k, (lo, hi) in bounds.items()
        },
        "scope": "Full-law recovery probabilities under the declared model.",
    }
    if exact_scores and all(
        max(v.numerator.bit_length(), v.denominator.bit_length()) <= 4096
        for v in exact_scores.values()
    ):
        comparison["exact_finite_success"] = {
            k: str(v) for k, v in exact_scores.items()
        }
    return comparison
