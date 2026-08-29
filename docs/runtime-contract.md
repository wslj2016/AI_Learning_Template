# Runtime Contract

> Phase 2.11 发布基线文档。本文档定义当前 Runtime 对用户与未来开发者保证的核心行为；实现细节见 `docs/architecture.md` / `docs/planner-system.md` / `docs/study-runtime.md` / `docs/progress-system.md` / `docs/runtime-integrity.md`。

## 1. 核心不变量

- **History 是唯一事实来源**；State / Progress / Planner result / Integrity report 都是可重建的派生结果。
- `planned ≠ started ≠ completed ≠ mastered`；`completion ≠ mastery`。
- State 不能成为新的事实来源；Progress 不能产生 Event；Planner 不能直接修改 History；Study Runtime 不能直接修改 State。
- 所有派生结果对相同输入（content + history + state + ref_date/date）确定。

## 2. Input

- Content：`content/`（LearningItem / Curriculum / Task），Git 文本文件，Source of Truth。
- Curriculum：模块、顺序、前置、完成标准（`content/*/curriculum.yaml`）。
- Check-in：`checkin_recorded` 事件（certain / uncertain 槽位）。
- History：不可变事件（`history/`）。
- Current State：Projector 输出（`state/`，可删除重建）。

## 3. Planner

- deterministic：同输入 → 同计划；显式 date；无随机。
- prerequisite-aware：前置未满足的模块不调度。
- time-budget-aware：`sum(estimated_min) <= allocated`（buffer 0.9）。
- review/weakness-aware：due/overdue/lapsed/weak 优先级高于 new。
- 输出最小单位 PlanItem（真实 task_id + item_id + 可执行 content）。
- 只追加决策事件（plan_created / plan_replanned），不修改 History。

## 4. Study

- PlanItem → task_id → LearningTask → item_slug → LearningItem（Resolver）。
- Session：运行时对象，非第二套 Source of Truth；结束经 `study_session_completed` 入 History。
- Result：correct/incorrect/partial/pass/fail → 既有 Event（review/test/skill）+ study_session_completed。
- Completion：只有执行事件发生后才由 Projector 计入 executed；planned/start 不构成 completed。
- 同一 session 重复 complete 被拒绝（重试使用新 session）。

## 5. Facts

- Event Store：原子追加、重复检测、immutable。
- History：append-only、Git-tracked、device-aware、UUID。
- 修正 = 追加新事件（supersedes_event_id），不修改旧事件。

## 6. Derived State

- Projector：`history → state`（确定性）。
- Review：SimpleSRS（grade 0–5、due_at=UTC+interval）。
- Weakness：由错误事件派生（Error=事实，Weakness=推断）。
- Mastery / Skill：由成功/练习事件派生。
- Progress：Overall / Domain / Module / Item + Activity / Streak / Summary（只读派生视图）。

## 7. Integrity / Doctor

- `learning integrity`：Event / History / State / Plan / Study / Version / Determinism / Rebuild 检查（只读；`--rebuild` 会重建并比对 state，不修改 History）。
- `learning doctor`：用户可读的 Runtime Health（HEALTHY / DEGRADED）。
- 二者不构成第二套 State Source of Truth。

## 8. CLI Exit Code Contract

```text
0 = success
1 = expected user / input / runtime error（如 plan item 无法解析、无 check-in）
2 = integrity / data consistency error（integrity 发现问题、doctor DEGRADED、validate-* 失败）
3 = configuration / environment error（保留：运行时无法找到必需环境/配置时使用）
```

## 9. JSON Contract

机器可读命令（integrity、doctor、progress-stats、content-stats、validate-content、validate-runtime、validate-self-contained-runtime、validate-progress）在 `--json` 下输出确定性 JSON：

- 结构稳定；不混入随机值；不依赖文件遍历顺序。
- validation 命令统一 `{"ok": bool, ...}`；human-readable 与 JSON 输出分离。
- `integrity` JSON：`{"checks": {...}, "summary": {...}, "issues": [...]}`。

## 10. 版本与兼容

- VERSION：`0.1.0`（`VERSION` 文件 + `learning --version`）。
- Event schema_version=1；content_version 正整数；runtime 版本见 `__version__`。
- `learning integrity --versions` 报告 Content / Event schema / Runtime / State 兼容性；未来不兼容时输出 `ERROR: incompatible state schema / Migration required`。
