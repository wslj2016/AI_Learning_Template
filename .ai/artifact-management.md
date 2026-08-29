# Artifact Management Framework

## 1. Purpose

- 统一管理工程资料：需求、规格、设计、实现、测试、证据、发布与决策，提供唯一 Artifact 登记与追踪入口。
- 满足 AI 辅助开发中的资料追踪需求：任何 Artifact 可回答“从哪里来、由谁产生、对应哪个任务、证明什么、被谁确认”。

## 2. Architecture Position

Artifact Management 是 Cross-layer Governance Capability：

- 不新增 Layer，不改变本工程继承的七层治理模型。
- 不属于 Task Lifecycle，不属于 Quality Gate。
- 与 Task Lifecycle 平级：Task Lifecycle 管理活动（Task Instance 与状态流转），Artifact Management 管理资产（Artifact、Artifact ID 与 Traceability）。

关系：

- 七层治理模型：Artifact Management 在模型之上提供跨层能力，不构成第八层。
- Task Lifecycle：Artifact Management 与 Task Lifecycle 互相引用，但不包含关系；Task 可引用 Artifact，Artifact 可引用 Task。

## 3. Responsibility

负责：

- Artifact 类型管理
- Artifact ID 管理
- Origin 分类
- Directory Convention
- Traceability Matrix
- Artifact 状态管理

不负责：

- Governance Rule 定义
- Review Rule 定义
- Quality Gate 定义
- Build/Test 执行逻辑
- ADR 决策内容

## 4. Artifact Lifecycle

```text
Requirement
 ↓
Specification
 ↓
Design
 ↓
Implementation
 ↓
Test Specification
 ↓
Test Evidence
 ↓
Release
```

说明：

- Artifact Management 管理对象关系，不替代 Task Lifecycle。
- Implementation 是生命周期阶段，不创建 Artifact ID。

## 5. Artifact Type Definition

| Type | 定义 |
| --- | --- |
| REQ | Requirement |
| SPEC | Specification |
| DES | Design |
| TST | Test Specification |
| EVID | Test Evidence |
| REL | Release |
| ADR | Decision Document |

Artifact ID 格式：`<TYPE>-####`，四位序号从 `0001` 递增。

说明：

- Implementation 不创建 Artifact ID；源码通过 `TSK-####` + Git Commit + Path 追踪。
- `ADR-####` 是 Decision Document Identifier，指向 `docs/decisions/` 下的决策文档。
- `ADR-####` 与 `ADR-xxx`（Governance Rule Identifier，登记于 `.ai/governance-index.md`）属于完全不同命名空间。
- Artifact ID 不进入 `.ai/governance-index.md`。

## 6. Artifact Origin Classification

| Origin | 定义 |
| --- | --- |
| HUMAN | 人工输入或人工维护资料。 |
| AI | AI 生成或 AI 辅助生成资料。 |
| MIX | AI 生成初稿，人类 Review 维护。 |

说明：

- Origin 表示来源责任，不是质量状态。

## 7. Directory Convention

目录格式：`NN_TYPE_ORIGIN_DESCRIPTION`

示例：

```text
artifacts/
  01_REQ_HUMAN_Requirements/
  02_SPEC_AI_Specification/
  03_DES_AI_Design/
  04_IMPL_HUMAN_Source/
  05_TEST_MIX_TestSpecification/
  06_EVID_AI_TestEvidence/
  07_REL_MIX_Release/
  08_DEC_HUMAN_Decision/
```

说明：

- `artifacts/` 是注册和追踪入口。
- 不替代 `spec/`、`src/`、`tests/`、`build/`、`docs/decisions/` 的内容归属。

## 8. Traceability Matrix

由 `artifacts/INDEX.md` 维护。

字段：

| 字段 | 说明 |
| --- | --- |
| Artifact ID | Artifact 唯一标识 |
| Type | Artifact 类型 |
| Origin | 来源分类（HUMAN / AI / MIX） |
| Path | 内容位置 |
| Status | Artifact 状态 |
| Parent | 上游 Artifact |
| Child | 下游 Artifact |
| Task | 关联 Task Instance（TSK-####） |
| Evidence | 证据引用 |
| Human Confirm | 人工确认状态 |

示例链：

```text
REQ-0001
 ↓
SPEC-0001
 ↓
DES-0001
 ↓
TSK-0001
 ↓
TST-0001
 ↓
EVID-0001
 ↓
REL-0001
```

## 9. Relationship with Task Lifecycle

- Task 使用 `TSK-####` 引用 Artifact。

示例：

```text
TSK-0002 References:
- ADR-0005
- SPEC-xxxx
- DES-xxxx
```

说明：

- Task Lifecycle 管活动。
- Artifact Management 管资产。
- 两者互相引用，但不包含关系。

## 10. Relationship with Existing Governance

只引用，不复制规则正文：

- DOD-001：Closing 时确认 Artifact 完整性。
- REV-001：Review Scope 包含 Artifact。
- G-003：Artifact Reference Integrity。

本文件不重新定义这些规则。

## 11. Ownership

- Owner: `.ai/artifact-management.md`
- Artifact Management Framework 是 Artifact 相关规则唯一来源，其他文件只引用、不复制正文。
