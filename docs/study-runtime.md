# Study Runtime（Runtime Learning Loop & User-Facing Study Workflow）

> Phase 2.7 实现文档。Study Runtime 把 Phase 2.1–2.6 的能力串联成用户可直接使用的学习闭环：PlanItem → LearningTask → LearningContent → 用户执行 → 既有 Event → History → Projector → State → Review/Weakness/Progress → 下一次 Planner。

## 1. Runtime Architecture

```text
Curriculum → Content → Task → Today's Plan → study start → 用户 Attempt
    → study complete → 既有 Event Type → Event Store → History
    → Projector → Mastery / Review / Weakness / Progress / Skill / Daily
    → Review Engine → Planner → 下一次 Today's Plan
```

- Study Runtime 只记录事实（通过 Event Factory + Event Store），绝不直接修改 State。
- State 一律由 Projector 从 History 派生；Review/Weakness/Mastery 不变更。

## 2. Task Resolution

`resolver.py`：`plan_item_id → plan item → task_id → LearningTask → item_slug → LearningItem`。

`study start` 输出完整学习上下文：objective、learning_content、explanation、example、practice/instructions、expected_output、completion_criteria、hints、evaluation、prerequisite、estimated_min、why（priority+reason）、current mastery/review/weakness、last_relevant_event_id。用户只依赖该输出即可开始，无需找文件/教材/网页。

## 3. Session

- `study start` 生成运行时 Session（session_id、started_at、plan_id、plan_item_id、task_id、item_id、domain）。
- Session 不是第二套 Source of Truth；结束时经 `study_session_completed` 写入 History。
- 会话 label 会被归一化为确定性 UUID 作为事件 item_id 与 payload session_id（非 UUID label 也兼容）。

## 4. Execution

```text
learning study start <plan_item_id>      # 输出学习内容 + 预期结果 + 完成标准
learning study complete <plan_item_id> --session <id> --result <...>
```

结果取值：correct / incorrect（知识）、partial / pass / fail（技能）。无法解析的 plan item 明确报错，不产生伪造事件。

## 5. Event Mapping（复用既有 Event Type）

| 条目类型 | Task 声明的事件 |
| --- | --- |
| vocabulary / kanji / concept / pattern | review_completed（payload: mode/correct/grade/answer/response_ms/plan_item_id/session_id） |
| grammar / reading / listening | test_completed（payload: test_id/score/attempts/plan_item_id/session_id） |
| practice / exercise / project_task / vi | skill_practice_completed（payload: practice_item_id/skill_id/stage/outcome/self_evaluation/evidence/plan_item_id/session_id） |
| 每次完成另写 | study_session_completed（session 汇总） |

`session_id` 为 Phase 2.7 新增的可选 payload 字段（非破坏性契约细化，见 event-schema.md）。**未新增任何 Event Type。**

## 6. Result → History

用户结果 → Event Factory → Event Validation → Event Store → History。禁止 `User Result → State`。

## 7. History → State

`EventStore → Projector → state/`。executed plan item 由 Projector 汇总（按 plan_item_id 归属到含该条目的当日计划），planned ≠ started ≠ completed。

## 8. Daily Progress

`learning progress --date`：planned / completed / skipped / remaining / duration_min / by_domain（Japanese / LabVIEW），全部来自 History → Projector 的 DailyState / LearningProgress。无独立 Progress 数据库。

## 9. Error Handling

- 未知 plan_item / task / item → 明确 StudyError，无静默失败。
- skip：不写入学习事实；项目经 plan_completed/missed 机制进入 backlog，由下一次 Planner 感知（不新增 Event Type；如需持久化 per-item skip 属 Open Issue）。

## 10. User Workflow（Quick Start）

```text
learning checkin --date 2026-08-30 --slots evening:40:u
learning plan --date 2026-08-30 --mode standard
learning today --date 2026-08-30
learning study start <plan_item_id>
learning study complete <plan_item_id> --session <id> --result correct|incorrect|pass|fail|partial
learning study result <session_id>
learning progress --date 2026-08-30
```

## 11. Japanese Workflow

40 分钟场景：checkin evening:40:u → plan → study start 词汇/语法/阅读/听力条目 → complete → review/test 事件 → ReviewState/WeaknessState → 次日 Planner 感知（错误 → weak/review candidate）。

## 12. LabVIEW Workflow

60 分钟场景：checkin evening:60:c → plan → study start 概念/VI/练习条目 → complete（pass/partial/fail）→ skill_practice_completed → SkillState/Mastery → 下次 Planner 感知。技能任务不强制转成 SRS Review。

## 13. Rebuild

`study → History → State`；删除 state/ 后 rebuild 逐字节一致（Mastery/Review/Weakness/Daily/Progress/Planner/Skill 全部恢复）。

## 14. Multi-device

Work / Home 各自 study → 事件文件独立 → Git merge → A+B 与 B+A 投影结果完全一致（确定性排序）。

## 15. CLI

`study start/show/complete/result/skip`、`today`、`progress`、`validate-runtime`；`validate-runtime` 校验全部任务可执行（21/21）。

## 16. Runtime Validation

`learning validate-runtime` 检查：task→item 存在、content 深度完整、objective/expected output/completion criteria 存在、Event Mapping 合法、domain 一致、review policy 合法、LabVIEW skill 任务可解析 skill_id、Japanese 任务有 assessment、self_contained=true、无 External 依赖。

`learning validate-self-contained-runtime`（Phase 2.8）：在 Runtime Validation 之上，额外扫描核心内容中的“必须外部资料”短语（参考教材/请参考/请自行搜索/请购买教材/请安装等，Optional reference 不算），并对每个 Task 校验完整学习信息（objective / explanation / example / practice / expected output / completion criteria / what_if_wrong / evaluation / how-to-record）。目标：**删除 External Materials 后，21/21 任务仍可完整执行**。

`learning content-stats --quality`：输出确定性 Content Quality Report（coverage / depth / weak / missing / external / backward / domain breakdown，见 docs/content-system.md §15）。

`learning progress` 额外输出：items（已完成条目）、weakness_count、due_review_count、practice_count。
