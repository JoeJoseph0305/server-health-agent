"""Core health checks.

Every check returns a :class:`Check` with a stable ``name``, a ``status``
(``ok`` / ``warn`` / ``critical`` / ``skipped``), a human-readable ``value``
and a ``message``. Checks never raise for missing platform features: they
report ``skipped`` with the reason instead, so the tool is safe to run from
an AI agent or a cron job on any machine.
"""

from __future__ import annotations

import os
import platform
import shutil
import socket
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Iterable, Optional

STATUS_ORDER = {"ok": 0, "warn": 1, "critical": 2}
EXIT_CODES = {"ok": 0, "warn": 1, "critical": 2}


@dataclass
class Check:
    """Result of a single health check."""

    name: str
    status: str  # ok | warn | critical | skipped
    value: str
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_percent(value: float, warn: float, critical: float) -> str:
    """Map a percentage to a status using warn/critical thresholds."""
    if value >= critical:
        return "critical"
    if value >= warn:
        return "warn"
    return "ok"


def overall_status(checks: Iterable[Check]) -> str:
    """Worst non-skipped status; ``ok`` when everything was skipped."""
    worst = "ok"
    for check in checks:
        if check.status == "skipped":
            continue
        if STATUS_ORDER.get(check.status, 0) > STATUS_ORDER[worst]:
            worst = check.status
    return worst


def exit_code_for(status: str) -> int:
    return EXIT_CODES.get(status, 0)


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_load(warn: float, critical: float) -> Check:
    """1-minute load average normalized by CPU count, as a percentage."""
    try:
        load1, load5, load15 = os.getloadavg()
    except (AttributeError, OSError) as exc:  # e.g. Windows
        return Check("cpu_load", "skipped", "-", f"load average unavailable: {exc}")
    cpus = os.cpu_count() or 1
    percent = load1 / cpus * 100
    status = evaluate_percent(percent, warn, critical)
    return Check(
        "cpu_load",
        status,
        f"{percent:.1f}% (load {load1:.2f}/{load5:.2f}/{load15:.2f}, {cpus} CPUs)",
        f"1m load is {percent:.1f}% of capacity (warn>={warn:g}%, critical>={critical:g}%)",
    )


def parse_meminfo(text: str) -> Optional[float]:
    """Return used-memory percentage from /proc/meminfo content, or None."""
    fields = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            fields[key.strip()] = int(parts[0])
    total = fields.get("MemTotal")
    available = fields.get("MemAvailable")
    if not total or available is None:
        return None
    return (total - available) / total * 100


def check_memory(warn: float, critical: float, meminfo_path: str = "/proc/meminfo") -> Check:
    try:
        with open(meminfo_path, encoding="utf-8") as fh:
            percent = parse_meminfo(fh.read())
    except OSError as exc:
        return Check("memory", "skipped", "-", f"cannot read {meminfo_path}: {exc.strerror or exc}")
    if percent is None:
        return Check("memory", "skipped", "-", "MemTotal/MemAvailable not found in meminfo")
    status = evaluate_percent(percent, warn, critical)
    return Check(
        "memory",
        status,
        f"{percent:.1f}% used",
        f"memory usage {percent:.1f}% (warn>={warn:g}%, critical>={critical:g}%)",
    )


def check_disk(path: str, warn: float, critical: float) -> Check:
    try:
        usage = shutil.disk_usage(path)
    except OSError as exc:
        return Check("disk", "skipped", "-", f"cannot stat {path}: {exc.strerror or exc}")
    percent = usage.used / usage.total * 100 if usage.total else 0.0
    status = evaluate_percent(percent, warn, critical)
    gib = 1024 ** 3
    return Check(
        "disk",
        status,
        f"{percent:.1f}% used ({usage.used / gib:.1f}/{usage.total / gib:.1f} GiB on {path})",
        f"disk usage {percent:.1f}% (warn>={warn:g}%, critical>={critical:g}%)",
    )


def _run(cmd: list[str], timeout: float = 5.0) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)


def check_docker() -> Check:
    if shutil.which("docker") is None:
        return Check("docker", "skipped", "-", "docker CLI not found in PATH")
    try:
        proc = _run(["docker", "ps", "--format", "{{.Names}}\t{{.Status}}"])
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Check("docker", "skipped", "-", f"docker ps failed to run: {exc}")
    if proc.returncode != 0:
        reason = (proc.stderr or proc.stdout).strip().splitlines()
        detail = reason[0] if reason else f"exit {proc.returncode}"
        return Check("docker", "skipped", "-", f"docker ps unavailable: {detail}")
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    unhealthy = [line.split("\t")[0] for line in lines if "unhealthy" in line.lower()]
    if unhealthy:
        return Check(
            "docker", "warn", f"{len(lines)} running, {len(unhealthy)} unhealthy",
            f"unhealthy containers: {', '.join(unhealthy)}",
        )
    return Check("docker", "ok", f"{len(lines)} running", "all running containers look healthy")


def check_systemd() -> Check:
    if shutil.which("systemctl") is None:
        return Check("systemd", "skipped", "-", "systemctl not found in PATH")
    try:
        proc = _run(["systemctl", "--failed", "--no-legend", "--plain"])
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Check("systemd", "skipped", "-", f"systemctl failed to run: {exc}")
    if proc.returncode != 0:
        reason = (proc.stderr or proc.stdout).strip().splitlines()
        detail = reason[0] if reason else f"exit {proc.returncode}"
        return Check("systemd", "skipped", "-", f"systemctl unavailable: {detail}")
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if lines:
        units = [line.split()[0] for line in lines]
        return Check(
            "systemd", "warn", f"{len(units)} failed unit(s)",
            f"failed units: {', '.join(units)}",
        )
    return Check("systemd", "ok", "0 failed units", "no failed systemd units")


# ---------------------------------------------------------------------------
# Host info + report assembly
# ---------------------------------------------------------------------------

def _uptime_seconds() -> Optional[float]:
    try:
        with open("/proc/uptime", encoding="utf-8") as fh:
            return float(fh.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def host_info() -> dict:
    uptime = _uptime_seconds()
    return {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "uptime_seconds": round(uptime) if uptime is not None else None,
    }


def collect_report(
    path: str = "/",
    disk_warn: float = 80.0,
    disk_critical: float = 95.0,
    mem_warn: float = 80.0,
    mem_critical: float = 95.0,
    load_warn: float = 80.0,
    load_critical: float = 100.0,
) -> dict:
    """Run all checks and return a JSON-serializable report dict."""
    checks = [
        check_load(load_warn, load_critical),
        check_memory(mem_warn, mem_critical),
        check_disk(path, disk_warn, disk_critical),
        check_docker(),
        check_systemd(),
    ]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "host": host_info(),
        "overall_status": overall_status(checks),
        "checks": [check.to_dict() for check in checks],
    }
