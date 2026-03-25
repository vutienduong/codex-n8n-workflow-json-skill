#!/usr/bin/env python3
"""Map pasted n8n execution/error text to likely workflow nodes."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from workflow_utils import (
    coerce_workflows,
    extract_json_objects,
    extract_node_refs,
    incoming_edge_map,
    load_json,
    node_map_by_name,
    normalize_text,
    outgoing_edge_map,
    summarize_workflow,
)

LIKELY_NODE_KEYS = {
    "node",
    "nodeName",
    "node_name",
    "lastNodeExecuted",
    "lastNode",
    "currentNode",
    "currentNodeName",
    "failedNode",
    "sourceNode",
    "targetNode",
}

LIKELY_ERROR_KEYS = {
    "message",
    "description",
    "error",
    "errorMessage",
    "failureReason",
    "stack",
    "stackTrace",
}

QUOTED_NODE_PATTERNS = [
    re.compile(r"""node\s+["']([^"']+)["']""", re.IGNORECASE),
    re.compile(r"""in\s+["']([^"']+)["']""", re.IGNORECASE),
    re.compile(r"""['"]([^"']+)['"]\s+node""", re.IGNORECASE),
]

AUTH_KEYWORDS = ("credential", "auth", "authentication", "unauthorized", "forbidden")


def parse_text_input(raw_value: str) -> str:
    if raw_value == "-":
        return sys.stdin.read()
    path = Path(raw_value)
    if path.exists():
        return path.read_text()
    return raw_value


def collect_structured_hints(value: Any) -> tuple[list[str], list[str]]:
    nodes: list[str] = []
    errors: list[str] = []

    def walk(current: Any) -> None:
        if isinstance(current, dict):
            for key, nested in current.items():
                if key in LIKELY_NODE_KEYS and isinstance(nested, str):
                    nodes.append(nested)
                if key in LIKELY_ERROR_KEYS and isinstance(nested, str):
                    errors.append(nested)
                walk(nested)
        elif isinstance(current, list):
            for nested in current:
                walk(nested)

    walk(value)
    return nodes, errors


def collect_mentions(raw_text: str, node_names: list[str]) -> dict[str, list[str]]:
    mentions: dict[str, list[str]] = {name: [] for name in node_names}
    lowered = raw_text.casefold()

    for name in node_names:
        if name.casefold() in lowered:
            mentions[name].append(f"text mentions node name '{name}'")

    for pattern in QUOTED_NODE_PATTERNS:
        for match in pattern.finditer(raw_text):
            candidate = match.group(1)
            if candidate in mentions:
                mentions[candidate].append(
                    f"error text contains explicit node reference '{candidate}'"
                )

    for ref in extract_node_refs(raw_text):
        if ref in mentions:
            mentions[ref].append(f"error text includes expression reference to '{ref}'")

    return mentions


def dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        output.append(item)
    return output


def looks_auth_related(raw_text: str) -> bool:
    lowered = raw_text.casefold()
    return any(keyword in lowered for keyword in AUTH_KEYWORDS)


def build_edit_plan(
    summary: dict[str, Any],
    candidates: list[dict[str, Any]],
    raw_text: str,
    nodes_by_name: dict[str, dict[str, Any]],
) -> list[dict[str, str]]:
    steps: list[dict[str, str]] = []

    def add_step(action: str, target: str, reason: str) -> None:
        for step in steps:
            if step["action"] == action and step["target"] == target:
                return
        steps.append({"action": action, "target": target, "reason": reason})

    if candidates:
        primary = candidates[0]
        add_step(
            "fix_node",
            primary["node"],
            "highest-confidence match from pasted error text and workflow structure",
        )

        for upstream in primary["upstream"][:2]:
            add_step(
                "inspect_upstream",
                upstream,
                f"feeds into {primary['node']} and may be the real source of bad input",
            )

        missing_refs = [
            ref for ref in primary["expression_refs"] if ref in summary["missing_expression_refs"]
        ]
        if missing_refs:
            for ref in missing_refs[:3]:
                add_step(
                    "verify_expression_refs",
                    f"{primary['node']} -> {ref}",
                    "primary node has an expression reference that does not resolve in the workflow",
                )
        elif primary["expression_refs"]:
            add_step(
                "verify_expression_refs",
                primary["node"],
                "primary node uses upstream expressions that should be re-checked after the edit",
            )

        if looks_auth_related(raw_text):
            credentials = nodes_by_name.get(primary["node"], {}).get("credentials")
            if isinstance(credentials, dict) and credentials:
                add_step(
                    "verify_credentials",
                    primary["node"],
                    "error wording looks auth-related and this node uses credentials",
                )

        if primary["downstream"]:
            add_step(
                "verify_downstream",
                ", ".join(primary["downstream"][:2]),
                f"downstream nodes consume output from {primary['node']} and should be sanity-checked after the fix",
            )

    if summary["missing_expression_refs"] and not any(
        step["action"] == "verify_expression_refs" for step in steps
    ):
        add_step(
            "verify_expression_refs",
            ", ".join(summary["missing_expression_refs"][:3]),
            "workflow contains broken expression references even if the error text is ambiguous",
        )

    add_step(
        "recheck_workflow",
        "analyze_workflow + workflow_diff",
        "confirm the fix did not introduce connection drift, renames, or new broken refs",
    )

    return steps


