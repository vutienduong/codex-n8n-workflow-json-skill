# n8n JSON Playbook

Use this file when you need extra guidance beyond `SKILL.md`.

## Purpose

This skill is for the local `export -> edit JSON -> import -> debug -> repeat` loop. The priority is to make each iteration safer and more explainable, not to rewrite the workflow aggressively.

## Workflow Shape

In exported workflows, the important stable structures are usually:

- top-level `name`
- top-level `nodes`
- top-level `connections`
- optional `settings`
- optional `staticData`
- optional `pinData`
- optional `meta`, `tags`, `versionId`, and instance-specific metadata

Preserve unknown keys unless the task explicitly requires changing them.

## High-Risk Changes

- Renaming a node: expressions and connection maps can reference node names.
- Changing node IDs: imports can become harder to reason about.
- Changing `typeVersion` without a clear reason: node schemas can shift subtly.
- Rewriting credentials: keep references, never fabricate secrets.
- Deleting `pinData` or debug-related fields during an active debugging loop unless the user asks.

## Debugging Packet

When possible, work from this bundle:

- exported workflow JSON
- exact error text
- intended behavior
- optional execution sample or screenshot

If only part of that bundle exists, make the smallest credible change and state what remains uncertain.

## Triage Heuristics

The triage script prefers these signals:

- explicit node names found in pasted text
- structured keys in pasted JSON such as `node`, `nodeName`, `lastNodeExecuted`, or `failedNode`
- expression references found inside the pasted error text
- existing broken expression references already present in the workflow
- auth-related wording when a node uses credentials

Treat the ranking as a starting point, not proof. The goal is to narrow the inspection set before editing JSON.

Use the suggested edit plan as the default next action list:

- fix the top candidate node first
- inspect the immediate upstream nodes for bad input shape or missing fields
- verify expression references used by the candidate node
- re-run workflow analysis and diff after editing

## Suggested Local Loop

```bash
python3 ~/.codex/skills/n8n-workflow-json/scripts/analyze_workflow.py workflow.json
pbpaste | python3 ~/.codex/skills/n8n-workflow-json/scripts/triage_execution_text.py workflow.json -
cp workflow.json workflow.before.json
# edit workflow.json
python3 ~/.codex/skills/n8n-workflow-json/scripts/analyze_workflow.py workflow.json
python3 ~/.codex/skills/n8n-workflow-json/scripts/workflow_diff.py workflow.before.json workflow.json
```

If you saved the pasted error to a file:

```bash
python3 ~/.codex/skills/n8n-workflow-json/scripts/triage_execution_text.py workflow.json error.txt
```

## Official Docs

Prefer official `n8n` docs when node behavior or expression syntax is unclear:

- CLI export/import: [https://docs.n8n.io/hosting/cli-commands/](https://docs.n8n.io/hosting/cli-commands/)
- Expressions: [https://docs.n8n.io/code/expressions/](https://docs.n8n.io/code/expressions/)
- Data mapping: [https://docs.n8n.io/data/data-mapping/](https://docs.n8n.io/data/data-mapping/)
- Workflows overview: [https://docs.n8n.io/workflows/](https://docs.n8n.io/workflows/)
- Debug executions: [https://docs.n8n.io/workflows/executions/debug/](https://docs.n8n.io/workflows/executions/debug/)

## Notes From Official Docs

- The `n8n` CLI supports exporting workflows to JSON and importing them back from JSON files.
- Official docs note that imported workflow IDs can overwrite existing records if the same IDs already exist.
- The workflows docs emphasize that nodes, connections, and executions are separate concepts. Do not treat a pasted error as a full replacement for the workflow artifact itself.
- Expressions and data mapping are first-class in `n8n`, so edits to node names and branch shapes should always be checked against expression references.
