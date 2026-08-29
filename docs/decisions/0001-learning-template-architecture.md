# ADR-0001 AI_Learning_Template 架构

## Status

Proposed（等待用户确认后转为 Accepted）

## Context

- 需要把通用 AI 辅助软件开发模板（AI_Project_Template）实例化为个人学习管理系统。
- 需要确定：分层架构、核心模块、数据模型、SRS 算法策略、每日计划与动态调节机制、Reminder/Scheduler 设计、MVP 范围。
- 用户同时学习日语与 LabVIEW，学习内容类型差异大（记忆型 vs 概念+实操型），需要统一的调度模型承载两类内容。

## Decision

1. 采用四层应用架构 + Config 横切：Interface → Application → Domain ← Infrastructure；Domain 通过 Ports & Adapters 与时钟、存储、通知解耦。
2. 以 Card 为统一调度单元，LearningItem 为内容本体，ReviewLog 为算法唯一输入。
3. SRS 算法可插拔：MVP 默认“艾宾浩斯间隔阶梯 + 简版 SM-2”，数据模型预留 FSRS 字段（stability / retrievability）。
4. 每日计划由 planner 生成：到期复习优先、按学科权重分配预算、新卡配额受动态调节规则约束。
5. 动态调节采用启发式规则（完成率/错误率/超时反馈），有上下限保护。
6. Scheduler 与 Reminder 采用端口抽象：MVP 本地触发 + 终端/系统通知，后续可扩展。
7. MVP 范围：本地 CLI + SQLite，不包含云同步、移动端、Anki 同步、发音评分。

## Consequences

优点：

- 领域逻辑可单测，算法可替换（艾宾浩斯/SM-2/FSRS 同接口）。
- 提醒与调度可扩展，不锁定实现。
- 治理骨架继承自 AI_Project_Template，AI 可长期维护。

缺点：

- 本地单机形态限制多设备使用，需在后续 Phase 引入同步。
- 启发式动态调节需要真实使用数据校准，初始参数需人工观察调整。
- 学习内容需要人工准备与导入，初期内容建设成本较高。

## 待确认项

- 默认提醒时间与免打扰时段。
- 日语/LabVIEW 的初始权重配比。
- 每日最大新卡数与总学习量上限。
