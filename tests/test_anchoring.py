"""Findings from the 2026-11-30 audit: NaN slipping past every check, empty ledgers, and the limit
of an unkeyed hash chain (a rebuilt or truncated chain still verifies) closed by anchoring."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from sousvide.certify import certify
from sousvide.haccp import cook_safety
from sousvide.ledger import build_chain

DENSE = [{"t": t, "temp_c": 20.0 if t == 0 else 60.0} for t in range(0, 100, 5)]


class NonFiniteRefused(unittest.TestCase):
    def test_nan_timestamp_is_refused_not_passed(self):
        readings = [{"t": 0, "temp_c": 60.0}, {"t": float("nan"), "temp_c": 60.0}, {"t": 95, "temp_c": 60.0}]
        c = certify(build_chain(readings), 54.4, 90, max_gap_minutes=10)
        self.assertEqual(c["verdict"], "REFUSED")

    def test_bool_and_string_values_are_refused(self):
        for bad in ({"t": True, "temp_c": 60.0}, {"t": 5, "temp_c": "60"}, {"t": 5}):
            with self.subTest(bad=bad):
                c = certify(build_chain([{"t": 0, "temp_c": 60.0}, bad]), 54.4, 1)
                self.assertEqual(c["verdict"], "REFUSED")

    def test_bad_parameters_are_usage_errors(self):
        chain = build_chain(DENSE)
        for args in ((54.4, 0), (54.4, -5), (54.4, float("nan")), (float("inf"), 90), (54.4, 90, float("nan")),
                     (54.4, 90, 0)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    certify(chain, *args)
        with self.assertRaises(ValueError):
            cook_safety(DENSE, 54.4, 0)

    def test_huge_integers_are_refused_not_crashes(self):
        c = certify(build_chain([{"t": 0, "temp_c": 60.0}, {"t": 10 ** 400, "temp_c": 60.0}]), 54.4, 1, 10)
        self.assertEqual(c["verdict"], "REFUSED")

    def test_empty_ledger_does_not_verify(self):
        from sousvide.ledger import verify_chain
        self.assertFalse(verify_chain([])["ok"])

    def test_empty_ledger_is_refused(self):
        self.assertEqual(certify([], 54.4, 90)["verdict"], "REFUSED")
        self.assertEqual(certify({"not": "a ledger"}, 54.4, 90)["verdict"], "REFUSED")


class Anchoring(unittest.TestCase):
    def setUp(self):
        self.chain = build_chain(DENSE)
        self.head = self.chain[-1]["hash"]

    def test_matching_anchor_passes(self):
        c = certify(self.chain, 54.4, 90, 10, expect_head=self.head)
        self.assertEqual(c["verdict"], "PASS")
        self.assertTrue(c["anchored"])

    def test_rebuilt_chain_verifies_but_fails_the_anchor(self):
        forged = [dict(r) for r in DENSE]
        forged[5]["temp_c"] = 99.0          # edit a reading...
        rebuilt = build_chain(forged)       # ...and re-run `log`: internally valid again
        self.assertEqual(certify(rebuilt, 54.4, 90, 10)["verdict"], "PASS")  # the documented limit
        self.assertEqual(certify(rebuilt, 54.4, 90, 10, expect_head=self.head)["verdict"], "REFUSED")

    def test_truncation_fails_the_anchor(self):
        c = certify(self.chain[:-3], 54.4, 1, 10, expect_head=self.head)
        self.assertEqual(c["verdict"], "REFUSED")

    def test_unanchored_verdict_says_so(self):
        c = certify(self.chain, 54.4, 90, 10)
        self.assertFalse(c["anchored"])
        self.assertEqual(c["head"], self.head)


class Cli(unittest.TestCase):
    def run_cli(self, *args, content):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write(content)
        try:
            env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), "..", "src"))
            return subprocess.run([sys.executable, "-m", "sousvide.cli", args[0], fh.name, *args[1:]],
                                  capture_output=True, text=True, env=env)
        finally:
            os.unlink(fh.name)

    def test_nan_in_json_is_exit_2(self):
        r = self.run_cli("certify", content='[{"reading": {"t": NaN, "temp_c": 60}, "prev": "0", "hash": "0"}]')
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_malformed_inputs_are_exit_2_not_tracebacks(self):
        for cmd, content in (("certify", "{oops"), ("check", "[1, 2]"), ("log", '{"readings": [{"t": "x"}]}')):
            with self.subTest(cmd=cmd):
                r = self.run_cli(cmd, content=content)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_bad_hold_is_exit_2(self):
        r = self.run_cli("certify", "--hold", "0", content=json.dumps(build_chain(DENSE)))
        self.assertEqual(r.returncode, 2)

    def test_log_prints_head_and_expect_head_round_trips(self):
        r = self.run_cli("log", content=json.dumps({"readings": DENSE}))
        self.assertEqual(r.returncode, 0)
        head = json.loads(r.stdout)[-1]["hash"]
        self.assertIn(head, r.stderr)
        r2 = self.run_cli("certify", "--max-gap", "10", "--expect-head", head, content=r.stdout)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        r3 = self.run_cli("certify", "--expect-head", "0" * 64, content=r.stdout)
        self.assertEqual(r3.returncode, 1)
        self.assertIn("REFUSED", r3.stderr)


if __name__ == "__main__":
    unittest.main()
