"""A repeated read keeps the two independently retained binary event masses."""

import unittest
from decimal import Decimal, localcontext
from fractions import Fraction

from homological_observability import RecordStudy, infer_history
from homological_observability._finite_weights import Stop
from homological_observability._weight_reread import binary_event_reference


class RareEventRereadTests(unittest.TestCase):
    def test_returning_poisson_cycle_costs_and_ranges(self):
        # An independent rc13 review identified this two-state Poisson return.
        # A return selects even jump counts. Zero completed cycles means N=0.
        request = {
            "schema_version": 2,
            "source": "two-rate Poisson return",
            "time_unit": "s",
            "model": {
                "states": ["0", "1"],
                "channels": [
                    {"id": "out", "from": "0", "to": "1"},
                    {"id": "back", "from": "1", "to": "0"},
                ],
            },
            "initial": {"0": 1},
            "emissions": {"0": {"0": 1}, "1": {"1": 1}},
            "acquisition": {"id": "A"},
            "candidates": [
                {"name": n, "rates": {"out": r, "back": r}}
                for n, r in (("slow", 40), ("fast", 45))
            ],
            "target": {"name": "completed cycles", "increments": {"back": 1}},
            "record": {"times": [1], "symbols": ["0"]},
            "weights": {
                "basis": "prior",
                "source": "equal priors",
                "values": {"slow": 0.5, "fast": 0.5},
            },
            "query": {"kind": "nonzero"},
        }
        source = infer_history(request)["result"]["mixture"]["conditioned_weights"]
        delta = source["qualification"]["numerical_qualification"][
            "conditional_truncation_bound"
        ]
        with localcontext() as ctx:
            ctx.prec = 85
            zero = sum(Decimal(-v).exp() for v in (40, 45)) / sum(
                (1 + Decimal(-2 * v).exp()) / 2 for v in (40, 45)
            )
            for fp, fn in ((1, 1), (10**17, 1), (10**18, 1), (1, 1e-18), (10**19, 1)):
                with self.subTest(fp=fp, fn=fn):
                    query = {
                        "kind": "nonzero",
                        "false_positive": fp,
                        "false_negative": fn,
                    }
                    expected = Decimal(fp) * zero < Decimal(fn) * (1 - zero)
                    reread = RecordStudy.from_request(
                        dict(request, weights=source, query=query)
                    ).run()
                    self.assertEqual(reread["status"], "COMPLETE")
                    body = reread["result"]
                    mix = body["mixture"]
                    d = mix["decision"]
                    self.assertIs(d["action"], expected)
                    self.assertIs(
                        infer_history(dict(request, query=query))["result"]["mixture"][
                            "decision"
                        ]["action"],
                        expected,
                    )
                    self.assertLess(
                        abs(Decimal(d["zero_probability"]) / zero - 1), Decimal("1e-12")
                    )
                    for point, interval in (
                        (d["loss_if_positive"], d["risk_if_positive_range"]),
                        (d["loss_if_negative"], d["risk_if_negative_range"]),
                        (d["risk"], d["optimal_risk_range"]),
                        (
                            mix["risk_with_model_known"],
                            mix["risk_with_model_known_range"],
                        ),
                    ):
                        self.assertLessEqual(interval[0], point)
                        self.assertLessEqual(point, interval[1])
                    self.assertEqual(
                        Fraction(
                            body["error_ledger"]["source_weight_truncation_tv_upper"]
                        ),
                        Fraction(delta),
                    )

    def test_subnormal_and_below_display_log_conversion(self):
        # These probabilities cannot be recovered from binary64 complements.
        # Reference the stored log, without claiming certification of its producer.
        for log_p in (-744.25, -1005.0, -2305.0):
            with self.subTest(log_p=log_p), localcontext() as ctx:
                ctx.prec = 125
                true = Fraction(Decimal(log_p).exp())
                for complement in (False, True):
                    key = "zero_probability" if complement else "event_probability"
                    other = "event_probability" if complement else "zero_probability"
                    event, radius = binary_event_reference(
                        {key: float(true), other: 1.0, "log_" + key: log_p}
                    )
                    small = 1 - event if complement else event
                    self.assertGreater(small - radius, 0)
                    self.assertLessEqual(abs(true - small), radius)
                    self.assertLess(radius / small, Fraction(1, 10**35))
        self.assertEqual(
            binary_event_reference({"event_probability": 0.0, "zero_probability": 1.0}),
            (0, 0),
        )
        with self.assertRaisesRegex(Stop, "conversion_budget"):
            binary_event_reference(
                {
                    "event_probability": 0.0,
                    "log_event_probability": -6001.0,
                    "zero_probability": 1.0,
                }
            )
