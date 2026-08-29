# Event Schema

> Phase 2.1 数据契约之二。本文档细化 ADR-0001 与 `docs/architecture.md` §4 已定义的统一 Event Envelope 与 10 种事件类型；不新增事件类型、不改变架构决策。

## 1. Event Envelope（字段语义）

统一外壳，业务数据一律进入 `payload`，不把领域字段塞进 Envelope。

| 字段 | Meaning | Required | Type | Format | Example | Producer | Consumer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| event_id | 事件唯一标识 | 是 | string | UUID v4 | `3f2a9c10-0000-0000-0000-000000000001` | 产生事件的设备 | Projector / 审计 |
| event_type | 事件类型 | 是 | enum | 见 §2（10 种） | `review_completed` | 学习执行 / Planner / Check-in | Projector / 校验 |
| schema_version | 事件契约版本 | 是 | int | 正整数 ≥ 1 | `1` | 产生事件的设备 | 读取方（按版本兼容解析） |
| timestamp | 事件发生时间 | 是 | datetime | ISO 8601 含时区偏移 | `2026-08-29T12:30:15+08:00` | 产生事件的设备 | Projector（排序参考） |
| device_id | 产生事件的逻辑设备 | 是 | string | `[a-z0-9-]{1,32}` | `work-pc` | 设备配置（config/learning.yaml） | Projector / 溯源 |
| subject | 学习领域 | 是 | enum | `japanese` / `labview` / `global` | `japanese` | 产生事件的设备 | Projector |
| item_id | 事件主体实体 UUID | 视类型 | string / null | UUID v4 或 null | `3f2a9c10-0000-0000-0000-000000000101` | 产生事件的设备 | Projector |
| result | 信封级结果 | 视类型 | enum | `success` / `failure` / `partial` / `skipped` / `unknown` | `success` | 产生事件的设备 | Projector |
| payload | 类型化业务数据 | 是 | mapping | YAML 对象（可为空 `{}`） | `{grade: 4, mode: quiz}` | 产生事件的设备 | Projector |

语义要点：

- `subject` 是领域维度，`item_id` 是实体维度（详见 `docs/learning-data-model.md` §8），二者正交，禁止 `subject = item_id`。
- `item_id` 的实体类型由 `event_type` 决定：ContentItem / Plan / Session。
- `timestamp` 是产生时设备时钟，仅作排序参考；跨设备顺序由确定排序规则决定（见 §4）。

示例：

```yaml
event_id: 3f2a9c10-0000-0000-0000-000000000001
event_type: review_completed
schema_version: 1
timestamp: 2026-08-29T12:30:15+08:00
device_id: work-pc
subject: japanese
item_id: 3f2a9c10-0000-0000-0000-000000000101
result: success
payload:
  mode: quiz
  answer: かいぜん
  correct: true
  grade: 4
  response_ms: 3200
  content_version: 1
```

## 2. Event Types（10 种，Event Schema Matrix）

### 2.1 总览矩阵

| Event Type | Purpose | Producer | Payload 要点 | Result | Related Subject | State Projection |
| --- | --- | --- | --- | --- | --- | --- |
| content_imported | 记录内容导入/更新 | CLI import / Codex / 用户 | domain、item_type、item_id?、content_version、source、file_path | success / failure | japanese / labview | 无（content 直接读取）；可选 content 索引缓存 |
| checkin_recorded | 记录当日可用时间 | CLI checkin | date、slots、note、declared_mode? | success | global | DailyState.checkin |
| plan_created | 记录当日计划决策 | Planner | date、mode、available_time_min、items、rationale | success | global | PlannerState / DailyState.plan |
| plan_replanned | 记录当天重新规划 | Planner | date、replanned_from_event_id、reason、remaining_time_min、kept/dropped/adjusted | success | global | PlannerState / DailyState.plan（更新） |
| study_session_completed | 记录一次学习会话 | 学习执行（CLI） | session_id、started_at、ended_at、duration_min、subject、plan_id?、summary | success / partial | japanese / labview | LearningProgress、DailyState |
| review_completed | 记录一次复习评分 | 学习执行（CLI） | mode、answer、correct、grade、response_ms、content_version | success / failure / partial | japanese / labview | MasteryState、ReviewState、WeaknessState、Stats |
| test_completed | 记录一次测试及逐题结果 | 学习执行（CLI） | test_id、plan_item_id?、mode、score、attempts[]、duration_ms | success / partial / failure | japanese / labview | MasteryState、ReviewState、WeaknessState、DailyState.test |
| mistake_recorded | 记录错题/错误 | 学习执行（自动派生）/ 用户（显式） | item_id、category、given_answer、expected_answer、source_event_id?、content_version | success | japanese / labview | WeaknessState、Stats |
| skill_practice_completed | 记录 LabVIEW 练习完成 | 学习执行（CLI） | practice_item_id、skill_id[]、stage、outcome、self_evaluation、evidence[]、duration_min | success / partial / failure | labview | SkillState、MasteryState、DailyState.practice |
| plan_completed | 记录当日计划执行结果 | 学习执行 / 会话收尾 | date、plan_id、status、completion、missed_items | success / partial / skipped | global | DailyState、LearningProgress、ReviewBacklog |

