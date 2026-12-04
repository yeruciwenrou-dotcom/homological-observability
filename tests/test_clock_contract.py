"""A calibrated record keeps its physical time across public input boundaries."""

import json
import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from homological_observability._clock_io import read_authored
from homological_observability._marked_experiment import (
    evidence_identity,
    verified_identity,
)
from homological_observability.onboarding import run_onboard
from homological_observability.posterior import infer_target_posterior
from homological_observability.record_io import load_record_request, write_record_bundle
from homological_observability.replay import replay_run


class ClockContract(unittest.TestCase):
    def test_json_clocks_keep_the_source_lexeme_only_at_declared_positions(self):
        req = read_authored(
            '{"schema_version":2,"record":{"times":[0.1,1700000000.000000001]},"candidates":[{"segments":[{"start":0.1,"rates":{"start":0.1}}]}]}'
        )
        self.assertEqual(
            list(map(Fraction, req["record"]["times"])),
            [Fraction(1, 10), Fraction("1700000000.000000001")],
        )
        segment = req["candidates"][0]["segments"][0]
        self.assertEqual(Fraction(segment["start"]), Fraction(1, 10))
        self.assertIsInstance(segment["rates"]["start"], float)
        for version in [1, 2]:
            doc = read_authored(
                '{"schema_version":' + str(version) + ',"record":{"times":[0.1]}}'
            )
            self.assertEqual(isinstance(doc["record"]["times"][0], float), version == 1)

    def test_native_float_and_authored_decimal_keep_their_own_times_on_replay(self):
        req = json.loads(
            (
                Path(__file__).parent / "fixtures/calibrated_decisions/ordinary.json"
            ).read_bytes()
        )["mechanism"]
        req.update(record={"times": [0.1, 0.2], "symbols": ["x", "x"]})
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "measurement"
            doc = infer_target_posterior(req)
            write_record_bundle(doc, archive, "posterior")
            self.assertEqual(
                json.loads((archive / "request.json").read_bytes()), doc["request"]
            )
            external = load_record_request(archive / "request.json")
            self.assertEqual(Fraction(external["record"]["times"][0]), Fraction(0.1))
            repeated = replay_run(archive, Path(tmp) / "again")
            self.assertTrue(repeated["replay"]["same_scientific_result"])
        self.assertNotEqual(
            Fraction(0.1),
            Fraction(
                read_authored('{"schema_version":2,"record":{"times":[0.1]}}')[
                    "record"
                ]["times"][0]
            ),
        )

    def test_verified_legacy_signature_cannot_follow_a_new_acquisition(self):
        request = {"acquisition": {"id": "A"}, "emissions": {"station": {"x": 1}}}
        record = {
            "times": ["0.50", "1.00"],
            "symbols": ["x", "x"],
            "counter": {"value": 1},
        }
        old = evidence_identity(request, record, legacy=True)
        canonical = verified_identity(request, record, old)
        self.assertEqual(
            canonical, evidence_identity(request, dict(record, times=["1/2", 1]))
        )
        self.assertNotEqual(canonical, old)
        for q, r in [
            (dict(request, acquisition={"id": "B"}), record),
            (dict(request, emissions={}), record),
            (request, dict(record, counter={"value": 2})),
            (request, dict(record, times=[0.5, "10001/10000"])),
        ]:
            self.assertIsNone(verified_identity(q, r, old))
            self.assertNotEqual(evidence_identity(q, r), canonical)

    def test_equal_frame_gaps_do_not_hide_a_common_offset(self):
        q = json.loads(
            (
                Path(__file__).parent / "fixtures/calibrated_decisions/ordinary.json"
            ).read_bytes()
        )
        times = ["1700000000.000000001", "1700000001.000000001"]
        for row, t in zip(q["rows"], times):
            row["t"] = t
        result = run_onboard(q)["result"]
        self.assertEqual(result["record_clock"]["absolute_coordinates"], times)
        self.assertEqual(
            list(map(Fraction, result["posterior_request"]["record"]["times"])),
            list(map(Fraction, times)),
        )
