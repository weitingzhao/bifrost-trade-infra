"""window.py: bounds() must give whole Chicago days, with real offsets, for the git-log scanners.

Origin: 2026-12-04, scripts/laws/window.py had no tests (local 4090 trial, 11-station/I43).
"""
import datetime as dt
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location('window', pathlib.Path(__file__).with_name('window.py'))
window = importlib.util.module_from_spec(spec); spec.loader.exec_module(window)


class BoundsTest(unittest.TestCase):
    def test_seven_day_window_ending_on_explicit_end(self):
        since, until, _ = window.bounds(7, end='2026-11-20')
        self.assertEqual(since, '2026-11-14T00:00:00-06:00')
        self.assertEqual(until, '2026-11-21T00:00:00-06:00')

    def test_default_end_is_yesterday_in_chicago_for_a_given_now(self):
        now = dt.datetime(2026, 12, 4, 0, 30, tzinfo=window.CHICAGO)
        since, until, label = window.bounds(7, now=now)
        self.assertEqual(since, '2026-11-27T00:00:00-06:00')
        self.assertEqual(until, '2026-12-04T00:00:00-06:00')
        self.assertEqual(label, '2026-11-27..2026-12-03 America/Chicago')

    def test_default_end_uses_the_chicago_day_of_now_not_the_utc_one(self):
        now = dt.datetime(2026, 12, 4, 4, 30, tzinfo=dt.timezone.utc)
        _, until, label = window.bounds(7, now=now)
        self.assertEqual(until, '2026-12-03T00:00:00-06:00')
        self.assertEqual(label, '2026-11-26..2026-12-02 America/Chicago')

    def test_window_across_the_november_dst_change_starts_and_ends_at_chicago_midnight(self):
        since, until, _ = window.bounds(7, end='2026-11-01')
        self.assertEqual(since, '2026-10-26T00:00:00-05:00')
        self.assertEqual(until, '2026-11-02T00:00:00-06:00')

    def test_label_is_first_dot_dot_last_with_the_timezone(self):
        _, _, label = window.bounds(7, end='2026-11-01')
        self.assertEqual(label, '2026-10-26..2026-11-01 America/Chicago')


if __name__ == '__main__':
    unittest.main()
