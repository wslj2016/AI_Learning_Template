# Quality Status

## 当前状态

Phase 1 / Architecture Decision Finalization / Phase 2.1 / Phase 2.2 / Phase 2.3 / Phase 2.4 / Phase 2.5 / Phase 2.6 / Phase 2.7 / Phase 2.8 / Phase 2.9 / Phase 2.10 / Phase 2.11 均已完成；ADR-0001 Accepted；等待用户确认后进入 Phase 2.12。

- Phase 2.1：4 份数据契约文档（learning-data-model / event-schema / state-projection / data-lifecycle）。
- Phase 2.2：Event Store + 确定性 Projector + CLI 已实现，`src/` 与 `tests/` 已有真实代码与测试。
- Phase 2.3：Self-Contained Curriculum 建立（Japanese JLPT N2 + LabVIEW Core，共 2 课程 / 44 条目 / 12 任务）；content 模块（Loader + Schema/Semantic Validator + CLI）实现；外部材料仅元数据、非前置。
- Phase 2.4：Curriculum 扩充与内容完成（Japanese 133 条目 / 9 模块 / 9 任务；LabVIEW 45 条目 / 8 模块 / 12 任务，共 178 条目 / 21 任务）；质量基础设施（stats、validate-independence、DAG/覆盖/深度校验、target_level、transcript-only、语法对比组）。
- Phase 2.5：Review / SRS 引擎与错题恢复（SimpleSRS 正式化、ReviewState 扩展、Review Candidate/Priority、review CLI×4、Mistake Recovery、docs/review-system.md）。
- Phase 2.6：Daily Check-in 与自适应 Planner（AvailableTime 规则、确定性评分/选择、Minimum/Standard/Deep、前置约束、plan_created/plan_replanned、planner CLI×5、docs/planner-system.md）。
- Phase 2.7：Runtime Learning Loop 与用户学习工作流（study 模块：Task 解析/Session/Event Mapping/Result/Daily Progress；study CLI×5 + today/progress/validate-runtime；会话事件可选 session_id 契约细化；docs/study-runtime.md）。
- Phase 2.8：User Journey / Content / Planner / Study UX Audit（validate-self-contained-runtime 21/21、content-stats --quality、Runtime Acceptance Tests、内容深度补齐：troubleshooting/common_confusion/example_sentences、Planner backlog 解析修复、progress UX 增强）。
- Phase 2.9：Progress Intelligence（progress 模块：Overall/Domain/Module/Item、Activity、Streak、Summary、Explain、progress-stats；CLI progress/summary/progress-stats/validate-progress；today/study UX 增强；docs/progress-system.md）。
- Phase 2.10：Production Readiness（integrity 模块：Event/History/State/Plan/Study/Version/Rebuild 检查；learning integrity/doctor；重复完成保护；友好错误；30 天模拟 + 多设备长跑；docs/runtime-integrity.md）。
- Phase 2.11：Productization & Release Readiness（v0.1.0 Baseline：docs/runtime-contract.md、VERSION、docs/releases/v0.1.0.md；CLI Exit Code 0/1/2/3 契约；--json 覆盖 8 个机器命令；README 环境/首次运行/进度/健康；Fresh Entry/Exit Codes/JSON/Release Gate 测试）。

## 阶段临时 Warning（已消除）

`report.build` 与 `report.test` 缺失警告已在 Phase 2.2 消除：`build/last-build.json` 与 `build/last-test.json` 状态均为 `passed`（uv sync + compileall；pytest 56 passed）。

说明：本工程是独立学习系统，继承 AI_Project_Template 治理设计思想；模板例外已全部移除。上述两项属于 Phase 1/架构定稿阶段状态，进入 Phase 3 前必须消除。

## 已配置项