### 2.2 Payload 契约

#### content_imported

- Required：`domain`、`item_type`、`content_version`、`source`
- Optional：`item_id`（单个）或 `batch`（{count, file_paths}）、`summary`

#### checkin_recorded

- Required：`date`（YYYY-MM-DD）、`slots`（数组：`{period, available_min?, certain}`）
- Optional：`note`、`declared_mode`（minimum/standard/deep）
- 语义：`available_min: null` + `certain: false` 表示“可能加班/暂不确定”。

#### plan_created

- Required：`date`、`mode`（minimum/standard/deep）、`available_time_min`、`items[]`（{plan_item_id, seq, kind, subject, item_id, estimated_min}）
- Optional：`rationale`（{due_count, overdue_count, backlog_count, error_rate, weakness_count, new_quota}——回答“为什么今天的计划是这样”）、`planner_version`

#### plan_replanned

- Required：`date`、`replanned_from_event_id`、`reason`、`remaining_time_min`
- Optional：`kept_items[]`、`dropped_items[]`、`adjusted_items[]`、`new_mode`

#### study_session_completed

- Required：`session_id`、`started_at`、`ended_at`、`duration_min`、`subject`
- Optional：`plan_id`、`item_count`、`summary`（{reviews, tests, practices, correct, incorrect}）

#### review_completed

- Required：`mode`、`correct`、`grade`
- Optional：`answer`、`response_ms`、`content_version`、`plan_item_id`、`session_id`（Phase 2.7 新增可选）、`interval_before`、`supersedes_event_id`（修正时）

#### test_completed

- Required：`test_id`、`mode`、`score`（{total, correct, incorrect, skipped}）、`attempts[]`（{item_id, answer, correct, grade}）
- Optional：`plan_item_id`、`session_id`（Phase 2.7 新增可选）、`duration_ms`、`content_version`

#### mistake_recorded

- Required：`item_id`、`category`
- Optional：`given_answer`、`expected_answer`、`source_event_id`、`content_version`、`note`

#### skill_practice_completed

- Required：`practice_item_id`、`skill_id[]`、`stage`（reproduce/modify/independent/project）、`outcome`（pass/fail/partial）
- Optional：`self_evaluation`（{difficulty, confidence, notes}）、`evidence[]`（{type, path}）、`duration_min`、`plan_item_id`、`session_id`（Phase 2.7 新增可选）

#### plan_completed

- Required：`date`、`plan_id`、`status`（done/partial/skipped）
- Optional：`completion`（{planned_count, completed_count, skipped_count, duration_min}）、`missed_items[]`

## 3. Immutability & Correction

原则：事件一旦写入，**不修改、不删除**。修正通过追加新事件表达。

| 场景 | 表达方式 |
| --- | --- |
| Correction（修正错误记录） | 追加同一 event_type 的新事件，payload 携带 `supersedes_event_id`（旧事件 ID）+ `correction: true`；Projector 以最新修正版为准 |
| Retry（重试） | 追加同类型事件，无特殊标记；Projector 按确定性顺序处理为新的历史事实 |
| Re-evaluation（重新评估） | 追加 `test_completed` / `review_completed` 事件；Mastery/Review 按新事件重投影 |
| Replan（重新规划） | `plan_replanned` 引用 `plan_created` 的 event_id；当日有效计划 = 最新版本 |
| 作废 | 禁止物理删除；必要时以同类型事件 + `void: true` + `void_reason` 表达 |

Projector 对同实体的事件流按 §4 顺序规则处理：`supersedes_event_id` 指向的事件不再参与最终状态（保留在 history 中供审计）。

