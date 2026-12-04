"""Finite exact weight definitions and certified binary64 projection.

The representation records normalized rational-exponential masses. Source
likelihoods are checked separately by the acquisition that produced them.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from fractions import Fraction as F
from typing import Mapping

SCHEMA = "ho.exact-weight-definition.v1"
MIN_FLOAT = math.ulp(0.0)


class RepresentationError(ValueError):
    pass


class PrecisionLimit(RuntimeError):
    pass


def rational(value) -> F:
    """An int, Fraction, or explicit rational string; never guess a float ratio."""
    if isinstance(value, bool) or not isinstance(value, (str, int, F)):
        raise RepresentationError("use an integer or explicit rational string")
    try:
        return F(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise RepresentationError("invalid rational") from exc


def binary64(value) -> F:
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise RepresentationError("legacy values must be finite binary64 numbers")
    value = float(value)
    if not math.isfinite(value):
        raise RepresentationError("legacy values must be finite binary64 numbers")
    return F.from_float(value)


def _canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _dyadic_down(x: F, bits: int) -> F:
    return F((x.numerator << bits) // x.denominator, 1 << bits)


def _dyadic_up(x: F, bits: int) -> F:
    n = x.numerator << bits
    return F(-((-n) // x.denominator), 1 << bits)


def exp_negative_interval(x: F, *, bits: int = 160, max_terms: int = 2000):
    """Enclose exp(x), x <= 0, by rational Taylor + outward rounded squaring.

    For a=-x, choose k with y=a/2**k <= 1/2. With S_N=sum(y**n/n!),
    the positive tail is <= t_(N+1)/(1-y/(N+2)). Reciprocal gives exp(-y),
    followed by k monotone squarings. Each dyadic rounding is outward.
    """
    x = F(x)
    if x > 0:
        raise RepresentationError("exp interval expects a nonpositive exponent")
    if bits < 16 or bits > 8192 or max_terms < 1:
        raise RepresentationError("invalid finite enclosure budget")
    if not x:
        return F(1), F(1)
    a = -x
    k = max(0, a.numerator.bit_length() - a.denominator.bit_length() + 2)
    while a / (1 << k) > F(1, 2):
        k += 1
    if k > 4096:
        # For a >= 2**4094, exp(-a) < 2**(-bits), since exp(1)>2.
        if a >= bits:
            return F(0), F(1, 1 << bits)
        raise PrecisionLimit("exponent range budget exhausted")
    y = a / (1 << k)
    work_bits = bits + k + 16
    target = F(1, 1 << work_bits)
    term = F(1)
    partial = F(1)
    for n in range(max_terms):
        next_term = term * y / (n + 1)
        remainder = next_term / (1 - y / (n + 2))
        lo = 1 / (partial + remainder)
        hi = 1 / partial
        if hi - lo <= target:
            lo, hi = _dyadic_down(lo, work_bits), _dyadic_up(hi, work_bits)
            for _ in range(k):
                lo = _dyadic_down(lo * lo, work_bits)
                hi = _dyadic_up(hi * hi, work_bits)
            return lo, hi
        partial += next_term
        term = next_term
    raise PrecisionLimit("Taylor term budget exhausted")


@dataclass(frozen=True)
class Distribution:
    # Terms specify q_i = c_i exp(ell_i) / sum_j c_j exp(ell_j).
    # c_i == 0 is the only way this representation declares a strict zero.
    terms: tuple[tuple[str, F, F], ...]
    origin_json: str

    @property
    def names(self):
        return tuple(n for n, _, _ in self.terms)

    @property
    def origin(self):
        return json.loads(self.origin_json)

    @classmethod
    def _make(cls, terms, origin):
        terms = tuple(sorted((str(n), F(c), F(e)) for n, c, e in terms))
        if not terms or len({n for n, _, _ in terms}) != len(terms):
            raise RepresentationError("candidate names must be distinct and nonempty")
        if any(not n or c < 0 for n, c, _ in terms) or not any(c for _, c, _ in terms):
            raise RepresentationError(
                "nonnegative masses and at least one positive mass required"
            )
        # Canonical relative scale, equal-log cancellation and strict zero form.
        positive = [(c, e) for _, c, e in terms if c]
        shift = max(e for c, e in positive)
        scale = max(c for c, e in positive)
        terms = tuple(
            (n, c / scale if c else F(0), e - shift if c else F(0)) for n, c, e in terms
        )
        return cls(terms, _canonical(origin))

    @classmethod
    def from_rationals(cls, masses: Mapping[str, object]):
        if not isinstance(masses, dict):
            raise RepresentationError("named rational masses required")
        parsed = {n: rational(v) for n, v in masses.items()}
        return cls._make(
            [(n, c, F(0)) for n, c in parsed.items()],
            {
                "operation": "declare_rational_relative_masses",
                "masses": {n: str(c) for n, c in parsed.items()},
            },
        )

    @classmethod
    def from_legacy(
        cls, values: dict, logs: dict | None = None, *, interpretation: str
    ):
        """Explicit, versioned semantic bridge; not an automatic old-archive edit.

        The existing product's validator must still run on a production request.
        This small gate mirrors its numeric-admissibility purpose only. No
        tolerance used here is a proof of equality of exact distributions.
        """
        expected = (
            "binary64-normalized-log-v1"
            if logs is not None
            else "binary64-relative-values-v1"
        )
        if interpretation != expected:
            raise RepresentationError("an explicit matching interpretation is required")
        if not isinstance(values, dict) or not values:
            raise RepresentationError("named legacy values required")
        fv = {n: float(binary64(v)) for n, v in values.items()}
        if any(v < 0 for v in fv.values()) or abs(math.fsum(fv.values()) - 1) > 1e-12:
            raise RepresentationError("legacy values must be a normalized distribution")
        if logs is None:
            terms = [(n, F.from_float(v), F(0)) for n, v in fv.items()]
        else:
            if not isinstance(logs, dict) or set(logs) != set(values):
                raise RepresentationError("logs must cover all candidates")
            le = {n: (None if logs[n] is None else binary64(logs[n])) for n in values}
            if any((fv[n] == 0) != (le[n] is None) for n in values):
                raise RepresentationError(
                    "strict zero needs null log; finite log needs positive declared value"
                )
            finite = [float(v) for v in le.values() if v is not None]
            if not finite:
                raise RepresentationError("at least one finite log required")
            m = max(finite)
            lse = m + math.log(math.fsum(math.exp(v - m) for v in finite))
            if abs(lse) > 1e-12:
                raise RepresentationError("legacy logs must be numerically normalized")
            for n, v in le.items():
                if v is not None and not math.isclose(
                    math.exp(float(v)), fv[n], rel_tol=1e-11, abs_tol=0
                ):
                    raise RepresentationError(
                        "legacy logs must numerically match values"
                    )
            terms = [
                (n, F(0) if e is None else F(1), F(0) if e is None else e)
                for n, e in le.items()
            ]
        return cls._make(
            terms,
            {
                "operation": "interpret_legacy_input",
                "interpretation": interpretation,
                "values": fv,
                "log_values": logs,
                "gate": "numeric-admissibility-only; source evidence verified separately",
            },
        )

    def condition(self, factors: dict):
        """Multiply by an externally justified exact likelihood factor.

        Passing factors does not itself prove a source model or its Bayes law.
        The caller must preserve/revalidate the actual finite source witness.
        """
        if not isinstance(factors, dict) or set(factors) != set(self.names):
            raise RepresentationError("factors must cover the same named candidates")
        f = {n: rational(v) for n, v in factors.items()}
        if any(v < 0 for v in f.values()):
            raise RepresentationError("likelihood factors must be nonnegative")
        return self._make(
            [(n, c * f[n], e) for n, c, e in self.terms],
            {
                "operation": "condition_on_exact_relative_likelihood",
                "parent": self.to_document(),
                "factors": {n: str(v) for n, v in f.items()},
            },
        )

    def definition(self):
        return {
            "schema": SCHEMA,
            "meaning": "q_i=c_i*exp(ell_i)/sum_j(c_j*exp(ell_j))",
            "terms": [
                {"name": n, "coefficient": str(c), "log_exponent": str(e)}
                for n, c, e in self.terms
            ],
        }

    @property
    def definition_hash(self):
        return digest(self.definition())

    def to_document(self):
        body = {"definition": self.definition(), "origin": self.origin}
        return {
            **body,
            "definition_sha256": self.definition_hash,
            "document_sha256": digest(body),
        }

    @classmethod
    def from_document(cls, document: dict, *, expected_definition_hash=None):
        if not isinstance(document, dict) or set(document) != {
            "definition",
            "origin",
            "definition_sha256",
            "document_sha256",
        }:
            raise RepresentationError("invalid representation envelope")
        definition = document["definition"]
        if not isinstance(definition, dict) or definition.get("schema") != SCHEMA:
            raise RepresentationError("unsupported representation version")
        if digest(definition) != document["definition_sha256"]:
            raise RepresentationError("definition hash mismatch")
        if (
            expected_definition_hash is not None
            and expected_definition_hash != document["definition_sha256"]
        ):
            raise RepresentationError("bound definition changed")
        if (
            digest({"definition": definition, "origin": document["origin"]})
            != document["document_sha256"]
        ):
            raise RepresentationError("document hash mismatch")
        origin = document["origin"]
        op = origin.get("operation")
        if op == "declare_rational_relative_masses":
            recreated = cls.from_rationals(origin["masses"])
        elif op == "interpret_legacy_input":
            recreated = cls.from_legacy(
                origin["values"],
                origin["log_values"],
                interpretation=origin["interpretation"],
            )
        elif op == "condition_on_exact_relative_likelihood":
            recreated = cls.from_document(origin["parent"]).condition(origin["factors"])
        else:
            raise RepresentationError("unrecognized representation operation")
        if recreated.to_document() != document:
            raise RepresentationError(
                "origin does not reconstruct the stored definition"
            )
        return recreated

    def exact_rational(self):
        positive = [(c, e) for _, c, e in self.terms if c]
        if len({e for c, e in positive}) != 1:
            return None
        total = sum(c for c, e in positive)
        return {n: c / total for n, c, e in self.terms}

    def enclose(self, *, bits=160, max_terms=2000):
        exact = self.exact_rational()
        if exact is not None:
            return {n: (v, v) for n, v in exact.items()}
        bounds = {}
        for n, c, e in self.terms:
            lo, hi = (
                exp_negative_interval(e, bits=bits, max_terms=max_terms)
                if c
                else (F(0), F(0))
            )
            bounds[n] = (c * lo, c * hi)
        sum_lo = sum(v[0] for v in bounds.values())
        sum_hi = sum(v[1] for v in bounds.values())
        if not sum_lo:
            raise PrecisionLimit("normalizer has no proved positive lower bound")
        return {
            n: (lo / (lo + sum_hi - hi), hi / (hi + sum_lo - lo))
            if hi
            else (F(0), F(0))
            for n, (lo, hi) in bounds.items()
        }

    def project_binary64(self, *, bits=160, max_terms=2000):
        """The certificate concerns normalized exact binary64 relative values.

        Additional backend log/exp/linear algebra rounding is NOT enclosed.
        Positive values below binary64 range project to its minimum positive
        number, and that displacement is charged to the exact TV bound.
        """
        bounds = self.enclose(bits=bits, max_terms=max_terms)
        exact = self.exact_rational()
        if exact is not None:
            values = {
                n: max(MIN_FLOAT, float(v)) if v else 0.0 for n, v in exact.items()
            }
        else:
            approx_logs = {}
            for n, c, e in self.terms:
                if c:
                    approx_logs[n] = (
                        math.log(c.numerator) - math.log(c.denominator) + float(e)
                    )
            m = max(approx_logs.values())
            masses = {
                n: (max(MIN_FLOAT, math.exp(approx_logs[n] - m)) if c else 0.0)
                for n, c, _ in self.terms
            }
            total = math.fsum(masses.values())
            values = {
                n: (max(MIN_FLOAT, v / total) if v else 0.0) for n, v in masses.items()
            }
        total = sum(F.from_float(v) for v in values.values())
        represented = {n: F.from_float(v) / total for n, v in values.items()}
        delta = min(
            F(1),
            sum(
                max(abs(represented[n] - lo), abs(represented[n] - hi))
                for n, (lo, hi) in bounds.items()
            )
            / 2,
        )
        return {
            "values": values,
            "represented_relative_distribution": {
                n: str(v) for n, v in represented.items()
            },
            "weight_tv_conversion_bound": str(delta),
            "definition_sha256": self.definition_hash,
            "positive_support": [n for n, c, _ in self.terms if c],
            "strict_zeros": [n for n, c, _ in self.terms if not c],
            "floating_point": "downstream-unenclosed",
            "conversion_claim": "exact definition to normalized exact binary64 relative values only",
            "enclosure_bits": bits,
        }

    def event_interval(self, conditional_intervals: dict, *, bits=160):
        if set(conditional_intervals) != set(self.names):
            raise RepresentationError("conditional intervals must cover candidates")
        q = self.enclose(bits=bits)
        lower = F(0)
        upper = F(0)
        for n, raw in conditional_intervals.items():
            lo, hi = map(rational, raw)
            if not 0 <= lo <= hi <= 1:
                raise RepresentationError("invalid conditional probability bounds")
            lower += q[n][0] * lo
            upper += q[n][1] * hi
        return max(F(0), lower), min(F(1), upper)


def binary_action_interval(probability_interval, *, false_positive=1, false_negative=1):
    lo, hi = map(rational, probability_interval)
    fp, fn = rational(false_positive), rational(false_negative)
    if not 0 <= lo <= hi <= 1 or fp <= 0 or fn <= 0:
        raise RepresentationError("invalid decision interval or costs")
    threshold = fp / (fp + fn)
    if lo > threshold:
        status, action = "RESOLVED", True
    elif hi < threshold:
        status, action = "RESOLVED", False
    elif lo == hi == threshold:
        # Preserve the product's deterministic False tie-break. Both actions
        # attain the same risk; an exact tie is not a precision failure.
        status, action = "EXACT_TIE", False
    else:
        status, action = "UNRESOLVED_INTERVAL", None
    return {
        "status": status,
        "action": action,
        "both_actions_optimal": status == "EXACT_TIE",
        "threshold": str(threshold),
        "probability_interval": [str(lo), str(hi)],
        "risk_false_interval": [str(fn * lo), str(fn * hi)],
        "risk_true_interval": [str(fp * (1 - hi)), str(fp * (1 - lo))],
    }
