# AI_Learning_Template

面向个人的 AI 辅助学习管理系统模板：长期、可复用、可扩展的个人 AI Learning Assistant / Learning Management Template。以间隔重复（Spaced Repetition）与主动回忆为核心，通过 Daily Check-in 与自适应计划生成每日学习计划，并根据复习与测试表现动态调整学习量。首批接入两个学习领域：日语（JLPT N2）与 LabVIEW。

## 与 AI_Project_Template 的关系

本工程是**独立的学习系统**，继承 `E:\VMWare_Share\CodexWorkspace\AI_Project_Template` 的治理设计思想：

- 七层治理模型（Entry / Convention / Review / Quality Gate / Execution / Record / Closing）、Task Lifecycle 与 Artifact Management。
- 绑定实现语言 profile：`python-automation`（uv + Python 3.12 + pytest）。
- 新增学习领域架构与领域 profile：日语学习、LabVIEW 学习。

它不是 AI_Project_Template 的项目实例，也不是简单复制后的修改版。

## 架构要点

- Git-tracked Text Files 是 Source of Truth：`content/`（知识本体）、`history/`（不可变事件）、`state/`（派生状态，可重建）。
- 第一版不使用 SQLite；未来仅允许作为可选 local index / cache。
- Multi-device 对等：Work PC / Home PC 通过 Git 同步，无 Master Device。
- Append-only Event History + State Projection。
- SRS 算法可插拔；Daily Check-in + Adaptive Planner（Minimum / Standard / Deep、当天 Re-plan）。
- Local-first / Offline-capable：无网络可学习、测试、记录、规划。

## 使用方式

1. 阅读 `AGENTS.md` 并按读取顺序恢复上下文。
2. 按 `spec/0001-project-spec.md` 确认 Project Definition。
3. 按 `docs/system-boundary.md` 确认系统边界。
4. 按 `docs/architecture.md` 了解整体架构（Content/History/State、Event Model、Projection、Multi-device、Planner）。
5. Phase 2.2 已完成 Event Store、Projector 与 CLI 基础设施（MVP 核心链路已可运行）。

## 基础设施 CLI

```text
uv run learning validate-event <file>             # 校验单个事件文件
uv run learning append-event <file> [--device]    # 校验并追加到 history/
uv run learning list-events [--type] [--date]     # 列出事件
uv run learning rebuild-state                     # 从 history/ 重建 state/
```

实现说明见 `docs/event-store.md` 与 `docs/projector.md`。

## 文档索引

- AI 入口：`AGENTS.md`
- 质量规则：`AI_REVIEW_RULES.md`
- 质量门：`AI_QUALITY_GATE.md`
- 项目定义：`docs/project-context.md`
- 系统边界：`docs/system-boundary.md`
- 架构：`docs/architecture.md`
- 数据模型：`docs/learning-data-model.md`
- 内容系统：`docs/content-system.md`
- 事件契约：`docs/event-schema.md`
- 状态投影：`docs/state-projection.md`
- 复习系统：`docs/review-system.md`
- 计划系统：`docs/planner-system.md`
- 数据生命周期与追踪：`docs/data-lifecycle.md`
- Runtime Contract：`docs/runtime-contract.md`
- Release Notes：`docs/releases/`
- 决策记录：`docs/decisions/`
- 术语表：`docs/glossary.md`
- LabVIEW 学习管理约定：`docs/labview/README.md`
- Spec：`spec/`
- Artifact Registry：`artifacts/`
- 领域 Profile：`.ai/profiles/`

Phase 2.3/2.4 已建立并扩充 Self-Contained Curriculum：`content/japanese/`（133 条目 / 9 模块 / 9 任务）与 `content/labview/`（45 条目 / 8 模块 / 12 任务）各含完整课程链（Goal → Curriculum → Syllabus → Content → Task），外部材料仅为可选旁路；`uv run learning validate-content` / `content-stats` / `validate-independence` 提供内容质量校验与统计。

Phase 2.5 已实现 Review / SRS 引擎与错题恢复：`uv run learning review-due` / `review-item` / `review-mistakes` / `review-stats`（SimpleSRS，兼容 Phase 2.2 的 0–5 grade 量表，可重建、领域无关）。

Phase 2.6 已实现 Daily Check-in 与自适应 Planner：`learning checkin` / `plan` / `plan-show` / `plan-explain` / `plan-replan`（确定性评分、前置约束、Minimum/Standard/Deep、plan_created/plan_replanned 事件、planned ≠ completed）。

Phase 2.7 已实现 Runtime Learning Loop：`learning study start/complete/result/skip`、`today`、`progress`、`validate-runtime`（PlanItem → Task → Content → 既有 Event → History → State → Review/Weakness → 下次 Planner）。

