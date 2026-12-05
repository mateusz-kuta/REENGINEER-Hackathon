import os
import subprocess
import sys
import tempfile
import unittest

from plengine import fmt, load_mspdi, to_csv
from plengine.mspdi import parse_datetime, parse_duration

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "sample.xml")
ROOT = os.path.join(os.path.dirname(__file__), "..")


def run(**kw):
    p = load_mspdi(SAMPLE, **kw)
    p.calculate()
    return p


class Parsing(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(parse_duration("PT8H0M0S"), 8 * 3600_000)
        self.assertEqual(parse_duration("PT24H30M0S"), 24 * 3600_000 + 30 * 60_000)
        self.assertEqual(parse_duration("PT0H0M0S"), 0)

    def test_datetime_is_naive_utc(self):                       # R-IMP-01
        self.assertEqual(fmt(parse_datetime("2026-03-02T08:00:00")), "Mon 2026-03-02 08:00")


class Sample(unittest.TestCase):
    def test_structure(self):
        p = run()
        self.assertEqual(list(p.tasks), ["1", "2", "3", "4", "5", "6"])      # korzeń (poziom 0) pominięty
        self.assertEqual(p.tasks["2"].parent, "1")
        self.assertTrue(p.tasks["1"].is_summary)
        self.assertEqual(fmt(p.start), "Mon 2026-03-02 08:00")              # R-IMP-03
        self.assertEqual(p.tasks["3"].preds[0].lag, 8 * 3600_000)           # 1d = 8 h (R-IMP-10)
        self.assertTrue(p.tasks["4"].is_milestone)
        self.assertEqual(p.tasks["5"].constraint, "SNET")

    def test_faithful_g04_g13(self):
        """Anna ma kalendarz pochodny: w trybie wiernym NIE dziedziczy święta z bazy (R-IMP-05)."""
        p = run()
        self.assertEqual(fmt(p.tasks["2"].ef), "Wed 2026-03-04 17:00")      # święto zignorowane
        self.assertEqual(fmt(p.tasks["6"].ef), "Thu 2026-03-05 17:00")      # bez zasobu święto działa

    def test_not_faithful_inherits_holiday(self):
        p = run(faithful=False)
        self.assertEqual(fmt(p.tasks["2"].ef), "Thu 2026-03-05 17:00")

    def test_chain_and_summary(self):
        p = run()
        t = p.tasks
        self.assertEqual(fmt(t["3"].es), "Fri 2026-03-06 08:00")            # lag +1d w kalendarzu poprzednika
        self.assertEqual(fmt(t["3"].ef), "Mon 2026-03-09 17:00")
        self.assertEqual(fmt(t["4"].es), "Mon 2026-03-09 17:00")            # kamień milowy: ten sam dzień
        self.assertEqual(fmt(t["1"].es), "Mon 2026-03-02 08:00")
        self.assertEqual(fmt(t["1"].ef), "Mon 2026-03-09 17:00")
        self.assertEqual(fmt(t["5"].es), "Mon 2026-03-09 08:00")            # SNET

    def test_jvm_offset_ignores_holidays(self):                             # G-02
        p = run(jvm_utc_offset_hours=1)
        self.assertEqual(fmt(p.tasks["6"].ef), "Wed 2026-03-04 17:00")

    def test_costs(self):
        p = run()
        # Anna: 10/h × 24 h + 50 za użycie
        self.assertAlmostEqual(p.tasks["2"].cost, 10 * 24 + 50)
        self.assertEqual(p.tasks["6"].cost, 0)
        self.assertAlmostEqual(p.total_cost, 290)

    def test_csv(self):
        text = to_csv(run())
        lines = text.strip().split("\n")
        self.assertEqual(lines[0].split(",")[0:3], ["uid", "id", "name"])
        self.assertEqual(len(lines), 7)
        self.assertIn("2026-03-09T17:00:00", text)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o.csv")
            r = subprocess.run([sys.executable, "-m", "plengine", SAMPLE, "-o", out, "--summary"],
                               capture_output=True, text=True, cwd=ROOT, env={**os.environ, "PYTHONPATH": ROOT})
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(out, encoding="utf-8") as f:
                self.assertIn("Bez zasobu", f.read())
            self.assertIn('"tasks": 6', r.stderr)


if __name__ == "__main__":
    unittest.main()
