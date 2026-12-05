"""
Zapis Project -> MSPDI (XML). Służy do:
  * testu okrężnego (projekt -> XML -> import -> te same wyniki),
  * generowania sond do uruchomienia w prawdziwym ProjectLibre (scripts/make_probes.py).

Zapisuje tylko to, co silnik rozumie: kalendarze (tydzień + wyjątki), zadania z hierarchią, powiązania z lagiem,
ograniczenia, zasoby (stawka, koszt użycia, kalendarz), przypisania, koszt stały.
Każdy kalendarz jest zapisywany jako kalendarz BAZOWY (bez dziedziczenia), więc import odtwarza go dokładnie.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

from .project import CONSTRAINT_CODES, DEP_TYPES, Project, Task
from .workcalendar import DAY, H, MIN, Calendar, iso

_TYPE_CODE = {t: i for i, t in enumerate(DEP_TYPES)}      # FF=0, FS=1, SF=2, SS=3


def _hms(ms: int) -> str:
    ms %= DAY                                              # 24:00 zapisujemy jako 00:00 (R-IMP-02)
    return f"{ms // H:02d}:{(ms % H) // MIN:02d}:{(ms % MIN) // 1000:02d}"


def _times(ranges: list) -> str:
    return "".join(f"<WorkingTime><FromTime>{_hms(s)}</FromTime><ToTime>{_hms(e)}</ToTime></WorkingTime>"
                   for s, e in ranges)


def _duration(ms: int) -> str:
    total = int(round(ms / 1000))
    return f"PT{total // 3600}H{(total % 3600) // 60}M{total % 60}S"


def _calendar_xml(uid: int, cal: Calendar) -> str:
    out = [f"<Calendar><UID>{uid}</UID><Name>{escape(cal.name or f'Kalendarz {uid}')}</Name>"
           f"<IsBaseCalendar>1</IsBaseCalendar><BaseCalendarUID>-1</BaseCalendarUID><WeekDays>"]
    for d in range(7):                                     # DayType 1 = niedziela ... 7 = sobota
        r = cal.week.get(d, [])
        if r:
            out.append(f"<WeekDay><DayType>{d + 1}</DayType><DayWorking>1</DayWorking>"
                       f"<WorkingTimes>{_times(r)}</WorkingTimes></WeekDay>")
        else:
            out.append(f"<WeekDay><DayType>{d + 1}</DayType><DayWorking>0</DayWorking></WeekDay>")
    out.append("</WeekDays>")
    if cal.exceptions:
        out.append("<Exceptions>")
        for day in sorted(cal.exceptions):
            r = cal.exceptions[day]
            out.append("<Exception><EnteredByOccurrences>0</EnteredByOccurrences><TimePeriod>"
                       f"<FromDate>{iso(day)}</FromDate><ToDate>{iso(day + DAY - MIN)}</ToDate></TimePeriod>"
                       f"<DayWorking>{1 if r else 0}</DayWorking>"
                       + (f"<WorkingTimes>{_times(r)}</WorkingTimes>" if r else "") + "</Exception>")
        out.append("</Exceptions>")
    out.append("</Calendar>")
    return "".join(out)


def _ordered(project: Project) -> list:
    """Kolejność pre-order (rodzic, potem jego dzieci), jak w pliku MSPDI."""
    out: list = []

    def visit(t: Task):
        out.append(t)
        for c in t.children:
            visit(project.tasks[c])

    for t in project.tasks.values():
        if t.parent is None:
            visit(t)
    return out


def to_mspdi(project: Project, name: str = "plengine") -> str:
    cal_ids: dict = {}                                     # id(obiektu) -> uid

    def cal_uid(cal: Calendar) -> int:
        return cal_ids.setdefault(id(cal), len(cal_ids) + 1)

    order = _ordered(project)
    cals = {id(project.calendar): project.calendar}
    for t in order:
        if t.calendar is not None:
            cals[id(t.calendar)] = t.calendar
    for r in project.resources.values():
        if r.calendar is not None:
            cals[id(r.calendar)] = r.calendar
    cal_uid(project.calendar)
    for c in cals.values():
        cal_uid(c)

    x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
         '<Project xmlns="http://schemas.microsoft.com/project">',
         f"<Name>{escape(name)}</Name><Title>{escape(name)}</Title><ScheduleFromStart>1</ScheduleFromStart>",
         f"<StartDate>{iso(project.start)}</StartDate>",
         "<DefaultStartTime>08:00:00</DefaultStartTime><DefaultFinishTime>17:00:00</DefaultFinishTime>",
         "<MinutesPerDay>480</MinutesPerDay><MinutesPerWeek>2400</MinutesPerWeek><DaysPerMonth>20</DaysPerMonth>",
         f"<CalendarUID>{cal_uid(project.calendar)}</CalendarUID><Calendars>"]
    x += [_calendar_xml(cal_ids[i], c) for i, c in cals.items()]
    x.append("</Calendars><Tasks>")
    for n, t in enumerate(order, 1):
        x.append(f"<Task><UID>{escape(t.uid)}</UID><ID>{n}</ID><Name>{escape(t.name)}</Name>"
                 f"<OutlineLevel>{t.outline_level}</OutlineLevel>")
        if t.is_summary:
            x.append("<Summary>1</Summary>")
        else:
            x.append(f"<Duration>{_duration(t.duration)}</Duration>"
                     f"<DurationFormat>{8 if t.elapsed else 7}</DurationFormat>")
            x.append(f"<Milestone>{1 if t.duration == 0 else 0}</Milestone>")
        x.append(f"<ConstraintType>{CONSTRAINT_CODES.index(t.constraint)}</ConstraintType>")
        if t.constraint != "ASAP" and t.constraint_date:
            x.append(f"<ConstraintDate>{iso(t.constraint_date)}</ConstraintDate>")
        if t.calendar is not None:
            x.append(f"<CalendarUID>{cal_uid(t.calendar)}</CalendarUID>")
        if t.fixed_cost:
            x.append(f"<FixedCost>{t.fixed_cost}</FixedCost>")
        if t.ignore_resource_calendar:
            x.append("<IgnoreResourceCalendar>1</IgnoreResourceCalendar>")
        for d in t.preds:
            minutes = d.lag / MIN
            x.append(f"<PredecessorLink><PredecessorUID>{escape(d.pred)}</PredecessorUID>"
                     f"<Type>{_TYPE_CODE[d.type]}</Type><LinkLag>{int(round(minutes * 10))}</LinkLag>"
                     f"<LagFormat>{8 if d.elapsed else 7}</LagFormat></PredecessorLink>")
        x.append("</Task>")
    x.append("</Tasks><Resources>")
    for r in project.resources.values():
        x.append(f"<Resource><UID>{escape(r.uid)}</UID><Name>{escape(r.name or r.uid)}</Name>"
                 f"<Type>{0 if r.kind == 'material' else 1}</Type>"
                 f"<StandardRate>{r.standard_rate}</StandardRate><StandardRateFormat>2</StandardRateFormat>"
                 f"<CostPerUse>{r.cost_per_use}</CostPerUse>"
                 + (f"<CalendarUID>{cal_uid(r.calendar)}</CalendarUID>" if r.calendar is not None else "")
                 + "</Resource>")
    x.append("</Resources><Assignments>")
    n = 0
    for t in order:                                        # ta sama kolejność co zadania: zapis jest powtarzalny
        for a in t.assignments:
            if a.resource is None:
                continue
            n += 1
            x.append(f"<Assignment><UID>{n}</UID><TaskUID>{escape(t.uid)}</TaskUID>"
                     f"<ResourceUID>{escape(a.resource.uid)}</ResourceUID><Units>{a.units}</Units></Assignment>")
    x.append("</Assignments></Project>")
    return "\n".join(x)
