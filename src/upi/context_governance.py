"""Task-scoped context selection for UPI.

A task names the rules it needs. The selector closes dependencies, checks
pinned source hashes, and returns one package. It does not read the rest of
the repository to fill a gap, and it does not write canonical data/.
"""

from __future__ import annotations

import json
import subprocess
from hashlib import sha256
from pathlib import Path
from typing import Any

import jsonschema

from .contribute.service import PUBLIC_STATUSES as SERVICE_PUBLIC_STATUSES
from .models import ScientificStatus
from .remote import PUBLIC_STATUSES as REMOTE_PUBLIC_STATUSES
from .schema_resources import schema_path
from .validation import validate_bridge_json, validate_node_json

CATALOG_FORMAT = "upi-context-rule-catalog"
KNOWN_TASKS = ("bridge-validation", "node-validation")
EVIDENCE_FIELDS = ("evidence", "primary_sources", "provenance")
EXIT_CODES = {"CONTEXT_READY": 0, "MISSING_CONTEXT": 2, "STOP": 3}
EST_STOP = "Public and model contributions cannot write EST."
BRIDGE_EVIDENCE_STOP = (
    "Bridge lacks evidence, primary_sources and provenance. "
    "Schema acceptance is not support."
)
NODE_KEYS = ("address", "title", "description", "status")
BRIDGE_KEYS = ("source", "target", "relation", "status")


def catalog_path() -> Path:
    """Return the bundled production rule catalog."""
    return Path(__file__).resolve().parent / "context_rules.json"


def load_catalog(path: Path | None = None) -> dict[str, Any]:
    """Load a catalog file. The caller validates it."""
    source = path or catalog_path()
    payload: dict[str, Any] = json.loads(source.read_text(encoding="utf-8"))
    return payload


