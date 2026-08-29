# 架构

> 本文档描述稳定边界，变更需新增 ADR（引用 AGENTS.md 硬约束 ADR-001）。

## 1. 概述

- 项目目标：建立长期、可复用、可扩展的个人 AI Learning Assistant / Learning Management Template，形成 Goal → Learning Content → Daily Planning → Study / Practice → Review → Test → Evaluation → Mastery → Spaced Repetition → Progress Analysis → Next Plan 的长期闭环。首批学科：日语（JLPT N2：词汇 / 汉字 / 语法 / 阅读 / 听力）与 LabVIEW（概念 / 模式 / VI / 练习 / 习题 / 项目任务），未来可扩展其他技术技能。
- 系统形态：本地优先（Local-first）CLI 应用（Python 3.12）。第一版存储采用 Git-tracked Human-readable Text Files（YAML / Markdown / CSV），Text Files 是 Learning System Source of Truth；第一版不使用 SQLite。
- 运行平台：Windows 本地桌面；Work PC 与 Home PC 为对等学习终端，通过 Git 同步。

## 2. 分层架构

依赖方向单向：Interface → Application → Domain ← Infrastructure（依赖倒置），Config 横切。

| 层 | 职责 | 关键约束 |
| --- | --- | --- |
| Interface Layer | CLI 子命令、输入输出、提示 | 不包含业务规则 |
| Application Layer | 用例编排：Check-in、计划/重规划、复习、测试、练习、统计 | 调用 Domain；通过 Port 访问基础设施 |
| Domain Layer | 领域模型与算法：内容、事件语义、MemoryState、SRS、计划规则、弱项分析 | 纯逻辑，无 I/O；存储/时钟/通知用 Port 抽象 |
| Infrastructure Layer | Git 文本事件存储、YAML/MD/CSV 解析、State Projector、本地通知、系统时钟 | 实现 Port；可替换、可测试 |
| Config | 用户设置与算法参数（YAML） | 单一配置源，配合 `config/project.yaml` |

Ports & Adapters：Domain 定义接口（EventStore、ContentRepository、SRSAlgorithm、Clock、ReminderProvider、SchedulerTrigger），Infrastructure 提供实现；Projector 由 Application 编排，保证算法可单测、提醒可替换、存储可替换。

## 3. 存储架构：Content / History / State

三者职责明确区分：

```text
content/  = What should be learned（学习知识本体）
history/  = What actually happened（不可变行为事实）
state/    = What the system currently infers（可重建的派生状态）
```

原则：

- Git-tracked Text Files 是 Source of Truth。
- Small Files + Single Responsibility + Append-only History；禁止巨无霸单文件（不设计 `learning.yaml`、`progress.yaml`、`history.yaml` 持续追加到几万行）。
- 格式按数据性质选择：Markdown（学习文档、笔记、Daily Plan、Weekly/Analysis Report、知识解释）、YAML（配置、事件、状态、目标、结构化知识）、CSV（批量词汇、批量导入、表格型数据）、JSON（仅机器交换确实更合适时）。
- History 不静默覆盖；删除历史需要显式操作；State 可以重建；History 优先于 State。

推荐目录结构：

```text
AI_Learning_Template/
├── config/            # 配置：project.yaml + learning.yaml + srs/ 参数
├── content/           # 学习知识本体（Source of Truth）
│   ├── japanese/
│   │   ├── vocab/ kanji/ grammar/ reading/ listening/
│   └── labview/
│       ├── concepts/ patterns/ vis/ practices/ exercises/ projects/
├── history/           # 不可变事件（Append-only，Source of Truth）
│   ├── sessions/ reviews/ tests/ mistakes/ checkins/ plans/ imports/
├── state/             # 派生状态（可删除、可重建）
│   ├── global/ japanese/ labview/
├── src/ tests/ scripts/ tools/ docs/ spec/ artifacts/ .ai/
```

详细数据契约见 `docs/learning-data-model.md`、`docs/event-schema.md`、`docs/state-projection.md`、`docs/data-lifecycle.md`。

### 3.1 Self-Contained Curriculum 原则

- 每个受支持的学习领域必须独立提供完成既定目标所需的核心大纲、课程结构、学习内容与学习任务（`content/`），用户无需自行购买教材、搜索网页或准备资料即可执行系统安排的学习任务。
- 外部教材、网页、课程、PDF、视频与用户材料属于 **Optional External Materials**：可以补充、扩展、替换部分核心内容，但绝不是 Core Learning System 正常工作的前置条件。
- Planner 只从 Curriculum + Learning Content + Learning Task 中选择与调度，不负责创造课程、生成核心内容或搜索学习材料。
- 层级：Learning Goal → Curriculum → Syllabus/Learning Path → Learning Content → Learning Task → Planner → Learning Activity → Event → History → Projector → State。
- 具体模型与文件结构见 `docs/content-system.md`。

