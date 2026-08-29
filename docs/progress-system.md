# Progress System（Learning Experience / Progress Intelligence）

> Phase 2.9 实现文档。Progress 是**派生视图**：只读 History + State，不改 Event、不改 State、不新增 Event Type。原则：History = Fact，State = Projection，Progress = Derived View，Planner = Decision。

## 1. Progress 的定义

- started：条目存在任何 ReviewState / MasteryState / SkillState。
- completed：至少一次成功的学习结果（MasteryState.correct ≥ 1 或 SkillState.pass_count ≥ 1）。
- mastered：MasteryState 达 familiar/mastered，或 SkillState 达 familiar。
- weak / due / overdue：分别来自 WeaknessState 与 ReviewState.due_at（相对显式 ref_date）。
- in_progress：started 且未 completed。

**completion ≠ mastery**：完成率只表示“至少学过一遍”，不伪装成掌握度。

## 2. Completion 与 Mastery 的区别

`completion_ratio = completed_items / total_items`（完成 ≠ 掌握）；`mastered_items` 单独统计。Planner 优先级不受完成率影响，仍以 ReviewState / WeaknessState / Prerequisite / Backlog 为核心。

## 3. Overall / Domain / Module / Item

- Overall：全领域聚合（total/started/completed/completion/mastered/weak/due/overdue + 分领域）。
- Domain：`progress --domain japanese|labview`（含 review_count / practice_count）。
- Module：`progress --module <module_id>`（module_total/started/completed/mastered/weak/due/overdue + progress_ratio）。
- Item：条目视图（首次/最近学习、attempts、correct/incorrect、mastery、weak、due/overdue、last_grade、next_review、last_review/error event id）。

## 4. Activity

`activity`（today / last_7_days / last_30_days）：study_count、duration_min（study_session_completed）、completed_tasks、errors、practices。全部从 History 派生，不新增事件。

## 5. Streak

- 定义：某自然日存在至少一个 **成功/部分成功** 的完成事件（review_completed / test_completed / skill_practice_completed，result ∈ success/partial）即 active day。
- study start、plan_created、checkin、失败-only 均不计。
- `current_streak`：从 ref_date 往回连续 active 天数；`longest_streak`：历史最长连续。
- 不新增 Event；确定性。

## 6. Summary

`learning summary --days N [--date]`：period、study_days、tasks_completed、study_time_min、分领域（completed/review/practice/errors）、review due/overdue、weakness high/medium。

## 7. 数据来源

全部来自：content/（条目与模块定义）、history/（不可变事件）、state/（Projector 输出：MasteryState / ReviewState / WeaknessState / SkillState / DailyState / LearningProgress）。

## 8. Determinism

相同（content, history, state, ref_date）→ 相同 progress / stats / summary。`progress-stats` 输出确定性（测试连续两次一致）。不依赖 random / 文件顺序 / 本地环境。

## 9. Rebuild

删除 state/ → rebuild → progress_before == progress_after（逐字节/逐值一致，测试覆盖）。

## 10. Multi-device

History merge（A+B == B+A）→ 相同 State → 相同 Progress。禁止直接 merge Progress State。

## 11. Planner Integration

- Planner 优先级核心不变（Review / Weakness / Prerequisite / Backlog）。
- Progress 作为派生信息用于展示与 rationale 辅助解释；**Progress → Event 被禁止**。

## 12. Empty State

无历史时：`progress` / `summary` 输出 “No learning history yet.”；`validate-progress` 输出 PROGRESS OK（全 0，无 NaN / 负值）；不虚构 streak。

## 13. CLI

```text
learning progress [--domain] [--module] [--explain <item>] [--date]
learning summary --days 7 [--date]
learning progress-stats [--date]
learning validate-progress [--date]
learning today            # 含 Plan / Completed / Remaining / Review / Weakness
learning study start      # 含当前模块进度与条目历史
```

## 14. 当前限制

- 完成度定义（至少一次成功）为确定性近似，不等于“全部掌握”。
- streak 以事件 result 判定 active day；partial 计为 active。
- ref_date 为显式输入；CLI 默认使用系统日期，测试使用显式日期保证确定性。
