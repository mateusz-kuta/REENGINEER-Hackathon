"""
Kalendarz kontra NIEZALEŻNY wzorzec (tests/helpers.py: proste nakładanie przedziałów, bez żadnego kodu z silnika).
Losowe kalendarze (różne wzorce dni, święta, dni dodatkowo robocze, sobota robocza), losowe daty co do minuty.
Sprawdza: arytmetykę add / add_back / compare, monotoniczność, przecięcie kalendarzy.
"""
import random
import unittest

from plengine import Calendar
from plengine.workcalendar import DAY, H, MIN, day_of
from tests.helpers import MON, day_ranges, oracle_work, random_calendar

SEEDS = range(40)
PER_SEED = 60


def working_at(cal, t):
    day = day_of(t)
    return any(day + s <= t < day + e for s, e in day_ranges(cal, day))


def earliest_reaching(cal, d, dur):
    """Najwcześniejszy moment, w którym od d uzbierano dur pracy (wzorzec)."""
    if dur == 0:
        return d
    remaining, day = dur, day_of(d)
    while True:
        for s, e in day_ranges(cal, day):
            lo, hi = max(day + s, d), day + e
            if hi <= lo:
                continue
            if hi - lo >= remaining:
                return lo + remaining
            remaining -= hi - lo
        day += DAY


def next_work_start(cal, t):
    day = day_of(t)
    while True:
        for s, e in day_ranges(cal, day):
            if day + e > t:
                return max(day + s, t)
        day += DAY


def latest_reaching(cal, d, dur):
    """Najpóźniejszy moment r, od którego do d jest dokładnie dur pracy (wzorzec, wstecz)."""
    if dur == 0:
        return d
    remaining, day = dur, day_of(d)
    while True:
        for s, e in reversed(day_ranges(cal, day)):
            lo, hi = day + s, min(day + e, d)
            if hi <= lo:
                continue
            if hi - lo >= remaining:
                return hi - remaining
            remaining -= hi - lo
        day -= DAY


def prev_work_end(cal, t):
    day = day_of(t)
    while True:
        for s, e in reversed(day_ranges(cal, day)):
            if day + s < t:
                return min(day + e, t)
        day -= DAY


class CalendarVsOracle(unittest.TestCase):
    def cases(self):
        for seed in SEEDS:
            rng = random.Random(seed)
            cal = random_calendar(rng, f"seed{seed}", span_days=120)
            for _ in range(PER_SEED):
                d = day_of(MON) + 14 * DAY + rng.randint(0, 60 * 24 * 60) * MIN       # dowolna minuta
                dur = rng.choice([0, 0, MIN, 30 * MIN, H, 4 * H, 8 * H, 12 * H, 40 * H, 100 * H, rng.randint(1, 3000) * MIN])
                yield seed, cal, d, dur

    def test_add_forward_matches_oracle(self):
        for seed, cal, d, dur in self.cases():
            if dur == 0 and not working_at(cal, d):
                continue                      # krawędź: zero pracy zaczęte w czasie wolnym (zob. README)
            for us in (True, False):
                with self.subTest(seed=seed, d=d, dur=dur, us=us):
                    r = cal.add(d, dur, us)
                    self.assertEqual(oracle_work(cal, d, r), dur, "ilość pracy między d i wynikiem")
                    E = earliest_reaching(cal, d, dur)
                    N = next_work_start(cal, E)
                    self.assertIn(r, {E, N}, "wynik tylko na granicy: koniec zakresu albo początek następnego")
                    if E == N:
                        self.assertEqual(r, E)

    def test_add_forward_boundary_rules(self):
        """useSooner i przerwa obiadowa (R-CAL-07, G-01) na granicy: koniec zakresu -> początek następnego
        (przerwa wewnątrz dnia: zawsze), koniec dnia: useSooner=True zostaje, False idzie na następny dzień."""
        for seed, cal, d, dur in self.cases():
            if dur == 0:
                continue
            E = earliest_reaching(cal, d, dur)
            day = day_of(E)
            ends = [day + e for s, e in day_ranges(cal, day)]
            if E not in ends:
                continue
            is_last = E == ends[-1]
            N = next_work_start(cal, E)
            with self.subTest(seed=seed, d=d, dur=dur):
                if is_last:
                    self.assertEqual(cal.add(d, dur, True), E)
                    self.assertEqual(cal.add(d, dur, False), N)
                else:
                    self.assertEqual(cal.add(d, dur, True), N)
                    self.assertEqual(cal.add(d, dur, False), N)

    def test_add_backward_matches_oracle(self):
        for seed, cal, d, dur in self.cases():
            if dur == 0 and not working_at(cal, d - 1):
                continue
            for us in (True, False):
                with self.subTest(seed=seed, d=d, dur=dur, us=us):
                    r = cal.add_back(d, dur, us)
                    self.assertEqual(oracle_work(cal, r, d), dur)
                    E = latest_reaching(cal, d, dur)
                    N = prev_work_end(cal, E)
                    self.assertIn(r, {E, N})

    def test_add_negative_equals_add_back(self):
        for seed, cal, d, dur in self.cases():
            for us in (True, False):
                self.assertEqual(cal.add(d, -dur, us), cal.add_back(d, dur, us) if dur else cal.add(d, 0, us))

    def test_compare_matches_oracle(self):
        rng = random.Random(7)
        for seed in SEEDS:
            cal = random_calendar(random.Random(seed), span_days=120)
            for _ in range(PER_SEED):
                a = day_of(MON) + rng.randint(0, 90 * 24 * 60) * MIN
                b = day_of(MON) + rng.randint(0, 90 * 24 * 60) * MIN
                with self.subTest(seed=seed, a=a, b=b):
                    self.assertEqual(cal.compare(b, a), oracle_work(cal, a, b))

    def test_roundtrip_add_compare(self):
        for seed, cal, d, dur in self.cases():
            if dur == 0:
                continue
            for us in (True, False):
                r = cal.add(d, dur, us)
                self.assertEqual(cal.compare(r, d), dur, f"seed={seed} d={d} dur={dur} us={us}")

    def test_monotonic(self):
        rng = random.Random(3)
        for seed in SEEDS:
            cal = random_calendar(random.Random(seed))
            d = next_work_start(cal, day_of(MON) + rng.randint(0, 40 * 24 * 60) * MIN)   # start w czasie pracy
            prev = d
            for dur in range(0, 60 * H, 3 * H + 7 * MIN):
                r = cal.add(d, dur, True)
                self.assertGreaterEqual(r, prev, f"seed={seed} dur={dur}")
                prev = r

    def test_intersection(self):
        for seed in SEEDS:
            rng = random.Random(seed)
            a = random_calendar(rng, "a")
            b = random_calendar(rng, "b")
            try:
                x = a.intersect(b)
            except Exception as e:                                    # brak wspólnego czasu pracy
                self.assertEqual(type(e).__name__, "InvalidCalendarIntersection")
                continue
            lo, hi = day_of(MON), day_of(MON) + 90 * DAY
            expect = 0
            day = lo
            while day < hi:
                for s1, e1 in day_ranges(a, day):
                    for s2, e2 in day_ranges(b, day):
                        expect += max(0, min(e1, e2) - max(s1, s2))
                day += DAY
            self.assertEqual(oracle_work(x, lo, hi), expect, f"seed={seed}")


