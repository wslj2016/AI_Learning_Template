# Project Information

> 本文件是项目长期上下文模板，由 AI 与人工长期共同维护。只填写稳定事实，不记录一次性任务状态；任务状态见 `.ai/status.md` 与 `.ai/handoff.md`。

| 字段 | 内容 |
| ---- | ---- |
| 项目名称 | AI_Learning_Template |
| 项目类型 | Python 自动化（学习管理系统核心） |
| 版本 | 0.1.0（与 config/project.yaml 保持一致） |

# Project Goal

- 构建一个以间隔重复（艾宾浩斯遗忘曲线）为核心的个人学习管理系统模板。
- 自动生成每日学习计划，并根据复习/测试表现动态调整每日学习量。
- 首批支持两个学习领域：日语（词汇/汉字/语法）与 LabVIEW（概念/VI 模式/实践任务）。
- 成功标准：连续使用 30 天后，用户可看到按遗忘曲线安排的复习节奏，且每日学习量在用户可承受范围内自动调节。

# Background

- 个人同时学习日语与 LabVIEW，需要系统化的复习调度。
- 通用项目管理模板已存在（AI_Project_Template），需要在其治理框架上实例化一个学习领域应用。
- 艾宾浩斯遗忘曲线与间隔重复是成熟方法（SM-2 / FSRS），适合以可配置算法接入。

# Scope

## 包含什么

- 学习内容管理（日语、LabVIEW）
- SRS 记忆调度（艾宾浩斯间隔阶梯 + 简版 SM-2，预留 FSRS）
- 每日计划生成与动态负载调节
- 复习/测试会话与结果记录
- 本地提醒与调度入口
- CLI 与 SQLite 持久化

## 不包含什么

- 不包含 AI_Project_Template 本体修改
- 不包含多用户/云同步（后续）
- 不包含移动端/Web UI（后续）
- 不包含 Anki 双向同步（后续）
- 不包含语言发音自动评分（后续）

# Technology Stack

- 语言：Python 3.12
- 框架/库：pydantic（配置与模型）、pytest（测试）、SQLite（标准库 sqlite3）
- 工具链：uv（依赖与虚拟环境管理）
- 运行平台：Windows 本地（个人桌面）

# Domain Knowledge

- 行业知识：间隔重复（SM-2 / FSRS / 艾宾浩斯遗忘曲线）、学习科学基本概念
- 专业术语：术语统一登记在 docs/glossary.md，新增术语先补充登记

# System Overview

- AI_Learning_Template 是一个本地优先的个人学习系统：内容库保存日语与 LabVIEW 学习条目；SRS 引擎为每个条目维护记忆状态与下次复习时间；每日计划生成器把到期复习、新卡与实践任务编排为一份可执行的日计划；复习/测试结果写回日志并更新记忆状态；统计模块聚合表现，动态调节次日学习量；调度器与提醒负责每日触发与通知。
- 模块级细节见 `docs/architecture.md`，本文档只描述长期稳定的总体认知。

# Architecture Principle

- 原则 1：分层设计、依赖单向（Interface → Application → Domain ← Infrastructure）。
- 原则 2：领域逻辑与基础设施解耦（时钟、存储、通知均通过 Port 抽象，可替换、可测试）。
- 原则 3：单一配置源（config/project.yaml 与用户设置 YAML）。
- 原则 4：Spec 驱动开发 + 治理门禁（七层治理模型）。

# Important Constraints

- 数据约束：MVP 数据本地存储（SQLite），无外部服务依赖。
- 性能约束：每日计划生成与调度在秒级完成；单用户规模无性能压力。
- 兼容性约束：Windows 10/11 本地运行；Python 3.12。
- 安全与合规约束：学习数据仅本地保存；提醒遵守用户配置的免打扰时段。

# External Dependencies

| 依赖 | 用途 | 版本或约束 |
| ---- | ---- | ---- |
| uv | 依赖与虚拟环境管理 | 最新稳定 |
| Python | 运行环境 | 3.12 |
| pytest | 测试框架 | 最新稳定 |

- 元数据与工具链版本以 `config/project.yaml` 为唯一来源。
- 包管理锁文件：`pyproject.toml` + `uv.lock`（Phase 2 创建）。

# Future Direction

- FSRS 全算法与参数优化
- Anki 导入/导出
- Web/移动端与多设备同步
- 提醒通道扩展（邮件/Telegram/移动推送）
- 语音练习与评分
- LabVIEW 实操任务闭环（提交 VI、自动验收）
