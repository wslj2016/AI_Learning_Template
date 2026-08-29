# Data Lifecycle & Traceability

> Phase 2.1 数据契约之四。本文档定义各类数据生命周期、Ownership、Planner / Check-in 数据模型与 Traceability。

## 1. Planning Loop

```mermaid
flowchart TD
    R["Reminder"] --> C["Daily Check-in"]
    C --> AT["Available Time"]
    AT --> AP["Adaptive Planner"]
    AP --> TP["Today's Plan"]
    TP --> ST["Study / Practice"]
    ST --> EV["Events"]
    EV --> H["history/"]
    H --> PR["Projector"]
    PR --> S["state/"]
    S --> NP["Next Plan"]
    NP --> AP
```

## 2. Planner / Check-in Data Model

### Checkin Data（checkin_recorded 事件 payload）

```yaml
date: 2026-08-29
slots:
  - period: lunch
    available_min: 20
    certain: true
  - period: evening
    available_min: null     # null + certain=false 表示“可能加班/不确定”
    certain: false
note: 晚上可能加班
declared_mode: standard      # optional
```

### Available Time（投影）

- `total_available_min` = 各 certain slot 之和。
- `certainty`：至少一个 uncertain slot 时为 low。
- 供 Planner 决策使用，不直接写入 history（由 checkin 事件派生）。

### Today's Plan（plan_created 事件 payload → PlannerState）

```yaml
date: 2026-08-29
mode: standard                # minimum | standard | deep
available_time_min: 70
items:
  - plan_item_id: 5c1e...uuid
    seq: 1
    kind: review              # review | new | daily_test | practice | reading | listening
    subject: japanese
    item_id: 3f2a9c10-...0101
    estimated_min: 5
rationale:
  due_count: 12
  overdue_count: 3
  backlog_count: 5
  error_rate: 0.25
  weakness_count: 4
  new_quota: 6
```

### Plan Result（plan_completed 事件 payload）

`status`: done / partial / skipped；`completion`: {planned_count, completed_count, skipped_count, duration_min}；`missed_items[]` → 次日 Backlog。

### Replan（plan_replanned 事件）

`replanned_from_event_id` 指向 `plan_created`（或前一次 replan）；`reason`、`remaining_time_min`、`kept_items[]`、`dropped_items[]`、`adjusted_items[]`。PlannerState 只保留最新版本。

### planned vs actually_done

- Planner 只追加**决策事件**（plan_created / plan_replanned），绝不修改既有 History，也绝不把计划状态写成执行事实。
- PlanItem 的 `done / skipped` 状态由执行事件（review_completed / test_completed / skill_practice_completed 携带 `plan_item_id`）经 Projector 得出。
- 用户实际执行后才产生 History Event；计划未执行 ≠ 学习事实。

### Planner 输入（来自 State）

Backlog、到期复习、Overdue、测试结果、错误率、Weakness、Mastery、Available Time、学科权重、连续性/完成率、超时情况 → `plan_created` 决策事件（rationale 快照保留输入，支持“为什么今天的计划是这样”的追踪）。

## 3. Data Lifecycle

| 数据 | 生命周期 | 关键原则 |
| --- | --- | --- |
| Content | draft → active → deprecated；created（编写/导入）→ updated（Git + content_version 递增）→ consumed（学习/计划）→ archived/deleted（用户显式操作） | human-maintained / version-controlled；item_id 终身不变 |
| Event | 产生即 immutable → consumed（Projector）→ 永不 update/delete | 修正 = 追加新事件（supersedes）；作废 = void 标记 |
| History | append-only；Git 归档；删除需显式用户操作（Git 历史仍保留） | 不静默覆盖；不因同步丢失 |
| State | 由 Projector created/updated → consumed（Planner/UI）→ 可随时 deleted/rebuilt | rebuildable；History 优先 |
| Plan | plan_created → (plan_replanned) → 执行 → plan_completed | planned ≠ actually_done |
| Result | 事件内嵌；consumed by Projector；不单独存储 | 细节在 payload，聚合在 State |

## 4. Ownership Matrix

| Data | Owner | Producer | Consumer | Storage |
| --- | --- | --- | --- | --- |
| Content | Content（人工/Codex 维护） | Human / Authoring / Import | Planner / Study / Projector | `content/` |
| Event | History | Learning Execution / Planner / Check-in | Projector | `history/` |
| State | Projector | Projector | Planner / UI / Review | `state/` |
| Plan（决策） | Planner | Planner | User / 学习执行 | `history/`（plan 事件） |
| Plan（执行结果） | History | Learning Execution | Projector | `history/`（执行事件） |
| Result | History | Learning Execution | Projector | 事件字段 / payload |
| Skill / Mastery | Projector | Projector | Planner / Review | `state/` |
| Device / Identity | 设备配置（config/learning.yaml） | 用户配置 | 事件产生方 / Projector | `config/` + 事件字段 |

## 5. Traceability

```text
Content → Learning Task（PlanItem）→ Attempt（事件 payload）→ Event → History → Projector → State → Planner / Review
```

可回答的四类问题：

1. **为什么系统认为这个 Item 是 Weak？** → WeaknessState `last_error_event_id` → mistake_recorded / test_completed 事件 payload（given_answer、expected_answer、category）。
2. **为什么这个 Item 被安排 Review？** → ReviewState `last_review_event_id` + `due_at` → 对应事件与 SRS 规则。
3. **为什么今天的 Plan 是这样？** → plan_created 事件 payload `rationale` 快照（backlog / due / error_rate / available_time）→ 上游 Check-in 与状态。
4. **某次 Mastery 变化来自哪些学习行为？** → MasteryState `last_update_event_id` → 对应事件（review/test/practice）→ Attempt 细节。

每个 State 文件保留 `last_*_event_id` / `derived_from_event_ids` 引用；每个事件保留 `item_id`、`device_id`、`plan_item_id?` 形成完整闭环。

## 6. 一句话总结

```text
Human-readable Content + Immutable Learning Events
  ↓ History
  ↓ Projection
  ↓ State
  ↓ Planner / Review / Learning
  ↓ New Events
```
