# Artifact Registry & Traceability Matrix

- 规则来源：`.ai/artifact-management.md`
- 本文件是 Artifact Registry 与 Traceability Matrix。

## Artifact Registry

| Artifact ID | Type | Origin | Path | Status | Parent | Child | Task | Evidence | Human Confirm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-0001 | REQ | HUMAN | docs/project-context.md + spec/0001-project-spec.md | Draft | - | SPEC-0001 | TSK-0001 | 待登记 | 待确认 |
| SPEC-0001 | SPEC | AI | spec/0001-project-spec.md | Draft | REQ-0001 | DES-0001 | TSK-0001 | 待登记 | 待确认 |
| DES-0001 | DES | AI | docs/architecture.md + docs/system-boundary.md | Draft | SPEC-0001 | - | TSK-0001 | 待登记 | 待确认 |

## Traceability Matrix

```text
REQ-0001
 ↓
SPEC-0001
 ↓
DES-0001
```

- `TSK-####` 是 Task Instance 引用，不是 Artifact ID。