class CalendarEdges(unittest.TestCase):
    def test_zero_duration_from_nonworking_time_CHARACTERIZATION(self):
        """CHARAKTERYZACJA, NIE WERYFIKACJA: add(d, 0) zaczete w czasie wolnym.
        Silnik (krok 8 R-CAL-07: 'brak zakresu -> nastepny dzien') zwraca:
          * czas wolny wewnatrz dnia roboczego (czw 19:55): useSooner=True -> koniec zakresu tego dnia (16:00)
          * dzien wolny (sobota 10:00): useSooner=True -> KONIEC nastepnego dnia roboczego (pon 17:00), False -> pon 08:00
        Ta niespojnosc moze byc wierna oryginalowi albo bledem. Brak danych z ProjectLibre -> sonda w scripts/make_probes.py
        (milestone z SNET w sobote). Gdy dane przyjda, ten test trzeba zastapic prawdziwym oczekiwaniem."""
        cal = Calendar.standard()
        sat = MON + 5 * DAY + 10 * H
        self.assertEqual(cal.add(sat, 0, True), MON + 7 * DAY + 17 * H)
        self.assertEqual(cal.add(sat, 0, False), MON + 7 * DAY + 8 * H)
        thu_evening = MON + 3 * DAY + 19 * H + 55 * MIN
        self.assertEqual(cal.add(thu_evening, 0, True), MON + 3 * DAY + 17 * H)

    def test_empty_calendar_raises_not_hangs(self):
        cal = Calendar({d: [] for d in range(7)})
        with self.assertRaises(ValueError):
            cal.add(MON + 8 * H, 8 * H)

    def test_24h_calendar(self):
        cal = Calendar.twenty_four_hours()
        self.assertEqual(cal.add(MON, 30 * H, True), MON + 30 * H)
        self.assertEqual(cal.compare(MON + DAY, MON), 24 * H)

    def test_split_day_with_three_ranges(self):
        cal = Calendar({d: [(8 * H, 10 * H), (11 * H, 12 * H), (13 * H, 15 * H)] for d in range(1, 6)})
        # 3 h konczy sie na koncu drugiego zakresu (12:00) -> przerwa wewnatrz dnia -> poczatek trzeciego (13:00), G-01
        self.assertEqual(cal.add(MON + 8 * H, 3 * H, True), MON + 13 * H)
        self.assertEqual(cal.add(MON + 8 * H, 4 * H, True), MON + 14 * H)

    def test_exception_with_extra_working_day(self):
        sat = MON + 5 * DAY
        cal = Calendar.standard()
        cal = cal.with_exceptions({sat: [(9 * H, 13 * H)]})
        self.assertEqual(cal.add(sat, 4 * H, True), sat + 13 * H)
        self.assertEqual(cal.compare(sat + 13 * H, sat), 4 * H)


if __name__ == "__main__":
    unittest.main()
