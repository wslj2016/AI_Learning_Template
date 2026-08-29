# Deterministic Projector（实现说明）

> Phase 2.2 实现文档。投影规则契约见 `docs/state-projection.md`；本文件描述实现与不变量。

## 管线

```text
history/ → EventLoader → sort(timestamp, device_id, event_id) → Projector → state/
```

## 确定性不变量

- 排序键：`(timestamp 归一化为 UTC, device_id, event_id)`；不依赖文件名/文件系统/Git 顺序。
- 投影输入：全部事件（从空状态重放），不是“当前 State + 新 Event”。
- 幂等：同一事件流连续投影两次输出完全一致。
- 修正语义：`payload.supersedes_event_id` 指向的事件不参与最终状态，修正事件本身参与。
- 无墙钟：Backlog 等按事件流 `as_of`（最新事件日期）计算，不读取系统当前时间。

## 输出 State

| State | 路径 | 来源事件 |
| --- | --- | --- |
| MasteryState | `state/<subject>/mastery/<item_id>.yaml` | review/test/practice |
| ReviewState | `state/<subject>/reviews/<item_id>.yaml` | review/test（simple_ladder 启发式） |
| WeaknessState | `state/<subject>/weakness/<item_id>.yaml` | mistake_recorded、错误 result |
| DailyState | `state/global/daily/<date>.yaml` | checkin/plan/replan/plan_completed/执行事件 |
| LearningProgress | `state/global/progress/<date>.yaml` | 执行事件 + plan_completed |
| SkillState | `state/labview/skills/<skill_id>.yaml` | skill_practice/test |
| Manifest | `state/manifest.yaml` | 投影元信息（版本、事件数、as_of） |

## 启发式（第一版，可替换）

- Mastery：`new → learning → familiar → mastered`；最近 10 次正确率 ≥ 0.9 且连续 ≥ 5 次正确 → familiar；连续 ≥ 10 次且 ≥ 2 次间隔成功复习 → mastered；错误降级。每个 State 记录 `last_update_event_id` 可回溯。
- Review：simple_ladder（默认 1/2/4/7/15/30/60）；成功推进阶梯，失败进入 lapsed（interval=1、repetitions=0、lapses++）。
- Weakness：最近 5 次错误 ≥ 3 → high，≥ 2 → medium；`Error = 事实`、`Weakness = 推断`。
- Skill：3 次全 pass → familiar；任一 fail → learning。

## Rebuild

`uv run learning rebuild-state`：先全量投影到内存，成功后删除 `state/` 再原子写回。删除 `state/` 后重新投影结果与删除前一致（有测试覆盖）。

## 禁止事项

- 任何代码不得直接修改 `state/` 或已有 `history/` 文件。
- 业务功能（Planner/Reminder/SRS 完整算法/日语或 LabVIEW 学习逻辑）不属于本模块。
