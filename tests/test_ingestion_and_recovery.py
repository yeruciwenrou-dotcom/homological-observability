import tempfile
import unittest
from pathlib import Path

import numpy as np

from homological_observability import onboard_data, replay_run, run_critical_request
from homological_observability.cli import main
from homological_observability.critical_recovery import critical_example
from homological_observability.onboarding import (
    minflux_request,
    onboard_file,
    run_onboard,
)


class ObservedDataTests(unittest.TestCase):
    def test_minflux_goals_and_replay(self):
        req = minflux_request()
        res = run_onboard(req)["result"]
        self.assertEqual(res["rows"], 331)
        self.assertAlmostEqual(res["measured_displacement"]["value"], 76.10456247535)
        fit = res["plateau_fit"]
        self.assertAlmostEqual(fit["net_fitted_displacement"], 94.50103001934)
        self.assertEqual((fit["positive_changes"], fit["negative_changes"]), (9, 1))
        d = run_onboard(dict(req, goal="physical_count"))
        self.assertEqual(d["status"], "INPUTS_REQUIRED")
        self.assertIn("directed physical event channels", d["result"]["missing_inputs"])
        with tempfile.TemporaryDirectory() as t:
            source = Path(t) / "original"
            out = Path(t) / "recalculated"
            main(["onboard", "--example", "minflux", "--output-dir", str(source)])
            original = {p.name: p.read_bytes() for p in source.iterdir()}
            again = replay_run(source, out)
            self.assertTrue(again["replay"]["same_scientific_result"])
            self.assertEqual(
                original, {p.name: p.read_bytes() for p in source.iterdir()}
            )
            with self.assertRaises(ValueError):
                replay_run(source, source / "child")
            (source / "result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "checksums"):
                replay_run(source, Path(t) / "third")

    def test_sampling_interval_and_missing_chemical_model(self):
        req = {
            "schema_version": 1,
            "source": "measured transition probabilities",
            "model_input": {
                "kind": "transition_matrix",
                "states": ["0", "1"],
                "time_unit": "ms",
                "sampling_interval": 8,
                "matrix": [[0.7, 0.3], [0.2, 0.8]],
            },
        }
        d = run_onboard(req)
        self.assertEqual(d["status"], "INPUTS_REQUIRED")
        self.assertEqual(d["result"]["sampling_interval"], 8)
        del req["model_input"]["sampling_interval"]
        with self.assertRaises((TypeError, ValueError)):
            run_onboard(req)

    def test_columns_arrays_and_csv(self):
        settings = {
            "mapping": {"time": "t", "position": "z"},
            "units": {"time": "s", "position": "nm"},
            "source": "test",
            "goal": "displacement",
        }
        self.assertEqual(
            onboard_data({"t": np.arange(2), "z": [10, 13]}, **settings)["result"][
                "measured_displacement"
            ]["value"],
            3,
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "record.csv"
            p.write_text("z,t\n10,0\n13,1\n")
            r = onboard_file(p, dict(settings, schema_version=1))
            self.assertEqual(r["result"]["measured_displacement"]["value"], 3)
            path = Path(tmp) / "record.npy"
            np.save(path, [[0, 10], [1, 13]])
            r = onboard_file(
                path,
                dict(settings, schema_version=1, mapping={"time": 0, "position": 1}),
            )
            self.assertEqual(r["result"]["measured_displacement"]["value"], 3)


class CriticalRecoveryTests(unittest.TestCase):
    def test_z4_condition_and_loss_before_average(self):
        req = critical_example("two-opportunities")
        r = run_critical_request(req)
        self.assertEqual(
            r["result"]["schemes"]["parity"]["map_success_retained_submeasure"], 0.75
        )
        req.update(
            operation="condition", readout="parity", residue=[0], target_shift=[1]
        )
        r = run_critical_request(req)["result"]
        self.assertEqual(r["map_success"], 0.5)
        self.assertEqual(r["map_actions"], [[1], [3]])
        req["event"] = {
            "nonzero_coordinate": 0,
            "false_negative": 3,
            "false_positive": 1,
        }
        self.assertEqual(
            run_critical_request(req)["result"]["bounded_decision"]["risk"], 0
        )
        req["target_shift"] = [0]
        self.assertEqual(
            run_critical_request(req)["result"]["bounded_decision"]["risk"], 0.5
        )
        del req["target_shift"]
        self.assertEqual(run_critical_request(req)["status"], "INPUTS_REQUIRED")
        req["counts"] = {}
        self.assertEqual(run_critical_request(req)["status"], "INPUTS_REQUIRED")

    def test_invalid_torsion_map_and_limits(self):
        req = critical_example("two-opportunities")
        req["target"]["codomain"] = {"free_rank": 1, "finite_moduli": []}
        with self.assertRaisesRegex(ValueError, "torsion relation"):
            run_critical_request(req)
        req = critical_example("winding-parity")
        req["limits"] = {"max_environments": 2}
        self.assertEqual(run_critical_request(req)["status"], "LIMIT_REACHED")

    def test_tiny_omitted_mass_can_hide_the_winning_label(self):
        req = critical_example("two-opportunities")
        group = {"free_rank": 0, "finite_moduli": [2]}
        req.update(
            group=group,
            opportunities=[],
            counts={},
            levy=[{"mark": [1], "intensity": 16}],
            target={"codomain": group, "matrix": [[1]]},
            readouts={
                "none": {
                    "codomain": {"free_rank": 0, "finite_moduli": []},
                    "matrix": [],
                }
            },
            operation="condition",
            readout="none",
            residue=[],
            limits={"event_cutoff": 53},
        )
        result = run_critical_request(req)["result"]
        self.assertLess(result["conditional_tv_analytic_bound"], 1e-12)
        self.assertFalse(result["map_gap_exceeds_truncation_error"])

    def test_35_state_group_fixture_against_closed_laws(self):
        req = critical_example("winding-parity")
        r = run_critical_request(req)["result"]
        for name, value in (
            ("none", 0.545592580315902318),
            ("p", 0.976610080400033504),
            ("b", 0.558659583047125387),
        ):
            a, b = r["schemes"][name]["map_success_analytic_range"]
            self.assertLessEqual(a - 1e-13, value)
            self.assertLessEqual(value, b + 1e-13)
