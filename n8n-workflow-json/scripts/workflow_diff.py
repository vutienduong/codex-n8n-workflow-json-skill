#!/usr/bin/env python3
"""Diff two exported n8n workflow JSON files with workflow-aware checks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from workflow_utils import (
    coerce_workflows,
    dump_compact,
    extract_node_refs,
    flatten_connections,
    load_json,
)


def edge_key(edge: dict[str, Any]) -> tuple[Any, ...]:
    return (
        edge.get("source"),
        edge.get("connection_type"),
        edge.get("branch_index"),
        edge.get("target"),
        edge.get("target_type"),
        edge.get("target_index"),
    )


def index_nodes(workflow: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    by_id: dict[str, Any] = {}
    by_name: dict[str, Any] = {}
    for node in workflow.get("nodes") or []:
        if node.get("id") is not None:
            by_id[str(node["id"])] = node
        if node.get("name"):
            by_name[node["name"]] = node
    return by_id, by_name


def position_distance(before_node: dict[str, Any], after_node: dict[str, Any]) -> float:
    before_position = before_node.get("position")
    after_position = after_node.get("position")
    if (
        not isinstance(before_position, list)
        or not isinstance(after_position, list)
        or len(before_position) != 2
        or len(after_position) != 2
    ):
        return float("inf")
    return abs(before_position[0] - after_position[0]) + abs(before_position[1] - after_position[1])


def match_nodes(
    before: dict[str, Any], after: dict[str, Any]
) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], list[dict[str, Any]], list[dict[str, Any]]]:
    before_by_id, before_by_name = index_nodes(before)
    after_by_id, after_by_name = index_nodes(after)

    matched: list[tuple[dict[str, Any], dict[str, Any]]] = []
    seen_before: set[int] = set()
    seen_after: set[int] = set()

    for node_id, before_node in before_by_id.items():
        after_node = after_by_id.get(node_id)
        if after_node is not None:
            matched.append((before_node, after_node))
            seen_before.add(id(before_node))
            seen_after.add(id(after_node))

    for name, before_node in before_by_name.items():
        if id(before_node) in seen_before:
            continue
        after_node = after_by_name.get(name)
        if after_node is not None and id(after_node) not in seen_after:
            matched.append((before_node, after_node))
            seen_before.add(id(before_node))
            seen_after.add(id(after_node))

    unmatched_before = [
        node for node in before.get("nodes") or [] if id(node) not in seen_before
    ]
    unmatched_after = [
        node for node in after.get("nodes") or [] if id(node) not in seen_after
    ]

    for before_node in unmatched_before:
        candidates = [
            after_node
            for after_node in unmatched_after
            if id(after_node) not in seen_after
            and after_node.get("type") == before_node.get("type")
        ]
        if not candidates:
            continue

        nearby = [
            candidate
            for candidate in candidates
            if position_distance(before_node, candidate) <= 160
        ]

        chosen: dict[str, Any] | None = None
        if len(candidates) == 1:
            chosen = candidates[0]
        elif len(nearby) == 1:
            chosen = nearby[0]

        if chosen is not None:
            matched.append((before_node, chosen))
            seen_before.add(id(before_node))
            seen_after.add(id(chosen))

    removed = [
        node
        for node in before.get("nodes") or []
        if id(node) not in seen_before
    ]
    added = [
        node
        for node in after.get("nodes") or []
        if id(node) not in seen_after
    ]
    return matched, removed, added


def diff_workflows(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    matched, removed, added = match_nodes(before, after)

    renamed_nodes: list[dict[str, Any]] = []
    id_changes: list[dict[str, Any]] = []
    changed_nodes: list[dict[str, Any]] = []

    for before_node, after_node in matched:
        before_name = before_node.get("name")
        after_name = after_node.get("name")
        before_id = before_node.get("id")
        after_id = after_node.get("id")

        if before_name != after_name:
            renamed_nodes.append(
                {
                    "before_name": before_name,
                    "after_name": after_name,
                    "id": after_id or before_id,
                }
            )

        if before_name == after_name and before_id != after_id:
            id_changes.append(
                {
                    "name": before_name,
                    "before_id": before_id,
                    "after_id": after_id,
                }
            )

        field_changes: list[str] = []
        for field in ("type", "typeVersion", "position"):
            if dump_compact(before_node.get(field)) != dump_compact(after_node.get(field)):
                field_changes.append(field)
        if dump_compact(before_node.get("parameters")) != dump_compact(
            after_node.get("parameters")
        ):
            field_changes.append("parameters")
        if dump_compact(before_node.get("credentials")) != dump_compact(
            after_node.get("credentials")
        ):
            field_changes.append("credentials")

        before_refs = sorted(set(extract_node_refs(before_node.get("parameters"))))
        after_refs = sorted(set(extract_node_refs(after_node.get("parameters"))))
        if before_refs != after_refs:
            field_changes.append("expression_refs")

        if field_changes:
            changed_nodes.append(
                {
                    "name": after_name or before_name,
                    "before_id": before_id,
                    "after_id": after_id,
                    "changed_fields": field_changes,
                }
            )

    before_edges = {edge_key(edge): edge for edge in flatten_connections(before.get("connections") or {})}
    after_edges = {edge_key(edge): edge for edge in flatten_connections(after.get("connections") or {})}

    top_level_changes = [
        key
        for key in sorted(set(before.keys()) | set(after.keys()))
        if dump_compact(before.get(key)) != dump_compact(after.get(key)) and key not in {"nodes", "connections"}
    ]

    warnings: list[str] = []
    if renamed_nodes:
        warnings.append("Node renames can break expressions and connection maps.")
    if id_changes:
        warnings.append("Node ID changes can make re-import behavior harder to predict.")

    return {
        "before_name": before.get("name"),
        "after_name": after.get("name"),
        "before_id": before.get("id"),
        "after_id": after.get("id"),
        "top_level_changes": top_level_changes,
        "added_nodes": [
            {"name": node.get("name"), "id": node.get("id"), "type": node.get("type")}
            for node in added
        ],
        "removed_nodes": [
            {"name": node.get("name"), "id": node.get("id"), "type": node.get("type")}
            for node in removed
        ],
        "renamed_nodes": renamed_nodes,
        "id_changes": id_changes,
        "changed_nodes": changed_nodes,
        "added_edges": [after_edges[key] for key in sorted(after_edges.keys() - before_edges.keys())],
        "removed_edges": [before_edges[key] for key in sorted(before_edges.keys() - after_edges.keys())],
        "warnings": warnings,
    }


def print_diff(diff: dict[str, Any], before_path: Path, after_path: Path) -> None:
    print(f"Before: {before_path}")
    print(f"After:  {after_path}")
    print(
        f"Workflow: {diff['before_name'] or '<unnamed>'} "
        f"(id: {diff['before_id'] or 'n/a'}) -> "
        f"{diff['after_name'] or '<unnamed>'} "
        f"(id: {diff['after_id'] or 'n/a'})"
    )

    if diff["top_level_changes"]:
        print("\nTop-level changes:")
        for key in diff["top_level_changes"]:
            print(f"- {key}")

    if diff["added_nodes"]:
        print("\nAdded nodes:")
        for node in diff["added_nodes"]:
            print(f"- {node['name']} [{node['type']}] id={node['id']}")

    if diff["removed_nodes"]:
        print("\nRemoved nodes:")
        for node in diff["removed_nodes"]:
            print(f"- {node['name']} [{node['type']}] id={node['id']}")

    if diff["renamed_nodes"]:
        print("\nRenamed nodes:")
        for node in diff["renamed_nodes"]:
            print(
                f"- {node['before_name']} -> {node['after_name']} "
                f"(id={node['id']})"
            )

    if diff["id_changes"]:
        print("\nNode ID changes:")
        for change in diff["id_changes"]:
            print(
                f"- {change['name']}: {change['before_id']} -> {change['after_id']}"
            )

    if diff["changed_nodes"]:
        print("\nChanged nodes:")
        for node in diff["changed_nodes"]:
            fields = ", ".join(node["changed_fields"])
            print(f"- {node['name']}: {fields}")

    if diff["added_edges"]:
        print("\nAdded connections:")
        for edge in diff["added_edges"]:
            print(
                f"- {edge['source']} --{edge['connection_type']}[{edge['branch_index']}]--> "
                f"{edge['target']}"
            )

    if diff["removed_edges"]:
        print("\nRemoved connections:")
        for edge in diff["removed_edges"]:
            print(
                f"- {edge['source']} --{edge['connection_type']}[{edge['branch_index']}]--> "
                f"{edge['target']}"
            )

    if diff["warnings"]:
        print("\nWarnings:")
        for warning in diff["warnings"]:
            print(f"- {warning}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Diff two exported n8n workflow JSON files."
    )
    parser.add_argument("before_json", help="Path to the original exported workflow JSON")
    parser.add_argument("after_json", help="Path to the updated exported workflow JSON")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of text",
    )
    args = parser.parse_args()

    try:
        before_path = Path(args.before_json).resolve()
        after_path = Path(args.after_json).resolve()
        before_workflows = coerce_workflows(load_json(before_path))
        after_workflows = coerce_workflows(load_json(after_path))
        if len(before_workflows) != 1 or len(after_workflows) != 1:
            raise ValueError("workflow_diff.py currently expects one workflow object per file.")
        diff = diff_workflows(before_workflows[0], after_workflows[0])
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(diff, indent=2, ensure_ascii=True))
        return 0

    print_diff(diff, before_path, after_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
