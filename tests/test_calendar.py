import unittest

from plengine import Calendar, H, MIN, fmt, utc
from plengine.workcalendar import DAY, InvalidCalendarIntersection

MON = utc(2026, 3, 2)           # poniedziałek


def d(off, hh=0):
    return MON + off * DAY + hh * H


class AddTests(unittest.TestCase):
    """Przykłady z tabeli w rules-calendars.md (R-CAL-07), kalendarz Standard."""
    std = Calendar.standard()

    def check(self, got, exp):
        self.assertEqual(got, exp, f"{fmt(got)} != {fmt(exp)}")

    def test_table(self):
        s = self.std
        self.check(s.add(d(0, 8), 3 * H), d(0, 11))
        self.check(s.add(d(0, 8), 4 * H), d(0, 13))            # G-01
        self.check(s.add(d(0, 8), 5 * H), d(0, 14))
        self.check(s.add(d(0, 8), 8 * H, True), d(0, 17))
        self.check(s.add(d(0, 8), 8 * H, False), d(1, 8))
        self.check(s.add(d(4, 8), 40 * H, True), d(10, 17))    # pt 8:00 + 5 dni = czwartek
        self.check(s.add(d(0, 17), 1 * H), d(1, 9))
        self.check(s.add(d(0, 12) + 30 * MIN, 1 * H), d(0, 14))
        self.check(s.add(d(4, 17), 0, False), d(7, 8))
        self.check(s.add(d(4, 17), 0, True), d(4, 17))
        self.check(s.add(d(0, 17), -4 * H), d(0, 12))          # wstecz: 12:00

    def test_add_back(self):
        s = self.std
        self.check(s.add_back(d(0, 8), 0, True), d(-3, 17))    # poprzedni dzień roboczy, koniec
        self.check(s.add_back(d(0, 8), 0, False), d(0, 8))
        self.check(s.add_back(d(1, 17), 8 * H, False), d(1, 8))

    def test_zero_is_no_date(self):                            # G-08
        self.assertEqual(self.std.add(0, 5 * H), 0)
        self.assertEqual(self.std.compare(d(0, 8), 0), d(0, 8))

    def test_compare(self):
        s = self.std
        self.assertEqual(s.compare(d(4, 17), d(0, 8)), 40 * H)
        self.assertEqual(s.compare(d(0, 13), d(0, 8)), 4 * H)
        self.assertEqual(s.compare(d(0, 8), d(0, 13)), -4 * H)
        self.assertEqual(s.compare(d(1, 8), d(0, 17)), 0)

    def test_day_is_8h_in_24h_calendar(self):                  # G-20: "1d" = 8 h także w kalendarzu 24 h
        c = Calendar.twenty_four_hours()
        self.check(c.add(d(0, 0), 8 * H, True), d(0, 8))

    def test_holiday(self):
        c = Calendar.standard([d(1)])                          # wtorek wolny
        self.check(c.add(d(0, 8), 24 * H, True), d(3, 17))     # pn, śr, czw
        self.check(c.compare(d(3, 17), d(0, 8)), 24 * H)

    def test_holiday_with_shifted_key_is_ignored(self):        # G-02 / R-CAL-06: dokładna równość
        c = Calendar.standard([d(1) - 2 * H])
        self.check(c.add(d(0, 8), 24 * H, True), d(2, 17))     # wtorek liczy się jak zwykły dzień

    def test_intersection(self):
        a = Calendar.standard()
        b = Calendar.standard([d(1)])
        x = a.intersect(b)
        self.check(x.add(d(0, 8), 24 * H, True), d(3, 17))
        night = Calendar({d_: [(20 * H, 24 * H)] for d_ in range(7)})
        with self.assertRaises(InvalidCalendarIntersection):
            a.intersect(night)

    def test_adjust_inside(self):
        s = self.std
        sat = d(5, 10)
        self.check(s.adjust_inside(sat, True), d(4, 17))
        self.check(s.adjust_inside(sat, False), d(7, 8))
        self.check(s.adjust_inside(d(0, 10), True), d(0, 10))


if __name__ == "__main__":
    unittest.main()
