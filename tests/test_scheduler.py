import unittest

from plengine import Calendar, Dep, Project, WORK_DAY as D, fmt, utc

MON8 = utc(2026, 3, 2, 8)


def proj(**kw):
    return Project(MON8, Calendar.standard(), **kw)


def at(day, hh):
    return utc(2026, 3, day, hh)


class Dependencies(unittest.TestCase):
    def test_fs_milestone_lag(self):
        p = proj()
        p.add_task("A", 2 * D)
        p.add_task("B", 3 * D, [("A",)])
        p.add_task("M", 0, [("A",)])
        p.add_task("C", 1 * D, [Dep("A", "FS", 1 * D)])
        p.calculate()
        t = p.tasks
        self.assertEqual(fmt(t["A"].ef), "Tue 2026-03-03 17:00")
        self.assertEqual(fmt(t["B"].es), "Wed 2026-03-04 08:00")
        self.assertEqual(fmt(t["B"].ef), "Fri 2026-03-06 17:00")
        self.assertEqual(fmt(t["M"].es), "Tue 2026-03-03 17:00")      # R-DEP-04: ten sam dzień
        self.assertEqual(fmt(t["C"].es), "Thu 2026-03-05 08:00")      # dzień lagu to środa
        self.assertTrue(t["A"].critical and t["B"].critical)
        self.assertFalse(t["M"].critical)
        self.assertEqual(t["M"].total_slack, 24 * 3600_000)

    def test_ff_ss_sf(self):
        p = proj()
        p.add_task("P", 2 * D)
        p.add_task("FF", 1 * D, [("P", "FF")])
        p.add_task("SS", 1 * D, [("P", "SS")])
        p.add_task("SF", 1 * D, [("P", "SF")])
        p.calculate()
        t = p.tasks
        self.assertEqual(t["FF"].ef, t["P"].ef)
        self.assertEqual(t["SS"].es, t["P"].es)
        self.assertTrue(t["SF"].ef <= t["P"].es or t["SF"].ef == t["P"].es)

    def test_negative_lag_lead(self):
        p = proj()
        p.add_task("A", 2 * D)
        p.add_task("B", 1 * D, [Dep("A", "FS", -1 * D)])
        p.calculate()
        self.assertEqual(fmt(p.tasks["B"].es), "Tue 2026-03-03 08:00")   # lead 1d: start w ostatnim dniu A

    def test_elapsed_lag(self):
        p = proj()
        p.add_task("A", 1 * D)
        p.add_task("B", 1 * D, [Dep("A", "FS", 24 * 3600_000, elapsed=True)])
        p.calculate()
        # Pn 17:00 + 24 h ciągłe = wt 17:00; B ma czas trwania, więc start w śr 8:00
        self.assertEqual(fmt(p.tasks["B"].es), "Wed 2026-03-04 08:00")

    def test_validation(self):
        p = proj()
        p.add_task("A", D, [("B",)])
        p.add_task("B", D, [("A",)])
        with self.assertRaises(ValueError):
            p.calculate()
        p = proj()
        p.add_task("A", D, [("A",)])
        with self.assertRaises(ValueError):
            p.calculate()
        p = proj()
        p.add_task("A", D, [("NIE_MA",)])
        with self.assertRaises(ValueError):
            p.calculate()

    def test_free_slack(self):
        p = proj()
        p.add_task("A", 1 * D)
        p.add_task("B", 3 * D, [("A",)])
        p.add_task("C", 1 * D, [("A",)])       # krótka gałąź
        p.calculate()
        self.assertEqual(p.tasks["C"].free_slack, p.tasks["C"].total_slack)
        self.assertEqual(p.tasks["A"].free_slack, 0)


