# DevMind deterministic core CLI

Run the bundled entrypoint from any workspace:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/devmind.py" COMMAND
```

The `devmind` token in the examples below is shorthand for that full command;
use the full bundled path when executing them.

All commands print JSON except `id new` and a SessionStart context message.
Expected user-actionable errors exit with status 2 and never print a traceback.
Do not edit registries or runtime JSON by hand.

## Setup

```bash
devmind config get
devmind vault init PATH
devmind vault adopt PATH
devmind config set-vault PATH [--obsidian]
devmind structure sync
```

Use `vault init` only for a new or empty directory. Use `vault adopt` for an
existing Markdown/Obsidian directory; unrelated notes are preserved and are not
silently treated as DevMind canonical assets. During first-use setup, the Agent
must ask the user for the exact Vault path before choosing either command. Never
search the filesystem, infer a path from the current project, or select a
candidate Vault automatically.

## Project and feature inventory

```bash
devmind project resolve --cwd PATH --register
devmind project analyze ps_ID
devmind project index ps_ID
```

`project analyze` creates a conservative cache. It can verify statically
declared HTTP features when they have cross-module code evidence. Agent-led
analysis may replace/extend it with `project write-index ps_ID --json FILE`;
the core rejects missing evidence paths and weak `verified` claims.

Start a selected verified Feature:

```bash
devmind learning start --project-source-id ps_ID --feature-id feature_ID \
  --knowledge-title "GitLab CI-CD 学习" \
  --knowledge-subject "GitLab" \
  [--claude-session-id ID] [--transcript-path PATH]
