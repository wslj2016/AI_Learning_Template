# 术语表（Learning Template / Architecture Terminology）

说明：本表登记学习系统与学习领域的稳定术语；学习内容正文（`content/`）不复制术语定义。新增术语按此格式追加。

## 学习系统 / 架构术语

| 术语 | 缩写 | 定义 |
| ---- | ---- | ---- |
| Source of Truth | - | 事实来源：Git-tracked 文本文件（`content/` 与 `history/`） |
| Learning Event | Event | 一次学习行为的不可变记录 |
| Append-only | - | 只追加、不修改/不删除的历史写入模式 |
| State Projection | Projection | 由事件历史确定性重算当前状态的过程 |
| Projector | - | 执行 State Projection 的组件（纯函数） |
| Derived State | - | 由历史派生的、可删除重建的状态（`state/`） |
| Event Envelope | - | 统一事件外壳（event_id / event_type / schema_version / timestamp / device_id / subject / item_id / result / payload） |
| Schema Version | - | 事件契约版本（正整数），非 Git 版本 |
| Learning Task | - | 工作单元：内容定义（Practice/Exercise 模板）或计划实例（PlanItem） |
| Learning Attempt | - | 一次作答/练习尝试（记录于事件 payload） |
| PlanItem | - | 日计划中的任务实例（planned → done/skipped） |
| Mastery / Weakness | - | State 派生：掌握程度估计 / 弱项推断 |
| Daily Check-in | Check-in | 每日报告当天可用时间/状态的行为 |
| Adaptive Planner | - | 根据可用时间、到期复习、Backlog 等生成/调整日计划 |
| Review Backlog | Backlog | 逾期未完成复习的累积量 |
| Minimum / Standard / Deep | - | 三种学习强度档位 |
| Spaced Repetition | SRS | 间隔重复调度 |
| Active Recall | - | 主动回忆式复习 |
| Lapsed | - | 记忆状态：复习失败后回到学习期 |

## 日语术语

| 术语 | 定义 |
| ---- | ---- |
| JLPT | 日语能力测试（N1–N5；本系统目标 N2） |
| 音读（onyomi） | 汉字源自汉语的读音 |
| 训读（kunyomi） | 汉字日语固有读音 |
| 组词（compounds） | 汉字构成的复合词 |
| 词汇 / 汉字 / 语法 / 阅读 / 听力 | 日语五类学习内容 |

## LabVIEW 术语

| 术语 | 定义 |
| ---- | ---- |
| VI | LabVIEW 程序（Virtual Instrument） |
| lvlib | LabVIEW 库 |
| Pattern | 可复用 VI 模式 |
| Practice / Exercise / Project Task | 练习 / 习题 / 项目任务 |
| Skill Mastery | 技能掌握度（由练习/测试事件派生） |
| 学习管线 | Understand → Follow Example → Reproduce → Modify → Independent Practice → Project Application |

## 保留待确认（来源：AI_Project_Template）

| 术语 | 定义 | 说明 |
| ---- | ---- | ---- |
| DUT | 被测设备 | 模板 ATE 约定术语 |
| ATE | 自动测试设备 | 模板 ATE 约定术语 |
| HIL | 硬件在环 | 模板 ATE 约定术语 |
| 固件 / 上位机 | - | 模板 ATE 约定术语 |

说明：以上条目为机械复制残留，既不属于学习系统术语，也不属于学习内容本体。暂保留不删除；建议后续由用户确认后迁移至 `content/labview/` 作为学习素材，或按用户决定移除。
