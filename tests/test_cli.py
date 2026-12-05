"""CLI jako użytkownik: błędne ścieżki i pliki dają czytelny komunikat i kod 2, poprawny plik daje wynik i kod 0."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, PYTHONPATH=ROOT)
SAMPLE = os.path.join(ROOT, "examples", "sample.xml")
GOLD = os.path.join(ROOT, "golden-tests", "S_wdrozenie_crm.xml")


def run(*args, cwd=None):
    return subprocess.run([sys.executable, "-m", "plengine", *args], capture_output=True, text=True, env=ENV, cwd=cwd)


class Cli(unittest.TestCase):
    def test_missing_file(self):
        r = run("projekt.xml")
        self.assertEqual(r.returncode, 2)
        self.assertIn("BŁĄD", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_not_xml(self):
        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
            f.write("to nie jest xml")
        try:
            r = run(f.name)
            self.assertEqual(r.returncode, 2)
            self.assertNotIn("Traceback", r.stderr)
        finally:
            os.unlink(f.name)

    def test_empty_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
            pass
        try:
            r = run(f.name)
            self.assertEqual(r.returncode, 2)
            self.assertNotIn("Traceback", r.stderr)
        finally:
            os.unlink(f.name)

    def test_xml_that_is_not_a_project(self):
        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
            f.write("<a><b/></a>")
        try:
            r = run(f.name)
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn("Traceback", r.stderr)
        finally:
            os.unlink(f.name)

    def test_directory_instead_of_file(self):
        r = run(tempfile.gettempdir())
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)

    def test_good_file_default_and_summary(self):
        r = run(GOLD)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertGreater(len(r.stdout.splitlines()), 5)
        r = run(GOLD, "--summary")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_reference_format_writes_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "wynik.csv")
            r = run(GOLD, "--format", "reference", "-o", out)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(os.path.getsize(out) > 100)

    def test_works_from_other_directory(self):
        with tempfile.TemporaryDirectory() as d:
            r = run(SAMPLE, cwd=d)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_unknown_flag(self):
        r = run(GOLD, "--nie-ma-takiej-flagi")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
