"""
Własności harmonogramu na losowych projektach (bez złotych danych): to, co MUSI być prawdą niezależnie od szczegółów.
Każdy test iteruje po ziarnach; przy porażce subTest podaje seed, więc przypadek da się odtworzyć:
    random_project(random.Random(SEED), ...)
"""
import copy
import random
import unittest

from plengine import Dep, Project
from plengine.workcalendar import DAY, H, day_of
from tests.helpers import MON, random_calendar, random_project

SEEDS = range(150)


def build(seed, **kw):
    """Domyślnie JEDEN kalendarz projektu (ze świętami). Kalendarze per zadanie: patrz klasę MixedCalendars."""
    kw.setdefault("task_calendars", False)
    return random_project(random.Random(seed), n=kw.pop("n", 14), **kw)


def geq(p, a, b):
    """a >= b w CZASIE PRACY (nie w surowych ms): piątek 17:00 i poniedziałek 08:00 to ten sam moment pracy."""
    return p.calendar.compare(a, b) >= 0


def calc(p):
    p.calculate()
    return p


class Determinism(unittest.TestCase):
    def test_same_input_same_output_and_idempotent(self):
        for seed in SEEDS:
            p = calc(build(seed))
            first = {u: (t.es, t.ef, t.ls, t.lf, t.critical, t.work, t.cost) for u, t in p.tasks.items()}
            p.calculate()                                               # drugie liczenie na tym samym obiekcie
            again = {u: (t.es, t.ef, t.ls, t.lf, t.critical, t.work, t.cost) for u, t in p.tasks.items()}
            q = calc(build(seed))                                       # świeży projekt z tego samego ziarna
            third = {u: (t.es, t.ef, t.ls, t.lf, t.critical, t.work, t.cost) for u, t in q.tasks.items()}
            self.assertEqual(first, again, f"seed={seed}: ponowne calculate() zmienia wynik")
            self.assertEqual(first, third, f"seed={seed}: niedeterministyczne")

    def test_insertion_order_independence(self):
        """Kolejność dodawania zadań (rodzic zawsze przed dzieckiem, ale zadania rodzeństwa dowolnie) nie wpływa na wynik."""
        for seed in SEEDS:
            p = calc(build(seed, resources=False))
            q = build(seed, resources=False)
            items = list(q.tasks.items())
            rng = random.Random(seed)
            rng.shuffle(items)
            q.tasks = dict(items)
            calc(q)
            for u, t in p.tasks.items():
                self.assertEqual((t.es, t.ef, t.ls, t.lf), (q.tasks[u].es, q.tasks[u].ef, q.tasks[u].ls, q.tasks[u].lf),
                                 f"seed={seed} task={u}")


