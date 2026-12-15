"""CLI tests for bounty-check."""

import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bounty_check.cli import main  # noqa: E402

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "programs.json"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCli(unittest.TestCase):
    def test_example_file_table(self):
        code, out, _ = run([str(EXAMPLES)])
        self.assertEqual(code, 0)
        self.assertIn("Acme Protocol (example)", out)
        self.assertIn("SKIP", out)
        self.assertIn("programs pass every hard filter", out)

    def test_json_mode(self):
        code, out, _ = run([str(EXAMPLES), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data), 5)
        # sorted by score, best first
        self.assertEqual(data[0]["name"], "Acme Protocol (example)")
        self.assertTrue(data[0]["eligible"])
        skipped = {d["name"] for d in data if not d["eligible"]}
        self.assertEqual(len(skipped), 3)  # fee, paypal, tiny reward

    def test_eligible_only(self):
        code, out, _ = run([str(EXAMPLES), "--json", "--eligible-only"])
        self.assertEqual(code, 0)
        self.assertTrue(all(d["eligible"] for d in json.loads(out)))

    def test_single_program_args(self):
        code, out, _ = run([
            "--name", "Solo", "--fee", "0", "--payout", "usdc",
            "--reward-max", "5000", "--no-kyc-required",
            "--known-issues-checked", "--scope", "contracts",
            "--payout-evidence", "5 resolved",
        ])
        self.assertEqual(code, 0)
        self.assertIn("Solo", out)
        self.assertIn("100", out)

    def test_missing_file_is_clean_error(self):
        code, _, err = run(["/nonexistent/programs.json"])
        self.assertEqual(code, 2)
        self.assertIn("bounty-check:", err)

    def test_no_input_errors(self):
        with self.assertRaises(SystemExit):
            run([])


if __name__ == "__main__":
    unittest.main()
