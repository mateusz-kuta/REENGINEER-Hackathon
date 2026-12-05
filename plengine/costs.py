"""
Praca i koszty (rules-costs-resources.md).

Zakres: kontur FLAT (praca = units × czas trwania), stawka standardowa, koszt użycia, koszt stały.
NIE obsługiwane (niezbadane w oryginale, zob. STATUS.md): kontury pracy, nadgodziny, tabele stawek
zmiennych w czasie, rozliczanie START/END/PRORATED rozkładające koszt w czasie (suma i tak jest taka sama).
"""
from __future__ import annotations

from .project import Project, Task
from .workcalendar import H


def task_work(t: Task) -> int:
    """R-RES-05: praca = (long)(units × czas pracy konturu). Zadanie bez zasobów ma przypisanie
    Unassigned z units = 1.0, więc jego praca = czas trwania (G-05). Rodzic: 0 dla samego siebie."""
    if t.is_summary:
        return 0
    if not t.assignments:
        return t.duration
    # zasób materiałowy ma pracę "non-temporal" (R-RES-05): nie wchodzi do sumy godzin
    return sum(int(a.units * t.duration) for a in t.assignments
               if a.resource is None or a.resource.kind != "material")


def task_cost(t: Task) -> float:
    """R-RES-08: koszt zadania = koszt stały + suma kosztów przypisań (Unassigned kosztuje 0)."""
    cost = t.fixed_cost
    if t.is_summary:
        return cost
    for a in t.assignments:
        r = a.resource
        if r is None:
            continue
        if r.kind == "material":
            cost += r.standard_rate * a.units            # materiał: bez mnożenia przez czas
        else:
            cost += r.standard_rate * a.units * (t.duration / H)
        cost += r.cost_per_use * a.units
    return cost


def compute_costs(p: Project) -> None:
    """R-RES-09: koszt projektu = suma po WSZYSTKICH zadaniach (rodzic nie dubluje kosztów dzieci)."""
    p.total_work = 0
    p.total_cost = 0.0
    for t in p.tasks.values():
        t.work = task_work(t)
        t.cost = task_cost(t)
        p.total_work += t.work
        p.total_cost += t.cost
