# Changelog

## 1.4.0

- 支持知识路由：当前主题中的零散缺口统一写入“相关知识补充”小节；系统性独立知识先查找并复用已有 Knowledge，否则创建同级主题文档，并挂接到当前 Session。
- 新 Learning Session 自动创建或绑定一个中文主题 Knowledge 文档；全部覆盖项写入同一文档，后续同主题学习可显式复用。
- Knowledge 文件名改为可读中文语义名称，正文通过 H2–H4 实际知识标题持续合并，禁止按交互轮次或问答记录组织；`concept_progress` 同步保存每个概念的教学与掌握情况。
- 新增 `learning checkpoint` 组合命令，一次更新知识章节、覆盖进度与源码接触，Skill 对失败命令强制修正载荷并重试。
- `learning assess` 缺少 `kind` 时返回完整字段提示，并默认创建、关联不可变 Evidence；正式问题仍受已教学前置门槛约束。
- 修复 `source_cases`、`learning_case_ids`、`learned_from` 输入不一致，统一存储为 `learned_from`；无 Evidence 的教学内容默认保持 `unknown`。
- 新增旧版多 Knowledge 节点 Session 的显式迁移命令，迁移后保留旧文件，避免破坏已有 Vault。
- 完成后台无感写入可行性分析；当前保持静默同步写入，未实现异步 Hook、队列或后台 Agent。
- Knowledge 正文改为稳定 teaching block：完整保存用户可见教学内容，快速预览只汇总知识结论；新增 revision、block hash 和隐藏边界，防止短摘要、陈旧写入或手工编辑被静默覆盖。
- 修复后续 checkpoint 将 Markdown 标题误认为文档结构、把新 teaching block 插入旧 block 内部的问题；将 `visible_teaching_markdown` 设为必填并强制逐字匹配，规定“完整展示 → checkpoint → question-check → 出题”的原子顺序，且正式题目必须依赖真实 teaching block，防止界面讲解被工具调用截断后仍继续考查未展示内容。
- 正式问题改为自包含契约，强制声明条件变化、边界分析、调试、修改影响、近场迁移或比较；依赖代码时必须已有会话内可见上下文，源码导航只用于用户明确选择的实践。
- 项目学习目录默认使用 `knowledge/engineering/<项目主体>/`，支持 `--knowledge-subject` 保存 `GitLab` 等稳定主体名称，不再生成 `project-learning`。

## 1.3.0

- 新增增量学习覆盖记录，分别保存 AI 实际讲解的知识、教学阶段、用户掌握判断和依据；Learning Case 完成时自动汇总。
- 新增 `question-check` 前置约束：正式理解题和应用题只能基于已讲知识，迁移题只能基于已练习知识；前测/探索答错不产生负向 Evidence。
- 新增来源支撑的开放回答判定，固定使用“正确/部分正确/信息不足/错误”，并保存逐项主张、依据和真实来源，禁止迎合式判分。
- 新增源码接触层级，区分 Agent 检查、口头讲解、片段展示、用户导航、用户解释和用户修改；代码摘录继续强制不超过 100 行。
- SessionStart 进行轻量引用完整性与代码版本漂移检查，恢复时完整加载覆盖、Evidence、Knowledge、误区、待办和下一步；孤立 Session 不再被部分激活。
- 强化完成门槛：必须存在带核心内容的 Knowledge、覆盖评估，以及 Evidence 或明确的实践跳过原因；未评估知识必须进入待补缺口。

## 1.2.1

- 将代码展示改为功能节点中的按需步骤；每个节点都解释实现逻辑，但仅在代码能实质帮助理解时展示最小片段或伪代码。
- 答题提示根据 Evidence 目标区分：选项筛查明确只回复选项；需要正向 Evidence 时明确要求理由、定位、影响或迁移说明，或在选择后继续追问。

## 1.2.0

- 区分 Agent 内部读取与用户实际看到的代码，禁止根据工具读取结果声称用户已经阅读或理解代码。
- 功能链路按“位置与目的 → 实现逻辑 → 最小代码摘录或伪代码 → 关键行解释 → 下一跳”逐层展开，单个代码块硬限制为最多 100 行。
- 理解验证要求所有干扰项真实、可信且处于同一抽象层级，禁止荒谬、敷衍、自我否定或机制不明的空泛选项。
- 理解验证不再显示回复示例或答案模式，只以“请直接回复。”结尾；选择字母本身仅作为弱诊断信号。

## 1.1.0

- 所有新生成的 Learning Case、Evidence、Knowledge 和知识结构 Markdown 使用中文标题及中文默认说明。
- 兼容读取 v1.0.x 英文章节标题，并在对应章节更新时迁移为中文标题。
- 新增统一交互规范：有限选项使用 `a/b/c/d`，多题支持 `a，a，acd` 紧凑回复，多选题显式标注。
- 熟悉度自报仅用于调整讲解节奏，不得直接成为能力 Evidence；真实诊断继续基于项目中的预测、解释、定位和实践。

## 1.0.2

- 新增本地 Marketplace 清单和幂等的用户级安装脚本。
- 用户安装一次后可在任意项目中直接运行 `claude` 使用 DevMind，无需 `--plugin-dir`。
- 补充安装、更新、卸载及知识库数据保留说明。

## 1.0.1

- 规定所有 DevMind Skill 的面向用户回复统一使用简体中文。
- 将插件清单和 Skill 的可见描述本地化为中文。
- 将会话恢复提示本地化为中文。

## 1.0.0

- Added the Claude Code plugin manifest, public and internal Skills.
- Added the standard-library deterministic core for Vault, Project Source,
  Project Index, Learning Session, canonical Markdown, Evidence, consolidation,
  validation, recovery, and lifecycle hooks.
- Added contract, integration, packaging, and two-project v1 E2E tests.
