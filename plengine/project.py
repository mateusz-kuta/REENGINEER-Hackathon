"""
Model danych: zadania, powiązania, zasoby, przypisania, projekt.
Zob. docs/architecture.md §2. Sam model nie liczy nic: obliczenia są w scheduler.py i costs.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .workcalendar import Calendar

# ---------------------------------------------------------------- ograniczenia (R-CON-01)
#                            wEarlyStart wEarlyFinish wLateStart wLateFinish
CONSTRAINT_WINDOWS = {
    "ASAP": lambda D: (0, 0, 0, 0),
    "ALAP": lambda D: (0, 0, 0, 0),      # ALAP = planowanie wstecz: trzeci przebieg (R-CON-05)
    "MSO":  lambda D: (D, 0, D, 0),      # must start on
    "MFO":  lambda D: (0, D, 0, D),      # must finish on
    "SNET": lambda D: (D, 0, 0, 0),      # start no earlier than
    "SNLT": lambda D: (0, 0, D, 0),      # start no later than
    "FNET": lambda D: (0, D, 0, 0),      # finish no earlier than
    "FNLT": lambda D: (0, 0, 0, D),      # finish no later than
}
# kody typów ograniczeń w MSPDI / ProjectLibre (R-CON-01)
CONSTRAINT_CODES = ["ASAP", "ALAP", "MSO", "MFO", "SNET", "SNLT", "FNET", "FNLT"]
DEP_TYPES = ("FF", "FS", "SF", "SS")     # kody 0, 1, 2, 3 (R-DEP-01)


@dataclass
class Dep:
    pred: str
    type: str = "FS"
    lag: int = 0              # ms czasu roboczego w kalendarzu POPRZEDNIKA (R-DEP-06); < 0 = lead
    elapsed: bool = False     # lag w czasie ciągłym (np. 2ed): zwykłe dodanie ms + adjust_inside


@dataclass
class Resource:
    uid: str
    name: str = ""
    calendar: Optional[Calendar] = None
    kind: str = "labor"       # "labor" | "material" (materiał: koszt bez mnożenia przez czas, R-RES-07)
    standard_rate: float = 0.0   # waluta / godzinę (labor) albo / jednostkę (material)
    overtime_rate: float = 0.0   # NIE jest używana (brak danych o nadgodzinach w modelu)
    cost_per_use: float = 0.0


@dataclass
class Assignment:
    resource: Optional[Resource]   # None = "Unassigned" (R-RES-01)
    units: float = 1.0             # 1.0 = 100%


@dataclass
class Task:
    uid: str
    duration: int = 0                     # ms czasu roboczego; 0 = kamień milowy (R-CPM-10)
    preds: list = field(default_factory=list)
    calendar: Optional[Calendar] = None   # None = kalendarz projektu (typowo po imporcie, R-IMP-07)
    constraint: str = "ASAP"
    constraint_date: int = 0              # NIE jest dosuwana do czasu pracy (R-CON-02, G-17)
    name: str = ""
    parent: Optional[str] = None
    children: list = field(default_factory=list)
    elapsed: bool = False                 # czas trwania w czasie ciągłym (np. 2ed)
    fixed_cost: float = 0.0
    ignore_resource_calendar: bool = False
    assignments: list = field(default_factory=list)
    outline_level: int = 1
    id: int = 0
    # --- wyniki (ms UTC; 0 = brak)
    es: int = 0
    ef: int = 0
    ls: int = 0
    lf: int = 0
    total_slack: int = 0
    free_slack: int = 0
    critical: bool = False
    work: int = 0                         # ms
    cost: float = 0.0
    # --- stan pośredni przebiegów (podłoga/sufit rodzica, R-CPM-07, R-DEP-11)
    floor: Optional[int] = None
    ceiling: Optional[int] = None

    def __post_init__(self):
        if not self.name:
            self.name = self.uid

    @property
    def is_summary(self) -> bool:
        return bool(self.children)

    @property
    def has_duration(self) -> bool:
        """R-DEP-04 / R-CPM-10: liczy się czas trwania, a NIE pole "milestone"; rodzic nigdy."""
        return (not self.is_summary) and self.duration > 0

    @property
    def is_milestone(self) -> bool:       # tylko do wyświetlania (R-CPM-10)
        return self.duration == 0 and not self.is_summary

    def windows(self) -> tuple:
        """(windowEarlyStart, windowEarlyFinish, windowLateStart, windowLateFinish); 0 = brak."""
        return CONSTRAINT_WINDOWS[self.constraint](self.constraint_date)

    # wygodne nazwy
    @property
    def start(self) -> int:
        return self.es

    @property
    def finish(self) -> int:
        return self.ef


class Project:
    def __init__(self, start: int, calendar: Calendar, honor_required_dates: bool = True):
        self.start = start
        self.calendar = calendar
        # R-CON-04 krok 5, domyślnie true: ograniczenia "nie później niż" mogą cofnąć
        # zadanie PRZED datę wynikającą z powiązań (G-15)
        self.honor_required_dates = honor_required_dates
        self.tasks: dict[str, Task] = {}
        self.resources: dict[str, Resource] = {}
        self.warnings: list[str] = []
        self.end = 0
        self.total_work = 0        # ms, wszystkie zadania łącznie z Unassigned (G-05)
        self.total_cost = 0.0

    # ------------------------------------------------------------ budowanie
    def add_resource(self, uid: str, **kw) -> Resource:
        r = Resource(uid=str(uid), **kw)
        self.resources[r.uid] = r
        return r

    def add_task(self, uid: str, duration: int = 0, preds=(), calendar=None,
                 constraint: str = "ASAP", date: int = 0, *, name: str = "",
                 parent: Optional[str] = None, elapsed: bool = False,
                 fixed_cost: float = 0.0, ignore_resource_calendar: bool = False) -> Task:
        uid = str(uid)
        if uid in self.tasks:
            raise ValueError(f"zadanie {uid} już istnieje")
        if constraint not in CONSTRAINT_WINDOWS:
            raise ValueError(f"nieznane ograniczenie {constraint}")
        if constraint not in ("ASAP", "ALAP") and not date:
            raise ValueError(f"ograniczenie {constraint} wymaga daty (0 = brak daty, G-08)")
        deps = []
        for p in preds:
            dep = p if isinstance(p, Dep) else Dep(*p)
            if dep.type not in DEP_TYPES:
                raise ValueError(f"nieznany typ powiązania {dep.type}")
            deps.append(dep)
        t = Task(uid=uid, duration=duration, preds=deps, calendar=calendar,
                 constraint=constraint, constraint_date=date, name=name,
                 parent=str(parent) if parent is not None else None, elapsed=elapsed,
                 fixed_cost=fixed_cost, ignore_resource_calendar=ignore_resource_calendar)
        t.id = len(self.tasks) + 1
        if t.parent is not None:
            par = self.tasks.get(t.parent)
            if par is None:
                raise ValueError(f"rodzic {t.parent} musi być dodany przed dzieckiem")
            par.children.append(uid)
            t.outline_level = par.outline_level + 1
        self.tasks[uid] = t
        return t

    def assign(self, task_uid: str, resource_uid: str, units: float = 1.0) -> Assignment:
        """Dodanie prawdziwego przypisania zastępuje domyślne przypisanie do 'Unassigned' (R-RES-01)."""
        t = self.tasks[str(task_uid)]
        a = Assignment(self.resources[str(resource_uid)], units)
        t.assignments.append(a)
        return a

    # ------------------------------------------------------------ obliczenia
    def calculate(self) -> list:
        from .scheduler import calculate
        return calculate(self)

    def to_csv(self, columns=None) -> str:
        from .export import to_csv
        return to_csv(self, columns=columns)
