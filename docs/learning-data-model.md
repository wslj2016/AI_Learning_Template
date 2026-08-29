# Learning Data Model

> Phase 2.1 数据契约之一。本文档定义 Learning Domain / Content / Japanese / LabVIEW / Subject / Result / Attempt 数据模型；事件契约见 `docs/event-schema.md`，状态投影见 `docs/state-projection.md`，生命周期与追踪见 `docs/data-lifecycle.md`。

## 1. 设计原则

- Content = 学什么；History = 实际发生了什么；State = 系统当前推断什么。
- 内容与用户行为严格分离：不把“词汇本体”和“用户学过这个词”混成一个对象。
- 最小必要模型：只为真实需求建模，不为“看起来完整”引入对象。
- 通用字段与领域字段分离：LearningItem 只有通用骨架，日语/LabVIEW 差异全部进入领域 payload 与 metadata。
- 本文件细化 ADR-0001 已确认的架构，不重新做架构决策。

## 2. Domain Model

| 对象 | 用途 | Owner | Producer | Consumer | Storage |
| --- | --- | --- | --- | --- | --- |
| LearningDomain | 学习领域枚举（japanese / labview；global 用于跨领域事件） | Architecture/Config | 系统定义 | 所有层 | 枚举（config/learning.yaml） |
| LearningItem | 最小可学习内容单位 | Content | 人工/Codex 编写或导入 | Study / Planner / Projector | `content/` |
| LearningTask | 工作单元（内容定义 = Practice/Exercise 模板；计划实例 = PlanItem） | Content + Planner | 内容作者 / Planner | 用户执行 | `content/`（定义）+ `history/`（计划事件） |
| LearningSession | 一次有边界的学习会话 | History | 学习执行（CLI） | Projector / Stats | `history/`（study_session_completed 事件） |
| LearningAttempt | 一次作答/练习尝试 | History | 学习执行 | Projector | 事件 payload（不单独存储） |
| LearningResult | 结果语义（result 枚举 + grade/score） | History | 学习执行 | Projector | 事件字段 |
| Skill | LabVIEW 技能（定义在 content，掌握在 state） | Content + Projector | 内容作者 / Projector | Planner / Study | `content/labview/` + `state/labview/skills/` |
| Mastery | 当前掌握程度估计 | Projector | Projector | Planner / Review | `state/` |
| Weakness | 学习弱项（推断） | Projector | Projector | Planner / Review | `state/` |
| Review | 复习调度状态与队列（推断） | Projector | Projector | Planner / CLI | `state/` |

### Domain Model Diagram

```mermaid
flowchart LR
    subgraph C["content/ = 学什么"]
        LI["Learning Item"]
        LT["Learning Task 定义<br/>(Practice / Exercise / Project)"]
    end
    subgraph H["history/ = 实际发生了什么"]
        A["Learning Attempt<br/>(事件 payload)"]
        R["Learning Result"]
        EV["Event"]
    end
    subgraph S["state/ = 系统当前推断什么"]
        ST["Mastery / Weakness /<br/>ReviewState / Skill"]
    end
    LI --> LT
    LT --> A
    A --> R
    R --> EV
    EV --> ST
```

## 3. LearningItem（通用结构）

`LearningItem` 是内容侧唯一核心对象，字段分三类：通用、日语、LabVIEW。

| 字段 | 归属 | Required | 说明 |
| --- | --- | --- | --- |
| item_id | 通用 | 是 | UUID，内容稳定标识，终身不变 |
| domain | 通用 | 是 | japanese / labview |
| item_type | 通用 | 是 | 领域内枚举（见 §5 / §6） |
| title / expression | 通用 | 是 | 人类可读标题或词条 |
| content | 领域 | 是 | 领域 payload（YAML/Markdown，随类型变化） |
| metadata.jlpt_level | 日语 | 否 | N5–N1 / unknown |
| metadata.difficulty | 通用 | 否 | 1–5 或领域自定义 |
| metadata.tags | 通用 | 否 | 标签数组 |
| metadata.source | 通用 | 否 | 来源（教材/文件/人工） |
| metadata.author | 通用 | 否 | 作者 |
| metadata.created_at / updated_at | 通用 | 否 | 时间戳 |
| content_version | 通用 | 是 | 正整数，编辑时递增 |
| status | 通用 | 是 | draft / active / deprecated |
| relations | 通用 | 否 | `[{relation_type, target_item_id}]` |
| attachments | 领域 | 否 | 图片 / .vi / PDF / 音频引用（LabVIEW、听力） |

