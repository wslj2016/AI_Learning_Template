# 架构

> 本文档描述稳定边界，变更需新增 ADR（引用 AGENTS.md 硬约束 ADR-001）。

## 1. 概述

- 项目目标：以间隔重复（艾宾浩斯遗忘曲线）为核心的个人学习管理系统模板，自动生成每日学习计划并根据表现动态调节学习量。
- 系统形态：本地 CLI 应用（Python 3.12），SQLite 本地持久化，无外部服务依赖（MVP）。
- 运行平台：Windows 本地桌面。

## 2. 分层架构

依赖方向单向：Interface → Application → Domain ← Infrastructure（依赖倒置），Config 横切。

| 层 | 职责 | 关键约束 |
| --- | --- | --- |
| Interface Layer | CLI 子命令、输入输出、提示 | 不包含业务规则 |
| Application Layer | 用例编排：复习、测试、计划、调度、统计 | 调用 Domain；通过 Port 访问基础设施 |
| Domain Layer | 领域模型与算法：Item / Card / MemoryState、SRS、计划规则 | 纯逻辑，无 I/O；时钟/存储/通知用 Port 抽象 |
| Infrastructure Layer | SQLite 仓储、文件导入、本地通知、系统时钟 | 实现 Port；可替换、可测试 |
| Config | 用户设置与算法参数（YAML） | 单一配置源，配合 `config/project.yaml` |

Ports & Adapters：Domain 定义接口（SRSAlgorithm、Repository、Clock、ReminderProvider、SchedulerTrigger），Infrastructure 提供实现，保证算法可单测、提醒可替换。

## 3. 核心模块

| 模块 | 职责 | 对外接口 | 依赖 |
| --- | --- | --- | --- |
| learning-content | 学习内容（日语/LabVIEW）导入、校验、检索 | ContentRepository | 文件系统、SQLite |
| srs-engine | 记忆调度算法：艾宾浩斯间隔阶梯 + 简版 SM-2；预留 FSRS | review(card, grade) → MemoryState | Domain |
| planner | 每日计划生成与动态负载调节 | generate(date, stats) → DailyPlan | srs-engine、stats、config |
| review-session | 复习/测试会话：出题、评分、写 ReviewLog | start / grade / finish | learning-content、srs-engine |
| scheduler | 到期计算、每日触发、幂等调度 | run_daily(now) | planner、clock、reminder |
| reminder | 提醒提供方抽象 | notify(summary) | 本地通知实现 |
| stats | 聚合完成率/错误率/耗时，输出调节输入 | aggregate(from, to) → StatSnapshot | ReviewLog、DailyPlan |
| config | 用户设置与算法参数加载 | load() → Settings | YAML |
| cli | 用户入口 | review / plan / test / import / stats / remind | Application 层 |

## 4. 数据模型

### 4.1 核心实体

| 实体 | 关键字段 | 说明 |
| --- | --- | --- |
| LearnerProfile | id、name、time_budget_min、max_new_per_day、max_total_per_day、subject_weights、quiet_hours、reminder_prefs | 用户偏好与约束 |
| LearningItem | id、subject(japanese/labview)、item_type、payload、source、created_at | 内容本体；日语与 LabVIEW 为不同 payload 模板 |
| Card | id、item_id、state(new/learning/review/lapsed)、due_at、interval_days、ease_factor、repetitions、lapses、stability、retrievability | 调度单元；MVP 中 1 个 Item 对应 1 张活跃卡 |
| ReviewLog | id、card_id、reviewed_at、grade(0-5)、mode(review/quiz)、response_ms、correct | 每次复习/测试记录 |
| DailyPlan | id、date、subject_breakdown、total_items、estimated_minutes、status(planned/done/partial/skipped)、generated_at | 每日计划 |
| PlanItem | plan_id、card_id、seq、kind(review/new/quiz)、subject | 计划明细 |
| Test / TestResult | test_id、item_id、answer、correct、graded_at | 测试与逐题结果 |
| StatSnapshot | date、completion_rate、error_rate、time_spent_min、new_introduced、adjusted_budget | 每日统计，动态调节输入 |

### 4.2 关系

- LearningItem 1—1 Card（MVP）
- Card 1—N ReviewLog
- DailyPlan 1—N PlanItem；PlanItem N—1 Card
- Test 1—N TestResult；TestResult N—1 Card

### 4.3 Card 状态机

```text
New → Learning → Review ⇄ Lapsed
```

- 评分 grade >= 3：正常推进间隔。
- 评分 grade < 3：进入 Lapsed（interval 重置为 1d、repetitions 归零、lapses++）。
- Lapsed 复习成功回到 Learning/Review。

## 5. 数据流

```text
导入内容 → learning-content 校验 → LearningItem 落库 → 创建 New 状态 Card

每日触发 → scheduler.run_daily(now)
  → 收集 due Card（due_at <= now）
  → planner 生成 DailyPlan（到期复习 + 新卡配额 + 动态调节）
  → reminder 推送“今日计划”摘要

复习/测试 → review-session 按 PlanItem 出题
  → 用户评分/作答 → 写 ReviewLog
  → srs-engine 更新 Card 状态与 due_at

反馈循环 → stats.aggregate()（完成率/错误率/耗时）
  → 次日 planner 调整新卡配额与复习量
```

## 6. 领域接入设计

### 6.1 日语学习接入

- 内容类型：词汇（surface / kana / meaning / example）、汉字（字形 / 音读 / 训读 / 组词）、语法（pattern / usage / example）。
- 卡片模板与题型：日→中 / 中→日词汇卡、汉字读音/组词卡、语法填空/判断卡；MVP 支持选择、填空、自评。
- 导入：Markdown / CSV / JSON 词表；后续 Anki .apkg。
- 计划体现：日语为默认主学科，按 subject_weights 分配复习与新卡配额。

