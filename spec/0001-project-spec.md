# Spec-0001: AI_Learning_Template 项目定义

- 状态：Review
- 作者：Codex（初稿；架构决策已由用户确认）
- 日期：2026-08-29（更新：2026-08-29）

## 背景

个人同时学习日语（JLPT N2）与 LabVIEW，需要以间隔重复 / 主动回忆为核心的学习管理系统：自动生成每日计划、记录复习与测试结果、动态调节学习量，并在 Work PC / Home PC 之间通过 Git 对等同步。通用项目管理模板 AI_Project_Template 提供了治理设计思想；本工程是独立的学习系统，继承其治理思想而非其项目实例。

架构决策已确认并记录于 ADR-0001（Accepted）：第一版使用 Human-readable Text Files + Git 作为 Source of Truth；Learning History 为 Append-only Event Model；Current State 为可确定性重建的 Derived State；Multi-device 为对等 Git workflow；第一版不使用 SQLite。

## 需求

- REQ-0001：工程骨架与治理体系（独立学习系统，继承 AI_Project_Template 七层治理、Task Lifecycle、Artifact Management）。
- REQ-0002：学习内容知识库（`content/`；日语：词汇/汉字/语法/阅读/听力；LabVIEW：概念/模式/VI/练习/习题/项目任务；Markdown/CSV/YAML 导入）。
- REQ-0003：Append-only Event History（统一 Event Envelope、immutable、UUID + device_id、小文件命名）。
- REQ-0004：State Projection（确定性重建、History 优先、State 可删除重生成）。
- REQ-0005：SRS 记忆调度（可插拔算法；第一版简单算法；间隔配置化；预留 SM-2 / FSRS）。
- REQ-0006：Daily Check-in + Adaptive Planner（可用时间输入、Minimum/Standard/Deep 三档、当天 Re-plan、Review Backlog/测试结果/错误率调节学习量）。
- REQ-0007：复习/测试/练习会话与错题记录（测试真正影响 SRS、掌握度、次日计划与新卡量）。
- REQ-0008：统计与弱项分析（完成率/错误率/连续天数/弱项识别）。
- REQ-0009：本地提醒与调度（与 Planner 解耦；尊重免打扰时段）。
- REQ-0010：CLI（checkin / plan / review / test / practice / stats / import / remind）。
- REQ-0011：Multi-device Git 同步（Work/Home 对等、无 Master、不共同维护大型可变状态文件）。
- REQ-0012：Local-first / Offline-capable（无网络可学习、测试、记录、生成计划；网络仅用于 Git 同步）。
- REQ-0013：Self-Contained Curriculum（每个领域独立提供 Learning Goal → Curriculum → Syllabus → Learning Content → Learning Task 的最小课程链；不依赖 External Material 才能 validate / load / plan / execute）。
- REQ-0014：Content 校验与任务映射（Schema + Semantic 校验、item→task 引用完整性、Content/Curriculum 版本化、复用既有 Event Types）。

## 验收标准

- [x] Phase 1 + Architecture Decision Finalization：治理骨架、项目定义/边界/架构文档完成；ADR-0001 Accepted；governance-check 6 PASS；ai-health-check 无 FAIL（build/test 临时 Warning 已登记）。
- [ ] MVP：CLI 可完成内容导入、Check-in、计划（含 Re-plan）、复习、测试、练习、统计闭环（文本存储）。
- [ ] MVP：State 可由 History 确定性重建（删除 state 后重算一致）。
- [ ] MVP：双设备模拟合并（两个分支同时产生事件）无丢失、无状态冲突。
- [ ] MVP：SRS 算法接口支持至少两种实现并可切换（换算法 = 重投影）。
- [ ] MVP：Planner 支持三档模式与当天 Re-plan；Backlog / 错误率影响新卡量且受上下限约束。
- [ ] MVP：离线（无网络）可完成基本学习流程。
- [ ] MVP：Japanese 与 LabVIEW Core Curriculum 在无任何 External Material 时可验证、加载并可执行任务。
- [ ] MVP：Content → Task → Event → History → State 的 Japanese 与 LabVIEW 两条 E2E 学习闭环通过。

## 范围

- 包含：内容知识库、事件历史、状态投影、SRS、Check-in/自适应计划、复习/测试/练习、错题/弱项、统计、提醒、CLI、Multi-device Git 同步、Local-first。
- 不包含（MVP）：SQLite、云数据库/在线 API 依赖、移动/Web、Anki 双向同步、发音评分、LabVIEW 自动验收。

## 依赖与风险

- 依赖：AI_Project_Template 治理设计思想（只读引用，不修改原模板）；uv + Python 3.12；Git。
- 风险：事件 schema 演进需要版本管理；投影确定性需要严格事件字段约束；双设备合并依赖事件规范与文件命名；内容建设成本高；启发式参数需真实数据校准。
