---
name: n8n-workflow-json
description: Edit and debug exported n8n workflow JSON files locally, then hand back a safe updated JSON for re-import into n8n. Use when the user provides an exported workflow `.json`, pasted execution errors, or asks to fix, add, remove, or refactor nodes, expressions, connections, credential references, pin data, or workflow settings without direct live access to the n8n editor.
---

# N8n Workflow Json

Work on exported `n8n` workflows as source artifacts. Optimize for minimal, import-safe edits that preserve graph integrity and make the next import round easier to verify.

## Default Loop

1. Locate the exported workflow JSON in the workspace. Prefer editing the real file over reconstructing a pasted fragment.
2. Run `scripts/analyze_workflow.py <file>` to map nodes, connections, credentials, and expression references before touching anything.
3. If the user pasted an execution log, stack trace, or raw error blob, run `scripts/triage_execution_text.py <file> <error.txt>` or pipe the pasted text through stdin to rank the most likely nodes to inspect first and generate a suggested edit plan.
4. Read the user's bug report or requested change. Identify the smallest set of nodes that must change.
5. For non-trivial edits, create a sibling copy first so you can diff the result:

```bash
cp workflow.json workflow.before.json
```

6. Edit the JSON in place.
7. Run `scripts/analyze_workflow.py <file>` again. If you created a before-copy, run `scripts/workflow_diff.py workflow.before.json workflow.json`.
8. Return the updated file plus short import notes and any residual risks.

## Safe Edit Rules

- Keep node `name` stable unless the user explicitly wants a rename. In `n8n`, connections and many expressions reference node names.
- Keep node `id` stable when present. Imported workflows can overwrite existing records if IDs collide.
- Preserve unknown top-level keys and node-level keys as-is unless the change requires touching them.
- Never invent credential secrets or encrypted values. Only preserve or minimally adjust the existing credential reference structure.
- Keep `type` and `typeVersion` stable unless the user explicitly asks for a version/type change or the bug clearly requires it.
- When changing expressions, match the file's current expression style instead of rewriting everything.
- When adding or removing nodes, update both `nodes` and `connections`. Re-check expression references afterward.
- Prefer small JSON patches over large rewrites or broad normalization.

## Debugging From Pasted Errors

Treat these three inputs as the minimum debugging packet:

- exported workflow JSON
- exact error text
- intended behavior

If the user provides execution payloads, stack traces, or screenshots, use them to identify the failing node and the minimal fix. Do not backfill `pinData` or test data unless the user asks for that explicitly.

Use the triage script when the error text is long, mixed with JSON, or ambiguous:

```bash
python3 ~/.codex/skills/n8n-workflow-json/scripts/triage_execution_text.py workflow.json error.txt
pbpaste | python3 ~/.codex/skills/n8n-workflow-json/scripts/triage_execution_text.py workflow.json -
```

Treat the generated plan as the default repair checklist:

- `fix node X`
- `inspect upstream Y`
- `verify expression refs Z`
- `recheck workflow`

## Change Patterns

### Fix an Existing Workflow

- Map the error to a node by `name`, `type`, and referenced expressions.
- Edit the smallest possible node set.
- Avoid node renames unless they are part of the requested fix.

### Add a New Step

- Append the new node with explicit `position`, `type`, `typeVersion`, and `parameters`.
- Wire the new node through `connections` without reshuffling unrelated branches.
- Leave credentials in a state that the user can re-bind after import if secrets are unavailable locally.

### Refactor Expressions

- Run the analyzer before and after.
- Check for old node-name references in expressions after any rename or branch move.
- Preserve the existing style of `$('Node')`, `$node["Node"]`, or other expression forms already used in the file.

## Tools

- `scripts/analyze_workflow.py`: Summarize graph structure, credential usage, expression references, and integrity warnings.
- `scripts/triage_execution_text.py`: Rank likely nodes from pasted error text, execution JSON, or stack traces, and generate a suggested edit plan.
- `scripts/workflow_diff.py`: Compare two exported workflow files and surface risky changes such as renames, ID changes, connection drift, or parameter edits.

## References

Open `references/n8n-json-playbook.md` when you need the high-signal workflow rules, common pitfalls, or links to the official `n8n` docs.
