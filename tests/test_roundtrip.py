"""
Test okrężny: losowy Project -> to_mspdi (XML) -> load_mspdi -> calculate -> te same wyniki co bezpośrednie liczenie.
Sprawdza importer, eksporter i zgodność formatu naraz na danych, których nikt nie układał ręcznie.
"""
import random
import unittest

from plengine import load_mspdi
from plengine.mspdi_writer import to_mspdi
from tests.helpers import random_project

SEEDS = range(120)
FIELDS = ("es", "ef", "ls", "lf", "critical", "total_slack", "free_slack", "work", "cost")


def snapshot(p):
    return {u: tuple(getattr(t, f) for f in FIELDS) for u, t in p.tasks.items()}


class RoundTrip(unittest.TestCase):
    def check(self, seed, **kw):
        a = random_project(random.Random(seed), n=14, **kw)
        a.calculate()
        xml = to_mspdi(a)
        b = load_mspdi(xml, faithful=False) if not isinstance(xml, (bytes,)) else None
        b.calculate()
        self.assertEqual(set(a.tasks), set(b.tasks), f"seed={seed}: inny zestaw zadań")
        sa, sb = snapshot(a), snapshot(b)
        for u in sa:
            with self.subTest(seed=seed, task=u):
                self.assertEqual(sa[u], sb[u])
        self.assertEqual(a.end, b.end, f"seed={seed}")
        self.assertEqual(a.total_work, b.total_work)
        self.assertAlmostEqual(a.total_cost, b.total_cost, places=6)

    def test_plain_projects(self):
        for seed in SEEDS:
            self.check(seed, summaries=False, resources=False, task_calendars=False)

    def test_with_hierarchy(self):
        for seed in SEEDS:
            self.check(seed, summaries=True, resources=False, task_calendars=False)

    def test_with_resources_and_costs(self):
        for seed in SEEDS:
            self.check(seed, summaries=True, resources=True, task_calendars=False)

    def test_with_task_and_resource_calendars(self):
        for seed in SEEDS:
            self.check(seed, summaries=True, resources=True, task_calendars=True)

    def test_with_constraints(self):
        for seed in SEEDS:
            self.check(seed, summaries=False, resources=False, task_calendars=False, constraints=("ASAP", "SNET", "FNET"))

    def test_with_all_constraint_kinds(self):
        for seed in SEEDS:
            self.check(seed, summaries=False, resources=False, task_calendars=False,
                       constraints=("ASAP", "SNET", "FNET", "SNLT", "FNLT", "MSO", "MFO"))

    def test_xml_is_well_formed_and_idempotent(self):
        import xml.etree.ElementTree as ET
        for seed in range(30):
            a = random_project(random.Random(seed), n=14)
            x1 = to_mspdi(a)
            ET.fromstring(x1)
            b = load_mspdi(x1, faithful=False)
            self.assertEqual(x1, to_mspdi(b), f"seed={seed}: zapis -> odczyt -> zapis zmienia plik")


if __name__ == "__main__":
    unittest.main()
