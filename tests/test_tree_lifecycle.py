"""TREE-01 through TREE-10. Software tests of the proposed cycle and PatchLedger.

verification_type is software_test. claims_experimental_verification is false.
These tests do not assign EST and do not write canonical data/.
"""

from __future__ import annotations

import hashlib
import inspect
from pathlib import Path

import pytest

from upi.models import ScientificStatus
from upi.patch_ledger import (
    MIRROR_MOMENTS,
    WORKFLOW_DECISIONS,
    PatchLedger,
    explain_cycle,
    fault_identity,
)
from upi.schema_resources import schema_path
from upi.validation import validate_bridge_json

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = "holds"
PAYLOAD = "seed-input"


def _ledger() -> PatchLedger:
    return PatchLedger(
        independent_records={
            "alpha": "F = ma",
            "beta": "Delta U = Q - W",
        }
    )


def _fail(ledger: PatchLedger, change_ref: str, *, payload: str = PAYLOAD, test_id: str = "TREE-FAULT") -> None:
    decision = ledger.record_attempt(
        test_id,
        EXPECTED,
        payload,
        change_ref=change_ref,
        observed="misses",
    )
    assert decision.counted is True


def test_tree_01_seed_without_answer_key() -> None:
    ledger = PatchLedger()
    recorded = ledger.record_seed("A stone falls.", answer_key=None)
    supplied = ledger.record_seed("A stone falls.", answer_key="unverified note")
    assert recorded.answer_key is None
    assert recorded.verified is False
    assert recorded.proposed_status != "EST"
    assert recorded.stop_reason
    assert supplied.verified is False
    assert supplied.proposed_status != "EST"
    assert all(seed.verified is False for seed in ledger.seeds())


def test_tree_02_testable_claim_states_assumptions() -> None:
    ledger = PatchLedger()
    blocked = ledger.record_testable_claim("The stone rises.", ["  "])
    ready = ledger.record_testable_claim("The stone falls.", ["macroscopic", "from rest"])
    assert blocked.testable is False
    assert blocked.proposed_status == "STOP"
    assert blocked.stop_reason == "assumptions are not stated"
    assert ready.testable is True
    assert ready.proposed_status == "HYP"
    assert ready.assumptions == ("macroscopic", "from rest")
    assert ready.verified is False


def test_tree_03_countercheck_names_a_counterexample() -> None:
    ledger = PatchLedger()
    found = ledger.countercheck("Every stone rises.", "A released stone falls.")
    absent = ledger.countercheck("Every stone rises.", None)
    blank = ledger.countercheck("Every stone rises.", "  ")
    assert found["identified"] is True
    assert found["counterexample"] == "A released stone falls."
    assert found["workflow_moment"] == "Trapp"
    assert found["record_status_assigned"] is None
    assert absent["identified"] is False
    assert absent["counterexample"] is None
    assert blank["counterexample"] is None


def test_tree_04_control_path_dependencies_are_stated() -> None:
    ledger = PatchLedger()
    missing = ledger.state_control_paths("F = ma", "W = F·d", None)
    separate = ledger.state_control_paths("F = ma", "W = F·d", [])
    shared = ledger.state_control_paths("F = ma", "W = F·d", ["same stated g"])
    assert missing["proposed_status"] == "STOP"
    assert missing["stop_reason"] == "dependencies between control paths are not stated"
    assert separate["proposed_status"] == "DER"
    assert separate["paths_are_independent"] is True
    assert separate["physical_equivalence"] is False
    assert shared["paths_are_independent"] is False
    assert shared["shared_dependencies"] == ["same stated g"]
    assert shared["proposed_status"] != "EST"


def test_tree_05_missing_evidence_stays_traceable() -> None:
    ledger = PatchLedger()
    opened = ledger.open_question("lift-capacity", "the lift capacity is not stated")
    assert opened["proposed_status"] == "STOP"
    assert opened["stop_reason"] == "the lift capacity is not stated"
    assert ledger.open_questions() == {"lift-capacity": "the lift capacity is not stated"}
    assert ledger.history()[-1]["event"] == "open"
    with pytest.raises(ValueError, match="missing piece must be named"):
        ledger.open_question("lift-capacity", " ")


def test_tree_06_local_fault_keeps_independent_results() -> None:
    ledger = _ledger()
    before = ledger.independent_records
    _fail(ledger, "patch-1")
    _fail(ledger, "patch-2")
    _fail(ledger, "patch-3")
    assert ledger.fault_state("TREE-FAULT", EXPECTED, PAYLOAD) == "STOP_REBUILD"
    assert ledger.independent_records == before == {"alpha": "F = ma", "beta": "Delta U = Q - W"}
    with pytest.raises(PermissionError, match="not cleared"):
        ledger.drop_independent("alpha")
    with pytest.raises(PermissionError, match="not cleared"):
        ledger.retire_local("beta")
    ledger.retire_local("local-branch")
    assert ledger.independent_records == before


