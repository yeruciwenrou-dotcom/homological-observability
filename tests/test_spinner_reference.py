"""Thin the reference without changing the observed rotor sectors."""

import unittest

import numpy as np

from examples.score_spinner_holdout import FPS, REFERENCE_RATES, TAU, windows


class SpinnerReferenceTests(unittest.TestCase):
    def test_two_turns_have_identical_observed_sectors(self):
        for turns in (-2, 0, 2):
            with self.subTest(turns=turns):
                angles = 0.3 + np.linspace(0, turns * TAU, FPS + 1)
                ((sectors, winding, _, max_step, labels),) = windows(angles)
                self.assertEqual(sectors, (0, 0, 0))
                self.assertLess(max_step, np.pi / 2)
                self.assertEqual(winding, turns)
                self.assertEqual(
                    dict(zip(REFERENCE_RATES, labels, strict=True)),
                    {30: turns, 15: turns, 10: turns, 2: 0},
                )
