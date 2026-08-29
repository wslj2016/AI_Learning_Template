# Encoding Rules

## 1. Default Encoding

- 所有项目文本文件默认使用 `UTF-8 without BOM`。

## 2. Applicable Files

以下扩展名与配置文件必须遵守本规则：

- `.md`
- `.yaml` / `.yml`
- `.json`
- `.xml`
- `.txt`
- `.csv`
- `.py`
- `.ps1`
- `.bat`
- `.editorconfig`
- `.gitignore`
- `.gitattributes`

## 3. Prohibited Encoding

禁止使用：

- GBK
- ANSI
- Shift-JIS
- EUC-JP

## 4. Line Ending Rule

- 所有文本文件统一使用 `LF` 换行符。
- 禁止 `CRLF` 与混合换行。

## 5. AI File Operation Rule

AI 创建、修改文件时必须：

1. 使用 UTF-8 without BOM。
2. 不使用系统默认编码。
3. 修改前确认文件编码。
4. 发现非 UTF-8 文件时先转换，再修改；不得直接覆盖导致内容丢失。

## 6. Verification Rule

- 提交前执行 `tools/encoding_check.ps1` 检查编码、BOM 与换行符。
- 任何 `FAIL` 必须先转换并复检，再提交。

## 7. Ownership

- Owner: `.ai/encoding-rules.md`
- 本文件是 Encoding Governance 的唯一 Owner 文件；其他文件只引用、不复制规则正文。
- 本文件不登记 governance-index，不新增治理规则 ID。
