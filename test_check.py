import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from check import InvalidFixture, compare


HERE = Path(__file__).parent


def sample():
    return {
        "legacy": [{"fixture_id": "a", "duration_minutes": 1, "send_reminder": False}],
        "replacement": [{"fixture_id": "a", "duration_seconds": 60, "send_reminder": False}],
    }


class CompareTests(unittest.TestCase):
    def test_normalized_match(self):
        self.assertEqual(compare(sample())["release"], "pass")

    def test_reminder_default_drift(self):
        x = sample()
        x["replacement"][0]["send_reminder"] = True
        self.assertEqual(compare(x)["rows"][0]["differences"]["send_reminder"],
                         {"legacy": False, "replacement": True})

    def test_unit_drift(self):
        x = sample()
        x["replacement"][0]["duration_seconds"] = 1
        self.assertEqual(compare(x)["rows"][0]["differences"]["duration_seconds"],
                         {"legacy": 60, "replacement": 1})

    def test_boolean_is_not_a_duration(self):
        x = sample()
        x["legacy"][0]["duration_minutes"] = True
        self.assertEqual(compare(x)["rows"][0]["reason"], "invalid_fields")

    def test_integer_is_not_a_boolean(self):
        x = sample()
        x["replacement"][0]["send_reminder"] = 0
        self.assertEqual(compare(x)["release"], "hold")

    def test_absent_reminder_not_filled_in(self):
        x = sample()
        del x["replacement"][0]["send_reminder"]
        self.assertEqual(compare(x)["rows"][0]["status"], "review")

    def test_no_fixtures_cannot_pass(self):
        self.assertEqual(compare({"legacy": [], "replacement": []})["release"], "hold")

    def test_unmatched_on_either_side(self):
        x = sample()
        x["replacement"][0]["fixture_id"] = "b"
        rows = compare(x)["rows"]
        self.assertEqual([r["reason"] for r in rows], ["missing_replacement", "missing_legacy"])

    def test_duplicate_ids_invalid(self):
        x = sample()
        x["legacy"] += x["legacy"]
        with self.assertRaisesRegex(InvalidFixture, "duplicate legacy fixture_id"):
            compare(x)

    def test_padded_identifier_invalid(self):
        x = sample()
        x["legacy"][0]["fixture_id"] = " a"
        with self.assertRaises(InvalidFixture):
            compare(x)

    def test_zero_oversized_fraction_or_null_duration(self):
        for bad in (0, -1, 86401, 60.0, None):
            with self.subTest(value=bad):
                x = sample()
                x["replacement"][0]["duration_seconds"] = bad
                self.assertEqual(compare(x)["rows"][0]["status"], "review")

    def test_demo_cli_receipt_stable(self):
        cmd = [sys.executable, "check.py", "demo.json"]
        first = subprocess.run(cmd, cwd=HERE, capture_output=True, check=False)
        second = subprocess.run(cmd, cwd=HERE, capture_output=True, check=False)
        self.assertEqual(first.returncode, 1)
        self.assertEqual(first.stderr, b"")
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(json.loads(first.stdout)["counts"], {"match": 1, "drift": 2, "review": 1})

    def test_good_cli_exit_is_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture.json"
            p.write_text(json.dumps(sample()), encoding="utf-8")
            r = subprocess.run([sys.executable, "check.py", str(p)], cwd=HERE, capture_output=True, check=False)
            self.assertEqual(r.returncode, 0)
            self.assertEqual(json.loads(r.stdout)["release"], "pass")

    def test_bad_cli_rejects_duplicate_keys_and_nan(self):
        for raw in ('{"legacy": [], "legacy": [], "replacement": []}',
                    '{"legacy": [], "replacement": NaN}'):
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "fixture.json"
                p.write_text(raw, encoding="utf-8")
                r = subprocess.run([sys.executable, "check.py", str(p)], cwd=HERE, capture_output=True, check=False)
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, b"")
                self.assertIn(b"Unreadable fixture:", r.stderr)


if __name__ == "__main__":
    unittest.main()
