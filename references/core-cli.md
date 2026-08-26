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
silently treated as DevMind canonical assets.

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
  [--claude-session-id ID] [--transcript-path PATH]
```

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

Incremental learning state must be written throughout the case:

```bash
devmind learning coverage ls_ID --json FILE
devmind learning source-exposure ls_ID --json FILE
devmind learning question-check ls_ID --json FILE
devmind learning assess ls_ID --json FILE
```

`coverage` records `introduced → explained → practiced → verified` separately
from Knowledge state. `source-exposure` records Agent inspection, explanation,
display, and active user interaction without pretending tool reads were seen.
`question-check` blocks formal questions whose prerequisites were not taught;
pretests/exploration explicitly disallow negative Evidence. `assess` requires
claim-by-claim judgments and real project source references for a `partial` or
`correct` result.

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
```

Evidence is immutable. Positive Evidence requires `attribution: user`; AI or
mixed authorship is rejected. A payload must include exact Case/Project/
Knowledge IDs, interaction `type`, qualitative `signal`, minimal source,
`user_demonstration`, `agent_assessment`, and `verification`.

Consolidation searches names and aliases before creating a node. It enforces
application and mastered invariants and only accepts `mental_model` when
`mental_model_verified: true`.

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
