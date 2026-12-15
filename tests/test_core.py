"""Unit tests for bounty_check.core (stdlib unittest, no dependencies)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bounty_check.core import Program, evaluate, load_programs  # noqa: E402


def good_program(**overrides):
    base = dict(
        name="Acme",
        fee=0,
        kyc=False,
        payout_method="usdc",
        reward_min=100,
        reward_max=10000,
        scope="core contracts",
        known_issues_checked=True,
        payout_evidence="12 resolved",
    )
    base.update(overrides)
    return Program(**base)


class TestEvaluate(unittest.TestCase):
    def test_good_program_scores_100(self):
        v = evaluate(good_program())
        self.assertTrue(v.eligible)
        self.assertEqual(v.score, 100)
        self.assertEqual(v.reasons, [])
        self.assertEqual(v.warnings, [])

    def test_fee_is_hard_skip(self):
        v = evaluate(good_program(fee=15))
        self.assertFalse(v.eligible)
        self.assertTrue(any("fee" in r for r in v.reasons))
        self.assertLessEqual(v.score, 20)

    def test_paypal_blocked_by_default(self):
        v = evaluate(good_program(payout_method="PayPal"))
        self.assertFalse(v.eligible)
        self.assertTrue(any("blocked" in r for r in v.reasons))

    def test_blocked_payouts_configurable(self):
        v = evaluate(good_program(payout_method="paypal"), blocked_payouts=[])
        self.assertTrue(v.eligible)
        v = evaluate(good_program(payout_method="bank"), blocked_payouts=["bank"])
        self.assertFalse(v.eligible)

    def test_reward_floor(self):
        v = evaluate(good_program(reward_max=10))
        self.assertFalse(v.eligible)
        v = evaluate(good_program(reward_max=10), min_reward=5)
        self.assertTrue(v.eligible)

    def test_kyc_filter(self):
        self.assertTrue(evaluate(good_program(kyc=True)).eligible)
        v = evaluate(good_program(kyc=True), allow_kyc=False)
        self.assertFalse(v.eligible)

    def test_unknowns_warn_and_cost_points(self):
        v = evaluate(Program(name="Mystery"))
        self.assertTrue(v.eligible)  # unknown is not a hard failure...
        self.assertLess(v.score, 50)  # ...but it scores badly
        self.assertTrue(any("known issues" in w for w in v.warnings))
        self.assertTrue(any("fee unknown" in w for w in v.warnings))

    def test_known_issues_unchecked_warns(self):
        v = evaluate(good_program(known_issues_checked=False,
                                  known_issues_url="https://example.com/ki"))
        self.assertEqual(v.score, 80)
        self.assertIn("https://example.com/ki", v.warnings[0])

    def test_score_clamped(self):
        v = evaluate(Program(name="X", fee=99, payout_method="paypal",
                             reward_max=1, kyc=True), allow_kyc=False)
        self.assertGreaterEqual(v.score, 0)
        self.assertFalse(v.eligible)
        self.assertEqual(len(v.reasons), 4)


class TestLoadPrograms(unittest.TestCase):
    def _write(self, data):
        tmp = tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8")
        tmp.write(data if isinstance(data, str) else json.dumps(data))
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink)
        return tmp.name

    def test_list_form(self):
        path = self._write([{"name": "A", "fee": 0}, {"name": "B"}])
        programs = load_programs(path)
        self.assertEqual([p.name for p in programs], ["A", "B"])
        self.assertEqual(programs[0].fee, 0)

    def test_wrapped_form_and_unknown_keys_ignored(self):
        path = self._write({"programs": [{"name": "A", "surprise": 1}]})
        self.assertEqual(load_programs(path)[0].name, "A")

    def test_missing_name_rejected(self):
        with self.assertRaises(ValueError):
            load_programs(self._write([{"fee": 0}]))

    def test_invalid_json_rejected(self):
        with self.assertRaises(ValueError):
            load_programs(self._write("{not json"))

    def test_wrong_shape_rejected(self):
        with self.assertRaises(ValueError):
            load_programs(self._write({"nope": []}))


if __name__ == "__main__":
    unittest.main()
