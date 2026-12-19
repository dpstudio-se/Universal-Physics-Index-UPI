"""One repair counter for a fault identity.

Decisions returned here are workflow decisions. They are not scientific
record statuses. This module does not assign EST and does not write
canonical data/. A software check of this module is verification_type
software_test, and claims_experimental_verification is false.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_DOCUMENTED_FAILURES = 3

MIRROR_MOMENTS = ("Tripp", "Trapp", "Trull")
WORKFLOW_DECISIONS = (
    "NONE",
    "NOT_COUNTED",
    "INCONCLUSIVE",
    "REVISE",
    "STOP_REBUILD",
    "CLOSED",
)
RECORD_STATUSES = frozenset({"EST", "DER", "HYP", "STOP", "ERR", "SYM"})
PROPOSABLE_STATUSES = frozenset({"DER", "HYP", "STOP", "ERR", "SYM"})

_CYCLE_LINE = (
    "**Question → Information → Testing → Bearing structure → "
    "Feedback → Next question**"
)
_STALE_SUITE_CLAIM = (
    "They have not been implemented as a test suite, and they have not been run."
)
_SUITE_SENTENCE = (
    "`tests/test_tree_lifecycle.py` implements them against `upi.patch_ledger`."
)


def fault_identity(test_id: str, expected_outcome: str, payload: str | bytes) -> str:
    """Return the stable identity: test id, expected outcome, SHA-256 of the input."""
    if not isinstance(test_id, str) or test_id == "":
        raise ValueError("test_id is empty")
    if not isinstance(expected_outcome, str) or expected_outcome == "":
        raise ValueError("expected_outcome is empty")
    raw = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
    digest = hashlib.sha256(raw).hexdigest()
    return f"{test_id}\n{expected_outcome}\n{digest}"


@dataclass(frozen=True)
class PatchDecision:
    """One call on the repair counter.

    call_outcome is what this call did. fault_state is the identity's
    repair state after the call. Neither value is a scientific record status.
    """

    call_outcome: str
    fault_state: str
    fault_key: str
    failed_attempts: int
    counted: bool
    reason: str
    record_status_assigned: None = None
    canonical_write: bool = False
    claims_experimental_verification: bool = False
    verification_type: str = "software_test"


@dataclass(frozen=True)
class SeedRecord:
    """A recorded idea. verified is always false at this gate."""

    claim: str
    answer_key: str | None
    assumptions: tuple[str, ...]
    proposed_status: str
    stop_reason: str | None
    testable: bool
    verified: bool = False


class _Fault:
    def __init__(self) -> None:
        self.fault_state = "NONE"
        self.failed_attempts = 0
        self.counted_changes: set[str] = set()
        self.failure_reasons: list[str] = []


class PatchLedger:
    """Append-only log of documented patch attempts.

    One counter lives on each fault identity. Independent records passed
    in at construction are retained. A second counter is not kept.
    """

    def __init__(self, independent_records: Mapping[str, str] | None = None) -> None:
        if independent_records is not None:
            for key, value in independent_records.items():
                if not isinstance(key, str) or not isinstance(value, str):
                    raise TypeError("independent records are strings")
        self._independent = dict(independent_records or {})
        self._baseline = dict(self._independent)
        self._faults: dict[str, _Fault] = {}
        self._history: list[dict[str, Any]] = []
        self._seeds: list[SeedRecord] = []
        self._open: dict[str, str] = {}
        self._retired_local: set[str] = set()

    @property
    def independent_records(self) -> dict[str, str]:
        self._guard()
        return dict(self._independent)

    def history(self) -> list[dict[str, Any]]:
        self._guard()
        return [dict(event) for event in self._history]

    def seeds(self) -> tuple[SeedRecord, ...]:
        self._guard()
        return tuple(self._seeds)

    def failure_reasons(self, test_id: str, expected_outcome: str, payload: str | bytes) -> list[str]:
        fault = self._faults.get(fault_identity(test_id, expected_outcome, payload))
        self._guard()
        if fault is None:
            return []
        return list(fault.failure_reasons)

    def fault_state(self, test_id: str, expected_outcome: str, payload: str | bytes) -> str:
        fault = self._faults.get(fault_identity(test_id, expected_outcome, payload))
        self._guard()
        if fault is None:
            return "NONE"
        return fault.fault_state

    def record_seed(self, claim: str, *, answer_key: str | None = None) -> SeedRecord:
        """TREE-01. Record an idea without requiring a finished answer key."""
        text = _claim(claim)
        if answer_key is not None and not isinstance(answer_key, str):
            raise TypeError("answer_key must be a string or None")
        record = SeedRecord(
            claim=text,
            answer_key=answer_key,
            assumptions=(),
            proposed_status="STOP",
            stop_reason="open question; the seed is recorded and is not a verified conclusion",
            testable=False,
        )
        self._remember_seed(record, "seed")
        return record

    def record_testable_claim(self, claim: str, assumptions: Sequence[str]) -> SeedRecord:
        """TREE-02. A testable claim carries its assumptions on the record."""
        text = _claim(claim)
        cleaned = tuple(_string_items(assumptions, "assumptions"))
        if not cleaned:
            record = SeedRecord(
                claim=text,
                answer_key=None,
                assumptions=(),
                proposed_status="STOP",
                stop_reason="assumptions are not stated",
                testable=False,
            )
        else:
            record = SeedRecord(
                claim=text,
                answer_key=None,
                assumptions=cleaned,
                proposed_status="HYP",
                stop_reason=None,
                testable=True,
            )
        self._remember_seed(record, "testable_claim")
        return record

    def countercheck(self, claim: str, counterexample: str | None) -> dict[str, Any]:
        """TREE-03. Name a supplied counterexample. Do not invent one."""
        text = _claim(claim)
        if counterexample is None or not str(counterexample).strip():
            found = None
            identified = False
        else:
            if not isinstance(counterexample, str):
                raise TypeError("counterexample must be a string or None")
            found = counterexample.strip()
            identified = True
        result = {
            "claim": text,
            "identified": identified,
            "counterexample": found,
            "workflow_moment": "Trapp",
            "record_status_assigned": None,
            "canonical_write": False,
        }
        self._history.append({"event": "countercheck", **result})
        self._guard()
        return result

    def state_control_paths(
        self,
        forward: str,
        backward: str,
        shared_dependencies: Sequence[str] | None,
    ) -> dict[str, Any]:
        """TREE-04. Dependencies between the two paths are either stated or STOP."""
        if not isinstance(forward, str) or not forward.strip():
            raise ValueError("forward path is empty")
        if not isinstance(backward, str) or not backward.strip():
            raise ValueError("backward path is empty")
        if shared_dependencies is None:
            result: dict[str, Any] = {
                "proposed_status": "STOP",
                "stop_reason": "dependencies between control paths are not stated",
                "forward": forward.strip(),
                "backward": backward.strip(),
                "shared_dependencies": None,
                "paths_are_independent": None,
                "physical_equivalence": False,
                "record_status_assigned": None,
            }
        else:
            deps = _string_items(shared_dependencies, "shared_dependencies")
            result = {
                "proposed_status": "DER",
                "stop_reason": None,
                "forward": forward.strip(),
                "backward": backward.strip(),
                "shared_dependencies": deps,
                "paths_are_independent": len(deps) == 0,
                "physical_equivalence": False,
                "record_status_assigned": None,
            }
        self._history.append({"event": "control_paths", **result})
        self._guard()
        return result

    def open_question(self, question_id: str, missing: str) -> dict[str, Any]:
        """TREE-05. Insufficient evidence stays open and names the missing piece."""
        if not isinstance(question_id, str) or not question_id.strip():
            raise ValueError("question_id is empty")
        if not isinstance(missing, str) or not missing.strip():
            raise ValueError("missing piece must be named")
        reason = missing.strip()
        self._open[question_id] = reason
        event = {
            "event": "open",
            "question_id": question_id,
            "proposed_status": "STOP",
            "stop_reason": reason,
            "record_status_assigned": None,
            "canonical_write": False,
        }
        self._history.append(event)
        self._guard()
        return dict(event)

    def open_questions(self) -> dict[str, str]:
        self._guard()
        return dict(self._open)

    def resume_question(self, question_id: str, evidence: str) -> dict[str, Any]:
        """TREE-07. New evidence resumes an open question. Empty evidence does not."""
        if question_id not in self._open:
            raise KeyError(question_id)
        if not isinstance(evidence, str) or not evidence.strip():
            event = {
                "event": "resume_refused",
                "question_id": question_id,
                "resumed": False,
                "proposed_status": "STOP",
                "stop_reason": self._open[question_id],
                "record_status_assigned": None,
            }
            self._history.append(event)
            self._guard()
            return dict(event)
        previous = self._open.pop(question_id)
        event = {
            "event": "resume",
            "question_id": question_id,
            "resumed": True,
            "previous_stop_reason": previous,
            "evidence": evidence.strip(),
            "proposed_status": "HYP",
            "record_status_assigned": None,
            "canonical_write": False,
            "claims_experimental_verification": False,
        }
        self._history.append(event)
        self._guard()
        return dict(event)

    def propose_status(self, status: str, *, reason: str) -> dict[str, Any]:
        """TREE-09. A model may propose a public status. EST is refused."""
        if status == "EST":
            raise ValueError("PatchLedger does not assign EST")
        if status not in PROPOSABLE_STATUSES:
            raise ValueError(f"not a proposable record status: {status}")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("a proposal needs a reason")
        proposal = {
            "event": "proposal",
            "proposed_status": status,
            "reason": reason.strip(),
            "record_status_assigned": None,
            "canonical_write": False,
            "verification_type": "software_test",
            "claims_experimental_verification": False,
        }
        self._history.append(proposal)
        self._guard()
        return dict(proposal)

    def refuse_canonical_write(self, path: str) -> None:
        """TREE-09. No call path writes canonical data/."""
        if not isinstance(path, str) or not path.strip():
            raise ValueError("path is empty")
        raise PermissionError("PatchLedger does not write canonical data/")

    def drop_independent(self, record_id: str) -> None:
        """TREE-06. A local fault cannot clear an independent record."""
        raise PermissionError(
            f"independent record {record_id!r} is not cleared by a local fault"
        )

    def clear_history(self) -> None:
        """TREE-08. History stays when a repair cycle stops."""
        raise PermissionError("PatchLedger history is append-only")

    def retire_local(self, record_id: str) -> None:
        """Retire one local construction. Independent records are refused."""
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError("record_id is empty")
        if record_id in self._independent:
            raise PermissionError(
                f"independent record {record_id!r} is not cleared by a local fault"
            )
        self._retired_local.add(record_id)
        self._history.append({"event": "retire_local", "record_id": record_id})
        self._guard()

    def record_attempt(
        self,
        test_id: str,
        expected_outcome: str,
        payload: str | bytes,
        *,
        change_ref: str,
        observed: str,
        registered_failures: Sequence[str] = (),
        inconclusive: bool = False,
        note: str | None = None,
    ) -> PatchDecision:
        """Count a documented failed patch, or close this identity only.

        A rerun without a new change_ref does not count. INCONCLUSIVE does
        not increment or reset the counter. Closure requires the expected
        outcome and an empty registered-failure list. The third counted
        failure is STOP_REBUILD and keeps history and independent records.
        """
        key = fault_identity(test_id, expected_outcome, payload)
        if not isinstance(observed, str):
            raise TypeError("observed must be a string")
        if not isinstance(change_ref, str):
            raise TypeError("change_ref must be a string")
        regressions = tuple(_string_items(registered_failures, "registered_failures"))
        fault = self._faults.setdefault(key, _Fault())

        if inconclusive:
            self._history.append(
                {
                    "event": "inconclusive",
                    "fault_key": key,
                    "change_ref": change_ref,
                    "counted": False,
                    "note": note,
                }
            )
            return self._decision(
                call_outcome="INCONCLUSIVE",
                fault_state=fault.fault_state,
                key=key,
                failed_attempts=fault.failed_attempts,
                counted=False,
                reason="tool abort before a verdict; the counter is unchanged",
            )

        if fault.fault_state == "STOP_REBUILD":
            return self._decision(
                call_outcome="STOP_REBUILD",
                fault_state="STOP_REBUILD",
                key=key,
                failed_attempts=fault.failed_attempts,
                counted=False,
                reason="STOP_REBUILD stands. No fourth failure reason was added.",
            )

        if fault.fault_state == "CLOSED":
            return self._decision(
                call_outcome="CLOSED",
                fault_state="CLOSED",
                key=key,
                failed_attempts=fault.failed_attempts,
                counted=False,
                reason="this fault identity is already closed",
            )

        ref = change_ref.strip()
        if not ref or ref in fault.counted_changes:
            self._history.append(
                {
                    "event": "not_counted",
                    "fault_key": key,
                    "change_ref": ref,
                    "counted": False,
                    "note": note,
                    "reason": "rerun without a new change",
                }
            )
            return self._decision(
                call_outcome="NOT_COUNTED",
                fault_state=fault.fault_state,
                key=key,
                failed_attempts=fault.failed_attempts,
                counted=False,
                reason="rerun without a new change does not count",
            )

        met = observed == expected_outcome
        if met and not regressions:
            fault.counted_changes.add(ref)
            fault.fault_state = "CLOSED"
            self._history.append(
                {
                    "event": "closed",
                    "fault_key": key,
                    "change_ref": ref,
                    "counted": False,
                    "note": note,
                    "record_status_assigned": None,
                    "promoted_to_est": False,
                    "canonical_write": False,
                }
            )
            return self._decision(
                call_outcome="CLOSED",
                fault_state="CLOSED",
                key=key,
                failed_attempts=fault.failed_attempts,
                counted=False,
                reason="expected outcome met and no registered regression failed",
            )

        fault.failed_attempts += 1
        fault.counted_changes.add(ref)
        if regressions and met:
            detail = (
                "registered regression failed: "
                + ", ".join(regressions)
                + ". Closure is not given."
            )
        elif regressions:
            detail = (
                "expected outcome was not met and registered regression failed: "
                + ", ".join(regressions)
                + "."
            )
        else:
            detail = "expected outcome was not met."

        if fault.failed_attempts >= MAX_DOCUMENTED_FAILURES:
            reason = (
                "STOP_REBUILD after three documented patch failures. "
                "Independent records retained. History retained. "
                "This is a workflow decision, not a record status. "
                + detail
            )
            fault.fault_state = "STOP_REBUILD"
            fault.failure_reasons.append(reason)
            self._history.append(
                {
                    "event": "stop_rebuild",
                    "fault_key": key,
                    "change_ref": ref,
                    "counted": True,
                    "failed_attempts": fault.failed_attempts,
                    "reason": reason,
                    "note": note,
                }
            )
            return self._decision(
                call_outcome="STOP_REBUILD",
                fault_state="STOP_REBUILD",
                key=key,
                failed_attempts=fault.failed_attempts,
                counted=True,
                reason=reason,
            )

        if fault.failed_attempts == 2:
            reason = (
                "REVISE: second documented failure. "
                "Review the dependencies of this fault before another patch. "
                + detail
            )
        else:
            reason = "REVISE: documented patch failed. " + detail
        fault.fault_state = "REVISE"
        fault.failure_reasons.append(reason)
        self._history.append(
            {
                "event": "revise",
                "fault_key": key,
                "change_ref": ref,
                "counted": True,
                "failed_attempts": fault.failed_attempts,
                "reason": reason,
                "note": note,
            }
        )
        return self._decision(
            call_outcome="REVISE",
            fault_state="REVISE",
            key=key,
            failed_attempts=fault.failed_attempts,
            counted=True,
            reason=reason,
        )

    def _remember_seed(self, record: SeedRecord, event: str) -> None:
        if record.proposed_status == "EST" or record.verified:
            raise RuntimeError("a seed must not be stored as EST or verified")
        self._seeds.append(record)
        self._history.append(
            {
                "event": event,
                "claim": record.claim,
                "proposed_status": record.proposed_status,
                "stop_reason": record.stop_reason,
                "testable": record.testable,
                "verified": False,
                "answer_key": record.answer_key,
            }
        )
        self._guard()

    def _decision(
        self,
        *,
        call_outcome: str,
        fault_state: str,
        key: str,
        failed_attempts: int,
        counted: bool,
        reason: str,
    ) -> PatchDecision:
        if call_outcome not in WORKFLOW_DECISIONS or fault_state not in WORKFLOW_DECISIONS:
            raise RuntimeError("unknown workflow decision")
        self._guard()
        return PatchDecision(
            call_outcome=call_outcome,
            fault_state=fault_state,
            fault_key=key,
            failed_attempts=failed_attempts,
            counted=counted,
            reason=reason,
        )

    def _guard(self) -> None:
        if self._independent != self._baseline:
            raise RuntimeError("PatchLedger changed an independent record")


def explain_cycle(root: Path) -> dict[str, Any]:
    """TREE-10. Read the published cycle and fail if a required piece is missing."""
    readme = _read_repo_text(root, "README.md")
    swedish = _read_repo_text(root, "README.sv.md")
    page = _read_repo_text(root, "docs/UPI_TREE_LIFECYCLE.md")
    svg = _read_repo_text(root, "docs/ui/upi-cycle-around-v.svg")
    tree_svg = _read_repo_text(root, "docs/ui/upi-tree-lifecycle.svg")
    figure = root / "assets" / "upi-tree-lifecycle.png"
    if not figure.is_file() or figure.stat().st_size == 0:
        raise FileNotFoundError("assets/upi-tree-lifecycle.png")
    if _STALE_SUITE_CLAIM in page:
        raise ValueError("lifecycle page still says the tree criteria have not been run")
    required = (
        "Seed → Mirror → Bearing V → New growth",
        _CYCLE_LINE,
        "The mirror is the passage from testing to a bearing relation.",
        "STOP_REBUILD** is a repair decision, not a scientific record status.",
        "Tripp, Trapp, and Trull are the three moments of the mirror.",
        _SUITE_SENTENCE,
        "verification_type` `software_test`",
        "claims_experimental_verification` is false",
        "upi.patch_ledger.PatchLedger",
        "This page does not assign `EST` and it does not write canonical `data/`.",
    )
    missing = [item for item in required if item not in page]
    if missing:
        raise ValueError("lifecycle page is missing: " + " | ".join(missing))
    for criterion in (
        "TREE-01",
        "TREE-02",
        "TREE-03",
        "TREE-04",
        "TREE-05",
        "TREE-06",
        "TREE-07",
        "TREE-08",
        "TREE-09",
        "TREE-10",
    ):
        if criterion not in page:
            raise ValueError(f"lifecycle page is missing {criterion}")
    if "docs/UPI_TREE_LIFECYCLE.md" not in readme or "docs/STATUS_MODEL.md" not in readme:
        raise ValueError("README.md does not link the tree and the status model")
    if "docs/UPI_TREE_LIFECYCLE.md" not in swedish or "docs/STATUS_MODEL.md" not in swedish:
        raise ValueError("README.sv.md does not link the tree and the status model")
    if "The mirror sits between testing and the bearing structure." not in readme:
        raise ValueError("README.md does not place the mirror")
    if _CYCLE_LINE not in readme:
        raise ValueError("README.md does not state the six-step cycle")
    swedish_cycle = (
        "**Fråga → Information → Prövning → Hållbar struktur → "
        "Återkoppling → Nästa fråga**"
    )
    if swedish_cycle not in swedish:
        raise ValueError("README.sv.md does not state the six-step cycle")
    if "currentColor" in tree_svg or 'fill="#f7f6f2"' not in tree_svg:
        raise ValueError("teaching tree labels are not on an explicit light background")
    positions = {
        label: _label_y(svg, label)
        for label in (
            "Question",
            "Information",
            "Testing",
            "Mirror",
            "Bearing structure",
            "Feedback",
            "Next question",
        )
    }
    if not (positions["Testing"] < positions["Mirror"] < positions["Bearing structure"]):
        raise ValueError("the mirror is not between testing and the bearing structure")
    return {
        "principle": "Seed → Mirror → Bearing V → New growth",
        "steps": [
            "Question",
            "Information",
            "Testing",
            "Bearing structure",
            "Feedback",
            "Next question",
        ],
        "mirror_between": ["Testing", "Bearing structure"],
        "center": "V: preserve and test",
        "verification_type": "software_test",
        "claims_experimental_verification": False,
        "sources": [
            "README.md",
            "README.sv.md",
            "docs/UPI_TREE_LIFECYCLE.md",
            "assets/upi-tree-lifecycle.png",
            "docs/ui/upi-cycle-around-v.svg",
        ],
    }


def _claim(claim: str) -> str:
    if not isinstance(claim, str) or not claim.strip():
        raise ValueError("claim is empty")
    return claim.strip()


def _string_items(items: Sequence[str], name: str) -> list[str]:
    if isinstance(items, str):
        raise TypeError(f"{name} must be a sequence of strings, not one string")
    cleaned = []
    for item in items:
        if not isinstance(item, str):
            raise TypeError(f"{name} must contain strings")
        if item.strip():
            cleaned.append(item.strip())
    return cleaned


def _read_repo_text(root: Path, relative: str) -> str:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(relative)
    return path.read_text(encoding="utf-8")


def _label_y(svg: str, label: str) -> int:
    match = re.search(rf'<text[^>]*\sy="(\d+)"[^>]*>{re.escape(label)}</text>', svg)
    if match is None:
        raise ValueError(f"cycle figure is missing {label}")
    return int(match.group(1))
