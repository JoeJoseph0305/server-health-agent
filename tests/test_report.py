import json
import unittest

from server_health_agent.report import format_json, format_markdown

SAMPLE = {
    "generated_at": "2026-01-01T00:00:00+00:00",
    "host": {
        "hostname": "web-01",
        "platform": "Linux-6.8-x86_64",
        "python": "3.12.0",
        "cpu_count": 4,
        "uptime_seconds": 7200,
    },
    "overall_status": "warn",
    "checks": [
        {"name": "cpu_load", "status": "ok", "value": "10.0%", "message": "fine"},
        {"name": "disk", "status": "warn", "value": "85.0% used", "message": "getting full | really"},
        {"name": "docker", "status": "skipped", "value": "-", "message": "docker CLI not found in PATH"},
    ],
}


class FormatJsonTest(unittest.TestCase):
    def test_round_trip(self):
        parsed = json.loads(format_json(SAMPLE))
        self.assertEqual(parsed["overall_status"], "warn")
        self.assertEqual(len(parsed["checks"]), 3)
        self.assertEqual(parsed["checks"][1]["name"], "disk")


class FormatMarkdownTest(unittest.TestCase):
    def setUp(self):
        self.md = format_markdown(SAMPLE)

    def test_contains_overall_and_host(self):
        self.assertIn("`warn`", self.md)
        self.assertIn("web-01", self.md)

    def test_contains_each_check_row(self):
        for name in ("cpu_load", "disk", "docker"):
            self.assertIn(name, self.md)

    def test_pipe_is_escaped(self):
        self.assertIn("getting full \\| really", self.md)

    def test_table_header(self):
        self.assertIn("| Check | Status | Value | Message |", self.md)


if __name__ == "__main__":
    unittest.main()