## 4. Event ID & Device ID

- `event_id`：UUID v4，由产生设备本地生成，**全局唯一**；禁止 centralized sequence number。
- `device_id`：逻辑设备标识（如 `work-pc`、`home-pc`），规范化 `[a-z0-9-]{1,32}`，配置于 `config/learning.yaml`；用于溯源与文件命名。device_id 不保证唯一（误配时仍由 event_id 区分）。
- 多设备同类型事件：以 `event_id` 区分；跨设备确定性顺序 = `(timestamp, device_id, event_id)` 字典序。时钟偏差可接受（个人规模），排序规则保证投影确定性。
- Git merge 后：两台设备追加的是不同文件，自动合并；冲突仅可能发生在同名文件（同设备同秒、或误配 device_id），解决方式为保留双方并重命名，随后重建 state。

## 5. History File Layout

- 一个事件一个文件：`history/<event_type>/<filename>.yaml`
- 文件名：`YYYY-MM-DD_HHMMSS_<device_id>_<event_id 前 8 位>.yaml`
  - 示例：`history/reviews/2026-08-29_123015_work-pc_3f2a9c10.yaml`
- 同秒多个事件：event_id 前缀天然唯一，无需序号。
- event_id 是否进入文件名：进入（前 8 位）——防冲突、便于调试；完整 event_id 在文件内。
- device_id 规范化：小写字母数字与连字符。
- 目录映射：`event_type` → 子目录名（content_imported→imports、checkin_recorded→checkins、plan_*→plans、study_session_completed→sessions、review_completed→reviews、test_completed→tests、mistake_recorded→mistakes、skill_practice_completed→skill_practices）。
- 禁止所有设备共同修改一个大型 History 文件。

## 6. Schema Versioning

- 格式：正整数（`schema_version: 1, 2, ...`），是 Event Contract 版本，不是 Git Repository 版本。
- 兼容规则：读取方必须支持当前项目所有已发布版本；旧版本事件永远可读，**永不重写历史**。
- Non-breaking change：新增可选 payload 字段、澄清语义、增加枚举值（旧消费者忽略未知可选字段）→ 发布新版本，旧事件继续有效。
- Breaking change：重命名/删除必填字段、改变既有字段语义、或改变影响投影的枚举 → 发布新版本，Projector 按版本分支处理；必要时通过 correction 事件表达语义迁移。
- Migration Strategy：无历史重写；Projector 是唯一消费方，按 `schema_version` 兼容解析；换 SRS 算法等语义变化 = 换投影规则重算，与数据迁移无关。
- 基线：v1 = 本文档定义的契约（Phase 2.2 实施首版）。

## 7. Validation Rules

### Schema 层（机械校验，适用于所有事件）

- Envelope 必填字段齐全。
- `event_id` 符合 UUID 格式。
- `timestamp` 可解析为 ISO 8601（含时区）。
- `device_id` 符合规范化模式。
- `subject` / `event_type` / `result` 在枚举内。
- `schema_version` 为正整数。
- `payload` 为 YAML mapping。
- 文件名与目录匹配 `event_type` 且命名符合 §5。

### Domain 层（业务语义，由 Domain/Application 校验）

- `item_id` 存在于 content 索引（针对 item 类事件）。
- `grade` 在 mode 合法范围；test `score` 自洽（total = correct + incorrect + skipped）。
- checkin `slots` 非负或可空（`certain: false` 时 allowed null）。
- plan items 引用有效 item；replan 引用的 `replanned_from_event_id` 存在。
- mastery 状态转移合法（见 `docs/state-projection.md` §4）。

分层原则：Schema 校验结构，Domain 校验语义；**不把业务规则塞进 Schema**。

## 8. Event Flow Diagram

```mermaid
flowchart LR
    U["User Action<br/>(学习/测试/Check-in/计划)"] --> E["Event<br/>(envelope + payload)"]
    E --> H["history/&lt;event_type&gt;/YYYY-MM-DD_HHMMSS_&lt;device&gt;_&lt;event_id_prefix&gt;.yaml"]
    H --> P["Projector"]
    P --> S["state/"]
```

## 9. 与 Architecture 一致性

- 信封字段与 `docs/architecture.md` §4.1 完全一致；10 种事件类型与 §4.2 完全一致。
- 本文件是契约细化，不修改 ADR-0001 的任何决策。