class Invariants(unittest.TestCase):
    def test_basic_ordering_and_summaries(self):
        for seed in SEEDS:
            p = calc(build(seed, resources=False))
            for u, t in p.tasks.items():
                with self.subTest(seed=seed, task=u):
                    self.assertLessEqual(t.es, t.ef)
                    self.assertLessEqual(t.ls, t.lf)
                    self.assertGreaterEqual(t.es, 0)
                    if t.is_summary and t.children:
                        kids = [p.tasks[c] for c in t.children]
                        self.assertEqual(t.es, min(k.es for k in kids))
                        self.assertEqual(t.ef, max(k.ef for k in kids))
                        self.assertEqual(t.ls, min(k.ls for k in kids))
                        self.assertEqual(t.lf, max(k.lf for k in kids))

    def test_no_task_before_project_start_with_start_driven_links(self):
        """Tylko FS/SS (nieujemny lag). FF/SF potrafią cofnąć START przed start projektu (end - czas trwania, R-CON-04 krok 1)."""
        for seed in SEEDS:
            p = calc(build(seed, resources=False, lags=True, dep_types=("FS", "FS", "SS")))
            for u, t in p.tasks.items():
                self.assertGreaterEqual(t.es, p.start, f"seed={seed} task={u}")

    def test_dependencies_satisfied_for_milestone_free_projects(self):
        """FS: start nast. >= koniec poprzednika (lag>=0, brak ograniczeń). Rodzic: dzieci w granicach rodzica."""
        for seed in SEEDS:
            p = calc(build(seed, resources=False, summaries=False, dep_types=("FS",), lags=True))
            for u, t in p.tasks.items():
                for d in t.preds:
                    pred = p.tasks[d.pred]
                    with self.subTest(seed=seed, task=u, pred=d.pred):
                        self.assertTrue(geq(p, t.es, pred.ef), "FS złamane")

    def test_dependency_types_with_oracle_semantics(self):
        """SS: es(nast) >= es(poprz); FF: ef(nast) >= ef(poprz); SF: ef(nast) >= es(poprz) (lag >= 0, bez ograniczeń)."""
        for seed in SEEDS:
            p = calc(build(seed, resources=False, summaries=False, lags=True))
            for u, t in p.tasks.items():
                for d in t.preds:
                    pr = p.tasks[d.pred]
                    with self.subTest(seed=seed, task=u, pred=d.pred, type=d.type):
                        if d.type == "FS":
                            self.assertTrue(geq(p, t.es, pr.ef))
                        elif d.type == "SS":
                            self.assertTrue(geq(p, t.es, pr.es))
                        elif d.type == "FF":
                            self.assertTrue(geq(p, t.ef, pr.ef))
                        else:
                            self.assertTrue(geq(p, t.ef, pr.es))

    def test_slack_and_critical(self):
        for seed in SEEDS:
            p = calc(build(seed, resources=False, summaries=False))
            for u, t in p.tasks.items():
                with self.subTest(seed=seed, task=u):
                    self.assertGreaterEqual(t.total_slack, 0, "bez ograniczeń 'nie później' zapas nie może być ujemny")
                    self.assertGreaterEqual(t.free_slack, 0)
                    if t.critical:
                        self.assertEqual(t.total_slack, 0)

    def test_free_slack_formula(self):
        """R-DEP-12, wyprowadzone niezależnie: wolny zapas = min(zapas całkowity, min po następnikach (odstęp w czasie pracy - lag)),
        gdzie odstęp liczy się między datą odniesienia następnika i poprzednika: FS (es, ef), FF (ef, ef), SS (es, es), SF (ef, es).
        Złote CSV nie mają kolumny wolnego zapasu, więc tylko ten test pilnuje wzoru."""
        for seed in SEEDS:
            p = calc(build(seed, resources=False, summaries=False))
            succs = {u: [] for u in p.tasks}
            for t in p.tasks.values():
                for d in t.preds:
                    succs[d.pred].append((t, d))
            for u, t in p.tasks.items():
                free = t.total_slack
                for s_, d in succs[u]:
                    sref = s_.es if d.type in ("FS", "SS") else s_.ef
                    tref = t.ef if d.type in ("FS", "FF") else t.es
                    free = min(free, p.calendar.compare(sref, tref) - d.lag)
                with self.subTest(seed=seed, task=u):
                    self.assertEqual(t.free_slack, free)

    def test_end_is_max_finish(self):
        for seed in SEEDS:
            p = calc(build(seed, resources=False))
            self.assertEqual(p.end, max(t.ef for t in p.tasks.values()), f"seed={seed}")

    def test_finish_driven_projects_always_have_a_critical_task(self):
        """Tylko FS i FF. Z SS/SF bywa ich brak (8-21% losowych projektów) - zob. klasę OpenQuestions."""
        for seed in SEEDS:
            for summaries in (False, True):
                p = calc(build(seed, resources=False, summaries=summaries, dep_types=("FS", "FS", "FF")))
                self.assertTrue(any(t.critical for t in p.tasks.values()), f"seed={seed} summaries={summaries}")

    def test_late_dates_do_not_precede_early(self):
        for seed in SEEDS:
            p = calc(build(seed, resources=False, summaries=False))
            for u, t in p.tasks.items():
                self.assertTrue(geq(p, t.lf, t.ef), f"seed={seed} task={u}")
                self.assertTrue(geq(p, t.ls, t.es), f"seed={seed} task={u}")

    def test_costs_and_work_match_independent_formula(self):
        """Wzór liczony w teście od zera (R-RES-05/08/09): praca = suma units*czas po zasobach niematerialnych
        (bez przypisań = czas trwania, G-05); koszt = stały + stawka*units*godziny (materiał: stawka*units) + koszt użycia*units;
        podsumowanie ma tylko koszt stały; suma projektu = po WSZYSTKICH zadaniach."""
        for seed in SEEDS:
            p = calc(build(seed))
            tw = tc = 0
            for u, t in p.tasks.items():
                if t.is_summary:
                    work, cost = 0, t.fixed_cost
                else:
                    cost = t.fixed_cost
                    work = t.duration if not t.assignments else 0
                    for a in t.assignments:
                        r = a.resource
                        if r.kind == "material":
                            cost += r.standard_rate * a.units
                        else:
                            work += int(a.units * t.duration)
                            cost += r.standard_rate * a.units * (t.duration / H)
                        cost += r.cost_per_use * a.units
                with self.subTest(seed=seed, task=u):
                    self.assertEqual(t.work, work)
                    self.assertAlmostEqual(t.cost, cost, places=6)
                tw += work
                tc += cost
            self.assertEqual(p.total_work, tw, f"seed={seed}")
            self.assertAlmostEqual(p.total_cost, tc, places=6, msg=f"seed={seed}")