def build_context(
    root: Path,
    task: str,
    *,
    record: Any = None,
    record_path: str | None = None,
    budget_tokens: int | None = None,
    catalog: dict[str, Any] | None = None,
    response_format: str = "json",
) -> dict[str, Any]:
    """Select rules for one task and return a context package.

    ``record`` and ``record_path`` are optional. A missing required source
    returns ``MISSING_CONTEXT`` and names that source. The selector does not
    open unrelated repository files to replace it.
    """
    root = Path(root)
    opened: list[str] = []
    if response_format != "json":
        return _finish(
            _base(root, task, budget_tokens or 0, opened),
            decision="STOP",
            stop_reason="format must be json",
            budget=budget_tokens or 0,
            request=_request(task, record, record_path, budget_tokens),
        )
    if task not in KNOWN_TASKS:
        known = ", ".join(KNOWN_TASKS)
        return _finish(
            _base(root, task, budget_tokens or 0, opened),
            decision="STOP",
            stop_reason=f"Unknown task '{task}'. Known tasks: {known}.",
            budget=budget_tokens or 0,
            request=_request(task, record, record_path, budget_tokens),
        )

    loaded, catalog_error = _load_valid_catalog(catalog, opened)
    if catalog_error is not None:
        return _finish(
            _base(root, task, budget_tokens or 0, opened),
            decision="STOP",
            stop_reason=catalog_error,
            budget=budget_tokens or 0,
            request=_request(task, record, record_path, budget_tokens),
        )
    assert loaded is not None
    budget = budget_tokens if budget_tokens is not None else int(loaded["budget_tokens_default"])
    if budget < 1:
        return _finish(
            _base(root, task, budget, opened),
            decision="STOP",
            stop_reason="Context budget must be a positive integer.",
            budget=budget,
            request=_request(task, record, record_path, budget),
        )

    rules = loaded["rules"]
    by_id = {rule["rule_id"]: rule for rule in rules}
    if len(by_id) != len(rules):
        return _finish(
            _base(root, task, budget, opened),
            decision="STOP",
            stop_reason="Catalog contains a duplicate rule_id.",
            budget=budget,
            request=_request(task, record, record_path, budget),
        )

    selected, missing_ids, cycle = _close_dependencies(task, rules, by_id)
    package = _base(root, task, budget, opened)
    package["catalog_version"] = loaded["version"]
    if missing_ids:
        return _finish(
            package,
            decision="MISSING_CONTEXT",
            stop_reason="A selected rule depends on a rule_id that is not in the catalog.",
            missing=missing_ids,
            budget=budget,
            request=_request(task, record, record_path, budget),
        )
    if cycle:
        return _finish(
            package,
            decision="STOP",
            stop_reason=f"Binding rule dependencies cycle: {cycle}.",
            budget=budget,
            request=_request(task, record, record_path, budget),
        )

    verified, missing_paths, hash_stops = _verify_sources(root, selected, opened)
    package["files_opened"] = list(opened)
    if missing_paths:
        return _finish(
            package,
            decision="MISSING_CONTEXT",
            stop_reason="A required source file is absent.",
            missing=missing_paths,
            budget=budget,
            request=_request(task, record, record_path, budget),
            rules=_public_rules(verified, include_statement=False),
        )
    if hash_stops:
        return _finish(
            package,
            decision="STOP",
            stop_reason="Pinned source hash mismatch: " + "; ".join(hash_stops),
            budget=budget,
            request=_request(task, record, record_path, budget),
            rules=_public_rules(verified, include_statement=False),
        )

    governing, shadowed, conflict = _resolve_precedence(verified)
    if conflict:
        return _finish(
            package,
            decision="STOP",
            stop_reason=conflict,
            budget=budget,
            request=_request(task, record, record_path, budget),
            rules=_public_rules(governing, include_statement=False),
            shadowed=_public_rules(shadowed, include_statement=False),
        )

    status_error = _status_boundary_error()
    if status_error:
        return _finish(
            package,
            decision="STOP",
            stop_reason=status_error,
            budget=budget,
            request=_request(task, record, record_path, budget),
            rules=_public_rules(governing, include_statement=False),
        )

    record_value = record
    record_missing: list[str] = []
    record_stop: str | None = None
    if record_path is not None and record is not None:
        record_stop = "Pass either a record object or a record_path, not both."
    elif record_path is not None:
        record_value, record_missing, record_stop = _read_record(root, record_path, opened)
        package["files_opened"] = list(opened)

    public_rules = _public_rules(governing, include_statement=True)
    request = _request(task, record_value, record_path, budget)
    retrieved = _canonical(public_rules)
    input_tokens = _count_tokens(_canonical(request))
    retrieved_tokens = _count_tokens(retrieved)
    peak = input_tokens["tokens"] + retrieved_tokens["tokens"]
    if peak > budget:
        return _finish(
            package,
            decision="STOP",
            stop_reason=(
                f"Context budget exceeded: peak_context_tokens {peak} > budget {budget}. "
                "Rule statements were omitted."
            ),
            budget=budget,
            request=request,
            rules=_public_rules(governing, include_statement=False),
            shadowed=_public_rules(shadowed, include_statement=False),
            peak_override=peak,
            retrieved_override=retrieved_tokens,
            input_override=input_tokens,
        )

    if record_missing:
        return _finish(
            package,
            decision="MISSING_CONTEXT",
            stop_reason=record_stop or "A required record source is absent.",
            missing=record_missing,
            budget=budget,
            request=request,
            rules=public_rules,
            shadowed=_public_rules(shadowed, include_statement=True),
            input_override=input_tokens,
            retrieved_override=retrieved_tokens,
        )
    if record_stop:
        return _finish(
            package,
            decision="STOP",
            stop_reason=record_stop,
            budget=budget,
            request=request,
            rules=public_rules,
            shadowed=_public_rules(shadowed, include_statement=True),
            input_override=input_tokens,
            retrieved_override=retrieved_tokens,
        )

    findings: dict[str, Any] = {"decision": "CONTEXT_READY", "stop_reason": None, "missing": []}
    if record_value is not None:
        findings = _assess_record(task, record_value)
    return _finish(
        package,
        decision=findings["decision"],
        stop_reason=findings["stop_reason"],
        missing=findings["missing"],
        budget=budget,
        request=request,
        rules=public_rules,
        shadowed=_public_rules(shadowed, include_statement=True),
        input_override=input_tokens,
        retrieved_override=retrieved_tokens,
    )


def _load_valid_catalog(
    catalog: dict[str, Any] | None, opened: list[str]
) -> tuple[dict[str, Any] | None, str | None]:
    if catalog is None:
        path = catalog_path()
        opened.append(path.as_posix())
        try:
            catalog = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return None, f"Rule catalog is unreadable: {exc}."
    if not isinstance(catalog, dict):
        return None, "Rule catalog must be a JSON object."
    schema = json.loads(schema_path("context-rule-catalog").read_text(encoding="utf-8"))
    errors = sorted(
        jsonschema.Draft7Validator(schema).iter_errors(catalog),
        key=lambda item: item.json_path or "$",
    )
    if errors:
        rendered = "; ".join(f"{error.json_path or '$'} {error.message}" for error in errors[:5])
        return None, f"Rule catalog failed schema validation: {rendered}."
    for rule in catalog["rules"]:
        pinned = rule["input_sha256"]
        required_paths = list(
            dict.fromkeys([*rule["required_inputs"], rule["source_path"], *rule["evidence_refs"]])
        )
        missing_pins = [item for item in required_paths if item not in pinned]
        if missing_pins:
            return None, (
                f"Rule {rule['rule_id']} has no input_sha256 pin for: {', '.join(missing_pins)}."
            )
    return catalog, None


