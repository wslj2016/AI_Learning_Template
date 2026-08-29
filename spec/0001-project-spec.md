# Spec-0001: AI_Learning_Template 项目定义

- 状态：Draft
- 作者：Codex（初稿，待用户 Review）
- 日期：2026-08-29

## 背景

个人同时学习日语与 LabVIEW，需要以艾宾浩斯遗忘曲线 / 间隔重复为核心的学习管理系统：自动生成每日计划、记录复习与测试结果、动态调节学习量。通用项目管理模板 AI_Project_Template 已存在，本工程在其治理框架上实例化。

## 需求

- REQ-0001：工程骨架与治理体系（继承 AI_Project_Template 七层治理、Task Lifecycle、Artifact Management）。
- REQ-0002：学习内容库（日语：词汇/汉字/语法；LabVIEW：概念/VI 模式/实践任务）与文件导入。
- REQ-0003：SRS 记忆调度（艾宾浩斯间隔阶梯 + 简版 SM-2，预留 FSRS）。
- REQ-0004：每日计划生成（到期复习 + 新卡配额 + 学科权重）。
- REQ-0005：动态学习量调节（基于完成率/错误率/耗时的启发式规则）。
- REQ-0006：复习/测试会话与 ReviewLog 记录。
- REQ-0007：本地提醒与每日调度触发。
- REQ-0008：统计（完成率/错误率/连续天数）。

## 验收标准

- [ ] Phase 1：治理骨架 + 项目定义/边界/架构文档完成；governance-check 6 PASS；ai-health-check 无 FAIL。
- [ ] MVP：CLI 可完成内容导入、复习、测试、计划生成、统计闭环。
- [ ] MVP：模拟数据下动态调节规则表现符合 6.6 节设计。
- [ ] MVP：SRS 算法接口支持至少两种实现并可切换。

## 范围

- 包含：内容管理、SRS、计划、复习/测试、统计、提醒、CLI、SQLite。
- 不包含：云同步、移动/Web、Anki 同步、发音评分、LabVIEW 自动验收（后续 Phase）。

## 依赖与风险

- 依赖：AI_Project_Template 治理骨架（只读引用）；uv + Python 3.12 环境。
- 风险：内容建设成本高；启发式参数需真实数据校准；提醒实现依赖 Windows 本地能力。
