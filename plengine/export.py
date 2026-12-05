"""
Eksport CSV.

UWAGA: format eksportu CSV oryginału (golden CSV) jest NIEZBADANY (STATUS.md, "Niezbadane").
Dlatego kolumny są zdefiniowane jako słownik `DEFAULT_COLUMNS`: nagłówek -> funkcja(task, project).
Gdy zobaczysz prawdziwy plik golden, zmień nazwy/kolejność/format tylko tutaj (albo przekaż własne
`columns=` do to_csv), silnik nie wymaga zmian.
"""
from __future__ import annotations

import csv
import io
from typing import Callable, Optional

from .project import Project, Task
from .workcalendar import H, iso


def _h(ms: int) -> float:
    return round(ms / H, 2)


DEFAULT_COLUMNS: dict = {
    "uid": lambda t, p: t.uid,
    "id": lambda t, p: t.id,
    "name": lambda t, p: t.name,
    "outline_level": lambda t, p: t.outline_level,
    "summary": lambda t, p: int(t.is_summary),
    "milestone": lambda t, p: int(t.is_milestone),
    "start": lambda t, p: iso(t.es),
    "finish": lambda t, p: iso(t.ef),
    "duration_h": lambda t, p: _h(t.duration),
    "work_h": lambda t, p: _h(t.work),
    "critical": lambda t, p: int(t.critical),
    "total_slack_h": lambda t, p: _h(t.total_slack),
    "free_slack_h": lambda t, p: _h(t.free_slack),
    "cost": lambda t, p: round(t.cost, 2),
}


def to_csv(project: Project, columns: Optional[dict] = None, delimiter: str = ",") -> str:
    cols = columns or DEFAULT_COLUMNS
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
    w.writerow(list(cols))
    for t in project.tasks.values():
        w.writerow([fn(t, project) for fn in cols.values()])
    return buf.getvalue()


def project_summary(p: Project) -> dict:
    """Podsumowanie projektu: start, koniec, praca, koszt (cel kontrolny: projekt M = koszt 31 080)."""
    return {
        "start": iso(min((t.es for t in p.tasks.values() if t.es), default=0)),
        "finish": iso(p.end),
        "tasks": len(p.tasks),
        "work_h": _h(p.total_work),
        "cost": round(p.total_cost, 2),
        "critical_tasks": sum(1 for t in p.tasks.values() if t.critical),
    }


# ================================================================ format referencyjny
# Odtwarza dokładnie format golden-tests/*_wyniki_referencyjne.csv:
# separator ';', BOM, CRLF, daty 'YYYY-MM-DD HH:MM', True/False, WBS, poprzedniki 'id[TYP][+lag]'.
def _wbs(project: Project) -> dict:
    out: dict = {}
    counters: dict = {}
    for t in project.tasks.values():
        key = t.parent
        counters[key] = counters.get(key, 0) + 1
        out[t.uid] = (out[t.parent] + "." if t.parent else "") + str(counters[key])
    return out


def _lag_text(lag_ms: int, elapsed: bool) -> str:
    if lag_ms == 0:
        return ""
    sign = "+" if lag_ms > 0 else "-"
    v = abs(lag_ms)
    unit_ms, unit = (24 * H, "ed") if elapsed else (8 * H, "d")
    if v % unit_ms == 0:
        return f"{sign}{v // unit_ms}{unit}"
    return f"{sign}{v / H:g}{'eh' if elapsed else 'h'}"


def _preds_text(t: Task) -> str:
    parts = []
    for d in t.preds:
        typ = d.type if (d.type != "FS" or d.lag) else ""
        parts.append(f"{d.pred}{typ}{_lag_text(d.lag, d.elapsed)}")
    return ";".join(parts)


def _constraint_text(t: Task) -> str:
    if t.constraint in ("ASAP",) or (t.constraint != "ALAP" and not t.constraint_date):
        return ""
    if t.constraint == "ALAP":
        return "ALAP"
    return f"{t.constraint} {iso(t.constraint_date)[:10]}"


def _resources_text(t: Task) -> str:
    return ";".join(f"{a.resource.name}[{round(a.units * 100):g}%]" for a in t.assignments
                    if a.resource is not None)


def _stamp(ms: int) -> str:
    return iso(ms).replace("T", " ")[:16]


def _num(x: float):
    """Referencja: 0 dla braku, 48.0 dla wartości."""
    return 0 if not x else round(x, 2)


def reference_csv(project: Project) -> str:
    """CSV w formacie plików referencyjnych (wyniki z ProjectLibre)."""
    wbs = _wbs(project)
    header = ["id", "wbs", "nazwa", "poziom", "sumaryczne", "kamien_milowy", "czas_trwania_dni", "start",
              "koniec", "krytyczne", "poprzedniki", "ograniczenie", "zasoby", "praca_h", "koszt"]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(header)
    for t in project.tasks.values():
        has_res = any(a.resource is not None for a in t.assignments)
        w.writerow([
            t.uid, wbs[t.uid], t.name, t.outline_level, t.is_summary, t.is_milestone,
            round(t.duration / (8 * H), 1), _stamp(t.es), _stamp(t.ef), t.critical,
            _preds_text(t), _constraint_text(t), _resources_text(t),
            _num(t.work / H) if has_res else 0, _num(t.cost) if t.cost else 0,
        ])
    return "﻿" + buf.getvalue()
