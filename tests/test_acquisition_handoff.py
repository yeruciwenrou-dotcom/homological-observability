"""Published acquisition and posterior decisions survive a table import."""

import json
import math
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from homological_observability import (
    RecordStudy,
    adopt_current_weights,
    infer_target_posterior,
    load_task_schema,
)
from homological_observability._artifacts import _sha256
from homological_observability.onboarding import render_onboard, run_onboard
from homological_observability.record_io import render_record_result


class AcquisitionHandoffTests(unittest.TestCase):
    def table(self):
        path = Path(__file__).parent / "fixtures/revision/lineage.json"
        mechanism = json.loads(path.read_text())
        mechanism["acquisition"] = {"id": "A"}
        mechanism["emissions"] = {"a": {"0": 1}, "b": {"1": 1}}
        mechanism["weights"] = {
            "basis": "prior",
            "values": {"slow": 0.5, "fast": 0.5},
            "source": "calibration",
        }
        return {
            "schema_version": 1,
            "goal": "physical_count",
            "source": "test acquisition",
            "rows": [{"t": 0, "s": "0"}, {"t": 1, "s": "1"}],
            "units": {"time": "s"},
            "mapping": {"time": "t", "symbol": "s"},
            "mechanism": mechanism,
        }

    def conditioned(self):
        table = self.table()
        table["mechanism"]["weights"] = RecordStudy.from_request(
            table["mechanism"]
        ).run()["result"]["mixture"]["conditioned_weights"]
        return table

    def test_identical_records_have_distinct_named_evidence(self):
        table = self.conditioned()
        mechanism = table["mechanism"]
        mechanism = table["mechanism"] = adopt_current_weights(
            mechanism, note="Use the A point for this identity control"
        )
        previous = mechanism["weights"]
        same = run_onboard(
            dict(table, acquisition_id="A", conditioned_weights="same_record")
        )
        knowledge = same["result"]["posterior"]["result"]["mixture"][
            "conditioned_weights"
        ]
        self.assertEqual(knowledge["evidence_sha256"], previous["evidence_sha256"])
        self.assertEqual(knowledge["values"], previous["values"])
        ids = {knowledge["evidence_sha256"]}
        probs = [-math.expm1(-c["rates"]["convert"]) for c in mechanism["candidates"]]
        expected = probs[0] ** 2 / sum(x**2 for x in probs)
        for name in ("B", "C"):
            doc = run_onboard(
                dict(
                    table,
                    acquisition_id=name,
                    conditioned_weights="prior_for_new_record",
                )
            )
            self.assertEqual(doc["status"], "COMPLETE")
            req = doc["result"]["posterior_request"]
            self.assertEqual(
                req["acquisition"],
                {
                    "id": name,
                    "independent_given_model_of": "A",
                    "parent_request_sha256": _sha256(mechanism),
                },
            )
            self.assertIn(previous["evidence_sha256"], req["weights"]["source"])
            self.assertIn(f"Acquisition ID: {name}.", render_onboard(doc))
            self.assertIn(
                f"A and {name} share the calibrated model", render_onboard(doc)
            )
            updated = doc["result"]["posterior"]["result"]["mixture"][
                "conditioned_weights"
            ]
            ids.add(updated["evidence_sha256"])
            self.assertAlmostEqual(updated["values"]["slow"], expected)
            study = RecordStudy.from_request(req)
            self.assertEqual(study.request(), req)
            self.assertEqual(
                study.revise().run()["result"]["mixture"]["weights"], updated["values"]
            )
            self.assertEqual(
                study.revise().request()["acquisition"]["independent_given_model_of"],
                "A",
            )
            with self.assertRaisesRegex(ValueError, "own acquisition ID"):
                study.next_experiment(name, [])
        self.assertEqual(len(ids), 3)

    def test_ambiguous_independent_table_has_no_executable_draft(self):
        table = self.conditioned()
        for options in (
            {"conditioned_weights": "prior_for_new_record"},
            {"acquisition_id": "A", "conditioned_weights": "prior_for_new_record"},
            {"acquisition_id": "B", "conditioned_weights": "same_record"},
            {"acquisition_id": "B"},
        ):
            with self.subTest(options=options):
                result = run_onboard(dict(table, **options))
                self.assertEqual(result["status"], "INPUTS_REQUIRED")
                self.assertNotIn("posterior_request", result["result"])
                self.assertIn("acquisition", str(result["result"]["missing_inputs"]))
        # Dropping a bound ID changes the source evidence; an unnamed experiment
        # is admissible when it supplied its own prior before this record.
        table = self.table()
        del table["mechanism"]["acquisition"]
        # The unnamed prior is valid. The two unequal finite-time likelihoods
        # still need a witness before a second acquisition can use their ratio.
        limited = run_onboard(dict(table, conditioned_weights="prior_for_new_record"))
        self.assertEqual(limited["status"], "LIMIT_REACHED")
        self.assertNotIn("posterior_request", limited["result"])

    def test_independent_table_conditions_on_the_complete_revised_source(self):
        table = self.table()
        source = table["mechanism"]
        source["record"] = {"times": [0], "symbols": ["0"]}
        source["weights"] = RecordStudy.from_request(source).run()["result"]["mixture"][
            "conditioned_weights"
        ]
        # Only the original posterior is available, so the new source frame
        # must enter by its conditional likelihood, exactly once.
        del source["weights"]["prior_values"]
        revised = RecordStudy.from_request(source).revise(
            record={"times": [0, 1], "symbols": ["0", "1"]}
        )
        table.update(
            mechanism=revised.request(),
            acquisition_id="B",
            conditioned_weights="prior_for_new_record",
            observations={"likelihoods": [{"a": 1, "b": 1}] * 2},
        )
        prior_likelihood = [
            -math.expm1(-c["rates"]["convert"]) for c in source["candidates"]
        ]
        expected = sum(p * p for p in prior_likelihood) / sum(prior_likelihood)
        limited = run_onboard(table)
        self.assertEqual(limited["status"], "LIMIT_REACHED")
        self.assertNotIn("posterior_request", limited["result"])
        table["mechanism"]["weights"] = revised.run()["result"]["mixture"][
            "conditioned_weights"
        ]
        table["mechanism"] = adopt_current_weights(
            table["mechanism"], note="Use the resolved point as a new assumption"
        )
        imported = run_onboard(table)
        self.assertEqual(imported["status"], "COMPLETE")
        decision = imported["result"]["posterior"]["result"]["mixture"]["decision"]
        self.assertAlmostEqual(decision["event_probability"], expected)
        self.assertEqual(decision["action"], expected > 0.5)

        table["mechanism"]["record"]["times"][-1] = 2
        rejected = run_onboard(table)
        self.assertEqual(rejected["status"], "INPUTS_REQUIRED")
        self.assertNotIn("posterior_request", rejected["result"])

    def test_independent_table_preserves_exclusions_and_unresolved_sources(self):
        root = Path(__file__).parent / "fixtures"
        only = json.loads((root / "revision/compatible.json").read_text())
        table = dict(
            self.table(),
            mechanism=only,
            acquisition_id="B",
            conditioned_weights="prior_for_new_record",
            rows=[{"t": 0, "s": "dark"}, {"t": 1, "s": "dark"}],
        )
        doc = run_onboard(table)
        self.assertEqual(doc["status"], "COMPLETE")
        child = doc["result"]["posterior"]
        Draft202012Validator(load_task_schema("marked-posterior")).validate(child)
        next_request = child["request"]
        self.assertEqual(next_request["weights"]["values"], {"on": 1})
        self.assertEqual(
            next_request["acquisition"]["excluded_by_previous_observation"], ["off"]
        )
        self.assertEqual(RecordStudy.from_request(next_request).request(), next_request)

        only["record"]["times"] = [0]  # impossible for every source candidate
        impossible = run_onboard(table)
        self.assertEqual(impossible["status"], "INPUTS_REQUIRED")
        self.assertNotIn("posterior", impossible["result"])
        self.assertIn("source observation zero probability", render_onboard(impossible))
        self.assertEqual(
            impossible["result"]["source_evidence"]["reason"], "impossible_record"
        )

        mixture = json.loads((root / "full_law/mixture.json").read_text())
        table.update(mechanism=mixture, rows=[{"t": 0, "s": "r"}, {"t": 1, "s": "d"}])
        self.assertEqual(run_onboard(table)["status"], "LIMIT_REACHED")
        current = dict(
            mixture,
            weights=RecordStudy.from_request(mixture).run()["result"]["mixture"][
                "conditioned_weights"
            ],
        )
        table["mechanism"] = adopt_current_weights(
            current, note="Use the represented point for planning"
        )
        resolved = run_onboard(table)
        table["mechanism"] = mixture
        weights = resolved["result"]["posterior_request"]["weights"]["values"]
        self.assertEqual(
            weights,
            RecordStudy.from_request(mixture).run()["result"]["mixture"]["weights"],
        )
        mixture["limits"] = {"max_steps": 1}
        limited = run_onboard(table)
        self.assertEqual(limited["status"], "LIMIT_REACHED")
        self.assertNotIn("posterior_request", limited["result"])
        self.assertIn(
            "source analysis reached its numerical limit", render_onboard(limited)
        )
        del mixture["record"]["symbols"]
        missing = run_onboard(table)
        self.assertEqual(missing["status"], "INPUTS_REQUIRED")
        self.assertNotIn("posterior_request", missing["result"])

    def test_same_record_import_accepts_a_verified_observation_extension(self):
        from copy import deepcopy

        for likelihoods in (False, True):
            for counted in (False, True):
                table = self.table()
                mechanism = table["mechanism"]
                if likelihoods:
                    mechanism["record"] = {
                        "times": [0, 1],
                        "likelihoods": [{"a": 1, "b": 0}, {"a": 0, "b": 1}],
                    }
                if counted:
                    mechanism["record"]["exact_readout"] = {
                        "quantity": mechanism["target"],
                        "value": 1,
                    }
                knowledge = RecordStudy.from_request(mechanism).run()["result"][
                    "mixture"
                ]["conditioned_weights"]
                knowledge.pop("prior_values")
                knowledge["source_record"] = deepcopy(mechanism["record"])
                mechanism["weights"] = knowledge
                table.update(
                    conditioned_weights="same_record",
                    acquisition_id="A",
                    template_observations="reuse",
                    rows=[
                        {"t": 0, "s": "0"},
                        {"t": 0.5, "s": "0"},
                        {"t": 1, "s": "1"},
                    ],
                )
                if likelihoods:
                    table["mapping"] = {"time": "t"}
                    table["observations"] = {
                        "likelihoods": [
                            {"a": 1, "b": 0},
                            {"a": 1, "b": 0},
                            {"a": 0, "b": 1},
                        ]
                    }
                with self.subTest(likelihoods=likelihoods, counted=counted):
                    imported = run_onboard(table)
                    self.assertEqual(imported["status"], "COMPLETE")
                    self.assertNotIn("missing_inputs", imported["result"])
                    inferred = imported["result"]["posterior"]["result"]["mixture"]
                    masses = {
                        c["name"]: math.exp(-c["rates"]["convert"] / 2)
                        - math.exp(-c["rates"]["convert"])
                        for c in mechanism["candidates"]
                    }
                    for name, mass in masses.items():
                        self.assertAlmostEqual(
                            inferred["weights"][name], mass / sum(masses.values())
                        )
                    self.assertEqual(inferred["decision"]["event_probability"], 1)
                    without_copy = deepcopy(table)
                    del without_copy["mechanism"]["weights"]["source_record"]
                    resumed = run_onboard(without_copy)
                    self.assertEqual(resumed["status"], "COMPLETE")
                    self.assertEqual(
                        resumed["result"]["posterior"]["result"]["mixture"], inferred
                    )
                    self.assertEqual(
                        resumed["result"]["posterior_request"]["weights"][
                            "source_record"
                        ],
                        mechanism["record"],
                    )
                    without_copy["mechanism"]["weights"]["source_record"] = {
                        "times": [0, 1],
                        "symbols": ["0", "0"],
                    }
                    self.assertEqual(
                        run_onboard(without_copy)["status"], "INPUTS_REQUIRED"
                    )
                    for change in ("time", "signature", "calibration", "count"):
                        if change == "count" and not counted:
                            continue
                        changed = deepcopy(table)
                        if change == "time":
                            changed["rows"][0]["t"] = 0.25
                        elif change == "signature":
                            changed["mechanism"]["weights"]["evidence_sha256"] = (
                                "f" * 64
                            )
                        elif change == "calibration":
                            changed["mechanism"]["candidates"][0]["rates"][
                                "convert"
                            ] = 1
                        else:
                            changed.setdefault("observations", {})["exact_readout"] = {
                                "quantity": mechanism["target"],
                                "value": 0,
                            }
                        with self.subTest(change=change):
                            rejected = run_onboard(changed)
                            self.assertEqual(rejected["status"], "INPUTS_REQUIRED")
                            self.assertNotIn("posterior", rejected["result"])
                            del changed["mechanism"]["weights"]["source_record"]
                            rejected = run_onboard(changed)
                            self.assertEqual(rejected["status"], "INPUTS_REQUIRED")
                            self.assertNotIn("posterior", rejected["result"])

    def test_unique_source_knowledge_does_not_require_a_resolved_old_action(self):
        from copy import deepcopy

        root = Path(__file__).parent / "fixtures"
        source = json.loads((root / "full_law/mixture.json").read_text())
        source.pop("weights")
        source["candidates"] = [
            {"name": "on", "rates": {"A": 1, "B": 1}},
            {"name": "off", "rates": {"A": 0, "B": 0}},
        ]
        table = dict(
            self.table(),
            mechanism=source,
            acquisition_id="B",
            conditioned_weights="prior_for_new_record",
            rows=[{"t": 1}],
            mapping={"time": "t"},
            observations={"likelihoods": [{"ready": 1, "done": 1}]},
        )
        expected = -math.expm1(-2) / 2
        for weighted in (False, True):
            for reverse in (False, True):
                q = deepcopy(source)
                if weighted:
                    q["weights"] = dict(
                        basis="prior",
                        source="calibration",
                        values={"on": 0.3, "off": 0.7},
                    )
                if reverse:
                    q["candidates"].reverse()
                with self.subTest(weighted=weighted, reverse=reverse):
                    old = RecordStudy.from_request(q).run()
                    self.assertEqual(old["status"], "LIMIT_REACHED")
                    self.assertTrue(
                        old["result"]["decision_scope"]["evidence_complete"]
                    )
                    imported = run_onboard(dict(table, mechanism=q))
                    self.assertEqual(imported["status"], "COMPLETE")
                    posterior = imported["result"]["posterior"]["result"]["mixture"]
                    self.assertEqual(posterior["weights"].get("on"), 1)
                    self.assertAlmostEqual(
                        posterior["decision"]["event_probability"], expected
                    )
                    self.assertFalse(posterior["decision"]["action"])
                    designed = RecordStudy.from_request(q).next_experiment(
                        "B", [{"name": "endpoint", "times": [1]}]
                    )
                    self.assertEqual(designed["status"], "COMPLETE")
                    self.assertAlmostEqual(
                        designed["result"]["protocols"][0]["mixture_risk"], expected
                    )

        zero_prior = deepcopy(source)
        zero_prior["weights"] = dict(
            basis="prior", source="calibration", values={"on": 0, "off": 1}
        )
        self.assertEqual(
            run_onboard(dict(table, mechanism=zero_prior))["status"], "INPUTS_REQUIRED"
        )
        for variant in ("two_compatible", "numerical_limit"):
            q = deepcopy(source)
            if variant == "two_compatible":
                q["candidates"][1]["rates"] = {"A": 2, "B": 2}
                q["weights"] = dict(
                    basis="prior",
                    source="calibration",
                    values={"on": 0.5, "off": 0.5},
                )
            else:
                q["limits"] = {"max_steps": 1}
            with self.subTest(variant=variant):
                limited = run_onboard(dict(table, mechanism=q))
                self.assertEqual(limited["status"], "LIMIT_REACHED")
                self.assertNotIn("posterior_request", limited["result"])
                with self.assertRaisesRegex(ValueError, "resolve the current evidence"):
                    RecordStudy.from_request(q).next_experiment(
                        "B", [{"name": "endpoint", "times": [1]}]
                    )

    def test_verified_legacy_request_derives_a_reusable_binding(self):
        from copy import deepcopy

        from homological_observability._clock_io import read_authored, request_json
        from homological_observability._marked_experiment import evidence_identity

        source = self.table()["mechanism"]
        source["record"]["times"] = [0.1, 0.9]
        for likelihoods in (False, True):
            with self.subTest(likelihoods=likelihoods):
                q = deepcopy(source)
                if likelihoods:
                    q["record"].pop("symbols")
                    q["record"]["likelihoods"] = [{"a": 1, "b": 0}, {"a": 0, "b": 1}]
                weights = RecordStudy.from_request(q).run()["result"]["mixture"][
                    "conditioned_weights"
                ]
                weights.pop("prior_values")
                weights.pop(
                    "qualification"
                )  # construct the actual pre-rc12 wire format
                old = evidence_identity(q, q["record"], legacy=True)
                weights["evidence_sha256"] = old
                q["weights"] = weights
                old_request_sha = _sha256(q)
                migrated = infer_target_posterior(q)
                new = migrated["request"]
                note = migrated["result"]["evidence_migration"]
                self.assertEqual(note["original_request_sha256"], old_request_sha)
                self.assertEqual(_sha256(q), old_request_sha)
                self.assertEqual(
                    new["weights"]["evidence_sha256"], note["canonical_sha256"]
                )
                self.assertEqual(note["canonical_request_sha256"], _sha256(new))
                self.assertNotEqual(note["original_request_sha256"], _sha256(new))
                for _ in range(2):
                    reopened = infer_target_posterior(read_authored(request_json(new)))
                    self.assertEqual(reopened["status"], "COMPLETE")
                    self.assertEqual(
                        reopened["result"]["mixture"], migrated["result"]["mixture"]
                    )
                    new = reopened["request"]

    def test_optional_fit_preserves_calibrated_decision(self):
        table = self.table()
        table["mapping"]["position"] = "x"
        table["units"]["position"] = "nm"
        table["rows"] = [
            {"t": 0, "s": "0", "x": 0},
            {"t": 0.5, "s": "0", "x": None},
            {"t": 1, "s": "1", "x": 8},
        ]
        control = run_onboard(table)
        doc = run_onboard(dict(table, fit={}))
        self.assertEqual(control["status"], "COMPLETE")
        self.assertIn(
            "Overall status: INPUTS_REQUIRED. Physical count results follow.",
            render_onboard(doc),
        )
        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
        self.assertEqual(doc["result"]["posterior"], control["result"]["posterior"])
        self.assertEqual(
            doc["result"]["posterior"]["result"]["mixture"]["decision"][
                "event_probability"
            ],
            1,
        )
        self.assertEqual(doc["result"]["measured_displacement"]["value"], 8)
        self.assertEqual(
            doc["result"]["missing_inputs"],
            ["complete position samples for the requested plateau fit"],
        )
        del table["mechanism"]["emissions"]
        incomplete = run_onboard(dict(table, fit={}))
        self.assertNotIn("posterior", incomplete["result"])
        self.assertIn(
            "instrument emission probabilities", incomplete["result"]["missing_inputs"]
        )

    def test_optional_fit_frame_limits_preserve_completed_components(self):
        table = self.table()
        table["mapping"]["position"] = "x"
        table["units"]["position"] = "nm"
        rows = [
            {"t": 0, "s": "0", "x": 0},
            {"t": 0.5, "s": "0", "x": 0},
            {"t": 1, "s": "1", "x": 8},
        ]
        schema = load_task_schema("onboard")
        for data, fit, status, reason in (
            ([rows[0], rows[-1]], {}, "INPUTS_REQUIRED", "insufficient_frames"),
            (rows, {"max_frames": 2}, "LIMIT_REACHED", "max_frames_exceeded"),
        ):
            with self.subTest(reason=reason):
                table["rows"] = data
                control = run_onboard(table)
                doc = run_onboard(dict(table, fit=fit))
                Draft202012Validator(schema).validate(doc)
                self.assertEqual(doc["status"], status)
                self.assertEqual(doc["result"]["plateau_fit_status"]["reason"], reason)
                self.assertNotIn("plateau_fit", doc["result"])
                self.assertEqual(
                    doc["result"]["posterior"], control["result"]["posterior"]
                )
                self.assertEqual(doc["result"]["measured_displacement"]["value"], 8)
                self.assertIn(
                    f"Overall status: {status}. Physical count results follow.",
                    render_onboard(doc),
                )
        completed = run_onboard(dict(table, fit={}))
        self.assertEqual(completed["status"], "COMPLETE")
        self.assertIn("plateau_fit", completed["result"])
        self.assertNotIn("plateau_fit_status", completed["result"])
        table["rows"] = [rows[0], rows[-1]]
        for invalid in (
            {"max_frames": 0},
            {"median_width": 2},
            {"penalty_factor": 0},
            {"min_step": -1},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                run_onboard(dict(table, fit=invalid))

    def test_coarse_grid_distinguishes_integer_decision_and_distribution(self):
        req = {
            "schema_version": 3,
            "time_unit": "s",
            "source": "Poisson reference",
            "initial": "uniform",
            "target": "clicks",
            "model": {"endpoint_potential": [0], "channels": [[0, 0, 0.5, 1]]},
            "record": {"state_masks": [[1]], "times": [1]},
            "numerics": {
                "mode": "enclosure",
                "grid_size": 3,
                "tolerance": 1e-4,
                "confidence": 0.5,
            },
        }
        coarse = infer_target_posterior(req)
        r = coarse["result"]
        self.assertEqual(coarse["status"], "UNRESOLVED")
        self.assertTrue(r["unique_map_certified"] and r["confidence_threshold_met"])
        self.assertGreater(r["map_probability_lower"], 0.5)
        report = render_record_result(coarse)
        self.assertIn("Certified most probable integer: 0", report)
        self.assertIn("probability of residue 0 modulo 3", report)
        self.assertNotIn("integer_unresolved_on_fourier_grid", report)
        req["numerics"]["grid_size"] = 15
        fine = infer_target_posterior(req)
        self.assertEqual(fine["status"], "COMPLETE")
        self.assertLess(
            abs(fine["result"]["map_probability"] - math.exp(-0.5)),
            fine["result"]["total_variation_upper"],
        )
        self.assertNotIn("probability of residue", render_record_result(fine))
        req["numerics"]["grid_size"] = 3
        req["model"]["channels"][0][2] = 4
        unresolved = infer_target_posterior(req)
        self.assertFalse(unresolved["result"].get("unique_map_certified"))
        self.assertIn("distinguish integer counts", render_record_result(unresolved))