## 4. Event Model

### 4.1 Event Envelope

每个 Learning Event 使用统一信封：

| 字段 | 说明 |
| --- | --- |
| event_id | UUID，全局稳定唯一 |
| event_type | 事件类型（见 4.2） |
| schema_version | 事件 schema 版本（整数，从 1 递增） |
| timestamp | ISO 8601（含时区偏移） |
| device_id | 产生事件的设备（如 work-pc / home-pc） |
| subject | 学科（japanese / labview / global） |
| item_id / entity_id | 关联内容或实体（UUID；global 事件可为 null） |
| result | 结果摘要（correct / incorrect / grade / score / mode 等） |
| payload | 类型化附加数据（YAML 对象） |

示例：

```yaml
event_id: 3f2a9c10-0000-0000-0000-000000000001
event_type: review_completed
schema_version: 1
timestamp: 2026-08-29T12:30:15+08:00
device_id: work-pc
subject: japanese
item_id: 3f2a9c10-0000-0000-0000-000000000101
result: correct
payload:
  grade: 4
  mode: quiz
  response_ms: 3200
```

### 4.2 主要事件类型

| event_type | 含义 |
| --- | --- |
| content_imported | 内容导入/更新 |
| checkin_recorded | 每日 Check-in（可用时间/状态） |
| plan_created | 生成当日计划 |
| plan_replanned | 当天重新规划 |
| study_session_completed | 学习会话完成 |
| review_completed | 复习完成（含 grade） |
| test_completed | 测试完成（含逐题结果） |
| mistake_recorded | 错题/错误记录 |
| skill_practice_completed | LabVIEW 练习任务完成（含自评与证据） |
| plan_completed | 当日计划完成/部分完成 |

### 4.3 文件命名与不变量

- 文件命名：一个事件一个文件，`history/<type>/YYYY-MM-DD_HHMMSS_<device>_<event_id前8位>.yaml`（同秒由 event_id 前缀保证唯一）；详细规则见 `docs/event-schema.md` §5。
- Immutable / Append-only：已写入事件不修改、不删除；作废使用显式 void 事件或标记，不做物理删除。
- 稳定 ID：event_id / item_id / card_id 一律 UUID，禁止依赖本机自增序列。
- schema_version 支撑事件结构演进；Projector 按版本兼容读取。
- History 不因同步而丢失；双设备各自追加独立文件，Git 合并无冲突面。

## 5. State Projection

```text
history/
  ↓
Projector（确定性纯函数）
  ↓
state/
```

- Projector 以全部（或增量）事件为输入，确定性重建 Current State（MemoryState、统计、弱项、技能掌握度、当日计划状态）。
- State 可以删除并重新生成；State 与 History 不一致时，History 优先。
- State 可以提交 Git 便于 Codex 与用户阅读，但绝不作为唯一事实来源。
- 更换 SRS 算法 = 更换投影规则重算，无需数据迁移。

## 6. Multi-device Strategy

Work PC 与 Home PC 是对等学习终端，无 Master Device：

```text
Work PC:  git pull → 读取最新状态 → 学习 → 追加事件 → git commit → git push
Home PC:  git pull → 读取最新状态 → 学习 → 追加事件 → git commit → git push
```

原则：

- 不要让两个设备共同维护一个可变的大型状态文件；事件各自追加到独立小文件，state 由各设备投影重算。
- 合并冲突时以 history 为准，重新投影 state；不手工合并状态文件。
- 稳定 UUID + device_id 保证事件身份与来源可追溯。
- 提交粒度建议按学习会话/批量事件；离线可学习，网络仅用于 Git 同步，恢复网络后 pull/push 即可。

## 7. 核心模块

| 模块 | 职责 | 对外接口 | 依赖 |
| --- | --- | --- | --- |
| learning-content | content/ 内容导入、校验、检索 | ContentRepository | 文件系统 |
| event-store | history/ 追加式事件读写 | EventStore | 文件系统、Git |
| projector | 事件 → 状态确定性投影 | project(events) → State | event-store |
| srs-engine | 记忆调度算法（可插拔） | review(card, grade) → MemoryState | Domain |
| planner | Check-in + 自适应计划/重规划 | generate(checkin, state) → DailyPlan | srs-engine、stats、config |
| review-session | 复习/测试/练习会话 | start / grade / finish | learning-content、srs-engine、event-store |
| weakness-analysis | 错误聚合与弱项识别 | analyze(from, to) → WeaknessSnapshot | event-store |
| stats | 完成率/错误率/耗时/连续性聚合 | aggregate(from, to) → StatSnapshot | event-store |
| scheduler | 触发提醒与到期检查 | run_daily(now) | reminder、config |
| reminder | 提醒提供方抽象 | notify(summary) | 本地通知实现 |
| config | 配置加载（用户设置与算法参数） | load() → Settings | YAML |
| cli | 用户入口 | checkin / plan / review / test / practice / stats / import / remind | Application |

