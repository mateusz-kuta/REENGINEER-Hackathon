"""
Silnik harmonogramu: kolejność zadań, trzy przebiegi CPM, zadania nadrzędne, zapas, krytyczność.

Mapa reguł -> kod:
  R-CPM-01 kolejność z PARENT_BEGIN/PARENT_END ..... arrange()
  R-CPM-02 trzy przebiegi ......................... calculate(), _forward(), _backward()
  R-DEP-02..06 powiązania + lag ................... _dep_forward(), _dep_backward_candidate()
  R-CON-04 kroki liczenia startu .................. _begin_forward(), _late_finish_windows()
  R-CPM-05 koniec = max po przypisaniach .......... _task_end(), _task_start_back()
  R-RES-02 kalendarz przypisania .................. _assignment_calendars()
  R-CPM-06/07, R-DEP-11 rodzice ................... wpisy 'B' / 'E', floor / ceiling
  R-CPM-08/09, R-DEP-12 krytyczność, zapas ........ _finish()
"""
from __future__ import annotations

from typing import Optional

from .project import Project, Task
from .workcalendar import Calendar, InvalidCalendarIntersection

# Rodzaje wpisów na liście przetwarzania (R-CPM-01):
#   'T' zwykłe zadanie, 'B' początek rodzica (PARENT_BEGIN), 'E' koniec rodzica (PARENT_END)


# ================================================================ walidacja
def _validate(p: Project) -> None:
    for t in p.tasks.values():
        for d in t.preds:
            if d.pred not in p.tasks:
                raise ValueError(f"zadanie {t.uid}: nieznany poprzednik {d.pred}")
            if d.pred == t.uid:
                raise ValueError(f"zadanie {t.uid}: powiązanie z samym sobą (R-DEP-10)")
            if t.is_summary and d.type in ("FF", "SF"):
                raise ValueError(f"rodzic {t.uid} jako następnik nie może mieć {d.type} (R-DEP-10)")
    # cykle w powiązaniach (oryginał wykrywa je tylko po głębokości rekurencji, G-18)
    state: dict = {}

    def visit(uid: str, path: tuple):
        if state.get(uid) == 2:
            return
        if state.get(uid) == 1:
            raise ValueError("cykl w powiązaniach: " + " -> ".join(path + (uid,)))
        state[uid] = 1
        for d in p.tasks[uid].preds:
            visit(d.pred, path + (uid,))
        state[uid] = 2

    for uid in p.tasks:
        visit(uid, ())


# ================================================================ kolejność (R-CPM-01)
def arrange(p: Project) -> list:
    """Kolejność topologiczna wpisów: 'T' (zadanie), 'B'/'E' (początek/koniec rodzica).

    Wymagania (R-CPM-01): rodzic 'B' przed dziećmi, 'E' po wszystkich dzieciach, poprzednik
    (jego ostatni wpis: 'T' albo 'E') przed pierwszym wpisem następnika ('T' albo 'B').
    Wynik nie zależy od wybranej kolejności topologicznej, więc wystarczy dowolna poprawna.
    Sortowanie jest po WĘZŁACH (a nie po zadaniach), więc działa też, gdy zależność wchodzi
    do środka rodzica i wychodzi z niego (poprzednik -> dziecko A -> poza rodzicem -> dziecko B)."""
    def last(t: Task) -> tuple:
        return (t.uid, "E" if t.is_summary else "T")

    prereq: dict = {}
    for t in p.tasks.values():
        par = [(t.parent, "B")] if t.parent else []
        pre = [last(p.tasks[d.pred]) for d in t.preds]
        if t.is_summary:
            prereq[(t.uid, "B")] = par + pre
            prereq[(t.uid, "E")] = [(t.uid, "B")] + [last(p.tasks[c]) for c in t.children]
        else:
            prereq[(t.uid, "T")] = par + pre

    order: list = []
    state: dict = {}                           # 1 = w toku, 2 = gotowe
    for start in prereq:                       # kolejność wstawiania = kolejność z projektu
        if start in state:
            continue
        state[start] = 1
        stack = [(start, iter(prereq[start]))]
        while stack:
            node, it = stack[-1]
            for nxt in it:
                st = state.get(nxt)
                if st == 1:
                    raise ValueError(f"cykl w kolejności zadań (powiązania przez zadanie nadrzędne): "
                                     f"{node[0]} <- {nxt[0]}")
                if st is None:
                    state[nxt] = 1
                    stack.append((nxt, iter(prereq[nxt])))
                    break
            else:
                state[node] = 2
                order.append(node)
                stack.pop()
    return [(p.tasks[u], k) for u, k in order]


