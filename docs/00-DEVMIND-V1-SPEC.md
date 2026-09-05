# DevMind v1 完整项目规格

## 1. 产品定义

DevMind 是一个程序员个人成长知识系统。它不以“总结项目”为终点，而是把项目、Bug、需求和后续工作经历视为 Knowledge Source，将用户真正表现出来的理解、实践和迁移能力沉淀成可追溯的个人知识图谱。

v1 目标用户是希望成为 **现代全栈工程师** 的开发者。这里的全栈不只包含 Web/App 前后端，还包含数据库、软件工程基础、基础设施和 AI Engineering。

### 1.1 核心价值

传统代码阅读通常产生短期“看懂了”的感觉，却没有长期能力资产。DevMind 将一次学习拆成：

```text
Project Source
  → Evidence-backed Feature
  → Learning Case
  → Feature Flow
  → Knowledge / Prerequisite
  → Diagnostic Interaction
  → Practice / Recall
  → Evidence
  → Personal Knowledge Graph
```

### 1.2 v1 范围

实现：
- 本地项目自动识别与 Project Source Index。
- 系统学习 / 部分学习两条入口。
- 项目 Feature Inventory 发现、证据验证、学习价值排序。
- Representative Coverage Learning。
- Initial Probe + Continuous Diagnosis。
- Modern Full-stack Engineer Baseline + Learning Depth Budget。
- MVPK（Minimum Viable Prerequisite Knowledge）。
- Temporary Learning Branch / 用户主动 Scope Expansion。
- Learning Mode / Case 内显式切换 Assist Mode。
- Practice、Feature Reconstruction、Transfer Question。
- Incremental Evidence + Milestone Consolidation。
- Markdown / Obsidian Knowledge Vault。
- Learning Session 跨 Claude Session 恢复。

v1 不实现：
- 全局后台监听所有日常开发会话。
- Assist Mode 自动反思所有 Coding Session。
- 向量数据库、图数据库、IRT/CAT 数学模型。
- 自动间隔重复、每日学习计划。
- 独立聊天 CLI。

## 2. 用户首次流程

### 2.1 Setup

第一次运行：

```text
/devmind:setup
```

如果 `~/.devmind/config.json` 尚未配置有效 Vault，必须先要求用户明确输入 Vault 路径（优先绝对路径）。不得扫描文件系统、根据当前项目推断路径、自动查找 Obsidian 目录或替用户选择候选路径；没有用户提供的明确路径时不得初始化或采用任何目录。

拿到路径后，再询问该路径是：
1. 采用已有 Obsidian/Markdown Vault；或
2. 初始化为新的 DevMind Markdown Vault。

写入全局配置 `~/.devmind/config.json`。不得要求用户声明“我精通 Node / React”等主观能力。

### 2.2 Learn

用户在本地项目中运行：

```text
/devmind:learn
```

Agent 自动解析当前 Git Root / Workspace，并自动注册 Project Source。随后仅问：

```text
你希望：
A. 系统学习这个项目
B. 学习这个项目的一部分
```

如果 A：分析项目，选择最小代表性 Feature Set 覆盖核心架构与工程机制；Agent 推荐顺序，用户可调整。

如果 B：分析并展示当前分析发现的全部 Evidence-backed Feature Inventory，按 Learning Value 排序；用户选择一个真实需求/功能，而不是技术名词。

## 3. 学习单元：Learning Case

一个 Learning Case 必须：
- 有明确业务/用户目标；
- 有输入与输出；
- 至少跨两个代码模块；
- 能追踪真实执行链；
- 能从代码中找到证据；
- 最好能生成一个小型实践修改。

项目不是 Learning Case。`project_source_id` 只表示代码来源。

## 4. Feature Learning Engine

```text
Select Learning Case
        ↓
Low-resolution Feature Map
        ↓
Initial Probe (2~3, max 5)
        ↓
Trace Real Feature Flow
        ↓
Continuous Diagnosis
        ↓
Check Prerequisites
        ↓
MVPK if needed
        ↓
Explain / Predict / Trace / Practice
        ↓
Temporary Branch if user asks
        ↓
Practice (optional)
        ↓
Feature Reconstruction
        ↓
0~1 Transfer Question
        ↓
Consolidate Evidence
        ↓
Complete Learning Case
```

### 4.1 Feature Map

开头只展示低分辨率地图，例如：

```text
Frontend → Backend → Auth → Persistence → Session
```

不要立即给出所有函数和答案，保留预测空间。

### 4.2 Initial Probe

