import unittest

from plengine import Calendar, Project, WORK_DAY as D, H, fmt, utc

MON8 = utc(2026, 3, 2, 8)
HOLIDAY = utc(2026, 3, 3)


def proj():
    return Project(MON8, Calendar.standard([HOLIDAY]))


class ResourceCalendars(unittest.TestCase):
    def test_g04_resource_ignores_project_holiday(self):
        p = proj()
        p.add_resource("R", calendar=Calendar.standard([], "zasób bez świąt"))
        p.add_task("bez", 3 * D)
        p.add_task("z", 3 * D)
        p.assign("z", "R")
        p.calculate()
        self.assertEqual(fmt(p.tasks["bez"].ef), "Thu 2026-03-05 17:00")
        self.assertEqual(fmt(p.tasks["z"].ef), "Wed 2026-03-04 17:00")    # święto zignorowane

    def test_task_calendar_plus_resource_gives_intersection(self):
        p = proj()
        p.add_resource("R", calendar=Calendar.standard([], "zasób"))
        p.add_task("z", 3 * D, calendar=Calendar.standard([HOLIDAY], "zadanie"))
        p.assign("z", "R")
        p.calculate()
        self.assertEqual(fmt(p.tasks["z"].ef), "Thu 2026-03-05 17:00")    # przecięcie ma święto

    def test_ignore_resource_calendar(self):
        p = proj()
        p.add_resource("R", calendar=Calendar.standard([], "zasób"))
        p.add_task("z", 3 * D, ignore_resource_calendar=True)
        p.assign("z", "R")
        p.calculate()
        self.assertEqual(fmt(p.tasks["z"].ef), "Thu 2026-03-05 17:00")

    def test_multiple_assignments_take_latest_end(self):
        p = proj()
        p.add_resource("R1", calendar=Calendar.standard([], "bez świąt"))
        p.add_resource("R2", calendar=Calendar.standard([HOLIDAY], "ze świętem"))
        p.add_task("z", 3 * D)
        p.assign("z", "R1")
        p.assign("z", "R2")
        p.calculate()
        self.assertEqual(fmt(p.tasks["z"].ef), "Thu 2026-03-05 17:00")    # R-CPM-05: max końców


class Costs(unittest.TestCase):
    def test_work_and_cost(self):
        p = proj()
        p.add_resource("R", standard_rate=10.0, cost_per_use=50.0)
        p.add_resource("M", kind="material", standard_rate=5.0)
        p.add_task("S", fixed_cost=40.0)
        p.add_task("A", 2 * D, parent="S", fixed_cost=100.0)
        p.add_task("B", 1 * D, parent="S")                 # bez zasobów: Unassigned
        p.assign("A", "R", 1.0)
        p.assign("A", "M", 3.0)
        p.calculate()
        a = p.tasks["A"]
        self.assertAlmostEqual(a.cost, 100 + 10 * 16 + 50 + 5 * 3)         # 325
        self.assertEqual(a.work, 16 * H)                                    # materiał nie ma pracy czasowej
        self.assertEqual(p.tasks["B"].work, 8 * H)                         # G-05: Unassigned wchodzi do pracy
        self.assertEqual(p.tasks["B"].cost, 0)
        self.assertEqual(p.tasks["S"].work, 0)                              # rodzic bez własnych przypisań
        self.assertAlmostEqual(p.total_cost, 40 + 325)                      # koszt stały rodzica raz
        self.assertEqual(p.total_work, 16 * H + 8 * H)

    def test_units_scale_cost_not_duration(self):
        p = proj()
        p.add_resource("R", standard_rate=10.0)
        p.add_task("A", 1 * D)
        p.assign("A", "R", 0.5)
        p.calculate()
        self.assertAlmostEqual(p.tasks["A"].cost, 40.0)
        self.assertEqual(fmt(p.tasks["A"].ef), "Mon 2026-03-02 17:00")      # R-RES-06: import nie zmienia czasu


if __name__ == "__main__":
    unittest.main()