# ================================================================ kalendarze
def _cal(p: Project, t: Task) -> Calendar:
    """Kalendarz zadania; po imporcie zwykle kalendarz projektu (R-IMP-07, R-CAL-10)."""
    return t.calendar or p.calendar


_cache: dict = {}


def _assignment_calendars(p: Project, t: Task) -> list:
    """R-RES-02: który kalendarz liczy każde przypisanie zadania.
       2. ignoreResourceCalendar / zasób bez kalendarza / Unassigned -> kalendarz zadania
       3. zadanie NIE ma własnego kalendarza -> kalendarz zasobu   (G-04: stąd święta znikają)
       4. inaczej przecięcie kalendarza zadania i zasobu (R-CAL-11)"""
    base = _cal(p, t)
    if t.is_summary or not t.assignments:
        return [base]
    out = []
    for a in t.assignments:
        r = a.resource
        if r is None or r.calendar is None or t.ignore_resource_calendar:
            out.append(base)
        elif t.calendar is None:
            out.append(r.calendar)
        else:
            key = (id(t.calendar), id(r.calendar))
            if key not in _cache:
                try:
                    _cache[key] = t.calendar.intersect(r.calendar)
                except InvalidCalendarIntersection:
                    p.warnings.append(f"zadanie {t.uid}: nieprawidłowe przecięcie kalendarzy, używam kalendarza zadania")
                    _cache[key] = t.calendar
            out.append(_cache[key])
    return out


def _task_end(p: Project, t: Task, begin: int) -> int:
    """EF: maksimum końców po przypisaniach (R-CPM-05). Czas ciągły (elapsed): zwykłe dodanie ms."""
    if t.elapsed:
        return _cal(p, t).adjust_inside(begin + t.duration, True) if begin else 0
    return max(c.add(begin, t.duration, True) for c in _assignment_calendars(p, t))


def _task_start_back(p: Project, t: Task, finish: int) -> int:
    """Cofnięcie o PEŁNY czas trwania; osobno dla każdego przypisania, bierze minimum
    (`calcOffsetFrom(ahead=false)`, R-DEP-02). Używane przy FF/SF, oknach końca i LS."""
    if t.elapsed:
        return _cal(p, t).adjust_inside(finish - t.duration, False) if finish else 0
    return min(c.add_back(finish, t.duration, False) for c in _assignment_calendars(p, t))


# ================================================================ powiązania
def _lag_forward(cal: Calendar, x: int, d, use_sooner: bool) -> int:
    if d.elapsed:
        return cal.adjust_inside(x + d.lag, use_sooner) if x else 0
    return cal.add(x, d.lag, use_sooner)


def _lag_backward(cal: Calendar, x: int, d, use_sooner: bool) -> int:
    if d.elapsed:
        return cal.adjust_inside(x - d.lag, use_sooner) if x else 0
    return cal.add_back(x, d.lag, use_sooner)


def _dep_forward(p: Project, t: Task, d) -> int:
    """R-DEP-02: najwcześniejszy start następnika t spełniający powiązanie d."""
    P = p.tasks[d.pred]
    pcal = _cal(p, P)                              # lag w kalendarzu POPRZEDNIKA (R-DEP-06)
    if d.type == "FS":
        x = P.ef
    elif d.type == "SS":
        x = P.es
    elif d.type == "FF":
        x = _task_start_back(p, t, P.ef)
    else:  # SF
        x = _task_start_back(p, t, P.es)
    # R-DEP-04: następnik z czasem trwania -> useSooner=False (start 8:00 następnego dnia);
    #           kamień milowy i rodzic -> useSooner=True (zostaje 17:00 tego samego dnia)
    return _lag_forward(pcal, x, d, not t.has_duration)


