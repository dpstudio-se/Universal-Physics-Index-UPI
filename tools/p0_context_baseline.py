#!/usr/bin/env python3
"""Compare published-main retrieval cost with the P0 task package.

verification_type: software_test. Token figures from utf8-bytes-div-4 are
estimates. This tool does not write canonical data/.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from upi.context_governance import build_context
from upi.merge import check_record
from upi.schema_resources import schema_path
from upi.validation import validate_bridge_json, validate_node_json

TEXT_SUFFIXES = {".py", ".md", ".json", ".txt", ".yml", ".yaml", ".toml", ".cjs"}
FIXTURES = [
    (
        "bridge-hyp-without-falsification",
        "bridge-validation",
        "bridge",
        {
            "source": "UPI<physics,1,classical,force>",
            "target": "UPI<physics,1,classical,acceleration>",
            "relation": "CAUSES",
            "status": "HYP",
            "evidence": [{"type": "calculation", "source": "note"}],
        },
    ),
    (
        "bridge-der-with-evidence",
        "bridge-validation",
        "bridge",
        {
            "source": "UPI<physics,1,classical,force>",
            "target": "UPI<physics,1,classical,acceleration>",
            "relation": "CAUSES",
            "status": "DER",
            "evidence": [{"type": "calculation", "source": "stated Newtonian assumption"}],
        },
    ),
    (
        "bridge-der-without-evidence",
        "bridge-validation",
        "bridge",
        {
            "source": "UPI<physics,1,classical,force>",
            "target": "UPI<physics,1,classical,acceleration>",
            "relation": "CAUSES",
            "status": "DER",
        },
    ),
    (
        "node-der-without-evidence",
        "node-validation",
        "node",
        {
            "address": "UPI<physics,1,classical,mass>",
            "title": "Mass",
            "description": "Inertial mass",
            "status": "DER",
        },
    ),
    (
        "node-est-with-evidence",
        "node-validation",
        "node",
        {
            "address": "UPI<physics,1,classical,mass>",
            "title": "Mass",
            "description": "Inertial mass",
            "status": "EST",
            "evidence": [{"type": "observation", "source": "textbook"}],
        },
    ),
]


def full_repo_cost(root: Path) -> dict[str, int | float]:
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        check=True,
        capture_output=True,
    )
    paths = [item for item in listed.stdout.decode("utf-8").split("\0") if item]
    started = time.perf_counter()
    files = 0
    total_bytes = 0
    for relative in paths:
        path = root / relative
        if path.suffix.lower() not in TEXT_SUFFIXES or not path.is_file():
            continue
        total_bytes += len(path.read_bytes())
        files += 1
    elapsed = time.perf_counter() - started
    return {
        "text_files": files,
        "tracked_files": len(paths),
        "estimated_tokens": (total_bytes + 3) // 4 if total_bytes else 0,
        "bytes": total_bytes,
        "seconds": elapsed,
    }


def legacy_errors(record: dict, kind: str) -> list[str]:
    if kind == "bridge":
        errors = validate_bridge_json(record, schema_path("bridge"))[1]
    else:
        errors = validate_node_json(record, schema_path("node"))[1]
    return [*errors, *check_record(record, kind)]


def baseline_errors(root: Path, record: dict, kind: str) -> list[str]:
    script = r"""
import json, sys
from upi.merge import check_record
from upi.schema_resources import schema_path
from upi.validation import validate_bridge_json, validate_node_json
record = json.loads(sys.argv[1])
kind = sys.argv[2]
if kind == "bridge":
    _valid, errors = validate_bridge_json(record, schema_path("bridge"))
else:
    _valid, errors = validate_node_json(record, schema_path("node"))
print(json.dumps([*errors, *check_record(record, kind)]))
"""
    completed = subprocess.run(
        [sys.executable, "-c", script, json.dumps(record), kind],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    return json.loads(completed.stdout)


def measure(root: Path, baseline_root: Path | None) -> dict:
    started = time.perf_counter()
    ready = build_context(root, "bridge-validation")
    ready_seconds = time.perf_counter() - started
    quality = []
    for name, task, kind, record in FIXTURES:
        current = legacy_errors(record, kind)
        package = build_context(root, task, record=record)
        row = {
            "fixture": name,
            "p0_legacy_rejects": bool(current),
            "p0_context_decision": package["decision"],
            "regression": bool(current) and package["decision"] == "CONTEXT_READY",
        }
        if baseline_root is not None:
            before = baseline_errors(baseline_root, record, kind)
            row["baseline_rejects"] = bool(before)
            row["legacy_decision_changed"] = bool(before) != bool(current)
        quality.append(row)
    repo = full_repo_cost(root)
    return {
        "verification_type": "software_test",
        "claims_experimental_verification": False,
        "tokenizer": ready["usage"]["tokenizer"],
        "estimate": ready["usage"]["estimate"],
        "baseline_full_text": repo,
        "p0_bridge_validation": {
            "decision": ready["decision"],
            "seconds": ready_seconds,
            "file_count": ready["usage"]["file_count"],
            "input_tokens": ready["usage"]["input_tokens"],
            "retrieved_tokens": ready["usage"]["retrieved_tokens"],
            "output_tokens": ready["usage"]["output_tokens"],
            "peak_context_tokens": ready["usage"]["peak_context_tokens"],
            "tool_calls": ready["usage"]["tool_calls"],
            "rule_count": len(ready["rules"]),
        },
        "quality": quality,
        "regression_count": sum(1 for row in quality if row["regression"] or row.get("legacy_decision_changed")),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--baseline-root", default=None)
    args = parser.parse_args()
    report = measure(Path(args.root).resolve(), Path(args.baseline_root).resolve() if args.baseline_root else None)
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["regression_count"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
