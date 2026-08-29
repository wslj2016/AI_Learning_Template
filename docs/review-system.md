# Review System（Review / SRS / Mistake Recovery）

> Phase 2.5 实现文档。第一代 SRS 采用简单、可解释、可替换的算法，不追求 FSRS/ML 级别的优化。

## 1. Review System Architecture

```text
content/ → 学什么（LearningItem）
history/ → 实际发生了什么（不可变事件）
state/   → 系统根据历史推断出的状态（Projector 输出）
Review Engine → 读取 state/ + content/ → Review Candidates（派生决策）
```

- Review Candidate 是派生结果，不是事实；不写入 History，不保存为权威 `review_queue.yaml`。
- Review Engine 领域无关：Japanese 与 LabVIEW 共用同一套调度基础设施。

## 2. ReviewState

每个可复习 LearningItem 的复习状态（`state/<domain>/reviews/<item_id>.yaml`）：

| 字段 | 用途 |
| --- | --- |
| item_id / domain | 标识与领域 |
| state | new / learning / review / lapsed |
| due_at | 下次复习时间（UTC，派生值） |
| interval_days | 当前间隔 |
| ease_factor | 难度系数（预留，v1 阶梯不直接使用） |
| repetitions | 连续成功次数 |
| lapses | 失败（Again）次数 |
| last_review_event_id / last_review_at / last_grade | 最近一次复习的可追溯信息 |
| first_review_at | 首次复习时间 |
| total_reviews / total_correct / total_incorrect | 累计统计 |
| consecutive_correct / consecutive_incorrect | 连续正确/错误 |
| next_review_reason | first_review / scheduled / recovery / hard_reset / lapsed_recovery |
| srs_algorithm / srs_params | 算法标识与参数（可替换） |

状态机（与 Phase 2.2 兼容）：`new → learning → review ⇄ lapsed`；连续 2 次成功进入 review；失败进入 lapsed。

## 3. SRS Algorithm

第一代 `simple_ladder`（保留 Phase 2.2 默认阶梯）：`1 → 2 → 4 → 7 → 15 → 30 → 60` 天。

- 简单、可解释、确定性、可测试、可重建、可替换。
- 不实现 FSRS / ML / AI 自动调参；未来通过替换 `srs_algorithm` 与 `apply_review` 实现升级，历史事件不变。

## 4. Grade Semantics（兼容 Phase 2.2 的 0–5 量表）

Phase 2.2 的 `review_completed` 使用 `grade 0–5`，成功阈值为 `grade >= 3`。本阶段保持该量表：

| Grade | 语义 | 行为 |
| --- | --- | --- |
| 0–1 | Again（明确错误） | lapses+1、repetitions=0、interval=1、state=lapsed、ease−0.2 |
| 2 | Hard（答对但困难） | 软重置：repetitions=0、interval=1、state=learning、ease−0.1，不计 lapse |
| 3–4 | Good（正常正确） | repetitions+1、interval 按阶梯增长、ease 不变 |
| 5 | Easy（非常容易） | repetitions+1、interval 跳一级增长、ease+0.1 |

`correct` 与 `grade >= 3` 一致；ease 夹在 [1.3, 3.0]。

## 5. Interval Ladder

- Good：`interval = ladder[repetitions - 1]`
- Easy：`interval = ladder[repetitions]`（跳一级）
- Hard：软重置到 1 天（不推进）
- Again：重置到 1 天
- 阶梯封顶 60 天；`repetitions` 越界时取最后一个阶梯值。

## 6. due_at

- `due_at = last_review_at(UTC) + interval_days`
- 内部统一 UTC（事件 timestamp 归一化为 UTC 后参与计算）；机器本地时间不进入 ReviewState。
- 事件 timestamp 是事实，due_at 是派生结果。

## 7. Candidate Selection

`ReviewEngine.select_candidates(state, content, current_time)`：

