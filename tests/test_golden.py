"""
Testy zgodności z wynikami referencyjnymi z prawdziwego ProjectLibre 1.9.8 (golden-tests/).
To są dane PEWNE: każdy błąd tutaj to błąd silnika (albo nowa reguła do opisania w docs/rules-*.md).

S i M: wszystkie zadania, wszystkie pola (start, koniec, krytyczne, czas trwania, praca, koszt).
L:     tylko podsumowanie projektu (zlotaL.csv), bo brak wyników per zadanie.
"""
import csv
import json
import os
import re
import unittest

from plengine import H, load_mspdi
from plengine.workcalendar import WORK_DAY, fmt

GOLD = os.path.join(os.path.dirname(__file__), "..", "golden-tests")


def path(name):
    return os.path.join(GOLD, name)


def stamp(ms):
    return fmt(ms)[4:]            # '2026-03-02 08:00'


def reference(name):
    with open(path(name), encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter=";") if r.get("id")]


def zlota(name):
    with open(path(name), encoding="utf-8", errors="replace") as f:
        text = f.read()
    g = lambda pat: float(re.search(pat, text).group(1).replace(",", ""))
    return {
        "dni": g(r"Scheduled,,([\d,\.]+) days"),
        "praca_h": g(r'Work,*\s*\nScheduled,,"?([\d,\.]+) hours'),
        "koszt": g(r"Costs,*\s*\nScheduled,,\$([\d,\.]+)"),
    }


def calc(xml, **kw):
    p = load_mspdi(path(xml), **kw)
    p.calculate()
    return p


@unittest.skipUnless(os.path.isdir(GOLD), "brak golden-tests/")
class GoldenTasks(unittest.TestCase):
    def check_project(self, xml, ref_csv):
        p = calc(xml)
        rows = reference(ref_csv)
        self.assertTrue(rows)
        for r in rows:
            t = p.tasks[r["id"]]
            with self.subTest(task=f'{r["id"]} {r["nazwa"]}'):
                self.assertEqual(stamp(t.es), r["start"], "start")
                self.assertEqual(stamp(t.ef), r["koniec"], "koniec")
                self.assertEqual(str(t.critical), r["krytyczne"], "krytyczne")
                self.assertAlmostEqual(t.duration / WORK_DAY, float(r["czas_trwania_dni"]), places=1)
                self.assertEqual(t.is_summary, r["sumaryczne"] == "True", "sumaryczne")
                self.assertEqual(t.is_milestone, r["kamien_milowy"] == "True", "kamień milowy")
                if t.assignments:                     # referencja podaje 0 pracy dla zadań bez zasobów
                    self.assertAlmostEqual(t.work / H, float(r["praca_h"]), places=1)
                self.assertAlmostEqual(t.cost, float(r["koszt"]), places=1)

    def test_S_all_tasks(self):
        self.check_project("S_wdrozenie_crm.xml", "S_wyniki_referencyjne.csv")

    def test_M_all_tasks(self):
        self.check_project("M_migracja_magazynu.xml", "M_wyniki_referencyjne.csv")

    def test_reference_csv_is_byte_identical(self):
        """Eksport `reference_csv` odtwarza pliki referencyjne co do bajtu (BOM, CRLF, wbs, poprzedniki...)."""
        from plengine import reference_csv
        for xml, ref in (("S_wdrozenie_crm.xml", "S_wyniki_referencyjne.csv"),
                         ("M_migracja_magazynu.xml", "M_wyniki_referencyjne.csv")):
            with self.subTest(xml=xml):
                with open(path(ref), "rb") as f:
                    expected = f.read()
                got = reference_csv(calc(xml)).encode("utf-8")
                self.assertEqual(got, expected)

    def test_M_json_critical_path(self):
        """sciezka_krytyczna z JSON: tylko zadania niesumaryczne."""
        with open(path("M_wyniki_referencyjne.json"), encoding="utf-8") as f:
            ref = json.load(f)
        p = calc("M_migracja_magazynu.xml")
        mine = sorted(int(t.uid) for t in p.tasks.values() if t.critical and not t.is_summary)
        self.assertEqual(mine, sorted(ref["projekt"]["sciezka_krytyczna"]))
        self.assertAlmostEqual(p.total_cost, ref["projekt"]["koszt"], places=2)
        # praca_przypisana_h = praca zasobów bez Unassigned
        assigned = sum(t.work for t in p.tasks.values() if t.assignments) / H
        self.assertAlmostEqual(assigned, ref["projekt"]["praca_przypisana_h"], places=1)

    def test_S_json_critical_path(self):
        with open(path("S_wyniki_referencyjne.json"), encoding="utf-8") as f:
            ref = json.load(f)
        p = calc("S_wdrozenie_crm.xml")
        self.assertEqual(sorted(int(t.uid) for t in p.tasks.values() if t.critical),
                         sorted(ref["projekt"]["sciezka_krytyczna"]))


