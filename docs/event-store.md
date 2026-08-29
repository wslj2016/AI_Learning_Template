# Event Store（实现说明）

> Phase 2.2 实现文档。契约定义见 `docs/event-schema.md`；本文件描述实现与用法。

## 职责

- 追加（append）已校验事件到 `history/`，绝不修改已有事件。
- 加载（load）与列出事件，带严格诊断。
- 校验（validate）分 Schema 层与 Domain 层（`src/learning/events/validator.py`）。

## 文件布局

- 一个事件一个文件：`history/<type>/YYYY-MM-DD_HHMMSS_<device>_<event_id前8位>.yaml`。
- 目录映射：content_imported→`imports`、checkin_recorded→`checkins`、plan_*→`plans`、study_session_completed→`sessions`、review_completed→`reviews`、test_completed→`tests`、mistake_recorded→`mistakes`、skill_practice_completed→`skill_practices`。

## Append 语义

1. Schema 校验 + Domain 校验（任何失败都不落盘）。
2. 计算目标路径。
3. 重复检测：目标文件已存在或 `event_id` 已存在于历史 → `DuplicateEventError`，不允许静默覆盖。
4. 原子写入：同目录临时文件 → flush + fsync → `os.replace`；失败不留半成品。
5. 不修改任何其他事件文件。

## Loader 诊断

`EventLoader.load_all()` 对以下情况一律抛 `LoadError` 并列出定位信息，绝不静默忽略：

- 文件名不符合命名模式
- YAML 解析失败
- Envelope 校验失败（含字段/格式/枚举/schema_version）
- 文件内容与文件名不一致（event_id 前缀、device、时间）
- 事件位于错误目录
- 跨文件 `event_id` 重复

## CLI

```text
uv run learning validate-event <file>            # 校验单个事件文件
uv run learning append-event <file> [--device]  # 校验并追加到 history/
uv run learning list-events [--type] [--date]   # 列出事件（确定性排序）
uv run learning rebuild-state                   # 从 history/ 重建 state/
```

`device_id` 可经 `--device` 注入（与文件内不一致时报错）；仓库根目录自动探测（向上查找 `config/project.yaml`）。
