# Content System（Curriculum & Learning Content）

> Phase 2.3/2.4 实现文档。Self-Contained Curriculum 原则见 `docs/architecture.md` §3.1；模型定义见 `docs/learning-data-model.md` §12。

## 1. 层级

```text
Learning Goal → Curriculum → Syllabus/Learning Path → Learning Content → Learning Task
```

职责：

- Curriculum：为实现目标需要学什么（模块、前置、完成标准）。
- Syllabus/Learning Path：按什么顺序学（module order / prerequisite）。
- Learning Content：具体知识（LearningItem）。
- Learning Task：用户现在做什么动作（引用 Item，映射到既有 Event Type）。
- External Material：可选旁路增强，永不是 Core 前置条件。

## 2. 文件结构

```text
content/<domain>/curriculum.yaml        # Curriculum + Modules
content/<domain>/tasks.yaml             # Learning Tasks
content/<domain>/<type>/<slug>.yaml     # Learning Items
content/external/materials.yaml         # Optional External Materials（仅元数据）
```

当前领域：

- `content/japanese/`：JLPT N2 课程（vocab / kanji / grammar / reading / listening）。
- `content/labview/`：LabVIEW 核心课程（concepts / patterns / vis / practices / exercises / projects）。

## 3. 稳定标识

- 内容文件使用人类可读 `slug`（如 `grammar-wake-dewa-nai`）。
- `item_id = uuid5("ai-learning:<domain>:<item_type>:<slug>")`，由 Loader 确定性生成，跨设备一致；文件也可显式提供 `item_id` 覆盖。
- 每个 Item 必须有 `content_version`（正整数），Curriculum 必须有 `version`；修改内容只递增版本，历史 Event 不修改。

## 4. 校验（Schema + Semantic）

`ContentValidator` 分层校验：

- Schema 层：必填字段、类型、枚举（status / item_type / event_type）、版本正整数、relations 结构、模块 order 唯一。
- Semantic 层：模块 items 引用存在、前置模块存在且无环（DAG）、task item 引用存在、relations target 存在、任务 self_contained、课程完成标准非空、核心内容深度字段完整、条目全部可被模块触达且被任务引用（informational 除外）。

CLI：`uv run learning validate-content`。

## 5. 内容深度

核心条目至少包含 Explanation + Example + Practice（Practice 经 Learning Task 提供）；重要条目补充 Common Mistakes / Relations / Assessment。严禁用「请自行搜索/购买教材」作为唯一学习材料。

## 6. Learning Task → Event

| Task 类型 | Event Type |
| --- | --- |
| 词汇/汉字/概念 Recall | review_completed |
| 语法/阅读/听力答题 | test_completed |
| LabVIEW Practice / Exercise / Project | skill_practice_completed |
| 会话收尾 | study_session_completed |

不新增 Event Type；任务通过 `item_slugs` 引用已有 Learning Item。

## 7. 自包含保证

- 核心任务全部 `self_contained: true`，校验器强制。
- 删除/不提供 `content/external/` 后，课程仍可 validate / load / 执行（有独立性测试覆盖）。
- `content/` 中禁止保存 user_answer / score / mastery / weakness / review_due（这些属于 History / State）。

## 8. 扩展新领域

1. 在 `content/<domain>/` 创建 `curriculum.yaml`（目标、模块、顺序、前置、完成标准）。
2. 创建 Learning Items（按领域子目录与字段约定）。
3. 创建 `tasks.yaml`（引用 item slug + 映射 Event Type）。
4. 运行 `uv run learning validate-content` 与测试。
5. 可选：在 `content/external/materials.yaml` 登记外部参考（仅元数据）。

## 9. Japanese Curriculum（v2）

