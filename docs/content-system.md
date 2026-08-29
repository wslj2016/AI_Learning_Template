# Content System（Curriculum & Learning Content）

> Phase 2.3 实现文档。Self-Contained Curriculum 原则见 `docs/architecture.md` §3.1；模型定义见 `docs/learning-data-model.md` §12。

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
- Semantic 层：模块 items 引用存在、前置模块存在、task item 引用存在、relations target 存在、任务 self_contained、课程完成标准非空、核心内容深度字段完整。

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