class Metamorphic(unittest.TestCase):
    """Zmieniamy wejście w sposób o znanym skutku i sprawdzamy wyjście."""

    def _bump_duration(self, seed, types, check_start):
        base = calc(build(seed, resources=False, summaries=False, dep_types=types))
        rng = random.Random(seed + 1000)
        u = rng.choice([x for x, t in base.tasks.items() if t.duration > 0] or [None])
        if u is None:
            return
        q = build(seed, resources=False, summaries=False, dep_types=types)
        q.tasks[u].duration += rng.choice([H, 8 * H, 24 * H])
        calc(q)
        for x, t in base.tasks.items():
            with self.subTest(seed=seed, bumped=u, task=x):
                self.assertTrue(geq(q, q.tasks[x].ef, t.ef))
                if check_start:
                    self.assertTrue(geq(q, q.tasks[x].es, t.es))
        self.assertTrue(geq(q, q.end, base.end))

    def test_longer_duration_never_makes_start_or_finish_earlier_FS_SS(self):
        for seed in SEEDS:
            self._bump_duration(seed, ("FS", "FS", "SS"), check_start=True)

    def test_longer_duration_never_makes_finish_earlier_with_FF(self):
        """Z FF koniec następnika jest przybity do końca poprzednika, więc dłuższe zadanie ZACZYNA się wcześniej (poprawne CPM).
        Dlatego tylko FS+FF (zależności oparte na KOŃCACH): z SS wcześniejszy start poprzednika cofa też start następnika."""
        for seed in SEEDS:
            self._bump_duration(seed, ("FS", "FS", "FF"), check_start=False)

    def test_longer_lag_never_makes_anything_earlier(self):
        for seed in SEEDS:
            base = calc(build(seed, resources=False, summaries=False, dep_types=("FS", "SS", "FF")))
            q = build(seed, resources=False, summaries=False, dep_types=("FS", "SS", "FF"))
            links = [(t, d) for t in q.tasks.values() for d in t.preds]
            if not links:
                continue
            t, d = random.Random(seed).choice(links)
            d.lag += 8 * H
            calc(q)
            for x, bt in base.tasks.items():
                with self.subTest(seed=seed, task=x):
                    self.assertTrue(geq(q, q.tasks[x].es, bt.es))
                    self.assertTrue(geq(q, q.tasks[x].ef, bt.ef))

    def test_start_shift_by_whole_weeks_without_holidays(self):
        """Bez świąt przesunięcie startu o N pełnych tygodni przesuwa każdą datę o dokładnie N tygodni."""
        for seed in SEEDS:
            kw = dict(resources=False, holidays=False)
            a = calc(build(seed, **kw))
            b = build(seed, **kw)
            weeks = random.Random(seed).randint(1, 9)
            b.start += weeks * 7 * DAY
            calc(b)
            for u, t in a.tasks.items():
                with self.subTest(seed=seed, task=u):
                    self.assertEqual(b.tasks[u].es, t.es + weeks * 7 * DAY)
                    self.assertEqual(b.tasks[u].ef, t.ef + weeks * 7 * DAY)
                    self.assertEqual(b.tasks[u].critical, t.critical)

    def test_adding_unrelated_task_does_not_change_others(self):
        for seed in SEEDS:
            a = calc(build(seed, resources=False))
            b = build(seed, resources=False)
            b.add_task("izolowane", 8 * H, [])
            calc(b)
            for u, t in a.tasks.items():
                self.assertEqual((t.es, t.ef), (b.tasks[u].es, b.tasks[u].ef), f"seed={seed} task={u}")

    def test_deepcopy_gives_same_result(self):
        for seed in range(40):
            p = build(seed)
            q = copy.deepcopy(p)
            calc(p), calc(q)
            for u, t in p.tasks.items():
                self.assertEqual((t.es, t.ef, t.cost), (q.tasks[u].es, q.tasks[u].ef, q.tasks[u].cost))


