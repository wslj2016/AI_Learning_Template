# LabVIEW 学习管理约定

## 职责区分

- `docs/labview/` = Learning Template 如何管理 LabVIEW 学习（内容创作约定、任务模板、证据要求、领域 profile 指引）。
- `content/labview/` = 真正的 LabVIEW 学习内容（concepts / patterns / vis / practices / exercises / projects）。

## 当前文件

| 文件 | 状态 | 说明 |
| --- | --- | --- |
| `ate-conventions.md` | 待确认 | 源自 AI_Project_Template 的工作项目 ATE 约定 |
| `hardware-abstraction.md` | 待确认 | 同上（硬件抽象层约定） |
| `vi-architecture.md` | 待确认 | 同上（VI 分层架构约定） |

## 调整方案（不删除重要资料）

上述三个文件性质上属于潜在 LabVIEW 学习素材（工作项目经验），不属于模板管理约定。建议：

1. 经用户确认后，将相关内容整理/迁移到 `content/labview/concepts/` 与 `content/labview/patterns/` 作为学习内容种子；
2. 或归档到保留区；
3. 在此之前保留原位，不删除、不移动。

领域模型与学习管线见 `docs/architecture.md` 10.2 节与 `.ai/profiles/labview-learning.md`。

## 知识分类（Phase 2.4 决策记录）

本课程内容按三类来源区分，避免把学习课程耦合到单一项目：

| 类别 | 去向 | 示例 |
| --- | --- | --- |
| 通用 LabVIEW 知识 | `content/labview/`（Stage 1–5） | 数据流、循环、Case、子 VI、状态机 |
| 测量/测试自动化知识 | `content/labview/`（Stage 6–7） | 仪器抽象、VISA 概念、限值判定、报告/追溯 |
| 项目特定 ATE 知识 | `docs/labview/` 原文档保留（候选参考） | ate-conventions、hardware-abstraction、vi-architecture |

原三个 ATE 文档不删除、不移动；其可复用概念（错误处理约定、硬件抽象思想）已提炼为 Core Content，但课程不依赖任何单项目细节。
