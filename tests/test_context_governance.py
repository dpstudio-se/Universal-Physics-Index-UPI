"""Task-scoped context selection. verification_type: software_test."""

from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest

from upi.cli import main
from upi.context_governance import build_context
from upi.merge import check_record
from upi.schema_resources import schema_path
from upi.validation import validate_bridge_json, validate_node_json

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = {
    "source": "UPI<physics,1,classical,force>",
    "target": "UPI<physics,1,classical,acceleration>",
    "relation": "CAUSES",
    "status": "DER",
    "equations": ["F = ma"],
    "evidence": [{"type": "calculation", "source": "stated Newtonian assumption"}],
}


def _pin(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _rule(
    rule_id: str,
    *,
    triggers: list[str],
    statement: str,
    effect: str,
    precedence: int,
    dependencies: list[str] | None = None,
    source: str = "docs/SCOPE.md",
) -> dict:
    digest = _pin(ROOT / "docs/SCOPE.md")
    return {
        "rule_id": rule_id,
        "scope": "test",
        "triggers": triggers,
        "required_inputs": [source],
        "evidence_refs": [source],
        "dependencies": dependencies or [],
        "precedence": precedence,
        "stop_conditions": [f"{rule_id} stops on a missing source"],
        "source_path": source,
        "version": "1.0.0",
        "binding": True,
        "effect": effect,
        "statement": statement,
        "input_sha256": {source: digest},
    }


def _catalog(*rules: dict) -> dict:
    return {
        "format": "upi-context-rule-catalog",
        "version": "1.0.0",
        "budget_tokens_default": 8000,
        "rules": list(rules),
    }


def test_bridge_task_selects_bridge_rules_and_not_the_repository() -> None:
    package = build_context(ROOT, "bridge-validation")
    assert package["decision"] == "CONTEXT_READY"
    assert package["claims_experimental_verification"] is False
    assert package["verification_type"] == "software_test"
    rule_ids = {rule["rule_id"] for rule in package["rules"]}
    assert "UPI-R011-BRIDGE-EVIDENCE" in rule_ids
    assert "UPI-R006-EST" in rule_ids
    assert "UPI-R001-SCOPE" in rule_ids
    assert "UPI-R009-NODE-EVIDENCE" not in rule_ids
    assert package["usage"]["file_count"] < 20
    assert package["usage"]["tool_calls"] == 0
    assert "docs/VIKING_SAGA_ODINS_EYE.md" not in json.dumps(package)
    assert "do not assign EST" in package["allowed_actions"]
    assert "do not write canonical data/" in package["allowed_actions"]


def test_dependency_closure_includes_parent_and_omits_unrelated_rule() -> None:
    catalog = _catalog(
        _rule("PARENT", triggers=["other-task"], statement="parent", effect="parent", precedence=10),
        _rule(
            "CHILD",
            triggers=["bridge-validation"],
            statement="child",
            effect="child",
            precedence=5,
            dependencies=["PARENT"],
        ),
        _rule("OTHER", triggers=["unused"], statement="other", effect="other", precedence=1),
    )
    package = build_context(ROOT, "bridge-validation", catalog=catalog)
    assert package["decision"] == "CONTEXT_READY"
    assert {rule["rule_id"] for rule in package["rules"]} == {"PARENT", "CHILD"}


def test_equal_precedence_conflict_stops() -> None:
    catalog = _catalog(
        _rule("A", triggers=["bridge-validation"], statement="left", effect="shared", precedence=5),
        _rule("B", triggers=["bridge-validation"], statement="right", effect="shared", precedence=5),
    )
    package = build_context(ROOT, "bridge-validation", catalog=catalog)
    assert package["decision"] == "STOP"
    assert "A" in package["stop_reason"]
    assert "B" in package["stop_reason"]
    assert all("statement" not in rule for rule in package["rules"])


def test_missing_source_names_the_path_and_does_not_borrow_the_repo(tmp_path: Path) -> None:
    catalog = _catalog(
        _rule("NEED", triggers=["bridge-validation"], statement="needed", effect="need", precedence=1)
    )
    package = build_context(tmp_path, "bridge-validation", catalog=catalog)
    assert package["decision"] == "MISSING_CONTEXT"
    assert package["missing"] == ["docs/SCOPE.md"]
    assert package["rules"] == []
    assert "needed" not in json.dumps(package)


def test_est_record_is_stopped() -> None:
    record = {**BRIDGE, "status": "EST"}
    package = build_context(ROOT, "bridge-validation", record=record)
    assert package["decision"] == "STOP"
    assert "cannot write EST" in package["stop_reason"]
    assert "assign EST" not in [
        action for action in package["allowed_actions"] if not action.startswith("do not")
    ]


def test_evidenceless_bridge_stops_with_the_missing_fields() -> None:
    record = {
        "source": BRIDGE["source"],
        "target": BRIDGE["target"],
        "relation": "CAUSES",
        "status": "DER",
        "equations": ["F = m/a"],
    }
    package = build_context(ROOT, "bridge-validation", record=record)
    assert package["decision"] == "STOP"
    assert package["missing"] == ["evidence", "primary_sources", "provenance"]
    assert "not support" in package["stop_reason"]
    legacy_ok, legacy_errors = validate_bridge_json(record, schema_path("bridge"))
    assert legacy_ok and legacy_errors == []


def test_schema_invalid_bridge_stops_and_node_without_evidence_stops() -> None:
    hyp = {**BRIDGE, "status": "HYP", "evidence": [{"type": "calculation", "source": "note"}]}
    hyp.pop("falsification_conditions", None)
    package = build_context(ROOT, "bridge-validation", record=hyp)
    assert package["decision"] == "STOP"
    assert "falsification_conditions" in package["stop_reason"]

    node = {
        "address": "UPI<physics,1,classical,mass>",
        "title": "Mass",
        "description": "Inertial mass",
        "status": "DER",
    }
    node_package = build_context(ROOT, "node-validation", record=node)
    assert node_package["decision"] == "STOP"
    assert "UPI-E007" in node_package["stop_reason"]


def test_context_does_not_allow_a_record_the_legacy_validator_rejects() -> None:
    fixtures = [
        (
            "bridge-validation",
            {**BRIDGE, "status": "HYP"},
            "bridge",
        ),
        (
            "node-validation",
            {
                "address": "UPI<physics,1,classical,mass>",
                "title": "Mass",
                "description": "Inertial mass",
                "status": "DER",
            },
            "node",
        ),
        (
            "node-validation",
            {
                "address": "UPI<physics,1,classical,mass>",
                "title": "Mass",
                "description": "Inertial mass",
                "status": "EST",
                "evidence": [{"type": "observation", "source": "textbook"}],
            },
            "node",
        ),
    ]
    for task, record, kind in fixtures:
        if kind == "bridge":
            _ok, errors = validate_bridge_json(record, schema_path("bridge"))
        else:
            _ok, errors = validate_node_json(record, schema_path("node"))
        merge_errors = check_record(record, kind)
        legacy_rejects = bool(errors or merge_errors)
        package = build_context(ROOT, task, record=record)
        if legacy_rejects:
            assert package["decision"] in {"STOP", "MISSING_CONTEXT"}
        else:
            assert package["decision"] == "CONTEXT_READY"


def test_ready_bridge_stays_ready_and_matches_twice() -> None:
    first = build_context(ROOT, "bridge-validation", record=BRIDGE)
    second = build_context(ROOT, "bridge-validation", record=BRIDGE)
    assert first["decision"] == "CONTEXT_READY"
    assert first == second
    assert first["usage"]["estimate"] is True
    assert first["usage"]["tokenizer"] == "utf8-bytes-div-4"
    assert first["usage"]["peak_context_tokens"] <= first["budget_tokens"]
    for key in (
        "input_tokens",
        "output_tokens",
        "retrieved_tokens",
        "peak_context_tokens",
        "file_count",
        "tool_calls",
    ):
        assert key in first["usage"]


def test_token_budget_stops_without_expanding_to_the_repository() -> None:
    package = build_context(ROOT, "bridge-validation", budget_tokens=1)
    assert package["decision"] == "STOP"
    assert "budget" in package["stop_reason"]
    assert package["usage"]["peak_context_tokens"] > 1
    assert package["usage"]["file_count"] < 20
    rendered = json.dumps(package)
    assert "validate_bridge_json does not apply UPI-E007" not in rendered
    assert "docs/VIKING_SAGA_ODINS_EYE.md" not in rendered


def test_cli_context_json(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "upi",
            "context",
            "--task",
            "bridge-validation",
            "--format",
            "json",
            "--root",
            str(ROOT),
        ],
    )
    with pytest.raises(SystemExit) as raised:
        main()
    assert raised.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["decision"] == "CONTEXT_READY"
    assert payload["task"] == "bridge-validation"
