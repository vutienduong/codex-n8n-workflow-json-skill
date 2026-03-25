#!/usr/bin/env python3
"""Shared helpers for exported n8n workflow JSON analysis."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

NODE_REF_PATTERNS = [
    re.compile(r"""\$\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""\$node\[\s*['"]([^'"]+)['"]\s*\]"""),
    re.compile(r"""\$items\(\s*['"]([^'"]+)['"]"""),
]


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text())


def dump_compact(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def coerce_workflows(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict) and isinstance(data.get("nodes"), list):
        return [data]
    if isinstance(data, list) and all(isinstance(item, dict) for item in data):
        return [item for item in data if isinstance(item.get("nodes"), list)]
    raise ValueError("Expected a workflow object or a list of workflow objects.")


def iter_strings(value: Any) -> list[str]:
    found: list[str] = []

    def walk(current: Any) -> None:
        if isinstance(current, str):
            found.append(current)
        elif isinstance(current, dict):
            for nested in current.values():
                walk(nested)
        elif isinstance(current, list):
            for nested in current:
                walk(nested)

    walk(value)
    return found


def extract_node_refs(value: Any) -> list[str]:
    refs: list[str] = []
    for text in iter_strings(value):
        if "$" not in text:
            continue
        for pattern in NODE_REF_PATTERNS:
            refs.extend(match.group(1) for match in pattern.finditer(text))
    return refs


def flatten_connections(connections: dict[str, Any]) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    if not isinstance(connections, dict):
        return edges

    for source_name, outputs in connections.items():
        if not isinstance(outputs, dict):
            continue
        for connection_type, branches in outputs.items():
            if not isinstance(branches, list):
                continue
            for branch_index, branch in enumerate(branches):
                if not isinstance(branch, list):
                    continue
                for target in branch:
                    if not isinstance(target, dict):
                        continue
                    edges.append(
                        {
                            "source": source_name,
                            "connection_type": connection_type,
                            "branch_index": branch_index,
                            "target": target.get("node"),
                            "target_type": target.get("type"),
                            "target_index": target.get("index"),
                        }
                    )
    return edges


def node_name_set(workflow: dict[str, Any]) -> set[str]:
    return {
        node.get("name")
        for node in workflow.get("nodes") or []
        if isinstance(node, dict) and node.get("name")
    }


def node_map_by_name(workflow: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        node["name"]: node
        for node in workflow.get("nodes") or []
        if isinstance(node, dict) and node.get("name")
    }


def incoming_edge_map(workflow: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    incoming: dict[str, list[dict[str, Any]]] = {}
    for edge in flatten_connections(workflow.get("connections") or {}):
        target = edge.get("target")
        if not target:
            continue
        incoming.setdefault(target, []).append(edge)
    return incoming


def outgoing_edge_map(workflow: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    outgoing: dict[str, list[dict[str, Any]]] = {}
    for edge in flatten_connections(workflow.get("connections") or {}):
        source = edge.get("source")
        if not source:
            continue
        outgoing.setdefault(source, []).append(edge)
    return outgoing


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_json_objects(text: str) -> list[Any]:
    decoder = json.JSONDecoder()
    found: list[Any] = []
    position = 0
    while position < len(text):
        match = re.search(r"[\{\[]", text[position:])
        if not match:
            break
        start = position + match.start()
        try:
            value, end = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            position = start + 1
            continue
        found.append(value)
        position = start + end
    return found


def summarize_workflow(workflow: dict[str, Any]) -> dict[str, Any]:
    nodes = workflow.get("nodes") or []
    node_names = [node.get("name") for node in nodes if node.get("name")]
    node_ids = [str(node.get("id")) for node in nodes if node.get("id") is not None]
    name_counts = Counter(node_names)
    id_counts = Counter(node_ids)
    node_name_set = set(node_names)

    edges = flatten_connections(workflow.get("connections") or {})

    missing_sources = sorted(
        {
            edge["source"]
            for edge in edges
            if edge["source"] and edge["source"] not in node_name_set
        }
    )
    missing_targets = sorted(
        {
            edge["target"]
            for edge in edges
            if edge["target"] and edge["target"] not in node_name_set
        }
    )

    node_summaries: list[dict[str, Any]] = []
    expression_refs: dict[str, list[str]] = {}
    credentials: list[dict[str, Any]] = []

    for node in nodes:
        name = node.get("name") or "<unnamed>"
        refs = sorted(set(extract_node_refs(node.get("parameters"))))
        expression_refs[name] = refs

        node_credentials = node.get("credentials") or {}
        if isinstance(node_credentials, dict):
            for credential_type, credential_value in node_credentials.items():
                credentials.append(
                    {
                        "node": name,
                        "credential_type": credential_type,
                        "credential_value": credential_value,
                    }
                )

        node_summaries.append(
            {
                "name": name,
                "id": node.get("id"),
                "type": node.get("type"),
                "typeVersion": node.get("typeVersion"),
                "position": node.get("position"),
                "credential_types": sorted(node_credentials.keys())
                if isinstance(node_credentials, dict)
                else [],
                "expression_refs": refs,
            }
        )

    missing_expression_refs = sorted(
        {
            ref
            for refs in expression_refs.values()
            for ref in refs
            if ref not in node_name_set
        }
    )

    return {
        "name": workflow.get("name"),
        "id": workflow.get("id"),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": node_summaries,
        "edges": edges,
        "duplicate_node_names": sorted(
            name for name, count in name_counts.items() if count > 1
        ),
        "duplicate_node_ids": sorted(
            node_id for node_id, count in id_counts.items() if count > 1
        ),
        "missing_connection_sources": missing_sources,
        "missing_connection_targets": missing_targets,
        "missing_expression_refs": missing_expression_refs,
        "credentials": credentials,
        "top_level_keys": sorted(workflow.keys()),
    }