```

`learning start` creates one primary `learning_topic` Knowledge document under
`knowledge/engineering/<knowledge-subject>/` and stores its ID in the Session.
The title must be a meaningful Chinese topic. To continue an
existing topic, inspect it first and pass `--knowledge-document-id kn_ID`.
Later checkpoints may route a small gap to the primary document’s `相关知识补充`,
or attach/reuse a peer `learning_topic` for a systematic independent topic.

Never start `documented_unverified` without first locating implementation
evidence and writing a validated index.

## Case and session state

```bash
devmind case get lc_ID
devmind case update lc_ID --json FILE
devmind session list [--project-source-id ps_ID] [--status paused]
devmind session update ls_ID --json FILE
devmind session pause ls_ID
devmind session resume ls_ID [--claude-session-id ID] [--transcript-path PATH]
devmind learning resume-context ls_ID
devmind learning complete ls_ID --json FILE
```

After each substantive explanation, use one composite checkpoint rather than
requiring the Agent to remember separate content, coverage, and exposure calls:

```bash
devmind learning checkpoint ls_ID --json FILE
devmind learning question-check ls_ID --json FILE
devmind learning assess ls_ID --json FILE
```

Checkpoint payload:

```json
{
  "knowledge_target": {"kind": "session_topic"},
  "heading_path": ["流水线创建流程", "配置解析", "YAML 校验"],
  "concept": "YAML 配置校验",
  "teaching_markdown": "GitLab 在创建 Pipeline 前解析并校验配置。这里必须与本轮已经展示给用户的教学内容完全一致；它不是 Agent 没有展示的后台详解。",
  "visible_teaching_markdown": "GitLab 在创建 Pipeline 前解析并校验配置。这里必须与本轮已经展示给用户的教学内容完全一致；它不是 Agent 没有展示的后台详解。",
  "preview_summary": "GitLab 在创建 Pipeline 前校验配置，语法或结构错误会阻止创建。",
  "expected_revision": 0,
  "stage": "explained",
  "prerequisite_concepts": ["Pipeline 创建流程"],
  "source_refs": [
    {"relative_path": "lib/gitlab/ci/yaml_processor.rb", "symbol": "YamlProcessor"}
  ],
  "source_exposure": [
    {
      "relative_path": "lib/gitlab/ci/yaml_processor.rb",
      "symbol": "YamlProcessor",
      "level": "explained_only",
      "purpose": "解释配置校验边界"
    }
  ]
}
```

`heading_path` contains one to three meaningful Chinese headings mapped to H2–H4.

`knowledge_target` 决定本次教学写入哪里：

- `{"kind":"session_topic"}`（默认）：写入当前 Session 的主主题文档。
- `{"kind":"related_gap"}`：仍写入主主题文档，但 Core 会自动在 `相关知识补充` H2 下建立本知识点的 H3，不把零散补充混入主流程。
- `{"kind":"independent_topic","name":"虚拟机与裸金属","category":"engineering","aliases":["虚拟化与裸金属"]}`：表示用户要系统性学习新的知识大类。Core 先按名称/别名查找并复用已有 `learning_topic`，找不到才创建同级文档；也可以直接传已确认的 `knowledge_id`。

独立主题的 `expected_revision` 以该目标文档为准；调用后使用返回结果或 `knowledge outline` 获取下一次写入所需的 revision。每个目标文档都会挂接到当前 Session 和 Learning Case，`knowledge_document_id` 仍表示主主题，`knowledge_document_ids` 保存本 Session 已挂接的全部主题文档。
The Core appends a stable teaching block under that path and rebuilds the managed
`快速预览` bullets from `preview_summary`. `teaching_markdown` is the complete
user-visible learning content; it must not be reduced to a recap or expanded with
content that the user did not see. The Agent must copy the exact already-emitted teaching
body into required `visible_teaching_markdown`; the Core rejects a missing field or any mismatch.
A heading or numbered section must never be emitted before a Shell/Core call unless its complete
explanation has already been shown. Updating an
existing block additionally requires `block_id` and `expected_content_hash` from
the previous result. `expected_revision` rejects stale document writes. The Core records
`introduced → explained → practiced → verified` separately from Knowledge
ability state. It also mirrors the concept's stage, heading path, taught summary,
and assessment into Knowledge `concept_progress`, so the Knowledge file contains
both the organized notes and auditable mastery context. `source_exposure` records Agent inspection, explanation, display,
and active user interaction without pretending tool reads were seen. The legacy
`learning coverage` and `learning source-exposure` commands remain available for
targeted repair, but are not the normal teaching path.

Every command result is mandatory. On exit status 2, inspect the complete error,
correct the payload, and retry before continuing; never abandon a failed state
transition and fall back to chat memory.

Formal question-check payload:

```json
{
  "kind": "application",
  "concepts": ["YAML 配置校验"],
  "question": "如果语法校验通过但结构校验失败，Pipeline 会进入哪个后续阶段？为什么？",
  "transformation": "condition_change",
  "novel_context": "把一般校验失败细化为语法通过、结构失败。",
  "expected_reasoning": ["区分两类校验", "判断创建流程是否继续"],
  "context_mode": "no_code",
  "requires_user_navigation": false,
  "source_refs": []
}
```

`transformation` must be `condition_change|boundary_analysis|debugging|change_impact|near_transfer|comparison`.
`context_mode` must be `no_code|inline_excerpt|inline_pseudocode|prior_display|navigation_practice`.
Source-dependent questions must include visible context or refer to a previously displayed excerpt.
`navigation_practice` additionally requires `user_opted_in: true` and is limited to application/transfer.
`question-check` also blocks formal questions unless every listed concept has both the
required stage and at least one teaching block created by `learning checkpoint`. A bare
`explained` coverage entry is insufficient, and `concepts` must enumerate each independently
required mechanism rather than hiding missing child concepts behind a broad parent label.
Pretests/exploration explicitly disallow negative Evidence. `assess` requires
claim-by-claim judgments and real project source references for a `partial` or
`correct` result. It creates and attaches immutable Evidence by default.

Assessment payload (all shown fields are required except `create_evidence`):

```json
{
  "concept": "YAML 配置校验",
  "kind": "comprehension",
  "verdict": "partial",
  "basis": "用户指出了校验阶段，但遗漏结构校验失败的影响。",
  "user_response": "用户回答的忠实中文摘要。",
  "claim_checks": [
    {
      "claim": "配置在 Pipeline 创建前校验",
      "verdict": "correct",
      "basis": "与实际调用位置一致。",
      "source_refs": [
        {"relative_path": "lib/gitlab/ci/yaml_processor.rb", "symbol": "YamlProcessor"}
      ]
    }
  ]
}
```

`resume-context` first audits canonical references and source commit drift, then
hydrates coverage, source exposure, Evidence, Knowledge estimates,
misconceptions, pending items, and the next action.

Completion JSON requires `reconstruction`, `practice`, optional `open_gaps`, and
optional `practice_skipped_reason`. Completion also requires linked Knowledge
with Core Knowledge, an explicit assessment per coverage item, and Evidence or
an explicit practice skip reason. Unassessed concepts must appear in Open Gaps.

## Evidence and Knowledge

Create payloads in a temporary JSON file, then run:

```bash
devmind evidence record --json FILE
devmind knowledge consolidate --json FILE
devmind knowledge query [TEXT]
devmind knowledge find NAME
devmind knowledge get kn_ID
devmind knowledge outline kn_ID
devmind knowledge section-upsert kn_ID --learning-session-id ls_ID --json FILE
```

Evidence is immutable. Positive Evidence requires `attribution: user`; AI or
mixed authorship is rejected. A payload must include exact Case/Project/
Knowledge IDs, interaction `type`, qualitative `signal`, minimal source,
`user_demonstration`, `agent_assessment`, and `verification`.

New Sessions use one primary topic document and update it through `learning checkpoint`. A checkpoint may route a small gap to `相关知识补充`, or attach/reuse a peer `learning_topic` for a systematic independent topic.
`knowledge consolidate` remains compatible with legacy standalone concept nodes.
Its input accepts `learning_case_ids`, `source_cases`, or `learned_from`; all map
to the stored canonical `learned_from` field, and conflicting aliases are rejected.
Teaching without Evidence defaults to `unknown`, not `exposed`. Consolidation
enforces application/mastered invariants and only accepts `mental_model` when
`mental_model_verified: true`.

Legacy Sessions with multiple concept files are not mutated automatically. Migrate
one explicitly after supplying a complete semantic structure:

```bash
devmind learning migrate-knowledge ls_ID --json FILE
```

The payload requires `name` plus one `{concept, heading_path, content}` section
for every existing coverage item. Migration points the Case and Session to the
new topic document and preserves every old Knowledge file for recovery.

## Validation and recovery

```bash
devmind schema validate --strict
devmind registry rebuild all
devmind project rebuild-registry
devmind structure sync
devmind project analyze ps_ID
```

Registries and Project Indexes are derived data. Canonical Case, Evidence, and
Knowledge Markdown must never be deleted to repair an index.
