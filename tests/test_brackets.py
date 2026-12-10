"""Check explorer inputs against canonical predictions and complete match paths.

Run: python -m unittest discover -s tests -v
"""
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit

from src.brackets import ROUNDS, actual_bracket, simulate_bracket

OUTPUTS = Path(__file__).resolve().parents[1] / "outputs"


class BracketChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual = pd.read_csv(OUTPUTS / "actual_bracket_matches.csv")
        cls.strength = pd.read_csv(OUTPUTS / "bracket_strengths.csv")

    def check_paths(self, bracket):
        previous = None
        for r, count in zip(ROUNDS, [64,32,16,8,4,2,1]):
            matches = bracket[r]
            self.assertEqual(len(matches), count)
            people = [m[k] for m in matches for k in ("a_id","b_id")]
            self.assertEqual(len(set(people)), 2*count)
            if previous is not None:
                self.assertEqual(set(people), previous)
            previous = {m["winner_id"] for m in matches}
            for m in matches:
                self.assertIn(m["winner_id"], [m["a_id"], m["b_id"]])

    def test_all_actual_paths_and_recorded_winners(self):
        self.assertEqual(self.actual.groupby(["tour","tournament_id"]).ngroups, 54)
        for _, event in self.actual.groupby(["tour","tournament_id"]):
            bracket = actual_bracket(event)
            self.check_paths(bracket)
            self.assertEqual(bracket["F"][0]["winner_id"], int(event.loc[event["round"].eq("F"),"winner_id"].iloc[0]))

    def test_strengths_reproduce_saved_match_predictions(self):
        predictions = pd.read_csv(OUTPUTS / "match_predictions.csv")
        predictions = predictions[predictions.model.isin(self.strength.model.unique())]
        keys = ["tour","tournament_id","model"]
        for side in ("a", "b"):
            lookup = self.strength[keys+["player_id","log_strength"]].rename(
                columns={"player_id":f"player_{side}_id", "log_strength":f"strength_{side}"})
            predictions = predictions.merge(lookup, on=keys+[f"player_{side}_id"], validate="many_to_one")
        self.assertEqual(len(predictions), 13330)
        np.testing.assert_allclose(expit(predictions.strength_a-predictions.strength_b),
                                   predictions.player_a_win_probability, atol=2e-14, rtol=0)

    def test_sampled_formats_and_reproducibility(self):
        for _, event in self.strength.groupby(["tour","tournament_id","model"]):
            for fmt in ("32","16","none"):
                self.check_paths(simulate_bracket(event, fmt, 9))
        event = self.strength.iloc[:128]
        self.assertEqual(simulate_bracket(event,"32",1), simulate_bracket(event,"32",1))
        self.assertNotEqual(simulate_bracket(event,"32",1), simulate_bracket(event,"32",2))

    def test_missing_actual_match_is_rejected(self):
        event = self.actual[self.actual.tournament_id.eq(self.actual.iloc[0].tournament_id) & self.actual.tour.eq("atp")]
        with self.assertRaises(ValueError):
            actual_bracket(event.iloc[1:])


if __name__ == "__main__":
    unittest.main()