class OpenQuestions(unittest.TestCase):
    """CHARAKTERYZACJA zachowań, których NIE potwierdzają złote dane S/M/L (w nich nie ma takich układów).
    Testy utrwalają to, co silnik robi dziś wg opisu reguł. Nie twierdzą, że ProjectLibre robi tak samo.
    Gdy przyjdą wyniki z prawdziwego ProjectLibre (scripts/make_probes.py), trzeba je zastąpić prawdziwymi oczekiwaniami."""

    def test_SS_predecessor_longer_than_successor_has_no_critical_task_UNVERIFIED(self):
        """A(40h) -SS-> B(8h): A wyznacza koniec projektu, a silnik daje mu LF tydzień PO końcu i zapas +32h (nic nie jest krytyczne).
        Klasyczne CPM/MS Project ograniczyłoby LF do końca projektu (A krytyczne, zapas 0)."""
        from plengine import Calendar
        p = Project(MON + 8 * H, Calendar.standard())
        p.add_task("A", 40 * H, [])
        p.add_task("B", 8 * H, [Dep("A", "SS", 0)])
        p.calculate()
        a = p.tasks["A"]
        self.assertEqual(a.ef, p.end)
        self.assertGreater(a.lf, p.end)
        self.assertEqual(a.total_slack, 32 * H)
        self.assertFalse(any(t.critical for t in p.tasks.values()))

    def test_successor_start_is_not_snapped_into_its_own_calendar_UNVERIFIED(self):
        """A (kalendarz 6-dniowy) -FS lag 0-> B (kalendarz standardowy): B dostaje start w SOBOTĘ 08:00, kiedy jego kalendarz nie pracuje
        (lag liczony w kalendarzu poprzednika, R-DEP). Faktyczna praca B i tak zaczyna się w poniedziałek."""
        from plengine import Calendar
        six = Calendar({d: [(8 * H, 12 * H), (13 * H, 17 * H)] for d in range(1, 7)}, name="6-dniowy")
        p = Project(MON + 8 * H, Calendar.standard())
        p.add_task("A", 40 * H, [], calendar=six)
        p.add_task("B", 16 * H, [Dep("A", "FS", 0)])
        p.calculate()
        self.assertEqual(p.tasks["B"].es, MON + 5 * DAY + 8 * H)          # sobota 2026-03-07 08:00
        self.assertEqual(p.tasks["B"].ef, MON + 8 * DAY + 17 * H)         # wtorek 2026-03-10 17:00

    def test_mixed_calendars_can_give_negative_slack_UNVERIFIED(self):
        """Gdy start projektu wypada w środku dnia kalendarza zadania, faza wstecz może wykorzystać godziny, których faza w przód
        nie użyła (LS < ES). Przykład z losowego projektu: zapas -1h na zadaniu krytycznym."""
        negatives = 0
        for seed in SEEDS:
            p = calc(random_project(random.Random(seed), n=14, resources=False, summaries=False,
                                    dep_types=("FS", "SS", "FF")))
            negatives += sum(1 for t in p.tasks.values() if t.total_slack < 0)
        self.assertGreater(negatives, 0, "jeśli to się zmieniło na 0, silnik zmieniono - zaktualizuj opis w README")


class Rejection(unittest.TestCase):
    def test_cycles_are_rejected(self):
        for n in (2, 3, 6):
            p = Project(MON + 8 * H, random_calendar(random.Random(1), holidays=False))
            for i in range(n):
                p.add_task(f"c{i}", 8 * H, [Dep(f"c{(i - 1) % n}", "FS", 0)] if False else [])
            for i in range(n):
                p.tasks[f"c{i}"].preds.append(Dep(f"c{(i - 1) % n}", "FS", 0))
            with self.assertRaises(ValueError):
                p.calculate()

    def test_self_dependency_unknown_pred(self):
        p = Project(MON + 8 * H, random_calendar(random.Random(1), holidays=False))
        p.add_task("a", 8 * H, [])
        p.tasks["a"].preds.append(Dep("a", "FS", 0))
        with self.assertRaises(ValueError):
            p.calculate()
        q = Project(MON + 8 * H, random_calendar(random.Random(1), holidays=False))
        q.add_task("a", 8 * H, [Dep("nie_ma", "FS", 0)])
        with self.assertRaises(ValueError):
            q.calculate()

    def test_cycle_through_summary_is_rejected(self):
        p = Project(MON + 8 * H, random_calendar(random.Random(1), holidays=False))
        p.add_task("s", 0, [])
        p.add_task("k", 8 * H, [], parent="s")
        p.add_task("x", 8 * H, [Dep("s", "FS", 0)])
        p.tasks["k"].preds.append(Dep("x", "FS", 0))                # k po x, x po s (czyli po k) -> cykl
        with self.assertRaises(ValueError):
            p.calculate()


if __name__ == "__main__":
    unittest.main()
