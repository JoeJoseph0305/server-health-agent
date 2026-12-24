import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from server_health_agent.cli import main

REPO_ROOT = Path(__file__).resolve().parent.parent

# Thresholds high enough that load/memory/disk cannot trip on a test runner.
LENIENT = [
    "--disk-warn", "99.9", "--disk-critical", "100",
    "--mem-warn", "99.9", "--mem-critical", "100",
    "--load-warn", "10000", "--load-critical", "20000",
]


class CliMainTest(unittest.TestCase):
    def test_json_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.json"
            code = main(["--format", "json", "--path", tmp, "--output", str(out), *LENIENT])
            self.assertIn(code, (0, 1))  # docker/systemd may legitimately warn
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn(report["overall_status"], ("ok", "warn", "critical"))
            names = {c["name"] for c in report["checks"]}
            self.assertEqual(names, {"cpu_load", "memory", "disk", "docker", "systemd"})
            for check in report["checks"]:
                self.assertIn(check["status"], ("ok", "warn", "critical", "skipped"))

    def test_markdown_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.md"
            code = main(["--path", tmp, "--output", str(out), *LENIENT])
            self.assertIn(code, (0, 1))
            text = out.read_text(encoding="utf-8")
            self.assertIn("# Server Health Report", text)
            self.assertIn("cpu_load", text)

    def test_invalid_thresholds_exit_with_usage_error(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["--disk-warn", "95", "--disk-critical", "80"])
        self.assertEqual(ctx.exception.code, 2)


class CliSubprocessTest(unittest.TestCase):
    def test_python_dash_m_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, "-m", "server_health_agent",
                 "--format", "json", "--path", tmp, *LENIENT],
                cwd=REPO_ROOT, capture_output=True, text=True, timeout=60,
            )
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            report = json.loads(proc.stdout)
            self.assertIn("overall_status", report)
            self.assertIn("hostname", report["host"])


if __name__ == "__main__":
    unittest.main()
