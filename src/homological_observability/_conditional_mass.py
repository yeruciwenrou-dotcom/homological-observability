"""Exact positive masses on the joint image of a conditioned critical record.

All masses share exp(-projected intensity). That scale cancels only within
this conditional law. The retained mass alone is not an absolute likelihood.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction as Q
from typing import Mapping

from ._critical_recovery_kernel import AbelianGroup

Label = tuple[int, ...]
Joint = tuple[Label, Label]


class ResourceLimit(ArithmeticError):
    pass


@dataclass
class Budget:
    max_states: int = 100_000
    max_products: int = 10_000_000
    max_rational_bits: int = 12_000
    max_scalar_terms: int = 4096
    max_input_atoms: int = 100_000
    products: int = 0
    peak_states: int = 0
    rational_bits: int = 0
    input_atoms: int = 0
    symmetry_checks: int = 0

    def scalar(self, q: Q) -> Q:
        bits = max(q.numerator.bit_length(), q.denominator.bit_length())
        self.rational_bits = max(self.rational_bits, bits)
        # A bounded certificate must also be serializable under Python's default
        # integer-to-decimal protection. 12000 binary digits are < 4300 decimals.
        if bits > min(self.max_rational_bits, 12_000):
            raise ResourceLimit("rational_bits_budget")
        return q

    def states(self, n: int) -> None:
        if n > self.max_states:
            raise ResourceLimit("dictionary_states_budget")
        self.peak_states = max(self.peak_states, n)

    def multiplication(self, n: int = 1) -> None:
        if self.products + n > self.max_products:
            raise ResourceLimit("pair_products_budget")
        self.products += n

    def atoms(self, n: int) -> None:
        self.input_atoms += n
        if self.input_atoms > self.max_input_atoms:
            raise ResourceLimit("input_atoms_budget")

    def stats(self) -> dict:
        return dict(
            pair_products=self.products,
            peak_dictionary_states=self.peak_states,
            maximum_rational_bits=self.rational_bits,
            input_atoms=self.input_atoms,
            symmetry_checks=self.symmetry_checks,
        )


def exact_number(raw):
    """Bound decimal exponents before Fraction expands a power of ten."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str, Q)):
        raise ValueError("expected a rational number")
    if isinstance(raw, str):
        if len(raw) > 8200:
            raise ResourceLimit("rational_bits_budget")
        exponent = re.search(r"[eE]([+-]?[0-9_]+)\s*$", raw)
        if exponent and abs(int(exponent[1])) > 8000:
            raise ResourceLimit("rational_bits_budget")
    return Q(raw)


@dataclass
class JointGroup:
    readout: AbelianGroup
    target: AbelianGroup

    @property
    def zero(self) -> Joint:
        return self.readout.zero, self.target.zero

    def add(self, a: Joint, b: Joint) -> Joint:
        return self.readout.add(a[0], b[0]), self.target.add(a[1], b[1])


def add_weight(out: dict, key, value: Q, budget: Budget) -> None:
    if not value:
        return
    if key not in out:
        budget.states(len(out) + 1)
    out[key] = budget.scalar(out.get(key, Q()) + budget.scalar(value))


def rational_sum(values, budget: Budget) -> Q:
    """Budget every intermediate sum, including differing denominators."""
    total = Q()
    for value in values:
        total = budget.scalar(total + value)
    return total


def convolve(
    group: JointGroup, a: Mapping[Joint, Q], b: Mapping[Joint, Q], budget: Budget
) -> dict[Joint, Q]:
    # One accumulator per output state; do not retain an O(|a|*|b|) term list.
    budget.multiplication(len(a) * len(b))
    out: dict[Joint, Q] = {}
    for x, px in a.items():
        for y, py in b.items():
            add_weight(out, group.add(x, y), px * py, budget)
    return out


