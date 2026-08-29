# Profile: 日语学习

## 适用内容

词汇、汉字、语法、阅读、听力；目标 JLPT N2，基线 N3。

## 内容模型

- 词汇：surface / kana / meaning / example（可扩展同反义词、搭配、例句翻译、音频引用）
- 汉字：character / onyomi / kunyomi / meaning / compounds
- 语法：pattern / usage / example
- 阅读：文章引用 + 理解题
- 听力：音频引用 + 文本 + 题目（MVP 可先文本化）
- 元数据：jlpt_level、优先级、标签

## 测试模式

- 日→中 / 中→日 选择、填空、自评
- 阅读判断、听力选择
- Daily Test（daily_test）纳入计划项

## 错题与弱项

- 错题 → mistake_recorded 事件 → 弱项分析 → 次日计划与复习权重调整

## 导入格式

- Markdown / CSV / JSON（MVP）；后续 Anki .apkg

## 调度权重

- 日语为默认主学科（subject_weights 可配置），新卡与复习配额在 planner 中按权重分配。