明确归属：

- Content 字段：上述全部字段都属于 `content/` 中的 LearningItem。
- History 字段：attempt / answer / correctness / grade / score / review 事件——永远不进入 LearningItem。
- State 字段：mastery / weakness / review 状态——永远不进入 LearningItem。

## 4. Content Model

- Content 是什么：人类可读文本文件集合（YAML / Markdown + front matter / CSV 批量导入后转 YAML），由 Git 版本控制，是 LearningItem 的持久化形态。
- 唯一标识：`item_id`（UUID）是稳定标识；文件路径可随整理重命名，item_id 不变。
- 版本化：Git 提交历史是权威修订轨迹；文件内 `content_version` 整数供事件快照引用（事件可记录当时内容版本）。
- 关联：`relations` 字段，relation_type 示例：`is_compound_of`（汉字↔词汇）、`prerequisite_of`（LabVIEW）、`example_uses`（语法↔词汇）、`skill_maps_to`（内容↔技能）、`related_to`。
- 领域元数据：日语 `jlpt_level / tags / source`；LabVIEW `difficulty / prerequisites / skill_id / attachments`。
- 修改追踪：内容修改通过 Git commit 记录；可选产生 `content_imported` 事件；历史事件不因内容修改而改写。

```yaml
# content/japanese/vocabulary/2026-08-29_n2_0001.yaml（结构示例）
item_id: 3f2a9c10-0000-0000-0000-000000000101
domain: japanese
item_type: vocabulary
expression: 改善
kana: かいぜん
meaning: 改善
examples:
  - text: 改善する
    translation: 进行改善
jlpt_level: N2
tags: [N2, 动词]
source: 个人词表
content_version: 1
status: active
relations:
  - relation_type: related_to
    target_item_id: 3f2a9c10-0000-0000-0000-000000000202
```

## 5. Japanese Learning Model

内容位于 `content/japanese/`，五类：

| item_type | 目录 | 领域 payload 字段 |
| --- | --- | --- |
| vocabulary | `content/japanese/vocab/` | surface、kana、meaning、examples[text/translation]、可选 synonyms/antonyms/collocations/audio_ref |
| kanji | `content/japanese/kanji/` | character、onyomi、kunyomi、meaning、compounds |
| grammar | `content/japanese/grammar/` | pattern、usage、example、可选 note |
| reading | `content/japanese/reading/` | title、passage（Markdown）、questions[{question, options, answer}]、可选 source |
| listening | `content/japanese/listening/` | title、audio_ref、transcript、questions[{question, options, answer}] |

关系示例：

- kanji.compounds → vocabulary 的 relation（`is_compound_of`）。
- grammar.example_uses → vocabulary 的 relation（`example_uses`）。
- reading/listening 题目 → 词汇/语法 item 的 relation（`related_to`）。

行为与结果：

- `history/`：复习/测试/错题/会话事件，按 `item_id` 关联内容。
- `state/`：`state/japanese/mastery/`、`state/japanese/reviews/`、`state/japanese/weakness/`。

不得把“词汇本体”和“用户学过这个词”混成一个对象：词汇本体在 `content/`，学习行为在 `history/`，掌握程度在 `state/`。

## 6. LabVIEW Learning Model

内容位于 `content/labview/`，六类：

| item_type | 目录 | 领域 payload 字段 |
| --- | --- | --- |
| concept | `content/labview/concepts/` | title、definition、usage、diagram_ref、skill_id、difficulty、prerequisites |
| pattern | `content/labview/patterns/` | pattern_name、scenario、steps、vi_ref、skill_id |
| vi | `content/labview/vis/` | name、purpose、interface、usage、example_ref、attachments |
| practice | `content/labview/practices/` | title、objective、difficulty、prerequisites、expected_result、evidence_required、completion_criteria、self_evaluation、skill_id、attachments |
| exercise | `content/labview/exercises/` | title、objective、steps、expected_result、difficulty、skill_id |
| project_task | `content/labview/projects/` | title、goal、acceptance_criteria、project_ref、skill_id、attachments |

Skill 定义（`content/labview/` 内，如 `skills.yaml` 或单个 skill 文件）：`skill_id`、name、description、关联 items。

六阶段管线与内容映射：

