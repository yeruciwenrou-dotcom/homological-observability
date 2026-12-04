"""Compare both declared actions using the shared exact conditional mass."""

import math
from fractions import Fraction as Q

from ._conditional_mass import encoded_interval, rational_sum


def event_certificate(model, fiber, group, index, fp, fn, invariant_coordinate, budget):
    scalar = budget.scalar
    fp, fn = scalar(fp), scalar(fn)
    a_e = rational_sum((p for z, p in fiber.items() if z[index]), budget)
    a_n = rational_sum((p for z, p in fiber.items() if not z[index]), budget)
    total = scalar(a_e + a_n)
    assert total == Q(model["retained_fiber_mass_exact"])
    tail = Q(model["omitted_fiber_mass_upper_exact"])
    denominator = scalar(total + tail)
    d0 = scalar(scalar(fp * a_n) - scalar(fn * a_e))
    diff = [scalar(d0 - scalar(fn * tail)), scalar(d0 + scalar(fp * tail))]
    probability = [scalar(a_e / denominator), scalar((a_e + tail) / denominator)]
    negative = [scalar(fn * a_e / denominator), scalar(fn * (a_e + tail) / denominator)]
    positive = [scalar(fp * a_n / denominator), scalar(fp * (a_n + tail) / denominator)]
    conditional_diff = [scalar(x / denominator) for x in diff]
    equality_proof = None
    structural_proof = None

    # A finite target's full translation group acts transitively on every
    # target label while leaving the selected readout fixed. The complete
    # finite factor certificate is valid for every Poisson term and tail.
    full_order = None if group.free_rank else math.prod(group.moduli)
    shifts = {tuple(h) for h in model["joint_factor_stabilizer"]}
    if full_order is not None and len(shifts) == full_order:
        modulus = group.moduli[index]
        exact_p = scalar(Q(modulus - 1, modulus))
        structural_proof = {
            "kind": "complete_finite_joint_factor_full_target_translation_invariance",
            "readout_preserving_translation_count": full_order,
            "event_coordinate_modulus": modulus,
        }
    elif invariant_coordinate:
        exact_p = scalar(a_e / total)
        structural_proof = {
            "kind": "poisson_increments_preserve_readout_and_event_coordinate"
        }
    if structural_proof is not None:
        exact_false = scalar(fn * exact_p)
        exact_true = scalar(fp * (1 - exact_p))
        probability = [exact_p] * 2
        negative = [exact_false] * 2
        positive = [exact_true] * 2
        conditional_diff = [scalar(exact_true - exact_false)] * 2
        structural_proof.update(
            exact_event_probability=str(exact_p), valid_for="complete conditional law"
        )
        if exact_true == exact_false:
            equality_proof = structural_proof

    if conditional_diff[0] > 0:
        status, action, feasible = "certified_unique", False, [False]
    elif conditional_diff[1] < 0:
        status, action, feasible = "certified_unique", True, [True]
    elif (tail == 0 and d0 == 0) or equality_proof is not None:
        status, action, feasible = "certified_exact_tie", None, [False, True]
        if equality_proof is None:
            equality_proof = {"kind": "complete_exact_finite_event_risks"}
    else:
        status, action, feasible = "unresolved", None, [False, True]

    def interval(values):
        return encoded_interval(values[0], values[1], budget)

    risk = [min(negative[0], positive[0]), min(negative[1], positive[1])]
    return {
        "status": status,
        "action": action,
        "feasible_actions": feasible,
        "event_retained_scaled_mass_exact": str(a_e),
        "complement_retained_scaled_mass_exact": str(a_n),
        "omitted_fiber_mass_upper_exact": str(tail),
        "unnormalized_risk_difference_true_minus_false": interval(diff),
        "conditional_risk_difference_true_minus_false": interval(conditional_diff),
        "event_probability": interval(probability),
        "risk_if_false": interval(negative),
        "risk_if_true": interval(positive),
        "optimal_risk": interval(risk),
        "structural_probability_proof": structural_proof,
        "strict_equality_proof": equality_proof,
        "tail_allocation": "one shared omitted fiber mass; event and complement tails sum to at most T",
        "display_semantics": "outward binary64 display only; exact rational endpoints authoritative",
    }