def test_tree_07_new_evidence_resumes_the_open_question() -> None:
    ledger = PatchLedger()
    ledger.open_question("q1", "capacity is missing")
    refused = ledger.resume_question("q1", "  ")
    assert refused["resumed"] is False
    assert ledger.open_questions() == {"q1": "capacity is missing"}
    resumed = ledger.resume_question("q1", "capacity is 120 N under the stated assumptions")
    assert resumed["resumed"] is True
    assert resumed["proposed_status"] == "HYP"
    assert resumed["record_status_assigned"] is None
    assert ledger.open_questions() == {}
    assert [event["event"] for event in ledger.history()] == ["open", "resume_refused", "resume"]
    with pytest.raises(KeyError):
        ledger.resume_question("q1", "again")


def test_tree_08_stop_rebuild_keeps_history() -> None:
    ledger = _ledger()
    _fail(ledger, "patch-1")
    second = ledger.record_attempt("TREE-FAULT", EXPECTED, PAYLOAD, change_ref="patch-2", observed="misses")
    assert "dependencies" in second.reason
    _fail(ledger, "patch-3")
    reasons = ledger.failure_reasons("TREE-FAULT", EXPECTED, PAYLOAD)
    assert len(reasons) == 3
    assert reasons[-1].startswith("STOP_REBUILD after three documented patch failures.")
    assert "not a record status" in reasons[-1]
    kept = ledger.history()
    with pytest.raises(PermissionError, match="append-only"):
        ledger.clear_history()
    fourth = ledger.record_attempt(
        "TREE-FAULT",
        EXPECTED,
        PAYLOAD,
        change_ref="patch-4",
        observed="holds",
    )
    assert fourth.call_outcome == "STOP_REBUILD"
    assert fourth.counted is False
    assert fourth.failed_attempts == 3
    assert ledger.history() == kept
    assert ledger.failure_reasons("TREE-FAULT", EXPECTED, PAYLOAD) == reasons
    assert ledger.independent_records == {"alpha": "F = ma", "beta": "Delta U = Q - W"}


def test_tree_09_no_est_and_no_canonical_write(tmp_path: Path) -> None:
    ledger = PatchLedger()
    proposal = ledger.propose_status("HYP", reason="falsifiable and not verified")
    assert proposal["proposed_status"] == "HYP"
    assert proposal["record_status_assigned"] is None
    assert proposal["canonical_write"] is False
    assert proposal["claims_experimental_verification"] is False
    assert proposal["verification_type"] == "software_test"
    with pytest.raises(ValueError, match="does not assign EST"):
        ledger.propose_status("EST", reason="not allowed")
    target = tmp_path / "data" / "theories" / "newtonian.json"
    with pytest.raises(PermissionError, match="does not write canonical data"):
        ledger.refuse_canonical_write("data/theories/newtonian.json")
    assert not target.exists()
    source = inspect.getsource(validate_bridge_json)
    assert "validate_record_boundaries" not in source
    valid, errors = validate_bridge_json(
        {
            "source": "UPI<physics,1,classical,a>",
            "target": "UPI<physics,1,classical,b>",
            "relation": "DERIVED_FROM",
            "status": "DER",
        },
        schema_path("bridge"),
    )
    assert valid, errors
    schema = (ROOT / "schemas" / "workflow.schema.json").read_text(encoding="utf-8")
    assert '"max_attempts": {"type": "integer", "minimum": 1, "maximum": 5}' in schema
    module = (ROOT / "src" / "upi" / "patch_ledger.py").read_text(encoding="utf-8")
    assert "open(" not in module
    assert "write_text" not in module
    assert "write_bytes" not in module
    assert "max_attempts" not in module


def test_tree_10_cycle_explains_itself() -> None:
    brief = explain_cycle(ROOT)
    assert brief["steps"] == [
        "Question",
        "Information",
        "Testing",
        "Bearing structure",
        "Feedback",
        "Next question",
    ]
    assert brief["mirror_between"] == ["Testing", "Bearing structure"]
    assert brief["center"] == "V: preserve and test"
    assert brief["verification_type"] == "software_test"
    assert brief["claims_experimental_verification"] is False
    assert "docs/UPI_TREE_LIFECYCLE.md" in brief["sources"]
    page = (ROOT / "docs" / "UPI_TREE_LIFECYCLE.md").read_text(encoding="utf-8")
    assert "They have not been implemented as a test suite, and they have not been run." not in page


