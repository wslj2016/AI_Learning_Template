# State Projection

> Phase 2.1 数据契约之三。State 是 Projection，不是事实：`history/ → Projector → state/`。删除 `state/` 后必须能仅凭 `history/` 重建。History 优先。

## 1. 原则

- History First / State Derived。
- 确定性：相同输入永远产生相同输出（顺序规则固定）。
- State 可提交 Git 供 Codex 与用户阅读，但**绝不作为唯一事实来源**。
- 更换 SRS 算法 = 更换投影规则重算，无需数据迁移。
- 增量更新可行，但全量重建必须可用且结果一致。

## 2. Projection Overview

```mermaid
flowchart TD
    H["history/（immutable events）"] --> PR["Projector<br/>(确定性纯函数)"]
    PR --> S["state/（derived, rebuildable）"]
    S --> PL["Planner / Review / CLI"]
    PL --> U["新事件"]
    U --> H
```

## 3. 核心 State 与来源

| State | 含义 | Source Events | Projection Rule | Output 位置 | Rebuild |
| --- | --- | --- | --- | --- | --- |
| MasteryState | 每条内容/技能的掌握程度估计 | review_completed、test_completed、skill_practice_completed | §4 简单启发式 | `state/<subject>/mastery/<item_id>.yaml` | 全量重算 |
| ReviewState | 每条内容的复习调度状态 | review_completed、test_completed（错→Lapsed）、mistake_recorded | SRS 规则（可插拔） | `state/<subject>/reviews/<item_id>.yaml` | 全量重算 |
| WeaknessState | 弱项推断 | mistake_recorded、review/test 错误 result | §5 错误聚合 | `state/<subject>/weakness/<item_id|skill_id>.yaml` | 全量重算 |
| LearningProgress | 学习量/正确率/连续天数/Backlog 聚合 | 全部执行事件、plan_completed | 按日/周聚合 | `state/global/progress/<period>.yaml` | 全量重算 |
| DailyState | 当天 Check-in、计划、执行、测试汇总 | checkin_recorded、plan_created、plan_replanned、执行事件、plan_completed | 按日期合并 | `state/global/daily/YYYY-MM-DD.yaml` | 全量重算 |
| PlannerState | 当天有效计划（决策版本） | plan_created、plan_replanned | 取最新计划版本 | `state/global/daily/YYYY-MM-DD.yaml`（plan 子集） | 全量重算 |
| SkillState | LabVIEW 技能掌握 | skill_practice_completed、test_completed | 技能聚合 | `state/labview/skills/<skill_id>.yaml` | 全量重算 |

## 4. Mastery Model

语义：当前掌握程度的**估计**，用于调度与计划，不是精确测量；第一版使用简单启发式，明确不使用 Bayesian / Neural / ML / FSRS 预测。

最小字段：

```yaml
item_id: 3f2a9c10-0000-0000-0000-000000000101
mastery_level: familiar      # new | learning | familiar | mastered
attempts: 12
correct: 10
incorrect: 2
recent_correct_rate: 0.9     # 最近 10 次
last_result: success
last_review_at: 2026-08-29T12:30:15+08:00
last_update_event_id: 3f2a9c10-0000-0000-0000-000000000001
```

更新触发：该 item 的任何 `review_completed` / `test_completed` / `skill_practice_completed` 事件。

第一版启发式（可替换）：

- 首次接触 → `learning`。
- 最近 10 次正确率 ≥ 0.9 且连续 ≥ 5 次正确 → `familiar`。
- 连续 ≥ 10 次正确且 ≥ 2 次间隔成功复习 → `mastered`。
- 出现错误 → 回到低一级并计 `lapses`（由 ReviewState 管理）。

Mastery 变化必须可追踪：`last_update_event_id` 指向引起变化的事件。

## 5. Weakness Model

区分：

- **Error 是 History 事实**：`mistake_recorded` 事件，或 review/test 事件中的错误 result。
- **Weakness 是 State 推断**：由错误聚合得出。

追踪链：

```text
Domain → Learning Item / Skill → Observed Error（History 事件）→ Derived Weakness（State）
```

最小字段：

```yaml
subject: japanese
item_id: 3f2a9c10-0000-0000-0000-000000000101
category: meaning
error_count: 4
recent_error_rate: 0.6       # 最近 5 次
last_error_at: 2026-08-29T22:10:00+08:00
last_error_event_id: 3f2a9c10-0000-0000-0000-000000000042
weakness_level: high         # low | medium | high
```

第一版判定启发式：最近 5 次中错误 ≥ 3 → `high`；≥ 2 → `medium`；否则 `low`。

## 6. Review State & Queue

ReviewState 最小字段：

```yaml
item_id: 3f2a9c10-0000-0000-0000-000000000101
state: review                # new | learning | review | lapsed
due_at: 2026-08-30T00:00:00+08:00
interval_days: 4
ease_factor: 2.5
repetitions: 3
lapses: 1
srs_algorithm: simple_ladder  # 可插拔
srs_params:
  ladder: [1, 2, 4, 7, 15, 30, 60]
last_review_event_id: 3f2a9c10-0000-0000-0000-000000000001
```

- Review Queue = 按 `due_at` 升序过滤出的 ReviewState（overdue 优先）。
- Backlog = `due_at < now` 的条目数（输出到 LearningProgress / DailyState）。
- 状态机沿用架构定义：`New → Learning → Review ⇄ Lapsed`。
- 换算法：`srs_algorithm` + `srs_params` 改变后，按同一事件流重投影即可。

## 7. Rebuild Strategy

1. 删除 `state/`（可随时执行）。
2. 运行 Projector：扫描 `history/**/*.yaml`，过滤 void/correction 逻辑，按 `(timestamp, device_id, event_id)` 确定性排序。
3. 全量重算 §3 各 State 并写回 `state/`。
4. 验证：两次独立全量重建结果一致。

可回答性：

- 为什么某 Item 是 Weak？→ WeaknessState `last_error_event_id` → 事件 payload（answer / expected_answer）。
- 为什么安排 Review？→ ReviewState `last_review_event_id` + `due_at` → SRS 规则。
- 某次 Mastery 变化来自哪些行为？→ MasteryState `last_update_event_id` 及事件流。
- 删除 `state/` 能否重建？→ **Yes**（本文件 §3 所有 State 均由 history 事件派生）。

复习决策（Review Candidate）由 Review Engine 从 ReviewState + WeaknessState + content 派生，详见 `docs/review-system.md`。