- language_profile：python-automation（`config/project.yaml`）
- 治理骨架：七层治理模型、Task Lifecycle、Artifact Management
- 架构基线：ADR-0001 Accepted（Text Files + Git、Event History、Derived State、Multi-device 对等、第一版无 SQLite）
- 数据契约基线：`docs/event-schema.md` v1（Event Envelope + 10 事件类型 payload 契约、文件布局、Schema Versioning）
- 复习基线：`docs/review-system.md`（SimpleSRS、grade 0–5 语义、due_at=UTC+interval、Candidate/Priority 公式）
- 计划基线：`docs/planner-system.md`（Check-in→AvailableTime→候选/评分/选择、buffer 0.9、显式 date 确定性）
- 运行时基线：`docs/study-runtime.md`（PlanItem→Task→Content→Event→History→State→Next Plan）
- 质量审计基线：`learning content-stats --quality` + `learning validate-self-contained-runtime`
- Progress 基线：`docs/progress-system.md`（completion ≠ mastery、Activity/Streak/Summary 全由 History+State 派生）
- 完整性基线：`docs/runtime-integrity.md`（Integrity/Doctor 只读验证；rebuild 确定性检查；版本边界）
- 发布基线：v0.1.0（`VERSION`、`docs/runtime-contract.md`、`docs/releases/v0.1.0.md`）
- 基础设施基线：`src/learning/`（events / store / projection / cli）、`uv run learning` 四个子命令
- 内容基线：`docs/content-system.md`、`content/`（curriculum/tasks/items）、`uv run learning validate-content`

## 验收记录

- governance-check：6 PASS（GOV-001 ~ GOV-006）
- ai-health-check：0 failure、0 warning（build/test 报告已生成并通过）
- encoding-check：通过（UTF-8 without BOM、LF）
- 残留检查：SQLite MVP、固定 07:00 Planner、Multi-device Out-of-Scope 均已清除（文档最终版以 ADR-0001 / docs/architecture.md 为准）
- Phase 2.1 检查：governance-check 6 PASS；ai-health-check 0 failure、2 warning（build/test）；encoding-check 通过
- Phase 2.2 检查：pytest 56 passed（unit / integration / replay / rebuild / multi-device / invalid / schema-version）；build/test 报告 passed；governance-check 6 PASS；encoding-check 通过
- Phase 2.3 检查：pytest 77 passed（新增 curriculum / content / task / self-contained / Japanese E2E / LabVIEW E2E）；内容校验 OK（2 curriculum / 44 items / 12 tasks / 4 external）；build/test 报告 passed；governance-check 6 PASS；encoding-check 通过
- Phase 2.4 检查：pytest 86 passed；validate-content OK（2 curriculum / 178 items / 21 tasks / 4 external，0 orphan / 0 unresolved）；content-stats 确定性；build/test 报告 passed；governance-check 6 PASS；encoding-check 通过
- Phase 2.5 检查：pytest 115 passed；review rebuild / multi-device / candidate determinism 通过；CLI smoke 通过；governance-check 6 PASS；encoding-check 通过
- Phase 2.6 检查：pytest 139 passed；planner determinism / budget / prerequisite / replan / CLI smoke 通过；governance-check 6 PASS；encoding-check 通过
- Phase 2.7 检查：pytest 159 passed；validate-runtime 21/21；JP/LV E2E、User Journey、Rebuild、Multi-device 通过；governance-check 6 PASS；encoding-check 通过
- Phase 2.8 检查：pytest 176 passed；validate-self-contained-runtime 21/21；content-stats --quality（0 weak / 0 missing / 0 external）；governance-check 6 PASS；encoding-check 通过
- Phase 2.9 检查：pytest 193 passed；progress determinism / rebuild / multi-device / empty-state 通过；validate-progress OK；governance-check 6 PASS；encoding-check 通过
- Phase 2.10 检查：pytest 212 passed；integrity（含 rebuild/versions）OK；doctor HEALTHY；30 天模拟 + 多设备长跑通过；governance-check 6 PASS；encoding-check 通过
- Phase 2.11 检查：pytest 220 passed；Exit Code / JSON / Fresh Entry / Release Gate 通过；integrity/doctor/content quality PASS；governance-check 6 PASS；encoding-check 通过
