# 状态

- 项目：AI_Learning_Template（元数据以 `config/project.yaml` 为准）
- 语言 profile：python-automation
- 版本：0.1.0（见 `config/project.yaml`）

## 当前里程碑

Phase 1 + Architecture Decision Finalization + Phase 2.1 + Phase 2.2 + Phase 2.3 + Phase 2.4 + Phase 2.5 + Phase 2.6 + Phase 2.7 + Phase 2.8 + Phase 2.9 + Phase 2.10 + Phase 2.11（Productization & Release）已完成；ADR-0001 Accepted；等待用户确认后进入 Phase 2.12。

## 已完成

- Phase 0：Workspace 检查与 AI_Project_Template 只读分析（未修改原模板）。
- Phase 1：创建 AI_Learning_Template 工程骨架（继承治理设计思想）。
- Phase 1：Project Definition（`docs/project-context.md`、`spec/0001-project-spec.md`）。
- Phase 1：System Boundary（`docs/system-boundary.md`）。
- Phase 1：Architecture Design（`docs/architecture.md`、`docs/decisions/0001-learning-template-architecture.md`）。
- Architecture Finalization（TSK-0002）：按用户确认的最终架构修订架构/边界/Spec/ADR-0001（Accepted）；明确 content/history/state 职责、Event Model、State Projection、Multi-device 对等、第一版无 SQLite。
- Phase 2.1 数据契约设计（TSK-0003）：产出 `docs/learning-data-model.md`、`docs/event-schema.md`、`docs/state-projection.md`、`docs/data-lifecycle.md`；定义 Content/Japanese/LabVIEW 模型、Event Envelope 与 10 事件 payload 契约、确定性排序与文件布局、Schema Versioning、Mastery/Weakness/Review 投影、Planner/Check-in 模型与 Traceability。
- Phase 2.2 基础设施实现（TSK-0004）：`src/learning/`（events/store/projection/cli）；Event Store 原子追加与重复检测、Loader 严格诊断、确定性排序、7 类 State 投影、rebuild-state；CLI validate/append/list/rebuild；pytest 56 passed；build/test 报告 passed（原 2 个 Warning 已消除）。
- Phase 2.3 内容系统（TSK-0005）：Self-Contained Curriculum 原则落地；content 模块（Loader + Schema/Semantic Validator + 5 个 CLI 命令）；Japanese JLPT N2 课程（30 条目）与 LabVIEW Core 课程（14 条目）共 12 个 Learning Tasks；外部材料仅元数据；pytest 77 passed。
- Phase 2.4 课程扩充与内容完成（TSK-0006）：Japanese 133 条目 / 9 模块 / 9 任务；LabVIEW 45 条目 / 8 模块 / 12 任务；内容质量基础设施（stats、validate-independence、DAG/覆盖/深度校验、target_level、transcript_only、语法对比组）；pytest 86 passed。
- Phase 2.5 复习系统（TSK-0007）：SimpleSRS 正式化（保留 simple_ladder、grade 0–5 兼容语义、Hard 软重置）；ReviewState 扩展（domain/last_grade/计数/next_review_reason）；Review Engine（Candidate 类型/Priority 公式/确定性排序/领域无关）；Mistake Recovery；review CLI×4；docs/review-system.md；pytest 115 passed。
- Phase 2.6 计划系统（TSK-0008）：Daily Check-in（checkin CLI）与 AvailableTime（certain/uncertain/budget/buffer 0.9）；Planner 引擎（候选/确定性评分/前置/三模式/时间预算/PlanItem/Rationale）；plan_created/plan_replanned 事件；planner CLI×5；docs/planner-system.md；pytest 139 passed。
- Phase 2.7 运行时学习闭环（TSK-0009）：study 模块（resolver/engine/validation）；PlanItem→Task→Content 解析与完整上下文输出；Session + 既有 Event 映射（review/test/skill + study_session_completed）；result/today/progress；validate-runtime 21/21；JP/LV E2E 与 User Journey；pytest 159 passed。
- Phase 2.8 用户旅程与质量审计（TSK-0010）：validate-self-contained-runtime（21/21 无需外部材料）；content-stats --quality 报告；Runtime Acceptance Tests（JP40/LV60/恢复×2/Replan/跨日/Multi-device）；内容深度补齐（troubleshooting/common_confusion/example_sentences/vi 完成标准）；Planner backlog 解析修复；progress/today UX 增强；pytest 176 passed。
- Phase 2.9 Progress Intelligence（TSK-0011）：progress 模块（Overall/Domain/Module/Item、Activity、Streak、Summary、Explain、stats，全部由 History+State 派生）；CLI progress/summary/progress-stats/validate-progress；today/study start UX 增强（模块进度/条目历史）；docs/progress-system.md；pytest 193 passed。
- Phase 2.10 产品级稳定性（TSK-0012）：integrity 模块（models/checker/rules/report）；learning integrity（--domain/--date/--strict/--json/--rebuild/--versions）与 doctor；重复完成保护；友好错误 UX；30 天长跑模拟 + 多设备长跑 + 性能 smoke；docs/runtime-integrity.md；pytest 212 passed。
- Phase 2.11 产品化与发布基线（TSK-0013）：v0.1.0 Baseline（VERSION、docs/runtime-contract.md、docs/releases/v0.1.0.md）；CLI Exit Code 契约（0/1/2/3）与 --json（8 个命令）；README 环境安装/首次运行/进度/健康；Fresh Entry / Exit Codes / JSON 稳定性 / Release Gate 测试；pytest 220 passed。
- 领域 profile：`.ai/profiles/japanese-learning.md`、`.ai/profiles/labview-learning.md` 已按最终架构更新。
- 治理验证：governance-check 6 PASS；ai-health-check 0 failure、2 warning（见 `docs/quality-status.md`）；encoding-check 通过。

## 进行中

无（等待用户确认 Phase 2.11 结果）。

## 阻塞项

- 无（等待用户确认后进入 Phase 2.12）。

## 下一步

1. 用户确认 Phase 2.11 产品化与 v0.1.0 Baseline。
2. 用户确认后定义 Phase 2.12 范围（Reminder 最小实现 / 可视化仪表 / 更多内容）。