class Constraints(unittest.TestCase):
    def run_x(self, ctype, date=0, honor=True):
        p = proj(honor_required_dates=honor)
        p.add_task("A", 2 * D)
        p.add_task("X", 1 * D, [("A",)], constraint=ctype, date=date)
        p.calculate()
        return p

    def test_table(self):
        rows = [
            ("ASAP", 0, at(4, 8)),
            ("SNET", at(6, 8), at(6, 8)),
            ("SNET", at(2, 8), at(4, 8)),      # powiązanie wygrywa
            ("SNET", at(7, 8), at(7, 8)),      # sobota zostaje sobotą (G-17)
            ("FNET", at(6, 17), at(6, 8)),
            ("SNLT", at(2, 8), at(2, 8)),      # G-15
            ("FNLT", at(3, 17), at(3, 8)),     # G-15
            ("MSO", at(2, 8), at(2, 8)),
            ("MSO", at(6, 8), at(6, 8)),
            ("MFO", at(6, 17), at(6, 8)),
        ]
        for ctype, date, exp in rows:
            with self.subTest(ctype=ctype, date=fmt(date) if date else ""):
                self.assertEqual(self.run_x(ctype, date).tasks["X"].es, exp)

    def test_saturday_finish(self):
        self.assertEqual(fmt(self.run_x("SNET", at(7, 8)).tasks["X"].ef), "Mon 2026-03-09 17:00")

    def test_honor_required_dates_off(self):
        self.assertEqual(self.run_x("SNLT", at(2, 8), honor=False).tasks["X"].es, at(4, 8))

    def test_negative_slack(self):
        a = self.run_x("SNLT", at(2, 8)).tasks["A"]
        self.assertLess(a.total_slack, 0)
        self.assertTrue(a.critical)

    def test_alap(self):
        p = proj()
        p.add_task("K", 5 * D)
        p.add_task("Y", 1 * D, constraint="ALAP")
        p.add_task("Z", 1 * D, [("Y",)])
        p.calculate()
        self.assertEqual(fmt(p.tasks["Y"].es), "Thu 2026-03-05 08:00")
        self.assertEqual(fmt(p.tasks["Z"].es), "Fri 2026-03-06 08:00")

    def test_constraint_needs_date(self):
        with self.assertRaises(ValueError):
            proj().add_task("Q", D, constraint="SNET")
        with self.assertRaises(ValueError):
            proj().add_task("Q", D, constraint="BŁĄD")


class Summary(unittest.TestCase):
    def build(self):
        p = proj()
        p.add_task("S", name="Faza")                       # rodzic dodany pierwszy: dzieci go wskazują
        p.add_task("C1", 2 * D, parent="S")
        p.add_task("C2", 1 * D, [("C1",)], parent="S")
        p.add_task("Pre", 1 * D)
        p.add_task("Post", 1 * D, [("S",)])
        p.tasks["S"].preds.append(Dep("Pre"))
        return p

    def test_dates_from_children(self):
        p = proj()
        p.add_task("S")
        p.add_task("C1", 2 * D, parent="S")
        p.add_task("C2", 1 * D, [("C1",)], parent="S")
        p.calculate()
        s = p.tasks["S"]
        self.assertTrue(s.is_summary)
        self.assertEqual(fmt(s.es), "Mon 2026-03-02 08:00")
        self.assertEqual(fmt(s.ef), "Wed 2026-03-04 17:00")
        self.assertEqual(s.duration, 3 * D)                 # R-CPM-06: praca w kalendarzu rodzica

    def test_dependency_to_and_from_parent(self):
        p = self.build()
        p.calculate()
        t = p.tasks
        self.assertEqual(fmt(t["Pre"].ef), "Mon 2026-03-02 17:00")
        # R-DEP-11: powiązanie DO rodzica przesuwa wszystkie dzieci
        self.assertEqual(fmt(t["C1"].es), "Tue 2026-03-03 08:00")
        self.assertEqual(fmt(t["C2"].ef), "Thu 2026-03-05 17:00")
        self.assertEqual(fmt(t["S"].es), "Tue 2026-03-03 08:00")
        # powiązanie OD rodzica liczy się z jego dat
        self.assertEqual(fmt(t["Post"].es), "Fri 2026-03-06 08:00")

    def test_order_independent_of_input_order(self):
        p = proj()
        p.add_task("Post", 1 * D, [("S",)])                 # następnik zdefiniowany przed rodzicem
        p.add_task("S")
        p.add_task("C1", 2 * D, parent="S")
        p.calculate()
        self.assertEqual(fmt(p.tasks["Post"].es), "Wed 2026-03-04 08:00")

    def test_summary_slack_and_critical(self):
        p = proj()
        p.add_task("S")
        p.add_task("C1", 2 * D, parent="S")
        p.add_task("Long", 5 * D)
        p.calculate()
        self.assertEqual(p.tasks["S"].lf, p.tasks["C1"].lf)     # R-CPM-08: LF rodzica = max LF dzieci
        self.assertFalse(p.tasks["S"].critical)
        self.assertEqual(p.tasks["S"].total_slack, 3 * D)

    def test_ff_to_summary_is_forbidden(self):
        p = proj()
        p.add_task("A", D)
        p.add_task("S", preds=[("A", "FF")])
        p.add_task("C", D, parent="S")
        with self.assertRaises(ValueError):
            p.calculate()

    def test_nested_summaries(self):
        p = proj()
        p.add_task("S1")
        p.add_task("S2", parent="S1")
        p.add_task("L", 2 * D, parent="S2")
        p.add_task("M", 1 * D, parent="S1")
        p.calculate()
        self.assertEqual(p.tasks["L"].outline_level, 3)
        self.assertEqual(fmt(p.tasks["S1"].ef), "Tue 2026-03-03 17:00")
        self.assertEqual(fmt(p.tasks["S2"].ef), "Tue 2026-03-03 17:00")


if __name__ == "__main__":
    unittest.main()