def _dep_backward_candidate(p: Project, t: Task, s: Task, d) -> int:
    """R-DEP-05: najpóźniejszy koniec poprzednika t wynikający z powiązania d do następnika s."""
    cal = _cal(p, t)
    use = s.has_duration                           # lustrzane odwrócenie useSooner (R-CAL-07 krok 2)
    base = s.ls if d.type in ("FS", "SS") else s.lf
    shifted = _lag_backward(cal, base, d, use)
    if d.type in ("FS", "FF"):
        return shifted
    return cal.add(shifted, t.duration, True)      # SS / SF: LS poprzednika + jego czas trwania


# ================================================================ przebieg wprzód
def _begin_forward(p: Project, t: Task, kind: str) -> int:
    """Początek wpisu w przebiegu wprzód: kroki 1–5 z R-CON-04."""
    cal = _cal(p, t)
    wes, wef, wls, wlf = t.windows()
    # krok 1: data z powiązań (R-DEP-03: maksimum)
    if t.preds:
        begin = max(_dep_forward(p, t, d) for d in t.preds)
    elif kind == "B":
        begin = 0                                  # rodzic bez powiązań nie dostaje startu projektu (R-CPM-07)
    else:
        begin = p.start                            # powiązanie z <Start>: surowa data, bez add() (G-21)
    # krok 2: podłoga rodzica (R-DEP-11): dziecko nie zacznie się przed datą z powiązań rodzica
    par = p.tasks.get(t.parent) if t.parent else None
    if par is not None and par.floor and par.floor > begin:
        begin = cal.add(par.floor, 0, not t.has_duration)
    # krok 3: okno początku (SNET/MSO przesuwa później; wcześniejsze okno przegrywa z powiązaniami)
    if wes and (begin == 0 or wes >= begin):
        begin = wes
    # krok 4: okno końca (FNET/MFO): start nie wcześniej niż okno − czas trwania
    if wef and kind == "T":
        begin = max(begin, _task_start_back(p, t, wef))
    # krok 5: "nie później niż" potrafi cofnąć start PRZED poprzednika (G-15)
    if p.honor_required_dates and kind == "T":
        if wlf:
            begin = min(begin, _task_start_back(p, t, wlf))
        if wls:
            begin = min(begin, wls)
    return begin


def _forward(p: Project, entries: list, alap_late: bool) -> None:
    """alap_late=False: przebieg 1 (ALAP liczy się jak ASAP).
    alap_late=True:  przebieg 3 (ALAP bierze daty LATE z przebiegu wstecz, R-CON-05)."""
    for t, kind in entries:
        if kind == "B":
            t.floor = _begin_forward(p, t, "B")
            continue
        if kind == "E":                            # R-CPM-06: rodzic z dat dzieci
            kids = [p.tasks[c] for c in t.children if p.tasks[c].es]
            if kids:
                t.es = min(k.es for k in kids)
                t.ef = max(k.ef for k in kids)
                t.duration = _cal(p, t).compare(t.ef, t.es)
            else:
                t.es = t.ef = 0
            continue
        es = _begin_forward(p, t, "T")
        ef = _task_end(p, t, es)                   # R-CPM-05
        if alap_late and t.constraint == "ALAP":
            es, ef = t.ls, t.lf                    # R-CON-05: daty bieżące ALAP = daty późne
        t.es, t.ef = es, ef


# ================================================================ przebieg wstecz
def _late_finish_windows(p: Project, t: Task, lf: Optional[int], kind: str) -> Optional[int]:
    """Kroki 3–5 z R-CON-04 w wersji lustrzanej (pola early<->late zamienione, daty ujemne)."""
    cal = _cal(p, t)
    wes, wef, wls, wlf = t.windows()
    if wlf and (lf is None or wlf <= lf):          # krok 3: FNLT/MFO ścina LF
        lf = wlf
    if kind == "T":
        if wls and lf is not None:                 # krok 4: SNLT/MSO: LS <= wls, więc LF <= wls + czas
            lf = min(lf, cal.add(wls, t.duration, True))
        if p.honor_required_dates and lf is not None:   # krok 5: SNET/MSO i FNET/MFO podnoszą LF
            if wes:
                lf = max(lf, cal.add(wes, t.duration, True))
            if wef:
                lf = max(lf, wef)
    return lf


