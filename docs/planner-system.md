# Planner System（Daily Check-in & Adaptive Learning Planner）

> Phase 2.6 实现文档。Planner 是派生决策层：读取 content/ + history/ 投影出的 state/，输出 Today's Plan（plan_created / plan_replanned 决策事件）。它不创造课程、不搜索材料、不直接修改 History/State。

## 1. Planner Architecture

```text
Daily Check-in → Available Time → Planner Input → Candidate Collection
    → Candidate Scoring → Plan Selection → Today's Plan → plan_created Event → History
    → Projector → DailyState / PlannerState → 下一次 Planner
```

- Planner 领域无关：只理解 LearningItem / LearningTask / ReviewCandidate / Priority / Prerequisite / EstimatedTime。
- 每个 PlanItem 落到具体 LearningTask + LearningItem，用户可直接按 content/ 执行。

## 2. Check-in Model

使用既有 `checkin_recorded` 事件（Phase 2.1 契约）：

```yaml
date: 2026-08-30
slots:
  - period: lunch
    available_min: 20
    certain: true
  - period: evening
    available_min: 60
    certain: false
note: 晚上可能加班
```

CLI：`learning checkin --date 2026-08-30 --slots lunch:20:c,evening:60:u`。

## 3. Available Time

从 Check-in 派生（规则固定）：

- `certain_min` = 所有 certain 槽位 available_min 之和
- `uncertain_min` = 所有 uncertain 槽位 available_min 之和
- `total_available_min` = certain_min + uncertain_min
- `planned_budget_min` = certain_min（>0 时），否则 uncertain_min（优先确定时间）
- `allocated_min` = floor(planned_budget_min × 0.9)（固定 buffer 0.9，不随机）
- `certainty` = certain / uncertain / none

## 4. Candidate Model

Candidate 来源（可合并，同一 item 只保留一个候选，reason 取并集）：

- A. Review：overdue / lapsed / due / weak（来自 ReviewState + WeaknessState）
- B. New：当前课程模块中尚未学习、且前置满足的条目（`reason: curriculum_next`）
- C. Backlog：之前计划但未完成的条目（`reason: backlog`）
- D. Weakness Recovery：weakness medium/high 的条目（`reason: weak`）

## 5. Priority Rules（确定性公式）

```text
overdue  +1000 + min(overdue_days, 30)
lapsed   +900
weak     +800 + severity（high 15 / medium 10 / low 5）
backlog  +700 + 距计划日天数
due      +600
new      +500 - module_order × 5
```

排序键：`(-priority, due_at, module_order, item_id)`。禁止随机 / 文件顺序 / Git 顺序 / 设备优先级。

## 6. Prerequisite Rules

- 模块前置：某模块可调度新条目当且仅当所有 `prerequisite_modules` 中至少一个条目有学习进度（ReviewState 为 learning/review，或 MasteryState 为 familiar/mastered）。
- 只从所有“前置满足且仍有新条目”的模块中选新条目，按 module order 排序；前置未满足的模块绝不提前调度。

## 7. Minimum / Standard / Deep

| 模式 | 目标 | 策略 |
| --- | --- | --- |
| Minimum | 今天再忙也完成最重要的学习 | 只选 overdue/lapsed/high-weak；有恢复项时不引入新知识；无紧急项时保留连续性（最多 3 个 new）；总条目 ≤ 3 |
| Standard | 正常一天 | 恢复复习 → 当前模块新知识 → 至少 1 个 practice（存在时） |
| Deep | 时间充足 | 恢复复习 → 新知识 → practice → 综合（reading/listening/daily_test） |

模式自动建议阈值（`auto`）：allocated ≤ 25min → minimum；≤ 75min → standard；否则 deep。

## 8. Time Budget

- `sum(estimated_min) <= allocated_min`（强制）。
- 单个条目超过剩余时间则跳过（不硬塞、不伪装成更短时间）。
- 每条目预估时间按 item_type 固定：vocabulary 2 / kanji 2 / grammar 3 / reading 6 / listening 6 / concept 3 / pattern 8 / vi 10 / practice 15 / exercise 15 / project_task 30 分钟。

## 9. PlanItem

```yaml
plan_item_id: <uuid5(plan:date:seq:item_id)>   # 确定性
task_id: t-jp-grammar-quiz
item_id: <item uuid>
domain: japanese
item_type: grammar
action: review
kind: review            # review | new | daily_test | practice | reading | listening
estimated_min: 3
priority: 1710
reason: [lapsed, weak]
seq: 1
```

## 10. Rationale

计划事件保存 `rationale`：strategy（模式策略）、constraints（available/certain/uncertain/certainty/mode/buffer）、selected_priorities（每项 item/priority/reason）、excluded_candidates（按 reason 统计的未选数量）、candidate_counts。可回答“为什么今天学这些”。

## 11. Replanning

- `plan_replanned` 事件：`replanned_from_event_id`、`reason`、`remaining_time_min`、`kept_items`、`dropped_items`、`adjusted_items`、`new_mode`。
- 规则：completed 的 plan_item_id 排除；kept 按剩余预算 ×0.9 裁剪；旧 plan_created 事件 immutable。
- Planner 只追加决策事件，不修改旧计划。

## 12. planned ≠ completed

- `plan_created` 不会增加 LearningProgress。
- 只有 review_completed / test_completed / skill_practice_completed / study_session_completed 发生后，Projector 才更新进度与 executed/missed。

## 13. Domain Agnostic Design

- Planner 无 `if domain == ...` 分支；Japanese / LabVIEW / 未来领域共用同一套候选、评分、预算逻辑。
- 领域差异由 Content Model 提供（item_type 预估、task 映射、review_policy）。

## 14. Determinism

- 相同 content + history + state + checkin + 配置 + 显式 date → byte-identical plan。
- `plan_item_id` 与 `plan_id` 由 uuid5(date/mode/seq/item) 派生；不读墙钟、无随机。
- due/overdue 以显式 plan date 的 UTC 日为界：`due_at < date 00:00Z` → overdue；`< 次日 00:00Z` → due。

## 15. Multi-device

- Planner 只依赖 History + Content + State + 显式 date + 显式 check-in；无中央序列、无 master。
- 两设备生成相同输入 → 相同计划（计划内容与 device_id 无关）。

## 16. Traceability

- PlanItem → task_id → LearningTask（instructions/assessment）→ item_id → content/。
- 执行后 review/test/skill 事件 → History → ReviewState/WeaknessState/SkillState → 下次 Planner 输入。
- rationale 保存输入快照（constraints/candidate_counts），可回溯“为什么”。

## 17. Examples

40 分钟（certain）：allocated=36min。示例输出：

```text
1. review  grammar-wake-dewa-nai（t-jp-grammar-quiz，3min，lapsed+weak）
2. new     vocab-shuccho（t-jp-vocab-recall，2min，curriculum_next）
3. practice practice-simple-vi（t-lv-practice-vi，15min，curriculum_next）
```

用户无需教材/网页/额外资料：Content + Task 即学习材料；External Materials 仅为可选补充。

## 18. Known Limitations

- LabVIEW 知识型 pattern 目前由技能型任务承载（content 中 pattern 仅被 skill 任务引用），属已知内容映射限制。
- 预估时间为固定默认值，未按用户历史校准（未来可由 LearningProgress 校准）。
- 技能型新条目只在对应模块前置满足后进入计划。
- 模块“有进度”判定为“任一条目有进度”，后续可细化到条目级完成标准。
