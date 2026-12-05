"""Wspólne narzędzia testowe: niezależny wzorzec (oracle) dla kalendarza i generator losowych projektów."""
from __future__ import annotations

import random

from plengine import Calendar, Dep, Project, utc
from plengine.workcalendar import DAY, H, MIN, day_of, weekday_sun0

MON = utc(2026, 3, 2)

# ------------------------------------------------------------------ wzorzec (oracle)
# Celowo NIE używa niczego z workcalendar poza danymi (week, exceptions). Liczy prostym przecięciem przedziałów.


def day_ranges(cal: Calendar, day: int) -> list:
    if day in cal.exceptions:
        return cal.exceptions[day]
    return cal.week.get(weekday_sun0(day), [])


def oracle_work(cal: Calendar, a: int, b: int) -> int:
    """Czas pracy w ms w przedziale [a, b), przez nałożenie zakresów godzin każdego dnia."""
    if b < a:
        return -oracle_work(cal, b, a)
    total = 0
    day = day_of(a)
    while day < b:
        for s, e in day_ranges(cal, day):
            lo, hi = max(day + s, a), min(day + e, b)
            if hi > lo:
                total += hi - lo
        day += DAY
    return total


def work_boundaries(cal: Calendar, day: int) -> list:
    return [day + x for r in day_ranges(cal, day) for x in r]


# ------------------------------------------------------------------ losowe dane
DAY_PATTERNS = [
    [(8 * H, 12 * H), (13 * H, 17 * H)],
    [(9 * H, 17 * H)],
    [(7 * H, 11 * H), (12 * H, 16 * H)],
    [(8 * H, 16 * H)],
    [(8 * H, 10 * H), (10 * H + 30 * MIN, 12 * H), (13 * H, 16 * H)],
]


def random_calendar(rng: random.Random, name: str = "", span_days: int = 200, holidays: bool = True,
                    base: int = MON) -> Calendar:
    pat = rng.choice(DAY_PATTERNS)
    week = {d: list(pat) for d in range(1, 6)}
    if rng.random() < 0.25:
        week[6] = list(rng.choice(DAY_PATTERNS))                 # sobota robocza
    if rng.random() < 0.1:
        week[3] = []                                              # środa wolna
    exc = {}
    if holidays:
        for _ in range(rng.randint(0, 8)):
            day = day_of(base) + rng.randint(0, span_days) * DAY
            exc[day] = [] if rng.random() < 0.8 else list(rng.choice(DAY_PATTERNS))   # święto albo inny dzień pracy
    cal = Calendar(week, exc, name)
    assert cal.has_work()
    return cal


def _random_project_once(rng: random.Random, n: int = 15, *, summaries: bool = True, constraints: tuple = ("ASAP",),
                   resources: bool = True, holidays: bool = True, task_calendars: bool = True,
                   lags: bool = True, elapsed: bool = False, allow_lead: bool = False,
                   dep_types: tuple = ("FS", "FS", "FS", "SS", "FF", "SF"), pattern_cal: Calendar = None) -> Project:
    cal = pattern_cal or random_calendar(rng, "projekt", holidays=holidays)
    start = day_of(MON) + rng.randint(0, 4) * DAY * 7 + 8 * H
    p = Project(start, cal)
    cals = [random_calendar(rng, f"c{i}", holidays=holidays) for i in range(3)] if task_calendars else []
    if resources:
        for i in range(rng.randint(1, 4)):
            p.add_resource(f"r{i}", name=f"Zasób {i}", standard_rate=float(rng.choice([0, 50, 75, 120])),
                           cost_per_use=float(rng.choice([0, 0, 25])),
                           calendar=rng.choice([None, None] + cals) if cals else None,
                           kind="material" if rng.random() < 0.15 else "labor")
    uids: list = []
    ancestors: dict = {}
    summary_pool: list = []
    for i in range(n):
        uid = f"t{i}"
        parent = None
        if summaries and summary_pool and rng.random() < 0.5:
            parent = rng.choice(summary_pool)
        is_summary = summaries and rng.random() < 0.18 and i < n - 3
        dur = 0 if rng.random() < 0.12 else rng.choice([2, 4, 8, 8, 16, 24, 40]) * H
        cstr, cdate = "ASAP", 0
        if not is_summary and rng.random() < 0.25:
            cstr = rng.choice(constraints)
            if cstr not in ("ASAP", "ALAP"):
                cdate = start + rng.randint(0, 60) * DAY + rng.choice([0, 8 * H, 17 * H])
        preds = []
        if uids and rng.random() < 0.85:
            for pu in rng.sample(uids, min(len(uids), rng.choice([1, 1, 2, 3]))):
                if pu == parent or pu in ancestors.get(uid, set()) or pu in ancestors.get(parent, set()) | {parent}:
                    continue                                       # zależność od własnego przodka = cykl
                typ = rng.choice(dep_types)
                if is_summary and typ in ("FF", "SF"):
                    typ = "FS"
                lag = 0
                if lags and rng.random() < 0.35:
                    lag = rng.choice([4, 8, 8, 16, -4, -8] if allow_lead else [4, 8, 8, 16]) * H
                el = elapsed and rng.random() < 0.2 and lag > 0
                preds.append(Dep(pu, typ, lag, el))
        t = p.add_task(uid, 0 if is_summary else dur, preds, calendar=rng.choice([None, None, None] + cals) if cals else None,
                       constraint=cstr, date=cdate, parent=parent, fixed_cost=float(rng.choice([0, 0, 0, 100])))
        ancestors[uid] = ancestors.get(parent, set()) | ({parent} if parent else set())
        uids.append(uid)
        if is_summary:
            summary_pool.append(uid)
        if resources and not is_summary and p.resources and rng.random() < 0.6:
            for r in rng.sample(list(p.resources), rng.randint(1, min(2, len(p.resources)))):
                p.assign(uid, r, rng.choice([0.5, 1.0, 1.0, 2.0]))
    # rodzic bez dzieci przestaje być rodzicem: nadaj mu czas trwania
    for t in p.tasks.values():
        if not t.children and t.duration == 0 and t.uid in summary_pool:
            t.duration = 8 * H
    return p


def random_project(rng: random.Random, n: int = 15, **kw) -> Project:
    """Jak _random_project_once, ale pomija losowania z cyklem (zależność przez podsumowanie bywa cyklem:
    x po S, a późniejsze dziecko S po x). Deterministyczne dla danego ziarna: kolejne próby biorą kolejne liczby z rng."""
    from plengine.scheduler import arrange
    for _ in range(200):
        p = _random_project_once(rng, n, **kw)
        try:
            arrange(p)
            return p
        except ValueError:
            continue
    raise RuntimeError("nie udało się wylosować projektu bez cyklu")
