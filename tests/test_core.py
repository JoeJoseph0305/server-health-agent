import unittest

from server_health_agent.core import (
    Check,
    evaluate_percent,
    exit_code_for,
    overall_status,
    parse_meminfo,
)


class EvaluatePercentTest(unittest.TestCase):
    def test_below_warn_is_ok(self):
        self.assertEqual(evaluate_percent(79.9, 80, 95), "ok")

    def test_at_warn_is_warn(self):
        self.assertEqual(evaluate_percent(80, 80, 95), "warn")

    def test_between_is_warn(self):
        self.assertEqual(evaluate_percent(90, 80, 95), "warn")

    def test_at_critical_is_critical(self):
        self.assertEqual(evaluate_percent(95, 80, 95), "critical")

    def test_above_critical(self):
        self.assertEqual(evaluate_percent(150, 80, 100), "critical")


class OverallStatusTest(unittest.TestCase):
    def check(self, status):
        return Check("x", status, "-", "-")

    def test_all_ok(self):
        self.assertEqual(overall_status([self.check("ok"), self.check("ok")]), "ok")

    def test_warn_beats_ok(self):
        self.assertEqual(overall_status([self.check("ok"), self.check("warn")]), "warn")

    def test_critical_beats_warn(self):
        checks = [self.check("warn"), self.check("critical"), self.check("ok")]
        self.assertEqual(overall_status(checks), "critical")

    def test_skipped_is_ignored(self):
        self.assertEqual(overall_status([self.check("skipped"), self.check("ok")]), "ok")

    def test_all_skipped_is_ok(self):
        self.assertEqual(overall_status([self.check("skipped")]), "ok")

    def test_empty_is_ok(self):
        self.assertEqual(overall_status([]), "ok")


class ParseMeminfoTest(unittest.TestCase):
    def test_used_percent(self):
        text = "MemTotal:       1000 kB\nMemFree:         100 kB\nMemAvailable:    250 kB\n"
        self.assertAlmostEqual(parse_meminfo(text), 75.0)

    def test_missing_fields_returns_none(self):
        self.assertIsNone(parse_meminfo("MemFree: 100 kB\n"))

    def test_garbage_returns_none(self):
        self.assertIsNone(parse_meminfo("not meminfo at all"))


class ExitCodeTest(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(exit_code_for("ok"), 0)
        self.assertEqual(exit_code_for("warn"), 1)
        self.assertEqual(exit_code_for("critical"), 2)


if __name__ == "__main__":
    unittest.main()