def _backward(p: Project, entries: list) -> None:
    succs: dict = {t.uid: [] for t, _ in entries}
    for t, kind in entries:
        if kind == "E" or kind == "T":
            for d in t.preds:
                succs[d.pred].append((t, d))
    for t, kind in reversed(entries):
        if kind == "B":                            # po przetworzeniu dzieci: LS/LF rodzica
            kids = [p.tasks[c] for c in t.children if p.tasks[c].ls]
            if kids:
                t.ls = min(k.ls for k in kids)
                t.lf = max(k.lf for k in kids)     # R-CPM-08: LF rodzica = max LF dzieci
            else:
                t.ls = t.lf = 0
            continue
        cands = [_dep_backward_candidate(p, t, s, d) for s, d in succs[t.uid]]
        if cands:
            lf: Optional[int] = min(cands)
        else:
            lf = None if kind == "E" else p.end    # LF zadań bez następników = surowy koniec projektu
        lf = _late_finish_windows(p, t, lf, kind)
        # sufit rodzica (lustro R-DEP-11)
        par = p.tasks.get(t.parent) if t.parent else None
        if par is not None and par.ceiling:
            if lf is None:
                lf = par.ceiling
            elif par.ceiling < lf:
                lf = _cal(p, t).add_back(par.ceiling, 0, t.has_duration)
        if kind == "E":
            t.ceiling = lf
            continue
        t.lf = lf
        t.ls = _task_start_back(p, t, lf)


# ================================================================ zapas i krytyczność
def _finish(p: Project, entries: list) -> None:
    succs: dict = {u: [] for u in p.tasks}
    for t in p.tasks.values():
        for d in t.preds:
            succs[d.pred].append((t, d))
    for t in p.tasks.values():
        cal = _cal(p, t)
        if not (t.es and t.lf):
            t.total_slack = t.free_slack = 0
            t.critical = False
            continue
        t.total_slack = cal.compare(t.lf, t.ef)            # R-CPM-09: w kalendarzu zadania
        t.critical = t.ef >= t.lf                          # R-CPM-08: surowe ms, bez tolerancji (G-07)
        # wolny zapas (R-DEP-12): min po następnikach, nie więcej niż zapas całkowity
        free = t.total_slack
        pcal = cal
        for s, d in succs[t.uid]:
            if d.type == "FS":
                gap = pcal.compare(pcal.add_back(s.es, d.lag, True), t.ef)
            elif d.type == "FF":
                gap = pcal.compare(pcal.add_back(s.ef, d.lag, True), t.ef)
            elif d.type == "SS":
                gap = pcal.compare(pcal.add_back(s.es, d.lag, True), t.es)
            else:
                gap = pcal.compare(pcal.add_back(s.ef, d.lag, True), t.es)
            free = min(free, gap)
        t.free_slack = free


# ================================================================ wejście
def calculate(p: Project) -> list:
    _validate(p)
    _cache.clear()
    for t in p.tasks.values():
        t.floor = t.ceiling = None
        t.es = t.ef = t.ls = t.lf = 0
    if not p.tasks:
        return []
    entries = arrange(p)
    _forward(p, entries, alap_late=False)                  # przebieg 1: EARLY
    p.end = max(t.ef for t in p.tasks.values())            # sentinel <End>
    _backward(p, entries)                                  # przebieg 2: LATE
    if any(t.constraint == "ALAP" and not t.is_summary for t in p.tasks.values()):
        _forward(p, entries, alap_late=True)               # przebieg 3: tylko gdy są zadania ALAP
    _finish(p, entries)
    from .costs import compute_costs
    compute_costs(p)
    return list(p.tasks.values())
