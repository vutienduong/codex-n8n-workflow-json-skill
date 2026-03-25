#!/usr/bin/env python3
"""Summarize an exported n8n workflow JSON file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from workflow_utils import coerce_workflows, load_json, summarize_workflow


def print_summary(summary: dict[str, object], path: Path) -> None:
    print(f"File: {path}")
    print(
        f"Workflow: {summary.get('name') or '<unnamed>'} "
        f"(id: {summary.get('id') or 'n/a'})"
    )
    print(
        f"Nodes: {summary['node_count']} | "
        f"Connections: {summary['edge_count']}"
    )
    print(f"Top-level keys: {', '.join(summary['top_level_keys'])}")

    print("\nNodes:")
    for node in summary["nodes"]:
        credentials = ", ".join(node["credential_types"]) or "-"
        refs = ", ".join(node["expression_refs"]) or "-"
        print(
            f"- {node['name']} [{node.get('type')}] "
            f"id={node.get('id') or 'n/a'} "
            f"typeVersion={node.get('typeVersion') or 'n/a'} "
            f"credentials={credentials} "
            f"exprRefs={refs}"
        )

    if summary["edges"]:
        print("\nConnections:")
        for edge in summary["edges"]:
            print(
                f"- {edge['source']} "
                f"--{edge['connection_type']}[{edge['branch_index']}]--> "
                f"{edge['target']} "
                f"(targetType={edge['target_type']}, targetIndex={edge['target_index']})"
            )

    warnings: list[str] = []
    if summary["duplicate_node_names"]:
        warnings.append(
            "Duplicate node names: " + ", ".join(summary["duplicate_node_names"])
        )
    if summary["duplicate_node_ids"]:
        warnings.append(
            "Duplicate node ids: " + ", ".join(summary["duplicate_node_ids"])
        )
    if summary["missing_connection_sources"]:
        warnings.append(
            "Connections reference missing source nodes: "
            + ", ".join(summary["missing_connection_sources"])
        )
    if summary["missing_connection_targets"]:
        warnings.append(
            "Connections reference missing target nodes: "
            + ", ".join(summary["missing_connection_targets"])
        )
    if summary["missing_expression_refs"]:
        warnings.append(
            "Expressions reference missing nodes: "
            + ", ".join(summary["missing_expression_refs"])
        )

    if warnings:
        print("\nWarnings:")
        for warning in warnings:
            print(f"- {warning}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Summarize an exported n8n workflow JSON file."
    )
    parser.add_argument("workflow_json", help="Path to the exported workflow JSON file")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of text",
    )
    args = parser.parse_args()

    try:
        path = Path(args.workflow_json).resolve()
        workflows = coerce_workflows(load_json(path))
        summaries = [summarize_workflow(workflow) for workflow in workflows]
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(summaries, indent=2, ensure_ascii=True))
        return 0

    for index, summary in enumerate(summaries):
        if index:
            print("\n" + "=" * 80 + "\n")
        print_summary(summary, path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
