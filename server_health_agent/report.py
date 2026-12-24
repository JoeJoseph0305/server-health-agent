"""Report formatters: Markdown for humans, JSON for machines/agents."""

from __future__ import annotations

import json

_STATUS_ICON = {"ok": "✅", "warn": "⚠️", "critical": "❌", "skipped": "⏭️"}


def format_json(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2)


def _escape_cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def format_markdown(report: dict) -> str:
    host = report.get("host", {})
    overall = report.get("overall_status", "ok")
    uptime = host.get("uptime_seconds")
    uptime_text = f"{uptime / 3600:.1f}h" if isinstance(uptime, (int, float)) else "unknown"

    lines = [
        "# Server Health Report",
        "",
        f"- **Overall:** {_STATUS_ICON.get(overall, '')} `{overall}`",
        f"- **Generated at:** {report.get('generated_at', '-')}",
        f"- **Hostname:** {host.get('hostname', '-')}",
        f"- **Platform:** {host.get('platform', '-')}",
        f"- **CPUs:** {host.get('cpu_count', '-')} · **Uptime:** {uptime_text} · "
        f"**Python:** {host.get('python', '-')}",
        "",
        "| Check | Status | Value | Message |",
        "| --- | --- | --- | --- |",
    ]
    for check in report.get("checks", []):
        status = check.get("status", "-")
        lines.append(
            "| {name} | {icon} {status} | {value} | {message} |".format(
                name=_escape_cell(check.get("name", "-")),
                icon=_STATUS_ICON.get(status, ""),
                status=_escape_cell(status),
                value=_escape_cell(check.get("value", "-")),
                message=_escape_cell(check.get("message", "-")),
            )
        )
    lines.append("")
    return "\n".join(lines)