### 6.2 LabVIEW 学习接入

- 内容类型：概念卡（名称 / 定义 / 用途 / 示意图引用）、VI 模式卡（模式名 / 场景 / 步骤 / VI 引用）、实践任务卡（目标 / 验收标准 / 附件引用）。
- 测试模式：概念卡用自评/选择；实践任务卡进入“练习计划”，完成后自评并登记，不进入选择题。
- 内容来源：`docs/labview/` 专项约定（ate-conventions、hardware-abstraction、vi-architecture）、个人项目经验、LabVIEW 文档。
- 附件支持：图片、.vi 路径、说明文档，由 infrastructure 层解析为可展示内容。

### 6.3 艾宾浩斯 / Spaced Repetition 接入

- srs-engine 提供 SRSAlgorithm 接口，MVP 提供两种实现：
  1. 默认艾宾浩斯间隔阶梯：1d → 2d → 4d → 7d → 15d → 30d → 60d（可配置），达标推进阶梯，失败回退。
  2. 简版 SM-2：grade 0-5；grade >= 3 时 interval × ease，ease 按 grade 调整；grade < 3 重置并 lapses++。
- 预留 FSRS：Card 已建模 stability / retrievability 字段，后续可替换为 FSRS 算法实现。
- 所有算法输出统一 MemoryState；ReviewLog 是算法唯一输入；算法可单测、可对比。

### 6.4 每日计划生成

planner.generate(date, stats) 步骤：

1. 取 due Card（overdue 天数降序）。
2. 按 subject_weights 与最近统计把预算分配给 Japanese / LabVIEW。
3. 复习量 = min(due_count, max_total_per_day)；新卡量 = min(new_quota, max_new_per_day)。
4. 生成 PlanItem 序列：紧急复习 → 常规复习 → 新卡 → 实践任务；科目交替。
5. 估算时间 = Σ(卡片预估秒数)；超预算则削减新卡或提示用户。
6. 持久化 DailyPlan，返回摘要。

### 6.5 测试对记忆调度的影响

- 测试（quiz）结果按题目映射到 Card，写 ReviewLog（mode=quiz）。
- 答对 → 等价 grade >= 4 的成功复习，正常推进间隔。
- 答错 → grade < 3，Card 进入 Lapsed：interval 重置为 1d、repetitions 归零、lapses++，ease 有下限保护。
- 聚合层面：测试错误率进入 StatSnapshot，影响次日新卡配额与复习量（见 6.6）。

### 6.6 动态调整每日学习量

stats + planner 形成闭环，MVP 使用启发式规则：

| 输入 | 规则 | 输出 |
| --- | --- | --- |
| 7 日平均完成率 < 70% | 新卡配额 × 0.8（下限 0） | new_quota 下调 |
| 7 日平均错误率 > 30% | 新卡配额 × 0.8，复习配额 × 1.2 | 减少引入、加强复习 |
| 7 日连续完成率 >= 90% | 新卡配额 × 1.1（上限 max_new_per_day） | new_quota 上调 |
| 单日耗时超预算每周 >= 2 次 | 新卡配额 × 0.8 | 防超载 |

所有调整受上下限约束（0 <= new_quota <= max_new_per_day；total <= max_total_per_day），避免剧烈波动。

### 6.7 Reminder / Scheduler 设计

- Scheduler：
  - 每日固定时间触发（默认 07:00，可配置）；到点调用 planner 生成当日计划。
  - 幂等：以 date 为 key 记录 last_generated_date，同日重复触发不重复生成。
  - 时钟注入（Clock Port），可测试；提供手动触发（cli plan --now）。
  - 触发器抽象 SchedulerTrigger：MVP 为“应用启动时检查 + CLI 手动触发”，后续接 Windows 任务计划程序或云 cron。
- Reminder：
  - ReminderProvider.notify(summary) 抽象；MVP 实现为终端摘要 + 本地系统通知。
  - 尊重 quiet_hours（如 22:00-07:00 不提醒）；失败重试一次，不阻塞主流程。

## 7. 平台依赖

- 硬件/仪器：无
- 操作系统：Windows 10/11（本地）
- 第三方库：uv、Python 3.12、pytest（开发）、pydantic（配置/模型）；SQLite 使用标准库 sqlite3

## 8. 功能分期

### MVP（Phase 2/3 候选）

- 内容库 + Markdown/CSV/JSON 导入
- SRS 核心（艾宾浩斯间隔阶梯 + 简版 SM-2）
- 复习/测试会话（选择、填空、自评）
- 每日计划生成 + 动态负载调节（启发式）
- 本地提醒（终端 + 系统通知）
- SQLite 持久化 + CLI
- 统计（完成率/错误率/连续天数）

### 后续 Phase

- FSRS 全算法与参数优化
- Anki 导入/导出
- Web/移动端与多设备同步
- 邮件/Telegram/移动推送提醒
- 语音/发音练习与评分
- LabVIEW 实操任务闭环（提交 VI、自动验收）
- 可视化仪表盘、目标与激励体系
- 多用户/云端部署

## 9. 待定问题

- FSRS 是否在 MVP 后立即引入（依赖历史数据量）。
- Anki 导入的优先级。
- 是否将 `docs/labview/` 内容批量转化为 LabVIEW 初始卡片（建议 Phase 2 做内容种子）。
- 本地通知的具体实现（类库或 PowerShell 弹窗）待 Phase 2 确定。
