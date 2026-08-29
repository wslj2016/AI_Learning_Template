# ADR-0001 AI_Learning_Template 架构

## Status

Accepted（2026-08-29 用户确认；此前为 Proposed，接受前已按确认的最终架构修订）

## Context

- 需要建立独立的个人 AI Learning Assistant / Learning Management Template，首批学科为日语（JLPT N2）与 LabVIEW，未来可扩展其他技术技能。
- AI_Project_Template 提供了治理设计思想（七层治理、Task Lifecycle、Artifact Management、Quality Gate）；本系统是独立学习系统，不是其项目实例。
- 需要确定：分层架构、存储方案、历史/状态模型、多设备同步、SRS 算法策略、Check-in / 自适应计划与 Reminder、MVP 范围。
- 用户于 2026-08-29 确认最终架构决策（见 Revision History）。

## Decision

1. 分层架构：Interface → Application → Domain ← Infrastructure，Config 横切；Domain 通过 Ports & Adapters 与存储、时钟、通知解耦。
2. Storage：第一版采用 Human-readable Text Files + Git 作为 Source of Truth；`content/`（知识本体）、`history/`（不可变事件）、`state/`（派生状态）职责分离；Small Files + Append-only；禁止巨无霸单文件。
3. History：Append-only Learning Events，统一 Event Envelope（event_id / event_type / schema_version / timestamp / device_id / subject / item_id / result / payload）；事件 immutable，使用稳定 UUID + device_id。
4. State：Derived / Rebuildable State；`history → projector → state`；State 可删除并重新生成；State 与 History 不一致时 History 优先；State 可提交 Git 但绝不作为唯一事实来源。
5. Multi-device：Work PC / Home PC 为对等终端，Git workflow（pull → study → append events → push），无 Master Device；不共同维护可变大型状态文件。
6. SQLite：第一版不使用 SQLite；未来仅允许作为 optional local index / cache，永不能成为唯一 Source of Truth。
7. SRS：算法可插拔；第一版使用简单算法（间隔阶梯配置化 + 简版 SM-2），数据模型预留 SM-2 / FSRS 字段；更换算法 = 更换投影规则重算，无需数据迁移。
8. Reminder 与 Adaptive Planner 解耦；Daily Check-in 决定当天可用时间；支持 Minimum / Standard / Deep 三档；支持当天 `plan_replanned`。
9. 学习量调节：Review Backlog、测试结果、错误率等影响新卡量与复习量，受 min_new_per_day / max_new_per_day / max_total_per_day / max_growth_rate 约束。
10. Local-first / Offline-capable：无网络也能学习、测试、记录、规划；网络仅用于 Git 同步。
11. 领域模型：Japanese 与 LabVIEW 使用不同学习模型（记忆型内容 vs 概念 + 实操型内容）。
12. MVP 范围：本地 CLI + 文本存储 + 事件 + 投影 + 简单 SRS + Check-in/Planner + 本地提醒；不含云依赖、移动端、Anki 同步、发音评分、LabVIEW 自动验收。

## Consequences

优点：

- 学习数据完全透明、可读、可审查，Codex 可直接读取理解。
- Git 同步友好：双设备追加独立小文件，合并冲突最小化；无 Master。
- State 可重建，算法可替换，无数据库迁移负担。
- 治理骨架继承 AI_Project_Template 设计思想，AI 可长期维护。

缺点：

- 事件 schema 与投影需要版本管理，实现复杂度略高于直接写库。
- 启发式动态调节需要真实使用数据校准，初始参数需人工观察调整。
- 学习内容需要人工准备与导入，初期内容建设成本较高。
- Git 使用纪律（学习前 pull、按会话提交、push 前确认）需要用户配合。

## Revision History

| 日期 | 变更 | 状态 |
| --- | --- | --- |
| 2026-08-29 | 初稿（四层架构、SQLite MVP、单机形态） | Proposed |
| 2026-08-29 | 按用户确认的最终架构修订：Text Files + Git、Append-only Event、Derived State、Multi-device 对等、第一版无 SQLite、Check-in/Adaptive Planner 三档与 Re-plan | Accepted |

## 待确认项

- 具体默认值（三档时间阈值、学科权重、每日配额、默认提醒时间与免打扰时段）属 Phase 2 配置项，不阻塞架构。
