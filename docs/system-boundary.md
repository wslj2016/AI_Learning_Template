# System Boundary

> 本文档定义 AI_Learning_Template 的系统边界：参与者、外部接口、包含/排除范围。重大边界变化需新增 ADR（引用 ADR-001）。

## 1. 系统定位

AI_Learning_Template 是一个本地优先（Local-first）的个人学习管理系统：维护学习内容知识库（`content/`）、不可变事件历史（`history/`）与派生状态（`state/`），负责 SRS 调度、Check-in / 自适应计划、复习 / 测试 / 练习、统计与提醒；Work PC / Home PC 通过 Git 对等同步。

## 2. 参与者（Actors）

| Actor | 角色 | 与系统交互 |
| --- | --- | --- |
| 学习者 | 主要用户 | 配置学习偏好；导入内容；Daily Check-in；执行计划/复习/测试/练习；查看计划与统计 |
| AI 协作者（Codex） | 维护者 | 按 `AGENTS.md` 与治理规则维护系统、内容与配置 |
| Work PC / Home PC | 对等学习终端 | 各自产生事件并 Git 同步；无 Master Device |
| Git 仓库 | 同步介质 | 承载 Source of Truth 文本文件（content / history / state） |
| 本地操作系统 | 运行环境 | 提供时钟、文件系统、进程调度与本地通知 |

## 3. 外部接口（External Interfaces）

| 接口 | 方向 | MVP 实现 | 后续 |
| --- | --- | --- | --- |
| 学习内容导入/编辑 | 输入/内部 | `content/` 文本文件（Markdown / CSV / YAML） | Anki .apkg、LabVIEW 工程扫描 |
| 持久化 | 内部 | Git-tracked 文本文件（content / history / state） | 可选 SQLite index/cache |
| 多设备同步 | 输入/输出 | Git remote（Work ↔ Home 对等） | 移动端/Web 同步 |
| 提醒通知 | 输出 | 终端摘要 + 本地系统通知 | 邮件、Telegram、移动推送 |
| 时间源 | 输入 | 系统时钟（Clock Port 注入） | 云时钟/校准 |

## 4. 系统包含（In Scope）

- 学习内容知识库（`content/`，Source of Truth）
- Append-only 事件历史（`history/`）
- 状态投影（`state/`，派生、可重建）
- SRS 调度引擎（可插拔算法）
- Daily Check-in + Adaptive Planner（三档模式、当天 Re-plan）
- 复习 / 测试 / 练习会话与错题记录
- 统计与弱项分析
- 本地提醒 / 调度（与 Planner 解耦）
- CLI
- Multi-device Git 同步（对等、无 Master）
- Local-first 离线学习（无网络可学习、测试、记录、规划）

## 5. 系统不包含（Out of Scope — MVP）

- SQLite
- 云数据库 / 在线 API 作为基本学习流程的依赖（网络仅用于 Git 同步）
- 移动端 / Web 客户端
- 社交 / 社区功能
- 课程制作工具（本系统消费 `content/` 文件）
- Anki 双向同步、发音评分、LabVIEW 自动验收（后续 Phase）
- AI_Project_Template 本体任何修改

## 6. 边界约束

- 领域层不依赖具体存储 / 时钟 / 通知实现（依赖倒置）。
- 所有外部副作用（写事件、发通知）必须经过应用层或基础设施层。
- 事件 immutable / append-only；State 派生；History 优先于 State。
- 无 Master 设备；稳定 UUID + device_id；不共同维护可变大型状态文件。
- 学习内容文件是系统知识库本体，不是“外部输入”的替代品。
- 未列入边界的新功能必须先新增 ADR 再实施（引用 ADR-001）。