学习前允许 2~3 个高信息密度问题，最多 5 个。目标不是考试，而是快速建立粗粒度能力假设。

问题必须基于当前 Feature 的真实场景，一题尽量覆盖多个 Knowledge Units。

### 4.3 Continuous Diagnosis

诊断持续发生在 Feature Flow 中：预测下一跳、解释设计原因、判断修改位置、分析失败原因都可形成 Evidence。

### 4.4 错误回答处理

采用自适应策略：
- 接近正确：给提示，让用户继续推导。
- 完全缺失概念：简洁讲解。
- 连续两次仍无法推导：停止苏格拉底式追问，直接解释。

DevMind 不是面试官。

## 5. Modern Full-stack Engineer Baseline

Baseline 不是固定百科目录，而是 Agent 判断“当前 Feature 对现代全栈工程师通常需要掌握到什么深度”的默认边界。

包含：
- Frontend：UI、状态、网络交互、浏览器/客户端运行机制。
- Backend：API、领域逻辑、鉴权、异步任务、集成。
- Database：模型、索引、事务、并发、缓存、查询。
- Fundamentals：网络、操作系统、数据结构、算法等与工程相关基础。
- Engineering：Git、测试、CI/CD、容器、可观测性、安全、架构。
- AI Engineering：LLM、Prompt/Context、Embedding、RAG、Vector Search、Agent、Tool Calling、Memory、Evaluation 等在项目中实际涉及的工程知识。

### 5.1 Learning Depth Budget

```text
L0 Recognition  知道是什么、为什么存在
L1 Usage        理解项目如何使用
L2 Mechanism    理解核心机制
L3 Engineering  掌握常见问题、边界与设计权衡
L4 Internals    协议/源码/算法内部实现
```

目标深度由：

```text
Feature Requirement
+ Modern Full-stack Engineer Baseline
+ User Current State
```

共同决定。

例如 JWT 通常学到工程安全使用即可，不默认深入密码学数学证明。

如果用户主动询问超出 Baseline 的内容：先回答，再询问是否希望正式学习。如果用户同意，将内容加入 `scope.expanded`，扩大当前 Learning Case，并检查新增前置知识。

## 6. MVPK：最小可行前置知识

如果某知识 A 学习需要前置知识 B：
1. 先查询个人 Knowledge Graph 的 B。
2. 判断已有 Evidence 是否足以支持当前目标。
3. 如果不确定，只进行少量诊断。
4. 不满足时询问用户是否补齐。
5. 若补齐，只学习支持当前 Feature 所需的最小深度，避免递归掉入知识兔子洞。

学习过程中如果用户暴露 B 的新误解，立即产生新 Evidence，并重新估计 B 的状态；必要时返回前置知识修复。

## 7. Learning Branch

用户主动提出当前主线之外但相关的问题时：
- 若仍在 Baseline / 当前目标内：建立临时 Branch，解决后返回主线。
- 若超出 Baseline：先回答，再询问是否扩展 Case。
- 同意扩展后写入 `scope.expanded`。

## 8. Practice

默认提供一个小型实践，允许跳过。

根据状态选择：
- understanding：原链路的小修改。
- applying：相似需求或迁移任务。

Learning Mode 中 AI 不应直接完成核心实践决策；可定位、提示、Review、运行测试。

用户要求“直接帮我改”时，可临时切换 Assist Mode。AI 完成代码并不能产生用户 Applying Evidence。

## 9. Recall

每个 Learning Case 默认只做：
1. 一次 Feature Reconstruction：不看代码，用自己的话复述完整链路。
2. 0~1 个 Transfer Question：预测一个相似需求需要修改哪里。

避免固定题库和长考试。

## 10. Case 完成条件

- 用户能够建立完整 Feature Flow 心智模型；
- 核心 Knowledge 达到本 Case 所需目标深度；
- 无阻塞性 prerequisite gap；
- 完成 Reconstruction；
- Practice 已完成或用户明确跳过。

Case 完成不代表其中所有知识 mastered。

## 11. Evidence 规则

只把以下行为作为能力证据：
- Explicit Demonstration：用户明确展示正确理解/判断/实践。
- Explicit Misconception：用户明确暴露错误理解。
- Diagnostic Interaction：Agent 通过高信息量交互验证出的表现。

以下不是能力 Evidence：
- AI 写了某段代码；
- 用户看过某段代码；
- 用户没有提问；
- 用户接受 AI 修改；
- 测试通过但核心实现由 AI 完成。

核心原则：`Silence is not evidence.`

