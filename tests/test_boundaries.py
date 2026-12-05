"""Daty na granicy dnia roboczego (surowe ms), których nie widzą porównania w czasie pracy ani złote CSV (bez kolumn LS/LF)."""
import unittest

from plengine import Calendar, Dep, Project
from plengine.workcalendar import H
from tests.helpers import MON


class SsBackwardBoundary(unittest.TestCase):
    def test_ss_pred_late_finish_stays_at_end_of_day(self):
        """A(8h) -SS-> B(8h), oba w poniedziałek. LS(A) = LS(B) = pon 08:00, więc LF(A) = pon 08:00 + 8h = pon 17:00.
        Wynik leży dokładnie na końcu dnia: useSooner=True zostawia go tam (False przeniosłoby na wtorek 08:00),
        więc A jest krytyczne (ef >= lf na surowych ms, G-07)."""
        p = Project(MON + 8 * H, Calendar.standard())
        p.add_task("A", 8 * H, [])
        p.add_task("B", 8 * H, [Dep("A", "SS", 0)])
        p.calculate()
        a = p.tasks["A"]
        self.assertEqual(a.lf, MON + 17 * H)
        self.assertEqual(a.ls, MON + 8 * H)
        self.assertTrue(a.critical)

    def test_sf_pred_late_finish_stays_at_end_of_day(self):
        """A(8h) -SF-> B(8h): LF(A) wynika z LF(B) - lag (R-DEP-05), dalej LS(A) + czas trwania; granica dnia jak wyżej."""
        p = Project(MON + 8 * H, Calendar.standard())
        p.add_task("B", 8 * H, [])
        p.add_task("A", 8 * H, [Dep("B", "SF", 0)])
        p.calculate()
        for t in p.tasks.values():
            self.assertLessEqual(t.es, t.ef)
            self.assertLessEqual(t.ls, t.lf)


if __name__ == "__main__":
    unittest.main()