## 8. 数据模型

### 8.1 核心实体

| 实体 | 关键字段 | 说明 |
| --- | --- | --- |
| LearnerProfile | id、name、device_id、time_budget、subject_weights、quiet_hours、reminder_prefs、min/max_new_per_day、max_total_per_day、max_growth_rate、study_mode_thresholds | 用户偏好与约束 |
| ContentItem | id、subject、item_type、payload、tags、source、created_at | 内容本体；日语与 LabVIEW 为不同 payload 模板；日语含 jlpt_level；LabVIEW 含 difficulty/prerequisite 等 |
| Event | event_id、event_type、schema_version、timestamp、device_id、subject、item_id、result、payload | 统一事件信封（见 §4） |
| MemoryState | card_id、state(new/learning/review/lapsed)、due_at、interval_days、ease_factor、repetitions、lapses、stability、retrievability、srs_algorithm、srs_params | 调度单元状态；算法专属参数放 srs_params |
| DailyPlan | id、date、mode(minimum/standard/deep)、available_time_min、source_checkin、status(planned/done/partial/skipped)、generated_at、replanned_from | 每日计划 |
| PlanItem | plan_id、item_id、seq、kind(review/new/daily_test/practice/reading/listening)、subject | 计划明细 |
| Checkin | id、date、slots、note | 每日 Check-in 记录（可表达加班/不确定） |
| MistakeRecord | item_id、category、detail、ref_event_id | 错题/弱项记录（由 review/test 事件派生并显式记录） |
| Skill | id、subject=labview、skill_name、mastery_level、progress | LabVIEW 技能掌握度（由练习/测试事件派生） |
| StatSnapshot | date、completion_rate、error_rate、time_spent_min、new_introduced、backlog_count、adjusted_budget | 每日统计，派生数据 |

### 8.2 关系

- ContentItem 1—1 Card（MVP）；Card N—1 ContentItem。
- Event N—1 ContentItem / Card（按 item_id 关联）。
- DailyPlan 1—N PlanItem；Checkin 1—1 当日 DailyPlan 来源。
- MistakeRecord 由 review/test 事件派生；Skill 由 practice/test 事件派生。

### 8.3 Card 状态机

```text
New → Learning → Review ⇄ Lapsed
```

- 评分 grade >= 3：正常推进间隔。
- 评分 grade < 3：进入 Lapsed（interval 重置、repetitions 归零、lapses++）。
- Lapsed 复习成功回到 Learning/Review。

## 9. 数据流

```text
content/ 内容文件 → content_imported 事件 → 建立/更新 ContentItem

每日：Reminder → Daily Check-in → checkin_recorded 事件
  → planner 读取 state（due / backlog / 弱项 / 可用时间）
  → plan_created 事件 → DailyPlan（Minimum/Standard/Deep 三档）
  → 执行复习/测试/练习 → review_completed / test_completed /
    skill_practice_completed / mistake_recorded 事件
  → 当天变化（如加班）→ plan_replanned 事件 → 保留高优先级复习、
    减少新知识、调整实践任务
  → 当日结束 → plan_completed 事件

projector 增量/全量投影 → state/（MemoryState、统计、弱项、技能）
stats / weakness → 次日 planner 输入（backlog / 错误率 / 完成率 → 调节新卡量，受上下限约束）
```

## 10. 领域接入设计

### 10.1 日语学习

- 内容类型：vocab / kanji / grammar / reading / listening；条目带 jlpt_level（目标 N2、基线 N3）、优先级、标签。
- 词汇 payload：surface / kana / meaning / example（可扩展同反义词、搭配、例句翻译、音频引用）。
- 汉字 payload：character / onyomi / kunyomi / meaning / compounds。
- 语法 payload：pattern / usage / example。
- 阅读：文章引用 + 理解题；听力：音频引用 + 文本 + 题目（MVP 可先文本化）。
- 测试模式：日↔中选择、填空、自评、阅读判断、听力选择；Daily Test（daily_test）纳入计划项。
- 错题 → mistake_recorded → 弱项分析 → 次日计划与复习权重；测试结果真正影响 SRS 与学习量。

### 10.2 LabVIEW 学习