def poisson_scaled_tail(lam: Q, cutoff: int, budget: Budget) -> Q:
    """Upper bound sum_{n>cutoff} lam**n/n!, in exact rational arithmetic.

    When cutoff+2 > lam this is the first omitted term / (1-lam/(cutoff+2)).
    Otherwise finitely extend the scalar sum until that geometric bound applies.
    No exponential is evaluated or rounded.
    """
    if not lam:
        return Q()
    last = max(cutoff, lam.numerator // lam.denominator)
    if last + 1 > budget.max_scalar_terms:
        raise ResourceLimit("scalar_tail_terms_budget")
    w, extension = Q(1), Q()
    for n in range(1, last + 2):
        w = budget.scalar(w * lam / n)
        if cutoff < n <= last:
            extension = budget.scalar(extension + w)
    return budget.scalar(extension + w / (1 - lam / (last + 2)))


def translation_stabilizer(
    base: Mapping[Joint, Q], group: JointGroup, budget: Budget
) -> set[Label]:
    """Exact (0,h)-translation invariance of the complete finite factor.

    These symmetries survive convolution with every independent Poisson term,
    including the omitted terms, and preserve the conditioning readout.
    """
    anchor = max(base, key=base.get)
    r, z = anchor
    shifts = {
        group.target.add(y, tuple(-v for v in z))
        for (rr, y), p in base.items()
        if rr == r and p == base[anchor]
    }
    good = set()
    for h in shifts:
        valid = True
        for (rr, y), p in base.items():
            budget.multiplication()
            budget.symmetry_checks += 1
            if base.get((rr, group.target.add(y, h)), Q()) != p:
                valid = False
                break
        if valid:
            good.add(h)
    return good


def outward_float(x: Q, upward: bool) -> float | None:
    """An outward binary64 display bound; exact rational remains authoritative."""
    try:
        y = float(x)
    except OverflowError:
        return None
    if not math.isfinite(y):
        return None
    qy = Q(y)
    if upward and qy < x:
        y = math.nextafter(y, math.inf)
    elif not upward and qy > x:
        y = math.nextafter(y, -math.inf)
    return y


def encoded_interval(lo: Q, hi: Q, budget: Budget) -> dict:
    lo, hi = budget.scalar(lo), budget.scalar(hi)
    return {
        "exact": [str(lo), str(hi)],
        "display_outward": [outward_float(lo, False), outward_float(hi, True)],
    }


def conditional_mass(q, domain, readout, target, shift, ncut, budget):
    """Project every atom before convolution and certify the complete-law MAP."""
    group = JointGroup(readout.codomain, target.codomain)
    residue = readout.codomain.canonical(q["residue"])
    if ncut > budget.max_scalar_terms:
        raise ResourceLimit("event_terms_budget")

    def project(raw) -> Joint:
        x = domain.canonical(raw)
        return readout(x), target(x)

    budget.states(1)
    opportunities = q["opportunities"]
    names = [o["name"] for o in opportunities]
    if len(set(names)) != len(names) or set(q["counts"]) != set(names):
        raise ValueError(
            "unique opportunity names and complete matching counts are required"
        )
    base: dict[Joint, Q] = {group.zero: Q(1)}
    input_law_sizes, projected_law_sizes = [], []
    for opportunity in opportunities:
        count = q["counts"][opportunity["name"]]
        rate = budget.scalar(exact_number(opportunity["rate"]))
        if count < 0 or (count > 0 and rate == 0):
            raise ValueError("unsupported opportunity count")
        if count > budget.max_scalar_terms:
            raise ResourceLimit("visible_count_budget")
        rows = opportunity["law"]
        budget.atoms(len(rows))
        atoms, original_marks = {}, set()
        for row in rows:
            mark = domain.canonical(row["mark"])
            if mark in original_marks:
                raise ValueError("duplicate group element in opportunity law")
            original_marks.add(mark)
            add_weight(
                atoms,
                project(mark),
                budget.scalar(exact_number(row["probability"])),
                budget,
            )
        total = rational_sum(atoms.values(), budget)
        if not total:
            raise ValueError("opportunity law is zero")
        # This exact normalization matches the candidate's existing finite-law
        # semantics, and only removes a common positive scale at fixed counts.
        atoms = {x: budget.scalar(p / total) for x, p in atoms.items()}
        input_law_sizes.append(len(rows))
        projected_law_sizes.append(len(atoms))
        for _ in range(count):
            base = convolve(group, base, atoms, budget)

    levy: dict[Joint, Q] = {}
    eliminated = Q()
    original_marks = set()
    budget.atoms(len(q["levy"]))
    for row in q["levy"]:
        original = domain.canonical(row["mark"])
        if original == domain.zero or original in original_marks:
            raise ValueError("original Levy marks must be nonzero and distinct")
        original_marks.add(original)
        weight = budget.scalar(exact_number(row["intensity"]))
        image = project(original)
        if image == group.zero:
            # Invisible to BOTH target and chosen readout: integrates to one.
            eliminated = budget.scalar(eliminated + weight)
        else:
            add_weight(levy, image, weight, budget)
    lam = rational_sum(levy.values(), budget)
    tail = poisson_scaled_tail(lam, ncut, budget)
    stabilizer = translation_stabilizer(base, group, budget)

    # q_n = base * Levy^{*n}/n!, so all operations are nonnegative rational.
    # Common exp(-lam) is deliberately absent; it cancels after conditioning.
    term = dict(base)
    fiber: dict[Label, Q] = {}
    effective_cutoff = ncut if lam else 0
    for n in range(effective_cutoff + 1):
        for (r, z), mass in term.items():
            if r == residue:
                add_weight(fiber, target.codomain.add(z, shift), mass, budget)
        if n < effective_cutoff:
            term = convolve(group, term, levy, budget)
            term = {x: budget.scalar(p / (n + 1)) for x, p in term.items()}
    retained = rational_sum(fiber.values(), budget)
    evidence = {
        "scale": "exp(-projected_nonzero_levy_intensity) omitted as a common positive factor",
        "projected_intensity_exact": str(lam),
        "integrated_out_joint_zero_intensity_exact": str(eliminated),
        "cutoff": effective_cutoff,
        "retained_fiber_mass_exact": str(retained),
        "omitted_fiber_mass_upper_exact": str(tail),
        "joint_factor_stabilizer": [list(h) for h in sorted(stabilizer)],
        "input_opportunity_atom_counts": input_law_sizes,
        "projected_joint_atom_counts": projected_law_sizes,
        "finite_joint_factor_states": len(base),
    }
    if retained == 0:
        return dict(
            evidence,
            status="impossible_record"
            if tail == 0
            else "unresolved_zero_retained_evidence",
            map_candidates=None,
            candidate_set_complete=False,
            reason="exact zero evidence"
            if tail == 0
            else "positive evidence may lie entirely beyond cutoff",
        ), fiber

    best = max(fiber.values())
    candidates = sorted(
        z for z, mass in fiber.items() if budget.scalar(mass + tail) >= best
    )
    full_finite_codomain = not target.codomain.free_rank and math.prod(
        target.codomain.moduli
    ) == len(fiber)
    unseen_possible = not full_finite_codomain and tail >= best
    status, witness = "unresolved", None
    if not unseen_possible:
        if len(candidates) == 1:
            status = "certified_unique"
            witness = "strict unnormalized mass separation from every retained and unseen competitor"
        elif tail == 0:
            status = "certified_exact_tie"
            witness = "complete exact finite conditional law"
        else:
            orbit = {target.codomain.add(candidates[0], h) for h in stabilizer}
            if set(candidates) == orbit:
                status = "certified_exact_tie"
                witness = "exact readout-preserving translation symmetry of full law; all other labels excluded"
    intervals = []
    denominator = budget.scalar(retained + tail)
    for z, mass in sorted(fiber.items()):
        intervals.append(
            {
                "target": list(z),
                "retained_scaled_mass_exact": str(mass),
                "conditional_probability": encoded_interval(
                    mass / denominator, (mass + tail) / denominator, budget
                ),
            }
        )
    chosen = max(fiber, key=lambda z: (fiber[z], tuple(-i for i in z)))
    competitors = [budget.scalar(p + tail) for z, p in fiber.items() if z != chosen]
    if not full_finite_codomain:
        competitors.append(tail)
    gap = budget.scalar(best - max(competitors)) if competitors else None
    if status == "certified_unique" and gap is None:
        witness = "target codomain has exactly one label"
    return dict(
        evidence,
        status=status,
        evidence_positive=True,
        map_candidates=[list(z) for z in candidates],
        candidate_set_complete=not unseen_possible,
        unseen_target_candidate=unseen_possible,
        unseen_target_mass_upper_exact=str(tail),
        proof=witness,
        certified_separation_margin_exact=str(gap) if gap is not None else None,
        conditional_probability_intervals=intervals,
        conditional_omitted_fraction_upper=encoded_interval(
            Q(), tail / denominator, budget
        ),
        symmetry_scope="complete finite joint factor; preserves selected readout; survives every Poisson term",
        qualification="exact-arithmetic and analytic-tail certificate within the declared critical model; no empirical calibration claim",
    ), fiber
