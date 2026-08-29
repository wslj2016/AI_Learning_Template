# Runtime Integrity（Product Readiness）

> Phase 2.10 实现文档。Integrity / Doctor 只读取与验证事实，**不允许成为第二套 State Source of Truth**。

## 1. Integrity Model

`src/learning/integrity/`：

- `models.py`：IntegrityIssue（severity: info/warning/error/fatal；category: event/history/state/projection/plan/study/content/reference/version/determinism/rebuild；entity_type/id；message；details；recoverable）、IntegrityReport。
- `rules.py`：领域无关的确定性检查规则。
- `checker.py`：IntegrityChecker（读 content + events + projection）。
- `report.py`：人类可读 / JSON 渲染。

## 2. Event / History Integrity

- event_id 唯一；timestamp 合法；event_type/payload 由 Schema+Domain 校验（Loader 保证）。
- plan_replanned 的 `replanned_from_event_id` 必须存在于 History。
- History 加载失败以 error 级 issue 报告（不静默）。
- 排序确定性：`sort_events` 两次一致。

## 3. State Integrity

- ReviewState / MasteryState / WeaknessState 的 item_id 必须存在于 content。
- `History → Projector → State` 一致；`--rebuild` 执行：快照 on-disk state → 删除 → 从 History 重建 → 比较，不一致则 **FATAL: rebuild mismatch**（不自动修改 History）。

## 4. Plan Integrity

- plan → plan_item → task → item 全部可解析；plan_item_id 唯一；seq 连续；estimated_min/priority 合法；domain 与 subject 一致。
- executed_plan_item_ids 必须属于当日 plan。

## 5. Study Integrity

- completion 事件（review/test/skill）的 session_id 应存在对应 study_session_completed；plan_item_id 必须可解析。
- review_completed 的 correct 与 grade（≥3）一致性检查。

## 6. Crash / Recovery

- `study start` 不写任何事件：进程中断无害。
- `study complete` 原子追加事件：重启后事实仍在、State 可重建、不重复产生 completion 事件。
- `learning today / progress / integrity` 在中断后均可正常运行。

## 7. Duplicate / Idempotency

- 同一 session_id 再次 `study complete` 被明确拒绝（`session already completed; 如需重试请使用新的 session`）。
- 重试 = 新建 session（新的事实）；拒绝重复 = 不污染 History。

## 8. Plan Lifecycle

`planned ≠ started ≠ completed ≠ mastered`；skip 不写事实（经 plan_completed/missed 进入 backlog）；replan 旧 plan immutable、新 plan 引用旧 plan；completed 项不再作为 new/backlog。

## 9. Version Compatibility

`learning integrity --versions`：Content（content_version）、Event schema（schema_version=1）、Runtime（__version__）、State（可解析）兼容性报告；未来不兼容时输出 `ERROR: incompatible state schema / Migration required`（本阶段只检测边界，不实现复杂迁移）。

## 10. Runtime Doctor

`learning doctor`：Content / Tasks / Self-contained / History / State / Review / Planner / Study Runtime / Progress / Rebuild / Multi-device / Version 行 → Overall HEALTHY / DEGRADED（含 ERROR/WARNING 计数与 `learning integrity` 提示）。不输出 traceback。

## 11. User-facing Errors

核心 CLI（study/plan/checkin 等）对已知错误输出：Cannot…、Reason、Possible reasons、Try（today / plan-show / integrity），无 traceback；main() 兜底捕获未知异常并给出诊断提示。

## 12. Long-running Simulation

30 天确定性模拟：checkin/plan/study/review/mistake/recovery/replan/skip、JP+LV 混合、跨日、重复会话；随后 integrity（含 rebuild/versions）、progress、planner 全绿；无损坏/无孤儿/无重复权威事实/无状态漂移/无非确定性输出。同时作为性能 smoke（记录耗时，不设激进 benchmark）。

## 13. Multi-device Long-run

Work/Home 交替 5 天（Day5 混合），merge(A,B) 与 merge(B,A) 得到：相同 State、相同 Progress、相同 Planner 结果。禁止 merge State。

## 14. CLI

```text
learning integrity [--domain] [--date] [--strict] [--json] [--rebuild] [--versions]
learning doctor
```

## 15. 当前限制

- Integrity 是读取/验证层，不修复数据（错误需按数据语义人工/脚本修正后重建 State）。
- `--rebuild` 会删除并重建 on-disk state（结果与原 state 等价，属预期副作用）。
- 版本检查为最小边界（schema_version=1、content_version 存在），未来迁移策略另议。
