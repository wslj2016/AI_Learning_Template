"""Human-readable / JSON rendering for integrity reports."""

from __future__ import annotations

import json

from .models import IntegrityReport


def render_text(report: IntegrityReport, strict: bool = False) -> str:
    lines: list[str] = []
    if report.ok(strict=strict):
        lines.append("INTEGRITY OK")
    else:
        lines.append("INTEGRITY ISSUES FOUND")
    for check, status in report.checks.items():
        lines.append(f"  {check}: {status}")
    summary = report.summary()
    lines.append(
        f"summary: {summary['info']} info / {summary['warning']} warning / "
        f"{summary['error']} error / {summary['fatal']} fatal"
    )
    for issue in report.issues:
        if issue.severity in ("info", "warning"):
            continue
        lines.append(f"  [{issue.severity}] {issue.category}/{issue.entity_type} {issue.entity_id}: {issue.message}")
    return "\n".join(lines)


def render_json(report: IntegrityReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)