- Candidate 类型：new（从未复习）、due（到期）、overdue（逾期）、weak（弱项）、lapsed。
- 一个 Candidate 可有多个 reason（如 `overdue + weak + lapsed`）。
- 默认不输出纯 new 条目（只统计计数，供未来 Planner）；弱项但无复习历史者作为 weak 候选输出。

## 8. Priority

确定性公式（无随机、无文件顺序依赖）：

```text
overdue  +100 + min(overdue_days, 30)
lapsed   +90
due      +60
weak     +40 + severity_extra（high=15, medium=10, low=5）
new      +10
总优先级 = 各适用项之和
```

标签：>=150 critical；>=100 high；>=50 medium；否则 low。

## 9. Tie-breaking

排序键：`(-priority, due_at, -severity, item_id)`。相同输入 → 相同顺序。

## 10. Weakness Integration

- Error = History 事实；Weakness = State 推断；Review Candidate = Decision。
- Review Engine 只读取 WeaknessState，绝不修改它；WeaknessState 只能由 Projector 从 History 得出。
- 弱项进入候选并提高优先级：`历史错误 → WeaknessState → Review Engine → 提高复习优先级`。

## 11. Mistake Recovery

- 连续/多次错误 → WeaknessState（最近 5 次 ≥3 错 = high）→ 候选 reason=weak。
- 之后 Again → interval 重置 1 天；Good → 恢复（learning，interval 1）；连续 Good/Easy → 阶梯逐步恢复正常。
- 全程可从 History 重建（有测试覆盖）。

## 12. Knowledge Review

Japanese 五类（vocabulary/kanji/grammar/reading/listening）与 LabVIEW concept/pattern 属于知识型复习，通过 `review_completed` / `test_completed` 影响 ReviewState。

## 13. Skill Practice

LabVIEW practice/exercise/project_task 属于技能型（`review_policy: skill`），通过 `skill_practice_completed` 影响 SkillState/MasteryState；不强行套用“背单词式 SRS”，不因技能练习生成 ReviewState。

## 14. Traceability

- ReviewState → `last_review_event_id` → History 事件（grade、timestamp、payload）。
- WeaknessState → `last_error_event_id` → History 错误事件。
- 回答“为什么复习”：reason + last_grade + lapses + last_review_at + due_at，全部由现有数据计算，无 AI 猜测。

## 15. Determinism

- 相同 History → 相同 ReviewState（Projector 确定性）。
- 相同 ReviewState + current_time → 相同 Candidate 列表（排序键固定）。
- current_time 是引擎输入，不写入 state、不改变 history。

## 16. Rebuild

`删除 state/ → history → Projector → ReviewState → Review Candidates` 结果逐字节一致（测试覆盖）。

## 17. Multi-device

Device A + Device B 与 B + A 合并后 ReviewState 完全一致（确定性排序 `(timestamp, device_id, event_id)`）。

## 18. CLI

```text
uv run learning review-due [--domain] [--limit]       # 到期/逾期/弱项/lapsed 候选
uv run learning review-item <item_id|slug>            # 单条目复习详情与追溯
uv run learning review-mistakes [--domain] [--limit]  # 错题恢复候选
uv run learning review-stats [--domain]               # 确定性复习统计
```

## 19. Statistics

`review-stats` 输出（确定性）：total_reviewable_items、new/learning/review/lapsed/due/overdue/weak 计数、total_reviews、total_lapses、average_interval、domain_breakdown。不生成无数据依据的“效率提升”类指标。

## 20. Future Planner Integration & SRS Upgrade

- 未来 Planner 直接读取：due/overdue/weak/lapsed/new 计数、候选优先级、领域分布、估算复习负载。
- 未来 SRS 升级：替换 `srs.py` 的 `apply_review` 实现（如 FSRS），ReviewState 与 Event History 不绑定具体算法；历史事件永远是事实，SRS 只是可替换的投影/决策层。
