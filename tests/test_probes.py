"""Sondy: plik XML, który trafi do prawdziwego ProjectLibre, musi po wczytaniu dać to samo, co przewidziano z obiektu,
a skrypty porównujące muszą działać od początku do końca (przewidywanie użyte jako wynik zastępczy = zero rozbieżności)."""
import glob
import os
import subprocess
import sys
import tempfile
import unittest

from plengine import load_mspdi, reference_csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_probes  # noqa: E402


class Probes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.n = make_probes.build(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_count_and_files(self):
        self.assertGreaterEqual(self.n, 15)
        self.assertEqual(len(glob.glob(os.path.join(self.tmp.name, "*.xml"))), self.n)
        self.assertEqual(len(glob.glob(os.path.join(self.tmp.name, "*.predicted.csv"))), self.n)
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, "README.md")))

    def test_loading_the_xml_reproduces_the_prediction(self):
        for xml in sorted(glob.glob(os.path.join(self.tmp.name, "*.xml"))):
            with self.subTest(probe=os.path.basename(xml)):
                p = load_mspdi(xml)                                   # tryb wierny: tak wczyta ProjectLibre
                p.calculate()
                with open(xml[:-4] + ".predicted.csv", encoding="utf-8", newline="") as f:
                    self.assertEqual(reference_csv(p), f.read())

    def test_compare_pipeline_end_to_end(self):
        for xml in sorted(glob.glob(os.path.join(self.tmp.name, "*.xml")))[:6]:
            ref = xml[:-4] + ".csv"
            with open(xml[:-4] + ".predicted.csv", "rb") as src, open(ref, "wb") as dst:
                dst.write(src.read())
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "compare_probes.py"), self.tmp.name],
                           capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=ROOT))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("porównano: 6", r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertNotRegex(r.stdout.lower(), r"rozbie[żz]no[śs][ćc]\s*:\s*[1-9]")


if __name__ == "__main__":
    unittest.main()
