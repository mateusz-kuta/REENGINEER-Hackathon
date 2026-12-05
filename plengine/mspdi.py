"""
Import MSPDI (XML Microsoft Project) -> Project. Odwzorowuje reguły z rules-import-xml.md.

Tryb `faithful=True` (domyślny) powiela zachowania ProjectLibre 1.9.8, także te "błędne":
  R-IMP-01  czas bez strefy w XML traktowany jako UTC
  R-IMP-03  start projektu = najwcześniejszy Start zadania (StartDate projektu tylko awaryjnie)
  R-IMP-05  kalendarz pochodny NIE dziedziczy świąt z bazowego (week: tak, wyjątki: nie)
  R-IMP-07  zadanie bez kalendarza w XML nie ma własnego kalendarza (kalendarz projektu)
  R-IMP-08  zadanie korzenia (OutlineLevel 0) jest pomijane
  R-IMP-10  lag przeliczany przy domyślnych 8 h/dzień
  R-IMP-02a święta dostają przesunięcie strefy z przeciwnym znakiem -> `jvm_utc_offset_hours`
Z `faithful=False` kalendarze dziedziczą wyjątki z bazy (zachowanie "poprawne", nie oryginalne).

Brak (zob. README): ręcznie planowane zadania, lag procentowy, ScheduleFromStart=0 (G-16), nadgodziny.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Optional, Union

from .project import CONSTRAINT_CODES, DEP_TYPES, Dep, Project
from .workcalendar import DAY, H, MIN, Calendar, day_of, utc

STANDARD_DAY = [(8 * H, 12 * H), (13 * H, 17 * H)]
_DT = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})")
_DUR = re.compile(r"^\s*-?P(?:(\d+)D)?(?:T(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?)?\s*$")
_ELAPSED_FORMATS = {4, 6, 8, 10, 12, 20}        # em, eh, ed, ew, emo, e%
_PERCENT_FORMATS = {19, 20}


def _strip_ns(root: ET.Element) -> None:
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]


def _text(el: Optional[ET.Element], tag: str, default: Optional[str] = None) -> Optional[str]:
    if el is None:
        return default
    c = el.find(tag)
    return c.text.strip() if c is not None and c.text and c.text.strip() else default


def _int(el, tag, default=None):
    v = _text(el, tag)
    try:
        return int(float(v)) if v is not None else default
    except ValueError:
        return default


def parse_datetime(s: Optional[str]) -> int:
    """R-IMP-01: czas z XML bez strefy = ten sam zegar w UTC. Strefę i ułamki ignorujemy."""
    if not s:
        return 0
    m = _DT.match(s)
    if not m:
        raise ValueError(f"nieczytelna data MSPDI: {s!r}")
    y, mo, d, hh, mi, ss = map(int, m.groups())
    return utc(y, mo, d, hh, mi, ss)


def parse_duration(s: Optional[str]) -> int:
    """'PT64H0M0S' -> ms."""
    if not s:
        return 0
    m = _DUR.match(s)
    if not m:
        raise ValueError(f"nieczytelny czas trwania MSPDI: {s!r}")
    d, h, mi, sec = (float(x) if x else 0.0 for x in m.groups())
    return int(round(((d * 24 + h) * 60 + mi) * 60_000 + sec * 1000))


def _time_of_day(s: Optional[str], is_end: bool = False) -> int:
    """'08:00:00' -> ms od północy; koniec 00:00 oznacza 24:00 (R-IMP-02)."""
    if not s:
        return 0
    hh, mi, ss = (int(x) for x in s.split(":")[:3])
    ms = (hh * 3600 + mi * 60 + ss) * 1000
    if is_end and ms == 0:
        ms = 24 * H
    return ms


def _working_times(el: ET.Element) -> list:
    out = []
    for wt in el.findall("WorkingTimes/WorkingTime"):
        s = _time_of_day(_text(wt, "FromTime"))
        e = _time_of_day(_text(wt, "ToTime"), is_end=True)
        if e > s:
            out.append((s, e))
    return sorted(out)


# ================================================================ kalendarze
class _RawCalendar:
    def __init__(self, el: ET.Element):
        self.uid = _text(el, "UID")
        self.name = _text(el, "Name", "")
        self.is_base = _text(el, "IsBaseCalendar", "0") == "1"
        base = _text(el, "BaseCalendarUID")
        self.base_uid = None if base in (None, "-1") else base
        self.week: dict = {}              # sun0 -> ranges ([] = wolny)
        self.exceptions: list = []        # (from_ms, to_ms, ranges)
        for wd in el.findall("WeekDays/WeekDay"):
            dtype = _int(wd, "DayType", 0)
            working = _text(wd, "DayWorking", "1") == "1"
            ranges = _working_times(wd) if working else []
            if working and not ranges:
                ranges = list(STANDARD_DAY)
            if dtype == 0:                # stary styl: wyjątek jako WeekDay z TimePeriod
                self._add_exception(wd, ranges)
            else:
                self.week[(dtype - 1) % 7] = ranges   # 1 = niedziela ... 7 = sobota
        for ex in el.findall("Exceptions/Exception"):
            working = _text(ex, "DayWorking", "0") == "1"
            ranges = _working_times(ex) if working else []
            if working and not ranges:
                ranges = list(STANDARD_DAY)
            self._add_exception(ex, ranges)

    def _add_exception(self, el: ET.Element, ranges: list) -> None:
        tp = el.find("TimePeriod")
        if tp is None:
            return
        f, t = parse_datetime(_text(tp, "FromDate")), parse_datetime(_text(tp, "ToDate"))
        if f:
            self.exceptions.append((f, t or f, ranges))


def _build_calendars(raws: dict, faithful: bool, jvm_offset_h: float) -> dict:
    """R-IMP-05: w trybie wiernym wyjątki bazy nie przechodzą do kalendarza pochodnego."""
    built: dict = {}

    def resolve(uid: str, stack=()) -> Calendar:
        if uid in built:
            return built[uid]
        raw = raws[uid]
        base_cal = None
        if raw.base_uid and raw.base_uid in raws and raw.base_uid not in stack + (uid,):
            base_cal = resolve(raw.base_uid, stack + (uid,))
        week = {d: [] for d in range(7)}
        if base_cal is not None:
            week = {d: list(base_cal.week[d]) for d in range(7)}
        for d, r in raw.week.items():           # dni zdefiniowane w kalendarzu nadpisują bazę
            week[d] = list(r)
        exc: dict = {}
        if base_cal is not None and not faithful:
            exc.update(base_cal.exceptions)
        # R-IMP-02a: przesunięcie strefy z przeciwnym znakiem; poza UTC klucz nie trafia w północ
        shift = int(round(-2 * jvm_offset_h * H))
        for f, t, ranges in raw.exceptions:
            d = day_of(f)
            last = day_of(t) if t % DAY else day_of(t) - DAY
            last = max(last, d)
            while d <= last:
                exc[d + shift] = list(ranges)
                d += DAY
        built[uid] = Calendar(week, exc, raw.name)
        return built[uid]

    for uid in raws:
        resolve(uid)
    return built


# ================================================================ lag (R-IMP-10)
def _lag_ms(raw_tenths_min: int, fmt: int, minutes_per_day: int, minutes_per_week: int) -> tuple:
    """LinkLag w dziesiątych częściach minuty -> (ms, elapsed). Przeliczenie jednostek przy domyślnych
    8 h/dzień i 40 h/tydzień (R-IMP-10), niezależnie od opcji projektu."""
    minutes = raw_tenths_min / 10.0
    if fmt >= 35:
        fmt -= 32                                # warianty "szacunkowe" (d?, h? ...)
    if fmt in _ELAPSED_FORMATS:
        return int(round(minutes * MIN)), True
    unit_min = {3: 1, 5: 60, 7: minutes_per_day, 9: minutes_per_week, 11: minutes_per_day * 20}.get(fmt, 1)
    unit_ms = {3: MIN, 5: H, 7: 8 * H, 9: 40 * H, 11: 160 * H}.get(fmt, MIN)
    return int(round(minutes / unit_min * unit_ms)), False


# ================================================================ import
def load(source: Union[str, bytes], *, faithful: bool = True, jvm_utc_offset_hours: float = 0.0,
         honor_required_dates: bool = True) -> Project:
    """Wczytaj MSPDI z ścieżki pliku, bajtów albo tekstu XML i zwróć Project (jeszcze nieprzeliczony)."""
    if isinstance(source, bytes):
        root = ET.fromstring(source)
    elif source.lstrip().startswith("<"):
        root = ET.fromstring(source)
    else:
        root = ET.parse(source).getroot()
    _strip_ns(root)
    if root.tag != "Project":
        raise ValueError(f"to nie jest plik MSPDI: oczekiwano elementu <Project>, jest <{root.tag}>")
    warnings: list = []

    mpd = _int(root, "MinutesPerDay", 480)
    mpw = _int(root, "MinutesPerWeek", 2400)

    # --- kalendarze
    raws = {}
    for el in root.findall("Calendars/Calendar"):
        rc = _RawCalendar(el)
        raws[rc.uid] = rc
    cals = _build_calendars(raws, faithful, jvm_utc_offset_hours)
    proj_cal_uid = _text(root, "CalendarUID")
    project_cal = cals.get(proj_cal_uid) or Calendar.standard()
    if proj_cal_uid and proj_cal_uid not in cals:
        warnings.append(f"CalendarUID projektu {proj_cal_uid} nie istnieje, używam wbudowanego Standard")

    # --- zadania (z hierarchią z OutlineLevel, R-IMP-08: korzeń pomijany)
    task_els = [t for t in root.findall("Tasks/Task") if _int(t, "OutlineLevel", 1) != 0
                and _text(t, "UID") not in (None, "")]
    starts = [parse_datetime(_text(t, "Start")) for t in task_els if _text(t, "Start")]
    start = min(starts) if starts else parse_datetime(_text(root, "StartDate"))   # R-IMP-03
    if not start:
        warnings.append("brak daty startu projektu: ustawiono 1970-01-01 (data 0 = brak daty, G-08)")
    if _text(root, "ScheduleFromStart") == "0":
        warnings.append("ScheduleFromStart=0 (planowanie od końca) nie jest obsługiwane (G-16)")

    p = Project(start, project_cal, honor_required_dates)
    p.warnings = warnings

    # --- zasoby (UID 0 = Unassigned, R-IMP-11)
    for r in root.findall("Resources/Resource"):
        uid = _text(r, "UID")
        if uid in (None, "0", ""):
            continue
        rate = float(_text(r, "StandardRate", "0") or 0)
        rate_fmt = _int(r, "StandardRateFormat", 2)
        per_hour = rate * {1: 60, 2: 1, 3: 1 / 8, 4: 1 / 40, 5: 1 / 160, 6: 1 / 1920}.get(rate_fmt, 1)
        cal_uid = _text(r, "CalendarUID")
        p.add_resource(
            uid, name=_text(r, "Name", "") or "",
            calendar=cals.get(cal_uid) if cal_uid not in (None, "-1") else None,
            kind="material" if _int(r, "Type", 1) == 0 else "labor",
            standard_rate=per_hour,
            cost_per_use=float(_text(r, "CostPerUse", "0") or 0),
        )

    # --- zadania: najpierw tworzymy je w kolejności pre-order
    stack: list = []                                   # (outline_level, uid)
    link_specs: list = []
    for el in task_els:
        uid = _text(el, "UID")
        level = _int(el, "OutlineLevel", 1)
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent = stack[-1][1] if stack else None
        fmt = _int(el, "DurationFormat", 7)
        if fmt >= 35:
            fmt -= 32
        ctype = _int(el, "ConstraintType", 0)
        cdate = parse_datetime(_text(el, "ConstraintDate"))
        constraint = CONSTRAINT_CODES[ctype] if 0 <= ctype < len(CONSTRAINT_CODES) else "ASAP"
        if constraint not in ("ASAP", "ALAP") and not cdate:
            warnings.append(f"zadanie {uid}: ograniczenie {constraint} bez daty, zamieniono na ASAP")
            constraint = "ASAP"
        if _text(el, "Manual") == "1":
            warnings.append(f"zadanie {uid}: planowanie ręczne nie jest obsługiwane")
        cal_uid = _text(el, "CalendarUID")
        t = p.add_task(
            uid, parse_duration(_text(el, "Duration")),
            calendar=cals.get(cal_uid) if cal_uid not in (None, "-1") else None,   # R-IMP-07
            constraint=constraint, date=cdate, name=_text(el, "Name", "") or "",
            parent=parent, elapsed=fmt in _ELAPSED_FORMATS and fmt not in _PERCENT_FORMATS,
            fixed_cost=float(_text(el, "FixedCost", "0") or 0),
            ignore_resource_calendar=_text(el, "IgnoreResourceCalendar") == "1",
        )
        if (_int(el, "ID") is not None):
            t.id = _int(el, "ID")
        stack.append((level, uid))
        for pl in el.findall("PredecessorLink"):
            link_specs.append((uid, pl))

    # --- powiązania (po utworzeniu wszystkich zadań)
    for uid, pl in link_specs:
        pred = _text(pl, "PredecessorUID")
        if pred not in p.tasks:
            warnings.append(f"zadanie {uid}: poprzednik {pred} nie istnieje (pominięto)")
            continue
        code = _int(pl, "Type", 1)
        lag_fmt = _int(pl, "LagFormat", 7)
        raw_lag = _int(pl, "LinkLag", 0) or 0
        if (lag_fmt in _PERCENT_FORMATS) and raw_lag:
            warnings.append(f"zadanie {uid}: lag procentowy nie jest obsługiwany (ustawiono 0)")
            lag, elapsed = 0, False
        else:
            lag, elapsed = _lag_ms(raw_lag, lag_fmt, mpd, mpw)
        p.tasks[uid].preds.append(Dep(pred, DEP_TYPES[code] if 0 <= code <= 3 else "FS", lag, elapsed))

    # --- przypisania (R-IMP-11: zasób 0 / -65535 = Unassigned = brak jawnego przypisania)
    for a in root.findall("Assignments/Assignment"):
        tuid, ruid = _text(a, "TaskUID"), _text(a, "ResourceUID")
        if tuid not in p.tasks or ruid in (None, "0", "-65535") or ruid not in p.resources:
            continue
        units = float(_text(a, "Units", "1") or 1)
        p.assign(tuid, ruid, units)
    return p