```text
Understand            → concept
Follow Example        → pattern / vi
Reproduce             → exercise
Modify                → exercise
Independent Practice  → practice（skill_practice_completed 事件，stage=independent）
Project Application   → project_task（stage=project）
```

`docs/labview/` 与 `content/labview/` 职责：

- `docs/labview/` = Template 如何管理 LabVIEW 学习（管理约定）。
- `content/labview/` = 真正的学习内容本体。
- 现有三个 ATE 文档（ate-conventions、hardware-abstraction、vi-architecture）为待确认内容种子：本阶段不删除、不迁移、不改变归属。

## 7. LearningTask / LearningSession / LearningAttempt / LearningResult

### LearningTask

两种形态：

- 内容定义：Practice / Exercise / Project Task 定义（`content/labview/`），是任务模板。
- 计划实例：PlanItem（`history/` 中 plan 事件），引用一个或多个 LearningItem，是任务的执行实例。

PlanItem 字段：`plan_item_id`（UUID）、`seq`、`kind`（review/new/daily_test/practice/reading/listening）、`subject`、`item_id`、`estimated_min`、`status`（planned / done / skipped，由投影从执行事件得出）。

### LearningSession

`session_id`（UUID）、`device_id`、`started_at`、`ended_at`、`duration_min`、`subject`、`plan_id?`、`item_count`。作为 `study_session_completed` 事件 payload 记录。

### LearningAttempt

一次作答/练习尝试，记录在事件 payload（不单独存储）：`mode`（recall/choice/fill/self_eval/practice）、`answer`、`correct`（true/false/partial）、`grade`、`response_ms`、`content_version`。

### LearningResult

- Event Result（信封级）：`success / failure / partial / skipped / unknown`。
- Learning Result（单次作答）：`correct / incorrect / partial / skipped` + `grade`（按 mode：0–5 或 pass/fail）。
- Test / Exercise Result（聚合）：`score {total, correct, incorrect, skipped}`。

不要因为字段名相同就假设它们是同一对象：Event Result 描述事件本身是否成功记录，Learning Result 描述作答正确性，Test Result 描述聚合成绩。

## 8. Subject Model

- `subject` = 学习领域（`japanese` / `labview` / `global`）。
- `item_id` = 事件主体实体的 UUID；具体实体类型由 `event_type` 决定。
- `subject` 与 `item_id` 是正交维度：subject 是领域维度，item_id 是实体维度；禁止 `subject = item_id` 的重复设计。

| event_type | subject 取值 | item_id 语义 |
| --- | --- | --- |
| content_imported | japanese / labview / global | ContentItem；批量导入时为 null |
| checkin_recorded | global | null（按日期） |
| plan_created / plan_replanned / plan_completed | global | plan_id（Plan 实体） |
| study_session_completed | japanese / labview | session_id |
| review_completed / test_completed / mistake_recorded | japanese / labview | ContentItem |
| skill_practice_completed | labview | Practice ContentItem |

## 9. Result Model

统一结果语义：

| 值 | 含义 |
| --- | --- |
| success | 事件成功完成（记录成功 / 作答正确 / 计划完成） |
| failure | 失败（作答错误 / 任务未完成） |
| partial | 部分完成 / 部分正确 |
| skipped | 跳过（计划项未执行、题目跳过） |
| unknown | 无法判定（罕见，用于旧数据） |

`result` 是信封级通用结果；`grade`、`score`、`correct` 等细节进入 payload。

## 10. Error / Attempt Model

```text
Attempt
  ↓
Result
  ↓
Error（History 事实：mistake_recorded 或错误 result 的 review/test 事件）
  ↓
Weakness Projection（State 推断：state/ 中的 WeaknessState）
```

- Error 是事实：必须可回溯到具体事件（`source_event_id`）。
- Weakness 是推断：由错误聚合得出，可重建。
- error 记录字段：`item_id`、`category`、`given_answer`、`expected_answer`、`source_event_id`、`content_version`。

## 11. 数据关系汇总

- LearningItem 1—N Event（按 `item_id`）。
- DailyPlan 1—N PlanItem；PlanItem N—1 LearningItem。
- LearningSession 1—N Attempt（payload 内）。
- Skill 1—N LearningItem（labview，经 `skill_id` / relations）。
- Event 0—N PlanItem（执行事件 payload 可携带 `plan_item_id`）。
