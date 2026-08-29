# Artifact Registry & Traceability Matrix

- 规则来源：`.ai/artifact-management.md`
- 本文件是 Artifact Registry 与 Traceability Matrix。

## Artifact Registry

| Artifact ID | Type | Origin | Path | Status | Parent | Child | Task | Evidence | Human Confirm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-0001 | REQ | HUMAN | docs/project-context.md + spec/0001-project-spec.md | Review | - | SPEC-0001 | TSK-0001 | 待登记 | 是（2026-08-29） |
| SPEC-0001 | SPEC | AI | spec/0001-project-spec.md | Review | REQ-0001 | ADR-0001 | TSK-0001 | 待登记 | 是（2026-08-29） |
| DES-0001 | DES | AI | docs/architecture.md + docs/system-boundary.md | Review | SPEC-0001 | ADR-0001 | TSK-0001 | 待登记 | 是（2026-08-29） |
| ADR-0001 | ADR | MIX | docs/decisions/0001-learning-template-architecture.md | Accepted | SPEC-0001 | - | TSK-0002 | governance/health/encoding 检查通过 | 是（2026-08-29） |
| DES-0002 | DES | AI | docs/learning-data-model.md + docs/event-schema.md + docs/state-projection.md + docs/data-lifecycle.md | Draft | ADR-0001 | - | TSK-0003 | governance/health/encoding 检查通过 | 待确认 |
| EVID-0001 | EVID | AI | build/last-build.json + build/last-test.json（pytest 56 passed） | Passed | DES-0002 | - | TSK-0004 | 真实命令输出 | 待确认 |
| DES-0003 | DES | AI | docs/content-system.md + content/**（2 curriculum / 44 items / 12 tasks） | Draft | ADR-0001 | - | TSK-0005 | validate-content + pytest 77 passed | 待确认 |
| EVID-0002 | EVID | AI | validate-content + content-stats + pytest 86 passed（2 curriculum / 178 items / 21 tasks） | Passed | DES-0003 | - | TSK-0006 | 真实命令输出 | 待确认 |
| DES-0004 | DES | AI | docs/review-system.md | Draft | ADR-0001 | - | TSK-0007 | pytest 115 passed + CLI smoke | 待确认 |
| EVID-0003 | EVID | AI | pytest 115 passed（SRS/Due/Candidate/Mistake/JP/LV/Rebuild/Multi-device/CLI） | Passed | DES-0004 | - | TSK-0007 | 真实命令输出 | 待确认 |
| DES-0005 | DES | AI | docs/planner-system.md | Draft | ADR-0001 | - | TSK-0008 | pytest 139 passed + CLI smoke | 待确认 |
| EVID-0004 | EVID | AI | pytest 139 passed（Planner/Check-in/AvailableTime/Replan/CLI） | Passed | DES-0005 | - | TSK-0008 | 真实命令输出 | 待确认 |
| DES-0006 | DES | AI | docs/study-runtime.md | Draft | ADR-0001 | - | TSK-0009 | pytest 159 passed + validate-runtime 21/21 | 待确认 |
| EVID-0005 | EVID | AI | pytest 159 passed（Study/JP E2E/LV E2E/User Journey/Rebuild/Multi-device） | Passed | DES-0006 | - | TSK-0009 | 真实命令输出 | 待确认 |
| EVID-0006 | EVID | AI | pytest 176 passed + validate-self-contained-runtime 21/21 + content-stats --quality | Passed | DES-0006 | - | TSK-0010 | 真实命令输出 | 待确认 |
| DES-0007 | DES | AI | docs/progress-system.md | Draft | ADR-0001 | - | TSK-0011 | pytest 193 passed + validate-progress | 待确认 |
| EVID-0007 | EVID | AI | pytest 193 passed（Progress/Activity/Streak/Summary/Determinism/Rebuild/Multi-device/Empty） | Passed | DES-0007 | - | TSK-0011 | 真实命令输出 | 待确认 |
| DES-0008 | DES | AI | docs/runtime-integrity.md | Draft | ADR-0001 | - | TSK-0012 | pytest 212 passed + integrity/doctor | 待确认 |
| EVID-0008 | EVID | AI | pytest 212 passed（Integrity/Doctor/Crash/Plan Lifecycle/30-day/Multi-device Long-run） | Passed | DES-0008 | - | TSK-0012 | 真实命令输出 | 待确认 |
| DES-0009 | DES | AI | docs/runtime-contract.md + docs/releases/ + VERSION | Review | ADR-0001 | - | TSK-0013 | pytest 220 passed + 全部 validation | 待确认 |
| EVID-0009 | EVID | AI | pytest 220 passed（Release Entry / Exit Codes / JSON / Release Gate） | Passed | DES-0009 | - | TSK-0013 | 真实命令输出 | 待确认 |

## Traceability Matrix

```text
REQ-0001
 ↓
SPEC-0001
 ↓
DES-0001
 ↓
ADR-0001
 ↓
DES-0002
 ↓
EVID-0001
 ↓
DES-0003
 ↓
EVID-0002
 ↓
DES-0004
 ↓
EVID-0003
 ↓
DES-0005
 ↓
EVID-0004
 ↓
DES-0006
 ↓
EVID-0005
 ↓
EVID-0006
 ↓
DES-0007
 ↓
EVID-0007
 ↓
DES-0008
 ↓
EVID-0008
 ↓
DES-0009
 ↓
EVID-0009
```

- `TSK-####` 是 Task Instance 引用，不是 Artifact ID。