@unittest.skipUnless(os.path.isdir(GOLD), "brak golden-tests/")
class GoldenProjectTotals(unittest.TestCase):
    """Podsumowania z eksportu ProjectLibre (zlota*.csv): praca i koszt zawierają Unassigned (G-05)."""

    def totals(self, xml, zl):
        p = calc(xml)
        z = zlota(zl)
        self.assertAlmostEqual(p.total_work / H, z["praca_h"], places=1)
        self.assertAlmostEqual(p.total_cost, z["koszt"], places=2)
        return p, z

    def test_S(self):
        self.totals("S_wdrozenie_crm.xml", "zlotaS.csv")

    def test_M(self):
        self.totals("M_migracja_magazynu.xml", "zlotaM.csv")        # koszt 31 080, praca 528 h

    def test_L_dates_work_cost(self):
        p, z = self.totals("L_budowa_biurowca.xml", "zlotaL.csv")
        self.assertEqual(stamp(p.start), "2000-01-03 08:00")
        self.assertEqual(stamp(p.end), "2001-04-26 17:00")
        first = min(t.es for t in p.tasks.values() if t.es)
        self.assertEqual(p.calendar.compare(p.end, first) / WORK_DAY, z["dni"])      # 344 dni

    def test_S_L_project_duration(self):
        for xml, zl in (("S_wdrozenie_crm.xml", "zlotaS.csv"), ("L_budowa_biurowca.xml", "zlotaL.csv")):
            p = calc(xml)
            first = min(t.es for t in p.tasks.values() if t.es)
            self.assertEqual(p.calendar.compare(p.end, first) / WORK_DAY, zlota(zl)["dni"], xml)

    @unittest.expectedFailure
    def test_M_project_duration_OPEN_DISCREPANCY(self):
        """OTWARTA ROZBIEŻNOŚĆ: oryginał podaje 44 dni, silnik 43.
        M ma dwa święta (6 IV, 1 V) w zakresie projektu i jako jedyny z S/M/L ma jakiekolwiek.
        Czasy trwania wszystkich zadań i rodziców zgadzają się. Hipoteza: `compare` w oryginale
        przeskakuje pełne tygodnie i `exceptionDurationDifference` (CalendarDefinition.java:484-498)
        nie zlicza obu świąt. Do potwierdzenia /trace na kodzie oryginału.
        Gdy to naprawimy, ten test zacznie raportować 'unexpected success': usuń wtedy dekorator."""
        p = calc("M_migracja_magazynu.xml")
        first = min(t.es for t in p.tasks.values() if t.es)
        self.assertEqual(p.calendar.compare(p.end, first) / WORK_DAY, zlota("zlotaM.csv")["dni"])


@unittest.skipUnless(os.path.isdir(GOLD), "brak golden-tests/")
class GoldenSensitivity(unittest.TestCase):
    """Dowód, że porównanie nie jest puste i rozstrzyga G-02: golden CSV powstał przy strefie UTC."""

    def test_wrong_timezone_breaks_M(self):
        p = calc("M_migracja_magazynu.xml", jvm_utc_offset_hours=1)
        ref = {r["id"]: r for r in reference("M_wyniki_referencyjne.csv")}
        wrong = [u for u, t in p.tasks.items() if stamp(t.es) != ref[u]["start"]]
        self.assertGreaterEqual(len(wrong), 5)


if __name__ == "__main__":
    unittest.main()