def score_candidates(workflow: dict[str, Any], raw_text: str) -> dict[str, Any]:
    summary = summarize_workflow(workflow)
    nodes_by_name = node_map_by_name(workflow)
    incoming = incoming_edge_map(workflow)
    outgoing = outgoing_edge_map(workflow)

    structured_node_mentions: list[str] = []
    structured_error_bits: list[str] = []
    for obj in extract_json_objects(raw_text):
        node_hints, error_hints = collect_structured_hints(obj)
        structured_node_mentions.extend(node_hints)
        structured_error_bits.extend(error_hints)

    text_mentions = collect_mentions(raw_text, [node["name"] for node in summary["nodes"]])
    structured_node_mentions = dedupe(structured_node_mentions)
    structured_error_bits = dedupe([normalize_text(bit) for bit in structured_error_bits if bit.strip()])

    scores: dict[str, dict[str, Any]] = {}
    missing_expression_refs = set(summary["missing_expression_refs"])

    for node in summary["nodes"]:
        name = node["name"]
        score = 0
        reasons: list[str] = []

        for reason in text_mentions.get(name, []):
            score += 12
            reasons.append(reason)

        if name in structured_node_mentions:
            score += 20
            reasons.append("structured execution data points to this node")

        if name in missing_expression_refs:
            score += 14
            reasons.append("workflow already contains broken expression references to this node")

        expression_refs = set(node["expression_refs"])
        missing_refs_used_here = sorted(ref for ref in expression_refs if ref in missing_expression_refs)
        if missing_refs_used_here:
            score += 16
            reasons.append(
                "node parameters reference missing nodes: "
                + ", ".join(missing_refs_used_here)
            )

        node_type = nodes_by_name[name].get("type")
        if isinstance(node_type, str) and node_type.casefold() in raw_text.casefold():
            score += 6
            reasons.append(f"error text mentions node type '{node_type}'")

        if looks_auth_related(raw_text):
            credentials = nodes_by_name[name].get("credentials")
            if isinstance(credentials, dict) and credentials:
                score += 4
                reasons.append("node uses credentials and the error looks auth-related")

        if score > 0:
            scores[name] = {
                "score": score,
                "reasons": reasons,
                "upstream": sorted({edge["source"] for edge in incoming.get(name, []) if edge.get("source")}),
                "downstream": sorted({edge["target"] for edge in outgoing.get(name, []) if edge.get("target")}),
                "type": node_type,
                "id": nodes_by_name[name].get("id"),
                "expression_refs": node["expression_refs"],
            }

    ranked = [
        {"node": name, **payload}
        for name, payload in sorted(
            scores.items(),
            key=lambda item: (-item[1]["score"], item[0].casefold()),
        )
    ]

    general_hints: list[str] = []
    if summary["missing_expression_refs"]:
        general_hints.append(
            "workflow has missing expression references: "
            + ", ".join(summary["missing_expression_refs"])
        )
    if not ranked and structured_error_bits:
        general_hints.append(
            "structured execution data contained error text but no node name matched the workflow"
        )
    if not ranked and not structured_error_bits and not raw_text.strip():
        general_hints.append("no error text provided")

    edit_plan = build_edit_plan(summary, ranked, raw_text, nodes_by_name)

    return {
        "workflow": summary["name"],
        "workflow_id": summary["id"],
        "structured_node_mentions": structured_node_mentions,
        "structured_error_bits": structured_error_bits,
        "candidates": ranked,
        "general_hints": general_hints,
        "edit_plan": edit_plan,
    }


def print_report(report: dict[str, Any], workflow_path: Path) -> None:
    print(f"Workflow file: {workflow_path}")
    print(
        f"Workflow: {report['workflow'] or '<unnamed>'} "
        f"(id: {report['workflow_id'] or 'n/a'})"
    )

    if report["structured_node_mentions"]:
        print("\nStructured node hints:")
        for item in report["structured_node_mentions"]:
            print(f"- {item}")

    if report["structured_error_bits"]:
        print("\nStructured error text:")
        for item in report["structured_error_bits"][:5]:
            print(f"- {item}")

    if report["candidates"]:
        print("\nLikely nodes to inspect first:")
        for candidate in report["candidates"][:8]:
            refs = ", ".join(candidate["expression_refs"]) or "-"
            upstream = ", ".join(candidate["upstream"]) or "-"
            downstream = ", ".join(candidate["downstream"]) or "-"
            reasons = "; ".join(dedupe(candidate["reasons"]))
            print(
                f"- {candidate['node']} [{candidate['type']}] "
                f"id={candidate['id'] or 'n/a'} "
                f"score={candidate['score']} "
                f"exprRefs={refs} "
                f"upstream={upstream} "
                f"downstream={downstream}"
            )
            print(f"  reasons: {reasons}")
    else:
        print("\nLikely nodes to inspect first:")
        print("- No direct node match found. Fall back to manual graph inspection.")

    if report["edit_plan"]:
        print("\nSuggested edit plan:")
        for step in report["edit_plan"]:
            label = step["action"].replace("_", " ")
            print(f"- {label}: {step['target']}")
            print(f"  reason: {step['reason']}")

    if report["general_hints"]:
        print("\nHints:")
        for hint in report["general_hints"]:
            print(f"- {hint}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Map pasted n8n execution/error text to likely workflow nodes."
    )
    parser.add_argument("workflow_json", help="Path to the exported workflow JSON file")
    parser.add_argument(
        "error_input",
        help="Path to a pasted error text file, raw text, or '-' to read from stdin",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of text",
    )
    args = parser.parse_args()

    try:
        workflow_path = Path(args.workflow_json).resolve()
        workflows = coerce_workflows(load_json(workflow_path))
        if len(workflows) != 1:
            raise ValueError("triage_execution_text.py currently expects one workflow object per file.")
        raw_text = parse_text_input(args.error_input)
        report = score_candidates(workflows[0], raw_text)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
        return 0

    print_report(report, workflow_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
