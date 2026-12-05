"""
Kalendarz roboczy i arytmetyka czasu pracy (rules-calendars.md).

Wszystko tutaj liczy się w UTC (R-CAL-12). Data to int ms od epoki; 0 = "brak daty" (G-08).
Czas trwania to ms CZASU ROBOCZEGO. "1 dzień" = 8 h zawsze (R-CAL-02), niezależnie od kalendarza.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

MIN = 60_000
H = 3_600_000
DAY = 24 * H            # doba kalendarzowa (do liczenia północy UTC)
WORK_DAY = 8 * H        # "1 dzień" w czasie pracy
WORK_WEEK = 40 * H


def utc(y: int, m: int, d: int, hh: int = 0, mm: int = 0, ss: int = 0) -> int:
    return int(datetime(y, m, d, hh, mm, ss, tzinfo=timezone.utc).timestamp() * 1000)


def fmt(ms: int) -> str:
    """Czytelny zapis do logów: 'Mon 2026-03-02 08:00'."""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%a %Y-%m-%d %H:%M")


def iso(ms: int) -> str:
    """ISO bez strefy (tak jak w MSPDI): '2026-03-02T08:00:00'. 0 -> pusty napis."""
    if not ms:
        return ""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def day_of(ms: int) -> int:
    """Północ UTC danego dnia."""
    return ms - ms % DAY


def weekday_sun0(day_ms: int) -> int:
    """0 = niedziela ... 6 = sobota (R-CAL-03). 1970-01-01 to czwartek."""
    return (day_ms // DAY + 4) % 7


Ranges = list  # lista krotek (start, koniec) w ms od północy


class InvalidCalendarIntersection(ValueError):
    """Przecięcie kalendarzy nie ma czasu pracy (R-CAL-11)."""


def _intersect_ranges(a: Ranges, b: Ranges) -> Ranges:
    out = []
    for s1, e1 in a:
        for s2, e2 in b:
            s, e = max(s1, s2), min(e1, e2)
            if s < e:
                out.append((s, e))
    return sorted(out)


class Calendar:
    """Tydzień (7 dni) + wyjątki (święta). Wyjątek wygrywa z dniem tygodnia (R-CAL-06):
    dopasowanie jest po DOKŁADNEJ równości z północą UTC."""

    _LIMIT = 366 * 30    # bezpiecznik przed kalendarzem bez dni roboczych

    def __init__(self, week: dict, exceptions: Optional[dict] = None, name: str = ""):
        self.week = {d: list(week.get(d, [])) for d in range(7)}   # {0..6: [(s, e), ...]}
        self.exceptions = dict(exceptions or {})                    # {północ_UTC: [(s, e)...]} ([] = święto)
        self.name = name

    # ------------------------------------------------------------ fabryki
    @classmethod
    def standard(cls, holidays=(), name: str = "Standard") -> "Calendar":
        """pn–pt 8–12 i 13–17, weekend wolny (R-CAL-04). holidays: lista północy UTC."""
        day = [(8 * H, 12 * H), (13 * H, 17 * H)]
        week = {0: [], 6: []}
        for d in range(1, 6):
            week[d] = list(day)
        return cls(week, {h: [] for h in holidays}, name)

    @classmethod
    def twenty_four_hours(cls, name: str = "24h") -> "Calendar":
        return cls({d: [(0, 24 * H)] for d in range(7)}, {}, name)

    def with_exceptions(self, exceptions: dict, name: Optional[str] = None) -> "Calendar":
        merged = dict(self.exceptions)
        merged.update(exceptions)
        return Calendar(self.week, merged, name or self.name)

    # ------------------------------------------------------------ odczyt dnia
    def ranges(self, day: int) -> Ranges:
        if day in self.exceptions:
            return self.exceptions[day]
        return self.week.get(weekday_sun0(day), [])

    def work_of_day(self, day: int) -> int:
        return sum(e - s for s, e in self.ranges(day))

    def work_after(self, day: int, tod: int) -> int:
        """Ile pracy zostaje w dniu PO godzinie tod (ms od północy)."""
        return sum(max(0, e - max(s, tod)) for s, e in self.ranges(day))

    def work_before(self, day: int, tod: int) -> int:
        return self.work_of_day(day) - self.work_after(day, tod)

    def has_work(self) -> bool:
        return any(sum(e - s for s, e in r) > 0 for r in self.week.values())

    # ------------------------------------------------------------ godzina wyniku (krok 8 R-CAL-07)
    def _time_at_remaining_work(self, day: int, rest: int) -> Optional[int]:
        """Wprzód: zakresy OD KOŃCA dnia. Dlatego 4 h od 8:00 daje 13:00, a nie 12:00 (G-01)."""
        s = 0
        for a, b in reversed(self.ranges(day)):
            s += b - a
            if s >= rest:
                return a + (s - rest)
        return None

    def _time_at_work(self, day: int, rest: int) -> Optional[int]:
        """Wstecz: zakresy OD POCZĄTKU dnia. Dlatego −4 h od 17:00 daje 12:00."""
        s = 0
        for a, b in self.ranges(day):
            s += b - a
            if s >= rest:
                return b - (s - rest)
        return None

    # ------------------------------------------------------------ add (R-CAL-07)
    def _add_forward(self, date: int, dur: int, use_sooner: bool) -> int:
        day, tod = day_of(date), date % DAY
        rem = dur - self.work_after(day, tod)            # krok 5: reszta pierwszego dnia
        steps = 0
        while rem >= 0:                                  # krok 7: dni pojedynczo
            if rem == 0 and use_sooner:                  # forward == useSooner -> koniec dnia
                break
            day += DAY
            rem -= self.work_of_day(day)
            steps += 1
            if steps > self._LIMIT:
                raise ValueError(f"kalendarz '{self.name}' nie ma dni roboczych")
        rest = -rem
        while True:                                      # krok 8
            t = self._time_at_remaining_work(day, rest)
            if t is not None:
                return day + t
            day += DAY                                   # brak zakresu: następny dzień (jak w oryginale)

    def _add_backward(self, date: int, dur: int, use_sooner: bool) -> int:
        day, tod = day_of(date), date % DAY
        rem = dur - self.work_before(day, tod)
        steps = 0
        while rem >= 0:
            if rem == 0 and not use_sooner:              # forward(False) == useSooner
                break
            day -= DAY
            rem -= self.work_of_day(day)
            steps += 1
            if steps > self._LIMIT:
                raise ValueError(f"kalendarz '{self.name}' nie ma dni roboczych")
        rest = -rem
        while True:
            t = self._time_at_work(day, rest)
            if t is not None:
                return day + t
            day -= DAY

    def add(self, date: int, dur: int, use_sooner: bool = True) -> int:
        """Dodaj dur ms czasu roboczego (dur < 0 = wstecz). add(0, ...) = 0 (G-08).
        use_sooner decyduje WYŁĄCZNIE o wyniku leżącym dokładnie na granicy dnia roboczego."""
        if date == 0:
            return 0
        if dur >= 0:
            return self._add_forward(date, dur, use_sooner)
        return self._add_backward(date, -dur, use_sooner)

    def add_back(self, date: int, dur: int, use_sooner: bool = False) -> int:
        """Odejmij dur ms czasu roboczego. Przy dur = 0 kierunek to WSTECZ (krok 2 R-CAL-07).
        use_sooner=False: data na granicy dnia zostaje; True: koniec poprzedniego dnia roboczego."""
        if date == 0:
            return 0
        if dur >= 0:
            return self._add_backward(date, dur, use_sooner)
        return self._add_forward(date, -dur, use_sooner)

    # ------------------------------------------------------------ compare (R-CAL-08)
    def compare(self, later: int, earlier: int) -> int:
        """Praca (ms czasu roboczego) między datami; ujemna, gdy later < earlier."""
        if earlier == 0:
            return later                                  # G-08: wartość bez sensu, ale tak działa oryginał
        if later < earlier:
            return -self.compare(earlier, later)
        d1, d2 = day_of(earlier), day_of(later)
        if d1 == d2:
            return self.work_after(d1, earlier % DAY) - self.work_after(d2, later % DAY)
        total = self.work_after(d1, earlier % DAY)
        d = d1 + DAY
        while d < d2:
            total += self.work_of_day(d)
            d += DAY
        return total + self.work_before(d2, later % DAY)

    # ------------------------------------------------------------ adjustInsideCalendar (R-CAL-09)
    def adjust_inside(self, date: int, use_sooner: bool) -> int:
        if date == 0:
            return 0
        if use_sooner:
            return self.add(self.add(date, -MIN, True), MIN, True)
        return self.add(self.add(date, MIN, False), -MIN, False)

    # ------------------------------------------------------------ przecięcie (R-CAL-11)
    def intersect(self, other: "Calendar") -> "Calendar":
        week = {d: _intersect_ranges(self.week.get(d, []), other.week.get(d, [])) for d in range(7)}
        exc = {}
        for day in set(self.exceptions) | set(other.exceptions):
            exc[day] = _intersect_ranges(self.ranges(day), other.ranges(day))
        cal = Calendar(week, exc, f"{self.name}∩{other.name}")
        if not cal.has_work():
            raise InvalidCalendarIntersection(cal.name)
        return cal
