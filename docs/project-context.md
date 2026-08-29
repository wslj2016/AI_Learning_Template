# Project Information

> 本文件是项目长期上下文模板，由 AI 与人工长期共同维护。只填写稳定事实，不记录一次性任务状态；任务状态见 `.ai/status.md` 与 `.ai/handoff.md`。

| 字段 | 内容 |
| ---- | ---- |
| 项目名称 | AI_Learning_Template |
| 项目类型 | Python 自动化（学习管理系统核心） |
| 版本 | 0.1.0（与 config/project.yaml 保持一致） |

# Project Goal

- 构建长期、可复用、可扩展的个人 AI Learning Assistant / Learning Management Template，形成 Goal → Learning Content → Daily Planning → Study / Practice → Review → Test → Evaluation → Mastery → Spaced Repetition → Progress Analysis → Next Plan 的长期闭环。
- 首批支持两个学习领域：日语（JLPT N2：词汇 / 汉字 / 语法 / 阅读 / 听力）与 LabVIEW（概念 / 模式 / VI / 练习 / 习题 / 项目任务），未来可扩展其他技术技能。
- 成功标准：连续使用 30 天后，用户可看到按间隔重复安排的复习节奏；每日学习量按当天可用时间与表现自动调节；Work PC / Home PC 双设备通过 Git 同步且无数据丢失。

# Background

- 个人在 Work PC 与 Home PC 两台电脑之间切换学习；日语 N3 未通过，重点提升词汇、汉字、语法、阅读与听力，需要间隔重复、主动回忆、每日测试、错题分析与自适应学习量。
- LabVIEW 是工作所需的新技能，需要 Understand → Follow Example → Reproduce → Modify → Independent Practice → Project Application 的学习管线，不能退化为单纯背单词。
- AI_Project_Template 提供了成熟的治理设计思想（七层治理、Task Lifecycle、Artifact Management、Quality Gate）。本工程是**独立的学习系统**，继承其治理设计思想，不是其项目实例，也不是简单复制后的修改版。

# Scope

## 包含什么

- 学习内容知识库（`content/`：日语五类、LabVIEW 六类）
- Append-only Event History（`history/`）与 State Projection（`state/`）
- SRS 记忆调度（可插拔算法；第一版简单算法，预留 SM-2 / FSRS）
- Daily Check-in + Adaptive Planner（Minimum / Standard / Deep、当天 Re-plan、Review Backlog 调节）
- 复习 / 测试 / 练习会话与错题记录
- 统计与弱项分析
- 本地提醒与调度入口（与 Planner 解耦）
- CLI
- Multi-device Git 同步（Work / Home 对等，无 Master）

## 不包含什么

- SQLite（第一版不使用）
- 云数据库 / 在线 API 作为基本学习流程的依赖（网络仅用于 Git 同步）
- AI_Project_Template 本体修改
- 移动端 / Web UI（后续）
- Anki 双向同步（后续）
- 语言发音自动评分（后续）

# Technology Stack

- 语言：Python 3.12
- 框架/库：pydantic（配置与模型）、pytest（测试）
- 存储：Git-tracked Human-readable Text Files（YAML / Markdown / CSV）；第一版无 SQLite
- 工具链：uv（依赖与虚拟环境管理）、Git（版本控制与同步）
- 运行平台：Windows 本地桌面（Work PC / Home PC）

# Domain Knowledge

- 行业知识：间隔重复（SM-2 / FSRS / 遗忘曲线）、主动回忆（Active Recall）、学习科学基本概念
- 专业术语：术语统一登记在 `docs/glossary.md`（学习系统与学习领域术语），新增术语先补充登记

# System Overview

- 学习内容知识库以 `content/` 文本文件维护；用户学习行为（Check-in、计划、复习、测试、练习、错题）以不可变事件追加到 `history/`；Projector 确定性投影出 `state/` 当前状态；SRS 引擎按可插拔算法调度复习；Daily Check-in + Adaptive Planner 生成可重规划的日计划；弱项与统计反馈调节次日学习量；提醒与调度解耦；两台 PC 通过 Git 对等同步。
- 模块级细节见 `docs/architecture.md`，本文档只描述长期稳定的总体认知。

# Architecture Principle

- 原则 1：分层设计、依赖单向（Interface → Application → Domain ← Infrastructure）。
- 原则 2：领域逻辑与基础设施解耦（时钟、存储、通知均通过 Port 抽象，可替换、可测试）。
- 原则 3：单一配置源（config/project.yaml 与用户设置 YAML）。
- 原则 4：Spec 驱动开发 + 治理门禁（七层治理模型）。
- 原则 5：Git-tracked Text Files 为 Source of Truth；History 不可变、State 派生可重建、History 优先。
- 原则 6：Multi-device 对等（无 Master）、Local-first / Offline-capable。

# Important Constraints

- 数据约束：第一版无 SQLite；文本文件为唯一事实来源；事件 Append-only、不静默覆盖；State 可重建；删除历史需要显式操作。
- 多设备约束：Work / Home 对等终端；稳定 UUID + device_id；不共同维护可变大型状态文件。
- 性能约束：每日计划生成与调度在秒级完成；单用户规模无性能压力。
- 兼容性约束：Windows 10/11 本地运行；Python 3.12；Git。
- 安全与合规约束：学习数据仅本地保存；提醒遵守用户配置的免打扰时段。

# External Dependencies

| 依赖 | 用途 | 版本或约束 |
| ---- | ---- | ---- |
| uv | 依赖与虚拟环境管理 | 最新稳定 |
| Python | 运行环境 | 3.12 |
| pytest | 测试框架 | 最新稳定 |
| Git | 版本控制与双设备同步 | 最新稳定 |

- 元数据与工具链版本以 `config/project.yaml` 为唯一来源。
- 包管理锁文件：`pyproject.toml` + `uv.lock`（Phase 2 创建）。

# Future Direction

- SQLite 作为可选 local index / cache（非唯一 Source of Truth）
- FSRS 全算法与参数优化
- Anki 导入/导出
- Web/移动端
- 提醒通道扩展（Windows Task Scheduler / 邮件 / Telegram / 移动推送）
- 语音练习与评分
- LabVIEW 实操任务闭环（提交 VI、自动验收）
- 可视化仪表盘、目标与激励体系