- 内容类型：concepts / patterns / vis / practices / exercises / projects。
- 学习管线：Understand → Follow Example → Reproduce → Modify → Independent Practice → Project Application。
- Practice/Exercise 字段：description、objective、difficulty、prerequisite、expected_result、evidence、completion、self_evaluation。
- 附件引用：图片、`.vi`、PDF、文档、示例工程。
- Skill / Mastery：技能掌握度由练习/测试事件派生；skill_practice_completed 事件携带自评与证据。
- `docs/labview/`（模板如何管理 LabVIEW 学习）与 `content/labview/`（真正的学习内容）职责区分见 `docs/labview/README.md`；现有 ATE 文档为待确认素材，不删除。

### 10.3 SRS / Spaced Repetition

- SRSAlgorithm 可插拔接口；第一版使用简单算法：艾宾浩斯间隔阶梯（间隔配置化，1d → 2d → 4d → 7d → 15d → 30d → 60d 仅为默认值，非固定事实）+ 简版 SM-2；未来可接 FSRS。
- MemoryState 统一输出：interval / ease / repetitions / lapses / stability / retrievability / next_review，并携带 srs_algorithm 与 srs_params。
- 算法唯一输入为复习/测试事件；更换算法 = 更换投影规则重算，无需数据迁移。
- 复习调度与错题恢复的正式定义见 `docs/review-system.md`（Phase 2.5：SimpleSRS、grade 语义、Candidate/Priority、Mistake Recovery）。

### 10.4 Check-in / Adaptive Planner / Reminder

- 流程：Reminder → Daily Check-in → Available Time → Adaptive Planner → Today's Plan。
- Check-in 可表达：午休 20 min + 晚上 50 min、今天可能加班、晚上暂时不确定。
- Planner 输入：今日可用时间、到期复习、Overdue、Review Backlog、近期测试结果、错误率、学科优先级、新知识量、学习连续性、最近完成率、最近超时情况。
- 计划优先级：紧急/逾期复习 → 高优先级复习 → 弱项强化 → 新知识 → LabVIEW Practice。
- 三档模式：Minimum / Standard / Deep Study；时间阈值配置化（`config/learning.yaml`）。
- 调节规则（启发式，受 min_new_per_day / max_new_per_day / max_total_per_day / max_growth_rate 约束）：Backlog ↑ → New ↓；错误率 ↑ → 弱项复习 ↑；长期完成率高且正确率高 → New 适度 ↑。
- plan_replanned：保留高优先级复习、减少新知识、调整实践任务，不简单判定 “Today Failed”。
- Reminder 与 Planner 通过端口解耦；第一版为 CLI/终端摘要 + 可选 Windows 通知；未来扩展 Windows Task Scheduler、邮件、Telegram、推送，但第一版不过度实现。
- Local-first：无网络也能学习、测试、记录、生成计划；网络仅用于 Git 同步。
- Planner 实现细节（Check-in → Available Time → Candidate/评分/选择 → plan_created）见 `docs/planner-system.md`。
- 运行时学习闭环（study start/complete、Task 解析、事件映射、Daily Progress）见 `docs/study-runtime.md`。

## 11. 平台依赖

- 硬件/仪器：无。
- 操作系统：Windows 10/11（本地，Work/Home 双设备）。
- 第三方：Git、uv、Python 3.12、pytest（开发）、pydantic（配置/模型）；无在线服务依赖。

## 12. 功能分期

### MVP（Phase 2/3 候选）

- content/ 内容知识库 + Markdown/CSV/YAML 导入
- Event Store（append-only 文本事件）
- Projector（确定性重建 state）
- SRS 核心（简单算法、可插拔接口）
- Daily Check-in + Adaptive Planner（三档模式、当天 Re-plan）
- 复习/测试/练习会话 + mistake 记录
- 统计与弱项分析
- CLI + 本地提醒（与 Planner 解耦）
- Multi-device Git 同步工作流（对等、无 Master）

### 后续 Phase

- FSRS 全算法与参数优化
- Anki 导入/导出
- Web/移动端
- SQLite 可选 local index/cache（非唯一 Source of Truth）
- 邮件/Telegram/移动推送提醒
- 语音/发音练习与评分
- LabVIEW 实操任务闭环（提交 VI、自动验收）
- 可视化仪表盘、目标与激励体系

## 13. 待定问题

- `docs/labview/` 现有 ATE 文档（ate-conventions、hardware-abstraction、vi-architecture）去留：建议作为 LabVIEW 内容种子迁入 `content/labview/` 或归档，待用户确认；当前不删除。
- 第一版默认 SRS 算法参数、三档时间阈值与配额默认值（Phase 2 配置化，不阻塞架构）。
- 本地通知的具体实现（Phase 2 确定）。
- 各事件类型 payload 的具体字段（Phase 2 细化；Event Envelope 已定）。