def _close_dependencies(
    task: str, rules: list[dict[str, Any]], by_id: dict[str, dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[str], str | None]:
    selected: dict[str, dict[str, Any]] = {}
    for rule in rules:
        triggers = set(rule["triggers"])
        if "*" in triggers or task in triggers:
            selected[rule["rule_id"]] = rule
    missing: list[str] = []
    pending = list(selected)
    seen_edges: set[tuple[str, str]] = set()
    while pending:
        rule_id = pending.pop(0)
        for dependency in selected[rule_id]["dependencies"]:
            if dependency not in by_id:
                label = f"rule:{dependency}"
                if label not in missing:
                    missing.append(label)
                continue
            if dependency not in selected:
                selected[dependency] = by_id[dependency]
                pending.append(dependency)
            seen_edges.add((rule_id, dependency))
    cycle = _cycle(selected, seen_edges) if not missing else None
    ordered = sorted(selected.values(), key=lambda rule: (-rule["precedence"], rule["rule_id"]))
    return ordered, missing, cycle


def _cycle(selected: dict[str, dict[str, Any]], edges: set[tuple[str, str]]) -> str | None:
    graph: dict[str, list[str]] = {rule_id: [] for rule_id in selected}
    for source, target in edges:
        if source in graph and target in graph:
            graph[source].append(target)
    color: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> str | None:
        color[node] = 1
        stack.append(node)
        for nxt in graph[node]:
            state = color.get(nxt, 0)
            if state == 0:
                found = visit(nxt)
                if found:
                    return found
            elif state == 1:
                loop = stack[stack.index(nxt) :] + [nxt]
                return " -> ".join(loop)
        stack.pop()
        color[node] = 2
        return None

    for rule_id in sorted(graph):
        if color.get(rule_id, 0) == 0:
            found = visit(rule_id)
            if found:
                return found
    return None


def _verify_sources(
    root: Path, rules: list[dict[str, Any]], opened: list[str]
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    cache: dict[str, str | None] = {}
    missing: list[str] = []
    mismatches: list[str] = []
    verified: list[dict[str, Any]] = []
    for rule in rules:
        paths = list(dict.fromkeys([*rule["required_inputs"], rule["source_path"], *rule["evidence_refs"]]))
        usable = True
        for relative in paths:
            if relative not in cache:
                cache[relative] = _hash_file(root / relative, opened)
            observed = cache[relative]
            if observed is None:
                if relative not in missing:
                    missing.append(relative)
                usable = False
                continue
            pinned = rule["input_sha256"].get(relative)
            if pinned is not None and pinned != observed:
                rendered = f"{relative} expected {pinned} observed {observed}"
                if rendered not in mismatches:
                    mismatches.append(rendered)
                usable = False
        if usable:
            verified.append(rule)
    return verified, missing, mismatches


def _hash_file(path: Path, opened: list[str]) -> str | None:
    if not path.is_file():
        return None
    opened.append(path.as_posix())
    return sha256(path.read_bytes()).hexdigest()


def _resolve_precedence(
    rules: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str | None]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for rule in rules:
        if rule["binding"]:
            grouped.setdefault(rule["effect"], []).append(rule)
    drop: set[str] = set()
    for effect, group in grouped.items():
        statements = {rule["statement"] for rule in group}
        if len(statements) == 1:
            continue
        top = max(rule["precedence"] for rule in group)
        winners = [rule for rule in group if rule["precedence"] == top]
        if len({rule["statement"] for rule in winners}) > 1:
            names = ", ".join(sorted(rule["rule_id"] for rule in winners))
            return [], [], (
                f"Conflicting binding rules for effect '{effect}' at precedence {top}: {names}."
            )
        for rule in group:
            if rule["precedence"] < top:
                drop.add(rule["rule_id"])
    governing = [rule for rule in rules if rule["rule_id"] not in drop]
    shadowed = [rule for rule in rules if rule["rule_id"] in drop]
    return governing, shadowed, None


def _read_record(
    root: Path, record_path: str, opened: list[str]
) -> tuple[Any, list[str], str | None]:
    path = Path(record_path)
    if not path.is_absolute():
        path = root / path
    exact = path.as_posix()
    if not path.is_file():
        return None, [exact], f"Record file is absent: {exact}."
    opened.append(exact)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, [], f"Record file is not valid JSON: {exact}: {exc.msg}."
    return value, [], None


def _assess_record(task: str, record: Any) -> dict[str, Any]:
    if not isinstance(record, dict):
        return {
            "decision": "STOP",
            "stop_reason": "Record must be a JSON object.",
            "missing": ["record"],
        }
    if task == "bridge-validation":
        return _assess_bridge(record)
    return _assess_node(record)


def _assess_bridge(record: dict[str, Any]) -> dict[str, Any]:
    missing = [f"record.{key}" for key in BRIDGE_KEYS if key not in record]
    if missing:
        return {
            "decision": "MISSING_CONTEXT",
            "stop_reason": "Bridge record is missing required keys.",
            "missing": missing,
        }
    errors = validate_bridge_json(record, schema_path("bridge"))[1]
    extra, evidence_missing = _status_and_evidence_stops(record, BRIDGE_EVIDENCE_STOP)
    if errors or extra:
        return {
            "decision": "STOP",
            "stop_reason": "; ".join([*errors, *extra]),
            "missing": evidence_missing,
        }
    return {"decision": "CONTEXT_READY", "stop_reason": None, "missing": []}


def _assess_node(record: dict[str, Any]) -> dict[str, Any]:
    missing = [f"record.{key}" for key in NODE_KEYS if key not in record]
    if missing:
        return {
            "decision": "MISSING_CONTEXT",
            "stop_reason": "Node record is missing required keys.",
            "missing": missing,
        }
    errors = validate_node_json(record, schema_path("node"))[1]
    extra, evidence_missing = _status_and_evidence_stops(
        record, "Node lacks evidence, primary_sources and provenance."
    )
    if errors or extra:
        return {
            "decision": "STOP",
            "stop_reason": "; ".join([*errors, *extra]),
            "missing": evidence_missing,
        }
    return {"decision": "CONTEXT_READY", "stop_reason": None, "missing": []}


def _status_and_evidence_stops(record: dict[str, Any], evidence_text: str) -> tuple[list[str], list[str]]:
    extra: list[str] = []
    evidence_missing: list[str] = []
    status = record.get("status")
    if status == "EST":
        extra.append(EST_STOP)
    if status in {"EST", "DER", "HYP"} and not any(record.get(field) for field in EVIDENCE_FIELDS):
        extra.append(evidence_text)
        evidence_missing = list(EVIDENCE_FIELDS)
    return extra, evidence_missing


def _status_boundary_error() -> str | None:
    if set(REMOTE_PUBLIC_STATUSES) != set(SERVICE_PUBLIC_STATUSES):
        return (
            "Conflicting binding status lists: "
            "upi.remote.PUBLIC_STATUSES and upi.contribute.service.PUBLIC_STATUSES differ."
        )
    if "EST" in SERVICE_PUBLIC_STATUSES:
        return "EST is present in the public status set."
    return None


def _public_rules(rules: list[dict[str, Any]], *, include_statement: bool) -> list[dict[str, Any]]:
    published = []
    for rule in rules:
        item = {
            "rule_id": rule["rule_id"],
            "scope": rule["scope"],
            "effect": rule["effect"],
            "precedence": rule["precedence"],
            "binding": rule["binding"],
            "source_path": rule["source_path"],
            "version": rule["version"],
            "required_inputs": list(rule["required_inputs"]),
            "evidence_refs": list(rule["evidence_refs"]),
            "dependencies": list(rule["dependencies"]),
            "stop_conditions": list(rule["stop_conditions"]),
            "input_sha256": dict(sorted(rule["input_sha256"].items())),
        }
        if include_statement:
            item["statement"] = rule["statement"]
        published.append(item)
    return published


def _base(root: Path, task: str, budget: int, opened: list[str]) -> dict[str, Any]:
    return {
        "format": "upi-context-package",
        "version": "1.0.0",
        "task": task,
        "decision": "STOP",
        "root": root.as_posix(),
        "budget_tokens": budget,
        "files_opened": list(opened),
        "verification_type": "software_test",
        "claims_experimental_verification": False,
        "status_boundaries": _status_boundaries(),
        "provenance": {
            "repository": "dpstudio-se/Universal-Physics-Index-UPI",
            "commit": _head_commit(root),
            "commit_note": "HEAD when the checkout is a git repository. Uncommitted edits are not a second commit.",
        },
    }


def _status_boundaries() -> dict[str, Any]:
    return {
        "enum": [status.value for status in ScientificStatus],
        "model_may_assign": list(REMOTE_PUBLIC_STATUSES),
        "model_may_not_assign": ["EST"],
        "verification_type": "software_test",
        "claims_experimental_verification": False,
        "source": "upi.models.ScientificStatus and upi.remote.PUBLIC_STATUSES",
    }


def _request(task: str, record: Any, record_path: str | None, budget: int | None) -> dict[str, Any]:
    return {
        "task": task,
        "record_path": record_path,
        "record": record,
        "budget_tokens": budget,
        "format": "json",
    }


def _finish(
    package: dict[str, Any],
    *,
    decision: str,
    stop_reason: str | None,
    budget: int,
    request: dict[str, Any],
    missing: list[str] | None = None,
    rules: list[dict[str, Any]] | None = None,
    shadowed: list[dict[str, Any]] | None = None,
    peak_override: int | None = None,
    input_override: dict[str, Any] | None = None,
    retrieved_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    governing = rules or []
    package["decision"] = decision
    package["rules"] = governing
    package["shadowed_rules"] = shadowed or []
    package["missing"] = list(missing or [])
    package["stop_reason"] = stop_reason
    package["stop_conditions"] = _stop_conditions(governing, decision, stop_reason)
    package["allowed_actions"] = _allowed_actions(decision)
    input_count = input_override or _count_tokens(_canonical(request))
    retrieved_count = retrieved_override or _count_tokens(_canonical(governing))
    peak = peak_override if peak_override is not None else input_count["tokens"] + retrieved_count["tokens"]
    body = dict(package)
    body["usage"] = _usage_skeleton(input_count, retrieved_count, peak, len(package["files_opened"]))
    output_count = _count_tokens(_canonical(body))
    body["usage"]["output_tokens"] = output_count["tokens"]
    body["usage"]["tokenizer"] = output_count["tokenizer"]
    body["usage"]["estimate"] = output_count["estimate"]
    body["budget_tokens"] = budget
    return body


def _stop_conditions(rules: list[dict[str, Any]], decision: str, stop_reason: str | None) -> list[str]:
    conditions: list[str] = []
    for rule in rules:
        for item in rule.get("stop_conditions", []):
            if item not in conditions:
                conditions.append(item)
    if decision != "CONTEXT_READY" and stop_reason and stop_reason not in conditions:
        conditions.append(stop_reason)
    if not conditions:
        conditions.append("Stop when a required source, binding rule, or context budget is missing or in conflict.")
    return conditions


def _allowed_actions(decision: str) -> list[str]:
    common = [
        "do not assign EST",
        "do not write canonical data/",
        "do not treat a software test as experimental verification",
        "do not scan the rest of the repository to fill a gap",
    ]
    if decision == "CONTEXT_READY":
        return [
            "apply the governing rules to the supplied record",
            "return the candidate to a human reviewer",
            *common,
        ]
    if decision == "MISSING_CONTEXT":
        return ["obtain only the named missing source", *common]
    return ["do not proceed", "report the stop_reason", *common]


def _usage_skeleton(
    input_count: dict[str, Any],
    retrieved_count: dict[str, Any],
    peak: int,
    file_count: int,
) -> dict[str, Any]:
    return {
        "tokenizer": input_count["tokenizer"],
        "estimate": input_count["estimate"],
        "input_tokens": input_count["tokens"],
        "output_tokens": 0,
        "retrieved_tokens": retrieved_count["tokens"],
        "peak_context_tokens": peak,
        "file_count": file_count,
        "tool_calls": 0,
        "note": (
            "tool_calls counts model or external tool invocations. This selector does not call a model. "
            "file_count is files opened for the catalog, pinned sources, and an optional record. "
            "output_tokens counts the package JSON before this output_tokens field is filled. "
            "When tokenizer is utf8-bytes-div-4, every token count is an estimate, not a provider total."
        ),
    }


def _count_tokens(text: str) -> dict[str, Any]:
    try:
        import tiktoken
    except ImportError:
        tiktoken = None
    if tiktoken is not None:
        encoder = tiktoken.get_encoding("cl100k_base")
        return {
            "tokenizer": "tiktoken.cl100k_base",
            "estimate": False,
            "tokens": len(encoder.encode(text)),
        }
    size = len(text.encode("utf-8"))
    tokens = 0 if size == 0 else (size + 3) // 4
    return {"tokenizer": "utf8-bytes-div-4", "estimate": True, "tokens": tokens}


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _head_commit(root: Path) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    commit = completed.stdout.strip()
    return commit or None