提问本身也不等于负面 Evidence。Agent 必须判断问题深度和具体 Knowledge Unit。

## 12. Knowledge State

状态：

```text
unknown → exposed → understanding → applying → mastered
```

Confidence：`low | medium | high`。

State 是估计，不是事实：
- 一个弱负面信号先降低 confidence；
- 经过验证或重复矛盾 Evidence 后才允许降 State；
- Evidence 永久保留，旧 Evidence 可标为 stale；
- 单一项目永远不能把知识提升到 mastered；
- mastered 需要跨项目/跨场景迁移 Evidence，且无未解决重大矛盾。

## 13. Knowledge Asset

新 Learning Session 采用“一次会话一个主主题 Knowledge 写入目标”。一次完整学习中的
零散理解缺口进入主文档的“相关知识补充”小节；系统性新知识大类先搜索已有 Knowledge，
不存在时创建同级 `learning_topic` Markdown，并按实际中文知识模块、知识点和
子知识点使用 H2–H4 组织。后续 Session 明确继续同一主题时可以复用该文档。

文件路径是人类导航，不是 ID。每个 Knowledge 文档有稳定 `kn_*` ID；文件名使用
实际中文主题，不以 ID 或时间戳命名。

Knowledge 正文是整理后的学习笔记，不是聊天记录。标题不能使用交互轮次、用户问题、
AI 回答或知识点编号。用户派生且经过验证的心智模型、工程应用、来源、状态和缺口仍
通过 metadata、Evidence、coverage 或对应语义章节表达。

项目学习文档默认位于 `knowledge/engineering/<项目主体>/`。正文采用稳定 teaching
block：保存用户实际看到的完整知识解释、代码、示例和边界；文档顶部“快速预览”仅由
各 block 的知识结论生成。Block ID、正文 hash 与文档 revision 用于精确更新和冲突保护，
用户手工修改不得被陈旧 Agent 写入覆盖。源码位置和 commit 跟随对应知识就近标注，不
建立独立源码索引。

旧版“一概念一文件”的 `concept` Node 保持兼容；仅在用户明确迁移时合并，并保留原文件。

用户错误理解只进入 Evidence；纠正并验证后才进入 canonical `My Mental Model`。

## 14. Vault

Markdown 是 Source of Truth。Obsidian 只是用 Wiki Links / Graph / Canvas 增强体验。

默认目录：

```text
knowledge/
  fundamentals/
  frontend/
  backend/
  ai/
  engineering/
cases/
evidence/
learning/sessions/
.devmind/
```

用户可新增目录。Agent 可自动创建普通子目录；新建一级知识分类需要询问用户。用户手动增加一级目录后，Agent 自动同步 `knowledge-structure.md`。

## 15. Project Source / Project Index

第一次 `/devmind:learn` 自动注册当前 Project Source，不要求 `attach`。

Git 项目：以 Git Root + canonical remote 为主要识别依据；路径变化但 remote 一致时优先复用原 Source。非 Git 项目用 workspace path。

Project Index 保存：目录结构、模块、Feature Inventory、关键入口、技术栈、last analyzed commit。它是机器缓存，不属于个人 Knowledge Asset，可删除重建。

## 16. Claude Session 与 Learning Session

```text
Claude Session != Learning Session
```

Learning Case 生命周期：

```text
planned → active ↔ paused → completed
                    ↘ abandoned
```

Evidence 在学习过程中增量写入；Milestone / 完成时 Consolidate。`SessionEnd` 只做快速机械暂停，不调用 LLM 做总结。下次 `/devmind:resume` 或 `/devmind:learn` 可恢复。

## 17. Local-first 与网络

默认只读取：
- 当前本地项目；
- 项目自带 README/docs/tests；
- 用户个人 Vault。

任何外部研究必须成为显式动作；不得自动把公司代码片段用于网络检索。

## 18. v1 E2E 成功标准

```text
setup Vault
→ 进入本地全栈项目
→ learn
→ 部分学习
→ 发现并验证 Feature Inventory
→ 用户选择真实功能
→ 2~3 Initial Probe
→ Feature Flow 学习
→ 动态 prerequisite / MVPK
→ Practice 或跳过
→ Reconstruction
→ Consolidate
→ 生成 Case / Evidence / Knowledge
→ 关闭 Claude，Case 正确 paused
→ 第二天恢复
→ 在另一个项目遇到相同 Knowledge
→ 正确读取历史 Knowledge State 并复用
```

这条链完整跑通即认为 DevMind v1 达到产品成功标准。