- Goal：通过 JLPT N2。
- 9 个阶段模块（顺序 = 课程路线）：Foundation → Vocabulary Core → Kanji Core → Grammar Core → Reading → Listening → Integrated → Review → Comprehensive。
- 内容：64 词汇（12 语义组）/ 34 汉字 / 19 语法（含 3 对比组）/ 10 阅读 / 6 听力（transcript-first）= 133 条目；9 个任务。
- 质量规则：`target_level: N2`（课程导向分类，非官方词表声明）；语法对比组独立成条；听力全部 `transcript_only: true`。

> 声明：本课程为 **N2-oriented 自包含课程**，不声称覆盖官方 JLPT N2 全部词汇/语法；LabVIEW 课程为面向当前学习目标与测量/测试工作场景的 Core Curriculum，不声称覆盖全部 LabVIEW。

## 10. LabVIEW Curriculum（v2）

- Goal：独立掌握 LabVIEW 基础与测量/测试自动化应用。
- 8 个阶段模块（Stage 1–8）：Fundamentals → VI Basics → Structures → Error Handling → Patterns → DAQ → Test Engineering → Project Practice。
- 内容：18 概念 / 4 模式 / 3 VI / 11 练习 / 6 习题 / 3 项目 = 45 条目；12 个任务。
- 知识分类：通用 LabVIEW、测量/测试自动化、项目特定 ATE（原文档保留，见 `docs/labview/README.md`）。

## 11. Content Statistics

`uv run learning content-stats` 输出确定性统计（不依赖时间/随机）：

- curriculum / module / item / task / external material 数量
- items by domain / type；tasks by domain / kind
- prerequisite_count、relation_count
- self_contained_coverage（核心任务自包含比例）
- orphan_item_count（未被模块触达的条目）、unreferenced_item_count（未被任务引用的条目）
- unresolved_reference_count（引用/前置/关系断裂数）

## 12. 内容质量规则

- 核心条目至少 Explanation + Example + Practice（Practice 经 Task 提供）。
- 不伪造官方 JLPT 词表/编号、不虚构 LabVIEW API 行为（实现细节标注“以所用驱动为准”）。
- 不要求用户自行搜索/购买材料；External Material 永远可选。
- 版本：修改条目递增 `content_version`；课程调整递增 curriculum `version`；item_id（uuid5(slug)）终身不变。
- 新增内容必须满足覆盖规则：每个条目被模块触达且被任务引用（或标记 `informational: true`）。

## 13. CLI 命令总览

```text
uv run learning validate-content        # Schema + Semantic 校验
uv run learning validate-independence   # 不加载 external 时校验
uv run learning content-stats           # 确定性内容统计
uv run learning list-curriculum / show-curriculum <id>
uv run learning list-content [--domain] [--type] / show-content <slug|item_id>
uv run learning list-tasks [--domain] [--kind] / show-task <task_id>
```

## 14. 内容扩充指南

1. 先规划模块路线与前置（无环），再写内容。
2. 新条目用新 slug（item_id 自动稳定派生）；修改既有条目递增 content_version。
3. 按条目类型满足深度字段（见 `src/learning/content/validator.py` ITEM_CONTENT_FIELDS）。
4. 把新条目加入对应模块并至少一个任务，否则 validate-content 报 unreferenced/orphan。
5. 运行 `uv run learning validate-content`、`content-stats` 与 pytest。

## 15. Content Quality Report（Phase 2.8）

`learning content-stats --quality` 输出确定性质量报告：

- 基础计数：curriculum / module / item / task
- coverage（条目覆盖率）、orphan / unreferenced / unresolved
- content_depth_ok_count、weak_content_count、missing_required_field_count（含明细）
- self_contained_coverage、task_executable_count / problems
- external_dependency_count（核心内容中的“必须外部资料”短语命中，必须为 0）
- backward_relation_count（跨模块向后引用，信息性指标）
- domain_breakdown（Japanese / LabVIEW 各类型的 count 与 depth_ok）

配套审计命令：`learning validate-self-contained-runtime`（21/21 任务无需外部材料即可完整执行）。
