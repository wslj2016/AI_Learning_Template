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