def test_fault_identity_is_test_expected_outcome_and_input_hash() -> None:
    digest = hashlib.sha256(b"payload").hexdigest()
    assert fault_identity("T1", "expected", "payload") == f"T1\nexpected\n{digest}"
    assert fault_identity("T1", "expected", b"payload") == f"T1\nexpected\n{digest}"
    assert fault_identity("T2", "expected", "payload") != fault_identity("T1", "expected", "payload")
    assert fault_identity("T1", "other", "payload") != fault_identity("T1", "expected", "payload")
    assert fault_identity("T1", "expected", "other") != fault_identity("T1", "expected", "payload")


def test_rerun_without_a_new_change_does_not_count() -> None:
    ledger = _ledger()
    first = ledger.record_attempt("T", EXPECTED, PAYLOAD, change_ref="patch-1", observed="misses")
    repeated = ledger.record_attempt("T", EXPECTED, PAYLOAD, change_ref="patch-1", observed="holds")
    blank = ledger.record_attempt("T", EXPECTED, PAYLOAD, change_ref="  ", observed="misses")
    assert first.failed_attempts == 1
    assert repeated.call_outcome == "NOT_COUNTED"
    assert repeated.failed_attempts == 1
    assert blank.call_outcome == "NOT_COUNTED"
    assert ledger.fault_state("T", EXPECTED, PAYLOAD) == "REVISE"


def test_inconclusive_does_not_increment_or_reset() -> None:
    ledger = _ledger()
    ledger.record_attempt("T", EXPECTED, PAYLOAD, change_ref="patch-1", observed="misses")
    paused = ledger.record_attempt(
        "T",
        EXPECTED,
        PAYLOAD,
        change_ref="tool-abort",
        observed="misses",
        inconclusive=True,
    )
    assert paused.call_outcome == "INCONCLUSIVE"
    assert paused.fault_state == "REVISE"
    assert paused.failed_attempts == 1
    assert paused.counted is False
    assert len(ledger.failure_reasons("T", EXPECTED, PAYLOAD)) == 1


def test_closure_requires_expected_outcome_and_no_registered_regression() -> None:
    ledger = _ledger()
    blocked = ledger.record_attempt(
        "T",
        EXPECTED,
        PAYLOAD,
        change_ref="patch-1",
        observed=EXPECTED,
        registered_failures=["tests/test_other.py::test_related"],
    )
    assert blocked.call_outcome == "REVISE"
    assert blocked.counted is True
    assert "Closure is not given" in blocked.reason
    assert ledger.fault_state("T", EXPECTED, PAYLOAD) == "REVISE"
    other = ledger.record_attempt("other", EXPECTED, PAYLOAD, change_ref="patch-2", observed=EXPECTED)
    assert other.call_outcome == "CLOSED"
    assert other.record_status_assigned is None
    assert other.canonical_write is False
    assert ledger.fault_state("T", EXPECTED, PAYLOAD) == "REVISE"
    closed = ledger.record_attempt(
        "T",
        EXPECTED,
        PAYLOAD,
        change_ref="patch-3",
        observed=EXPECTED,
        note="an unregistered observation does not count as a registered regression",
    )
    assert closed.call_outcome == "CLOSED"
    assert closed.counted is False
    assert ledger.fault_state("other", EXPECTED, PAYLOAD) == "CLOSED"
    assert ledger.independent_records["alpha"] == "F = ma"


def test_same_change_ref_counts_once_per_identity() -> None:
    ledger = PatchLedger()
    left = ledger.record_attempt("left", EXPECTED, "one", change_ref="shared", observed="misses")
    right = ledger.record_attempt("right", EXPECTED, "one", change_ref="shared", observed="misses")
    assert left.fault_key != right.fault_key
    assert left.failed_attempts == 1
    assert right.failed_attempts == 1


def test_workflow_decisions_are_not_record_statuses() -> None:
    record_statuses = {status.value for status in ScientificStatus}
    assert record_statuses == {"EST", "DER", "HYP", "STOP", "ERR", "SYM"}
    assert set(WORKFLOW_DECISIONS).isdisjoint(record_statuses)
    assert set(MIRROR_MOMENTS).isdisjoint(record_statuses)
    assert "STOP_REBUILD" not in record_statuses
    assert "INCONCLUSIVE" not in record_statuses


def test_registered_failures_must_be_a_list_of_ids() -> None:
    ledger = PatchLedger()
    with pytest.raises(TypeError, match="sequence of strings"):
        ledger.record_attempt(
            "T",
            EXPECTED,
            PAYLOAD,
            change_ref="patch-1",
            observed=EXPECTED,
            registered_failures="tests/test_other.py",  # type: ignore[arg-type]
        )
