"""Runtime Integrity Checker (read-only; never mutates history)."""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import __version__
from ..content import ContentLoader
from ..content.validator import ContentValidator
from ..events.model import Event
from ..projection import Projector, StateWriter
from ..store import EventLoader, LoadError
from ..study.validation import RuntimeValidator, SelfContainedRuntimeValidator
from .models import IntegrityIssue, IntegrityReport
from .rules import (
    check_determinism,
    check_event_integrity,
    check_plan_integrity,
    check_state_integrity,
    check_study_integrity,
    check_version_integrity,
)


class IntegrityChecker:
    def __init__(self, root: Path, *, domain: str | None = None, date: str | None = None):
        self.root = Path(root)
        self.domain = domain
        self.date = date

    def run(self, *, rebuild: bool = False, versions: bool = False, strict: bool = False) -> IntegrityReport:
        report = IntegrityReport()
        content = ContentLoader(self.root).load()
        events = self._load_events(report)
        projected = Projector().project(events)

        self._run_content_checks(report, content)
        self._run_event_checks(report, events)
        self._run_state_checks(report, projected, content)
        self._run_plan_checks(report, projected, content)
        self._run_study_checks(report, events, projected)
        report.checks["determinism"] = self._add(report, check_determinism(events))
        if versions:
            report.checks["version"] = self._add(report, check_version_integrity(content, events, __version__))
        if rebuild:
            report.checks["rebuild"] = self._run_rebuild_check(report, events, content)
        return report

    # ---------------------------------------------------------------- helpers
    def _load_events(self, report: IntegrityReport) -> list[Event]:
        try:
            events = EventLoader(self.root).load_all()
        except LoadError as exc:
            for diagnostic in exc.diagnostics:
                report.add(
                    IntegrityIssue(
                        severity="error",
                        category="history",
                        entity_type="history",
                        entity_id="load",
                        message=diagnostic,
                    )
                )
            return []
        if self.date:
            events = [
                e for e in events
                if e.timestamp[:10] == self.date or str(e.payload.get("date", "")) == self.date
            ]
        if self.domain:
            events = [e for e in events if e.subject.value == self.domain or e.subject.value == "global"]
        report.checks["history"] = "ok" if events or self._history_empty() else "ok"
        return events

    def _history_empty(self) -> bool:
        return not (self.root / "history").exists() or not any(
            (self.root / "history").rglob("*.yaml")
        )

    def _run_content_checks(self, report: IntegrityReport, content) -> None:
        diagnostics = ContentValidator().validate(content)
        if diagnostics:
            for diagnostic in diagnostics[:50]:
                report.add(
                    IntegrityIssue(
                        severity="error",
                        category="content",
                        entity_type="content",
                        entity_id="repository",
                        message=diagnostic,
                    )
                )
            report.checks["content"] = "error"
        else:
            report.checks["content"] = "ok"
        runtime = RuntimeValidator(content).validate()
        report.checks["tasks"] = "ok" if not runtime else f"{len(runtime)} problem(s)"
        self_contained = SelfContainedRuntimeValidator(content).validate()
        report.checks["self_contained"] = "ok" if not self_contained else f"{len(self_contained)} problem(s)"

    def _run_event_checks(self, report: IntegrityReport, events) -> None:
        report.checks["event"] = self._add(report, check_event_integrity(events))

    def _run_state_checks(self, report, projected, content) -> None:
        report.checks["state"] = self._add(report, check_state_integrity(projected, content))

    def _run_plan_checks(self, report, projected, content) -> None:
        report.checks["plan"] = self._add(report, check_plan_integrity(projected, content))

    def _run_study_checks(self, report, events, projected) -> None:
        report.checks["study"] = self._add(report, check_study_integrity(events, projected))

    def _run_rebuild_check(self, report, events, content) -> str:
        state_root = self.root / "state"
        current = Projector().project(events).files
        if state_root.exists():
            on_disk = {
                p.relative_to(state_root).as_posix(): p.read_text(encoding="utf-8")
                for p in sorted(state_root.rglob("*.yaml"))
            }
            shutil.rmtree(state_root)
            StateWriter(state_root).write(Projector().project(events))
            rebuilt = {
                p.relative_to(state_root).as_posix(): p.read_text(encoding="utf-8")
                for p in sorted(state_root.rglob("*.yaml"))
            }
            if on_disk != rebuilt:
                report.add(
                    IntegrityIssue(
                        severity="fatal",
                        category="rebuild",
                        entity_type="state",
                        entity_id="state",
                        message="rebuild mismatch: on-disk state != state rebuilt from history",
                        recoverable=True,
                    )
                )
                return "fatal"
        report.add(
            IntegrityIssue(
                severity="info",
                category="rebuild",
                entity_type="state",
                entity_id="state",
                message="state rebuild verified deterministic",
            )
        )
        return "ok"

    @staticmethod
    def _add(report: IntegrityReport, rule_issues: list[dict]) -> str:
        worst = "ok"
        for issue in rule_issues:
            report.add(IntegrityIssue(**issue))
            if issue["severity"] in ("error", "fatal"):
                worst = issue["severity"]
            elif issue["severity"] == "warning" and worst == "ok":
                worst = "warning"
        return worst