Phase 2.8 已完成 User Journey / Content / Planner / Study UX Audit：`validate-self-contained-runtime`（21/21 无需外部材料）、`content-stats --quality`（确定性质量报告）、Runtime Acceptance Tests（JP40 / LV60 / 错题恢复 / 技能恢复 / Replan / 跨日 / Multi-device）。

Phase 2.9 已实现 Progress Intelligence：`learning progress`（Overall/Domain/Module/Item）、`summary --days 7`、`progress-stats`、`validate-progress`、`today`/`study start` UX 增强（完成率 ≠ 掌握、Activity、Streak 均从 History+State 派生）。

Phase 2.10 已实现 Production Readiness：`learning integrity`（Event/History/State/Plan/Study/Version/Rebuild 检查）、`learning doctor`（Runtime Health）、重复完成保护、友好错误、30 天长跑模拟与多设备长跑测试。

Phase 2.11 已发布 **v0.1.0 Baseline**：Runtime Contract（`docs/runtime-contract.md`）、Release Notes（`docs/releases/v0.1.0.md`）、Exit Code / JSON 契约、环境安装与首次运行指南。

> 声明：Japanese 为 N2-oriented 自包含课程，不声称覆盖官方 JLPT N2 全部词汇/语法；LabVIEW 为面向测量/测试工作场景的 Core Curriculum。

## Quick Start

```text
# 1. 查看课程
learning list-curriculum

# 2. 记录今天可用时间
learning checkin --date 2026-08-30 --slots evening:40:u

# 3. 生成今天计划
learning plan --date 2026-08-30 --mode standard
learning today --date 2026-08-30

# 4. 开始任务（输出学习内容/练习/完成标准）
learning study start <plan_item_id>

# 5. 完成任务
learning study complete <plan_item_id> --session <session_id> --result correct

# 6. 查看结果与进度
learning study result <session_id>
learning progress --date 2026-08-30

# 7. 生成下一次计划
learning plan --date 2026-08-31
```

用户无需理解 YAML / Event / UUID / State；所有学习材料由 content/ 自包含提供。

## 环境要求与安装

- Python **3.12**；依赖管理 **uv**（首次运行 `python -m pip install uv` 或按官方方式安装）。

```text
# 安装依赖（生成 .venv 与 uv.lock）
uv sync

# 查看版本与帮助
uv run learning --version
uv run learning --help

# 运行测试
uv run pytest -q

# 快速健康检查
uv run learning doctor
```

## 第一次运行

### 日语（今晚 40 分钟）

```text
uv run learning checkin --date <今天> --slots evening:40:u
uv run learning plan --date <今天> --mode standard
uv run learning today --date <今天>
uv run learning study start <plan_item_id>
uv run learning study complete <plan_item_id> --session <session_id> --result correct
uv run learning progress --date <今天>
```

### LabVIEW（今晚 60 分钟）

```text
uv run learning checkin --date <今天> --slots evening:60:c
uv run learning plan --date <今天> --mode deep
uv run learning today --date <今天>
uv run learning study start <plan_item_id>
uv run learning study complete <plan_item_id> --session <session_id> --result pass
uv run learning progress --domain labview --date <今天>
```

## 进度与错题

```text
uv run learning progress [--domain japanese|labview] [--module <module_id>] [--explain <item>]
uv run learning summary --days 7
uv run learning review-mistakes
uv run learning progress --explain <item_id|slug>
```

完成率 ≠ 掌握度：`progress` 同时显示 completed 与 mastered；弱项、到期/逾期复习均从 History + State 派生。

## 系统健康

```text
uv run learning doctor                # Runtime Health（HEALTHY / DEGRADED）
uv run learning integrity             # Event/History/State/Plan/Study 一致性
uv run learning integrity --rebuild   # 删除 state 后重建并比对（确定性）
uv run learning integrity --versions  # 版本兼容性
```

## 版本

- 当前版本：`0.1.0`（`VERSION` / `uv run learning --version`）
- Runtime Contract：`docs/runtime-contract.md`
- Release Notes：`docs/releases/v0.1.0.md`
- 范围声明：Japanese 为 N2-oriented 自包含课程；LabVIEW 为测量/测试场景 Core Curriculum（不夸大覆盖度）。

## 目录结构

```text
AGENTS.md / README.md / .gitignore / .editorconfig
.github/workflows/       CI 模板
.ai/                     AI 工作记忆区与领域 profile
artifacts/               Artifact Registry 与 Traceability 入口
docs/                    长期知识库（项目定义、边界、架构、决策、质量状态、LabVIEW 管理约定）
spec/                    Spec 驱动开发
config/                  配置（project.yaml + learning.yaml）
content/                 学习知识本体（japanese / labview）
history/                 不可变事件（sessions / reviews / tests / mistakes / checkins / plans / imports）
state/                   派生状态（global / japanese / labview）
src/ tests/ scripts/     代码、测试、构建脚本（MVP 阶段填充）
tools/ third_party/ build/
```
