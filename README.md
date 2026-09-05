<div align="center">

# DevMind

### Project is Source. Knowledge is Asset.

**从真实项目中学习工程能力，把每一次理解沉淀为真正属于你的知识资产。**

[![Version](https://img.shields.io/badge/version-1.4.0-7C3AED?style=flat-square)](https://github.com/liu12138666/DevMind)
[![Claude Code](https://img.shields.io/badge/Claude_Code-Plugin-D97757?style=flat-square)](https://docs.anthropic.com/en/docs/claude-code)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
![Tests](https://img.shields.io/badge/tests-49%20passed-22C55E?style=flat-square)
![Local First](https://img.shields.io/badge/data-local--first-0F766E?style=flat-square)

DevMind 是一个面向现代全栈工程师的 **Claude Code 学习插件**。它从本地项目中识别有代码证据支撑的真实功能，沿输入、业务逻辑、数据持久化和输出的完整执行链组织学习，并将知识、证据与学习经历持续写入用户拥有的 Markdown / Obsidian Vault。

</div>

---

## 为什么需要 DevMind？

AI 可以快速解释代码、生成实现，但“看过”和“掌握”并不是一回事：

- 教程中的例子与手头项目脱节，学完依然不知道真实代码该从哪里读起；
- AI 替你完成代码，测试通过了，却无法证明你理解了背后的工程决策；
- 一次对话里获得的理解散落在聊天记录中，下次换项目又从头开始；
- 笔记记录了概念，却缺少来源、实践和可追溯的掌握依据。

DevMind 把学习单元从“技术名词”换成项目中的 **Learning Case（真实功能闭环）**，再用可验证的 Evidence 更新个人知识状态。

| 常见的 AI 学习方式 | DevMind |
| --- | --- |
| 按框架或目录泛泛讲解 | 沿真实 Feature Flow 学习端到端工程闭环 |
| 根据技术栈猜测项目功能 | 至少使用跨文件、跨证据类型的代码事实验证 Feature |
| 用户说“懂了”就视为掌握 | 根据解释、预测、定位、修改和迁移表现形成 Evidence |
| AI 写完代码就算学习完成 | 区分 AI 产出与用户能力，不把代写当作掌握证据 |
| 知识留在聊天记录或平台中 | Markdown 是 Source of Truth，可直接使用 Obsidian 管理 |
| 新会话重新开始 | 保存学习进度、源码接触、误区、待办和下一步，可跨会话恢复 |

## 一条真实的学习闭环

```mermaid
flowchart LR
    A[真实本地项目] --> B[发现并验证 Feature]
    B --> C[建立 Learning Case]
    C --> D[初始诊断与前置知识]
    D --> E[沿真实执行链逐跳学习]
    E --> F[Practice 与 Recall]
    F --> G[生成不可变 Evidence]
    G --> H[更新 Markdown 知识图谱]
    H -. 跨项目复用 .-> D
```

DevMind 不会一开始倾倒整个代码库。它先给出低分辨率的功能地图，再按真实链路逐步展开文件、符号、输入输出和设计取舍。需要代码时只展示最小必要片段；需要验证理解时，优先要求预测、解释、定位、影响分析或实践，而不是背诵定义。

## 核心特色

### 1. Evidence-backed Feature Discovery

从 route、page、controller、service、model、test 和项目文档中交叉验证功能。只有能够追踪“输入 → 处理 → 输出”、并拥有足够实现证据的 Feature，才会进入默认学习候选；README 中存在但代码未验证的功能会被明确标记为 `documented_unverified`。

### 2. Feature Flow，而不是目录导览

学习围绕真实需求闭环展开，而不是逐文件念代码。每一跳都会回答：

- 这一层为什么存在？
- 输入和输出是什么？
- 为什么下一跳会到这里？
- 如果需求变化，影响会扩散到哪里？

### 3. 诚实的能力判断

熟悉度自报只用于调整讲解节奏，不直接证明能力。DevMind 只从可归因的用户表现中提取 Evidence，并明确区分：

- Agent 检查了源码；
- Agent 向用户解释或展示了源码；
- 用户能够导航、解释、修改或迁移知识。

沉默、接受 AI 代码、AI 自动修复或测试通过，都不会被错误地记成用户掌握。

### 4. 可修正的个人知识状态

Knowledge State 使用 `unknown → exposed → understanding → applying → mastered` 表达当前估计，并附带置信度与证据来源。状态可以随着新证据上升、下降或修正；单一项目不能直接获得 `mastered`，跨场景迁移才是更强依据。

### 5. Local-first 的知识资产

主题 Knowledge 文档、Learning Case、Evidence 和 Session 都保存在用户选择的本地 Markdown Vault 中：

- 不依赖隐藏数据库；
- 不把唯一知识副本锁在插件缓存或远端 SaaS；
- Obsidian 是增强体验，而不是运行依赖；
- 注册表和索引均可从规范 Markdown 重建。

每个新 Learning Session 绑定一个主 Knowledge 文件；零散理解缺口写入主文档的“相关知识补充”小节，
系统性新知识则先查找并复用已有同级 Knowledge，找不到才新建文档。这样既不会为每个知识点创建碎片文件，
也不会把虚拟机、裸金属等独立知识大类混入 GitLab Runner 的主题笔记。明确继续同一主题时可以复用
已有主题文档；项目笔记默认位于 `knowledge/engineering/GitLab/` 这类主体目录，文件名
采用 `GitLab CI-CD学习.md` 这类可读中文名称。用户看到的完整教学内容以稳定 block
写入正文，文档顶部“快速预览”只汇总知识结论。

### 6. 可暂停、可恢复、可跨项目复用

Claude 会话不等于学习会话。关闭 Claude Code 只会暂停当前 Learning Case；再次进入项目后，DevMind 可以恢复已验证步骤、覆盖记录、Evidence、误区、待办和下一步，而不必从头重讲。换到另一个项目时，已有知识也会作为新的诊断上下文继续使用。

## 快速开始

### 环境要求

- Claude Code（支持 Plugin）
- Python 3.11+
- Git

DevMind Core 仅使用 Python 标准库，不需要额外安装 Python 依赖。

### 1. 安装插件

```bash
git clone https://github.com/liu12138666/DevMind.git
cd DevMind
./scripts/install-user.sh
```

安装脚本会将当前仓库注册为本地 Marketplace，并以用户级作用域安装 DevMind。安装一次后，它会对当前用户的所有本地项目生效。

### 2. 在目标项目中启动 Claude Code

```bash
cd /path/to/your-project
claude
```

首次使用时初始化或采用一个 Markdown / Obsidian Vault：

```text
/devmind:setup
```

随后开始学习：

```text
/devmind:learn
```

### 3. 日常入口

| 命令 | 用途 |
| --- | --- |
| `/devmind:setup` | 创建、采用或修复中央知识 Vault |
| `/devmind:learn` | 系统学习整个项目，或选择一个真实功能进行学习 |
| `/devmind:resume` | 恢复当前项目中暂停的 Learning Case |
| `/devmind:knowledge` | 查询知识状态、证据、缺口、案例和跨项目经历 |

### 更新与卸载

拉取新版本后重新执行安装脚本即可刷新本地 Marketplace 和用户级安装：

```bash
git pull
./scripts/install-user.sh
```

卸载插件：

```bash
claude plugin uninstall devmind@devmind --scope user
claude plugin marketplace remove devmind
```

知识 Vault 位于插件目录之外，更新或卸载插件不会删除你的知识资产。

## 两种学习方式

### 部分学习

DevMind 扫描当前项目，展示本轮发现的完整 Feature Inventory，并按架构覆盖、知识价值、代表性、复杂度匹配和前置成本排序。你保留最终选择权，不会因为系统评分较低而看不到某个真实功能。

### 系统学习

DevMind 建立 Architecture / Domain / Mechanism Coverage Map，再选择一组具有代表性的 Learning Cases 覆盖核心架构。目标不是机械遍历所有文件，而是用尽可能少的真实功能建立对项目的系统认识。

## 学习产物长什么样？

默认 Vault 保持清晰、可读、可迁移：

```text
DevMindVault/
├── knowledge/
│   ├── fundamentals/
│   ├── frontend/
│   ├── backend/
│   ├── ai/
│   └── engineering/
│       └── GitLab/        # 按项目主体组织项目学习笔记
├── cases/                  # 真实功能学习案例
├── evidence/               # 不可变的学习证据
├── learning/sessions/      # 跨 Claude 会话的学习状态
└── .devmind/
    ├── knowledge-structure.md
    ├── projects/           # 可重建的项目索引
    └── state/              # 轻量运行状态
```

目录用于人类导航，稳定 ID 和图关系用于语义关联。Knowledge 正文按实际中文知识点的
父子关系使用 H2–H4 组织，不按对话轮次组织。移动知识文件不会改变它的身份；派生索引
损坏或删除后也可以从 canonical Markdown 重建。

每个完整教学单元都有不可见的稳定 block 边界。新增内容按 block 追加，修正内容按 ID
精确更新；revision 和正文 hash 会阻止陈旧写入或用户手工修改被静默覆盖。代码路径、
符号和 commit 跟随相关知识就近标注，不生成单独源码索引。

仓库中提供了可直接阅读的 [示例 Vault](examples/sample-vault/) 和 [知识结构示例](examples/knowledge-structure.md)。

## 架构设计

```mermaid
flowchart TD
    A[Claude Code] --> B[DevMind Public Skills]
    B --> C[Internal Learning Skills]
    B --> D[Session Hooks]
    C --> E[Deterministic Python Core]
    D --> E
    E --> F[Project Source / Index]
    E --> G[Runtime Session State]
    E --> H[User-owned Markdown Vault]
```

DevMind 将语义判断与确定性数据操作分离：

| 层 | 主要职责 |
| --- | --- |
| Claude / Skills | Feature 识别、执行链追踪、教学、诊断、前置知识、实践与回忆 |
| Python Core | Stable ID、原子写入、索引、Schema 校验、状态迁移和恢复 |
| Hooks | SessionStart 轻量恢复检查、SessionEnd 快速暂停 |
| Markdown Vault | 用户知识、Evidence、Case 与 Session 的唯一规范来源 |

插件包含 4 个公开入口和 15 个内部能力 Skill。通过 Progressive Disclosure，每个 Skill 只加载当前职责需要的规则，避免把整个学习系统塞进一个巨型 Prompt。完整调用关系见 [Skill Map](docs/11-skill-map.md)。

## 项目结构

```text
DevMind/
├── .claude-plugin/         # Plugin 与本地 Marketplace 清单
├── skills/                 # 公开入口及内部学习能力
├── hooks/                  # Claude Code 生命周期 Hook
├── devmind_core/           # 仅依赖标准库的确定性 Python Core
├── scripts/                # CLI、安装与发布打包脚本
├── schemas/                # Knowledge / Evidence / Case / Session 数据规范
├── docs/                   # 产品、架构、学习引擎与验收文档
├── references/             # Core CLI 与交互规范
├── examples/               # 示例 Vault 和数据
└── tests/                  # Contract、Integration 与双项目 E2E 测试
```

## 可靠性与验证

当前版本包含 **49 项自动化测试**，覆盖：

- Vault 初始化、采用、原子写入与注册表重建；
- Git / 非 Git Project Source 识别与路径迁移；
- 防止虚构 Feature 的项目分析约束；
- 中文交互、问题设计与 Evidence 归因等 Skill Contract；
- Learning Case、覆盖记录、源码接触、判分和完成门槛；
- Session pause / resume 与跨项目 Knowledge reuse；
- 插件打包、Schema 引用完整性和恢复能力。

本地验证：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/devmind.py schema validate --vault examples/sample-vault --strict
python3 scripts/package_plugin.py
claude plugin validate .
```

## 隐私与安全

DevMind 默认只使用当前本地工作区、项目自带文档与用户选择的 Vault。需要互联网资料时，应先说明原因并获得用户同意；搜索内容只描述通用技术问题，不拼接私有代码。Evidence 默认保存最小必要定位和用户回答摘要，避免复制大段私有源码。

更完整的设计见 [Privacy / Safety / Local-first](docs/08-privacy-security.md)。

## v1 的边界

当前 v1.4.0 聚焦 **主动的项目驱动学习**：用户通过 `/devmind:learn` 明确开始学习，并可在 Learning Case 中切换 Learning / Assist Mode。知识记录采用不播报状态的同步组合检查点；当前不会启动后台 Agent 自动观察所有日常开发会话，也不会把 AI 完成的工作自动转换为用户能力证据。真正异步写入的分析见 [后台 Knowledge 写入架构分析](docs/12-background-knowledge-writing-analysis.md)。

这个边界是刻意的：知识状态应该来自可解释、可追溯的学习行为，而不是对聊天历史的乐观猜测。

## 深入了解

- [完整产品规格](docs/00-DEVMIND-V1-SPEC.md)
- [系统架构](docs/01-system-architecture.md)
- [Feature Learning Engine](docs/02-learning-engine.md)
- [数据模型与状态规则](docs/03-data-model.md)
- [Vault 规范](docs/04-vault-spec.md)
- [项目分析与 Feature Discovery](docs/05-project-analysis.md)
- [测试与验收](docs/09-testing-acceptance.md)
- [Changelog](CHANGELOG.md)

## 参与贡献

欢迎提交 Issue、改进建议和 Pull Request。尤其欢迎围绕以下方向提供反馈：

- 不同技术栈中的 Feature Discovery 质量；
- 更可信、低打扰的学习 Evidence；
- 跨项目知识迁移与复习体验；
- Markdown / Obsidian 知识组织方式；
- Claude Code Plugin 的安装、兼容性与使用体验。

提交改动前，请确保自动化测试和插件校验全部通过。

---

<div align="center">

**真正的学习，不是让 AI 替你写完，而是让你在下一个项目里仍然知道为什么。**

</div>
