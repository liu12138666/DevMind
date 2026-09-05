# Feature Learning Engine

## 1. 设计目标

让用户通过“一个真实功能如何从输入走到输出”学习工程闭环，而不是按目录、框架教程或技术名词学习。

## 2. Learning Case 建立

### 部分学习

1. `project-analyze` 读取项目结构与核心入口。
2. `feature-discover` 从 route/page/API/controller/service/model/test/docs 交叉验证 Feature。
3. 输出当前扫描发现的 **完整 Feature Inventory**；不因为分数低而隐藏。
4. 按 Learning Value 分组/排序。
5. 用户选择一个真实 Feature。

### 系统学习

1. 建立 Architecture / Domain / Mechanism Coverage Map。
2. 使用 Representative Coverage 原则选最小 Feature Set。
3. Agent 推荐顺序，用户可调整。
4. 每个 Feature 独立成为 Learning Case。

## 3. Learning Value

v1 不使用虚假精确分数，用 `high | medium | low` + 排序理由。

评估维度：
- Architecture Coverage
- Knowledge Value
- Representativeness
- Complexity Fit
- Prerequisite Cost

复杂度太低没有学习价值；复杂度过大不适合作为第一个 Case。

## 4. Initial Probe

默认 2~3 题，最大 5 题。

每题必须：
- 来自真实 Feature 场景；
- 尽量覆盖多个 Knowledge Units；
- 可用熟悉度选项校准讲解节奏，但自报内容不作为能力 Evidence；
- 有限选项统一用 `a/b/c/d`，多题允许按顺序回复如 `a，a，acd`；兴趣和范围题可多选；
- 不问纯记忆定义，优先预测/定位/解释/修改。

理解验证题的干扰项必须来自真实的相邻阶段、常见职责混淆、错误边界或其他场景成立的设计取舍；不得使用荒谬、敷衍或机制不明的选项。正确答案位置需要打散，不展示答案示例。只做初步筛查时明确要求回复选项，且选择字母只算弱信号；如果希望本轮回答支持正向 Evidence，必须明确要求用户同时说明原因、代码定位、影响判断或迁移结论，也可以在用户选择后继续追问。

正式问题必须通过条件变化、边界分析、调试、修改影响、近场迁移或方案比较形成至少一个新推理步骤，不能复述刚给出的结论。问题默认在当前会话中自包含；依赖具体实现时先展示必要代码或映射伪代码。只有用户明确选择源码导航实践时，才能要求其主动打开项目文件。

输出不是数字考试分，而是初始 Knowledge Hypotheses。

## 5. Feature Trace

先给低分辨率地图；之后逐跳展开真实文件、类、函数、数据结构。

Agent 的 Read/Search 工具结果只代表内部检查，不代表用户看到了代码。未在回复中实际展示代码时，不得声称“你已经看到了核心代码”。每一跳都要说明位置、目的和实现逻辑，但代码展示不是固定步骤；仅当具体控制流、数据结构、实现核对、代码定位或实践修改确实需要时，才展示最小必要代码摘录或明确标注的伪代码。单个代码块不得超过 100 行，长实现的伪代码必须保持真实执行顺序并映射回实际文件与符号。

每跳至少回答：
- 为什么存在？
- 输入是什么？
- 输出是什么？
- 下一跳为什么是这里？
- 如果修改当前需求，可能影响哪里？

每完成一段实质性讲解，Agent 使用一次 `learning checkpoint` 把中文知识内容合并到
当前 Session 的主主题 Knowledge 文档；零散补充进入“相关知识补充”，系统性新主题通过显式路由挂接同级 Knowledge 文档，并同时记录覆盖阶段与真实源码接触。
正文按知识语义层级组织，不按对话轮次组织，也不为每个概念创建独立文件。
checkpoint 将用户实际看到的完整学习内容保存为 teaching block，并从独立的知识结论
生成文档顶部快速预览；不允许用简短摘要替换整章正文，也不允许把用户未看到的后台详解
写入正文。教学采用原子顺序“完整展示正文 → checkpoint → question-check → 出题”，禁止在
章节标题和解释正文之间插入 Shell/Core 调用。正式题目的每个前置概念还必须存在 teaching
block，只有 `explained` 标记而没有可见教学 checkpoint 时不得出题。首次低分辨率功能地图
和“核心管理”教学必须单独记录，避免只留下后续深入实现。

## 6. 动态诊断

连续观察：
- 用户能否预测下一跳；
- 能否解释模块职责；
- 能否识别设计错误；
- 能否指出修改位置；
- 能否自己完成关键实践决策。

用户提问只产生 uncertainty signal，不能自动判定不会。

## 7. 前置知识

调用 `prerequisite`：
- 读取当前主题 Knowledge 目录，并查询已有主题文档；
- 判断 State/Confidence/Evidence 是否支持当前学习深度；
- 必要时做最小验证；
- 不足则询问用户是否补齐；
- 使用 MVPK，不无限递归；补齐内容仍写入当前 Session 的单一 Knowledge 文档。

## 8. Scope Expansion

用户问超出工程基准线的问题：
1. 正常回答。
2. 明确它超出当前 Case 的默认工程深度。
3. 询问是否正式纳入本 Case。
4. 同意后写 `scope.expanded`，建立 Branch，并重新计算 prerequisite/depth。

## 9. Practice

状态与任务映射：
- exposed/understanding 早期：小修改、填空式设计、定位点。
- understanding：修改当前 Feature 的一个变量。
- applying：相似 Feature 或跨模块迁移。

用户可跳过，不阻塞 Case，只会影响 Evidence 强度。

## 10. Learning / Assist Mode

Learning Mode：AI 允许定位、解释、提示、Review、测试，但不抢走核心实践决策。

Assist Mode：用户明确要求直接做时，AI 正常写代码；AI 完成的部分不作为用户能力 Evidence。

v1 Assist Mode 只存在于当前 Learning Case 的显式切换，不自动观察所有普通 Coding Session。

## 11. Recall

- 1 次 Feature Reconstruction。
- 0~1 个 Transfer Question。

Reconstruction 优先形成 `My Mental Model` 的候选文本。

## 12. Completion

由 `learning-guide` 判定 Case 条件满足后，先审计 Knowledge 目录、覆盖、评估和 Evidence，
再调用 `learning complete`。完成时不要求 Knowledge 达到 `mastered`；教学本身也不能把
能力状态从 `unknown` 提升为 `exposed`。
