# AI_Learning_Template

面向个人的 AI 辅助学习管理系统模板：以艾宾浩斯遗忘曲线 / 间隔重复（Spaced Repetition）为核心，自动生成每日学习计划，并根据复习与测试表现动态调整每日学习量。首批接入两个学习领域：日语与 LabVIEW。

## 与 AI_Project_Template 的关系

本工程是 `E:\VMWare_Share\CodexWorkspace\AI_Project_Template`（通用 AI 辅助软件开发项目模板）的实例化应用：

- 继承其七层治理模型（Entry / Convention / Review / Quality Gate / Execution / Record / Closing）、Task Lifecycle 与 Artifact Management。
- 绑定实现语言 profile：`python-automation`（uv + Python 3.12 + pytest）。
- 新增学习领域架构与领域 profile：日语学习、LabVIEW 学习。

## 使用方式

1. 阅读 `AGENTS.md` 并按读取顺序恢复上下文。
2. 按 `spec/0001-project-spec.md` 确认 Project Definition。
3. 按 `docs/system-boundary.md` 确认系统边界。
4. 按 `docs/architecture.md` 了解整体架构、核心模块与领域接入设计。
5. 后续 Phase 按 Spec/ADR 驱动实施，先实现 SRS 核心与 CLI（MVP）。

## 文档索引

- AI 入口：`AGENTS.md`
- 质量规则：`AI_REVIEW_RULES.md`
- 质量门：`AI_QUALITY_GATE.md`
- 项目定义：`docs/project-context.md`
- 系统边界：`docs/system-boundary.md`
- 架构：`docs/architecture.md`
- 决策记录：`docs/decisions/`
- Spec：`spec/`
- Artifact Registry：`artifacts/`
- 领域 Profile：`.ai/profiles/`

## 目录结构

```text
AGENTS.md / README.md / .gitignore / .editorconfig
.github/workflows/       CI 模板
.ai/                     AI 工作记忆区与领域 profile
artifacts/               Artifact Registry 与 Traceability 入口
docs/                    长期知识库（项目定义、边界、架构、决策、质量状态）
spec/                    Spec 驱动开发
src/ tests/ scripts/     代码、测试、构建脚本（MVP 阶段填充）
config/ tools/ third_party/ build/
```
