"""Test whether two names share a relation, and keep verified support.

A passing result has ``verification_type = software_test``. It does not assign
``EST``, does not write canonical ``data/``, and does not establish physical
equivalence or experimental verification.

The expected set is built only from the previous expected set and the disjoint
change sets. The registered set is compared afterwards.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from .dimensions import equation_dimensions_match

VERIFICATION_TYPE = "software_test"
MAX_PATCH_ATTEMPTS = 3
_STATUSES = frozenset({"DER", "HYP", "STOP", "ERR", "SYM"})


class Likeness(str, Enum):
    """Outcome of a name-and-structure comparison."""

    SAME_STRUCTURE = "same_structure"
    NAME_DIMENSION_CONFLICT = "name_dimension_conflict"
    ANALOGY = "analogy"
    INCOMPLETE = "incomplete"


class StepDecision(str, Enum):
    """Review decision for one ledger step or patch attempt."""

    ACCEPT = "ACCEPT"
    REVISE = "REVISE"
    STOP = "STOP"


def _clean(value: str) -> str:
    return "".join(value.split())


def _has_text(items: tuple[str, ...]) -> bool:
    return bool(items) and all(item.strip() for item in items)


@dataclass(frozen=True)
class RelationSpec:
    """One declared relation. The name is not evidence that the expression holds."""

    name: str
    expression: str
    units: tuple[tuple[str, str], ...]
    output_unit: str
    symmetries: frozenset[str]
    provenance: tuple[str, ...]

    def unit_map(self) -> dict[str, str]:
        return dict(self.units)


@dataclass(frozen=True)
class LikenessVerdict:
    """Software comparison of two declared relations."""

    likeness: Likeness
    status: str
    verification_type: str
    claims_experimental_verification: bool
    physical_equivalence: bool
    stop_reason: str
    confusion_guard: str
    assumptions: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.status not in _STATUSES:
            raise ValueError("relation comparison cannot assign EST")
        if self.verification_type != VERIFICATION_TYPE:
            raise ValueError("relation comparison is a software test")
        if self.claims_experimental_verification or self.physical_equivalence:
            raise ValueError("relation comparison cannot claim physical proof")


def compare_relations(
    left: RelationSpec,
    right: RelationSpec,
    *,
    claim_physical_equivalence: bool = False,
) -> LikenessVerdict:
    """Compare declared structure. Equal names are not equal relations."""
    guard = (
        "A matching expression is a software comparison of declared structure. "
        "It is not physical equivalence and it is not experimental verification."
    )
    assumptions = (
        "Whitespace is ignored.",
        "Expressions are not rewritten algebraically.",
        "Equal dimensions alone do not establish the same relation.",
    )
    if claim_physical_equivalence:
        return LikenessVerdict(
            Likeness.INCOMPLETE,
            "STOP",
            VERIFICATION_TYPE,
            False,
            False,
            "A software comparison cannot establish physical equivalence.",
            guard,
            assumptions,
        )
    if not _has_text(left.provenance) or not _has_text(right.provenance):
        return LikenessVerdict(
            Likeness.INCOMPLETE,
            "STOP",
            VERIFICATION_TYPE,
            False,
            False,
            "Both relations need non-empty provenance before likeness can be tested.",
            guard,
            assumptions,
        )
    left_ok = equation_dimensions_match(left.expression, left.unit_map(), left.output_unit)
    right_ok = equation_dimensions_match(right.expression, right.unit_map(), right.output_unit)
    if not left_ok or not right_ok:
        return LikenessVerdict(
            Likeness.INCOMPLETE,
            "STOP",
            VERIFICATION_TYPE,
            False,
            False,
            "A declared expression does not match its declared output unit.",
            guard,
            assumptions,
        )
    same_name = left.name.casefold() == right.name.casefold()
    same_expression = _clean(left.expression) == _clean(right.expression)
    same_output = left.output_unit == right.output_unit
    same_symmetry = left.symmetries == right.symmetries
    same_structure = same_expression and same_output and same_symmetry
    if same_name and not same_structure:
        return LikenessVerdict(
            Likeness.NAME_DIMENSION_CONFLICT,
            "ERR",
            VERIFICATION_TYPE,
            False,
            False,
            "",
            "The same name with different dimensions or expressions is not one relation.",
            assumptions,
        )
    if same_structure:
        return LikenessVerdict(
            Likeness.SAME_STRUCTURE,
            "DER",
            VERIFICATION_TYPE,
            False,
            False,
            "",
            guard,
            assumptions,
        )
    if same_expression:
        return LikenessVerdict(
            Likeness.INCOMPLETE,
            "STOP",
            VERIFICATION_TYPE,
            False,
            False,
            "The expressions match, but the declared symmetries or output units do not.",
            guard,
            assumptions,
        )
    return LikenessVerdict(
        Likeness.ANALOGY,
        "SYM",
        VERIFICATION_TYPE,
        False,
        False,
        "",
        "Different expressions remain an analogy until an explicit identity is derived.",
        assumptions,
    )


@dataclass(frozen=True)
class SupportPath:
    """One support path for a statement."""

    path_id: str
    valid: bool
    provenance: tuple[str, ...]


@dataclass(frozen=True)
class StatementEvidence:
    """Evidence used to decide whether a statement belongs in the expected set."""

    statement_id: str
    paths: tuple[SupportPath, ...]
    provenance: tuple[str, ...]
    direct_contradiction: bool = False


def statement_holds(evidence: StatementEvidence) -> bool:
    """Return whether the statement still has one valid, sourced support path."""
    if evidence.direct_contradiction or not _has_text(evidence.provenance):
        return False
    return any(path.valid and _has_text(path.provenance) for path in evidence.paths)


def expected_verified(
    previous: frozenset[str],
    invalidated: frozenset[str],
    restored: frozenset[str],
    new: frozenset[str],
) -> frozenset[str]:
    """Return ``(E_(k-1) \\ D_k) ∪ A_k ∪ N_k``.

    This function does not read the registered set. ``D``, ``A`` and ``N`` must
    be pairwise disjoint. ``D`` removes only current members. ``A`` and ``N`` add
    only statements that are currently absent.
    """
    overlap = (invalidated & restored) | (invalidated & new) | (restored & new)
    if overlap:
        raise ValueError(f"D, A and N must be pairwise disjoint: {sorted(overlap)}")
    if not invalidated <= previous:
        raise ValueError("D can only name statements in the previous expected set")
    added = restored | new
    if added & previous:
        raise ValueError("A and N can only name statements outside the previous expected set")
    return (previous - invalidated) | restored | new


@dataclass(frozen=True)
class HistoryEvent:
    """Append-only record. Earlier provenance stays in the tuple."""

    kind: str
    statement_ids: tuple[str, ...]
    provenance: tuple[tuple[str, tuple[str, ...]], ...]
    reason: str
    branch: str = ""


@dataclass(frozen=True)
class InvariantReport:
    """Comparison of an independently built expected set with the registered set."""

    decision: StepDecision
    invariant_holds: bool
    expected: frozenset[str]
    evidenced: frozenset[str]
    registered: frozenset[str]
    false_removed: frozenset[str]
    false_kept: frozenset[str]
    reasons: tuple[str, ...]
    verification_type: str = VERIFICATION_TYPE
    claims_experimental_verification: bool = False
    assigns_est: bool = False

    def __post_init__(self) -> None:
        if self.assigns_est or self.claims_experimental_verification:
            raise ValueError("invariant report cannot assign EST or experimental proof")
        if self.verification_type != VERIFICATION_TYPE:
            raise ValueError("invariant report is a software test")


def _provenance_snapshot(
    evidence: Mapping[str, StatementEvidence],
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    return tuple(
        sorted((statement_id, evidence[statement_id].provenance) for statement_id in evidence)
    )


def _report(
    decision: StepDecision,
    *,
    invariant_holds: bool,
    expected: frozenset[str],
    evidenced: frozenset[str],
    registered: frozenset[str],
    reasons: tuple[str, ...] = (),
) -> InvariantReport:
    return InvariantReport(
        decision,
        invariant_holds,
        expected,
        evidenced,
        registered,
        expected - registered,
        registered - expected,
        reasons,
    )


class RelationLedger:
    """Verified-set ledger. Failed steps do not replace the bearing set."""

    def __init__(
        self,
        evidence: Mapping[str, StatementEvidence],
        verified: frozenset[str],
    ) -> None:
        verified_set = frozenset(verified)
        evidence_map = dict(evidence)
        missing = verified_set - evidence_map.keys()
        if missing:
            raise ValueError(f"verified statements need evidence: {sorted(missing)}")
        unsupported = sorted(
            statement_id
            for statement_id in verified_set
            if not statement_holds(evidence_map[statement_id])
        )
        if unsupported:
            raise ValueError(f"initial verified statements must hold: {unsupported}")
        self._evidence = evidence_map
        self._expected = verified_set
        self._registered = verified_set
        self._bearing = verified_set
        self._history: list[HistoryEvent] = [
            HistoryEvent(
                "bearing",
                tuple(sorted(verified_set)),
                _provenance_snapshot(evidence_map),
                "Initial verified bearing set.",
            )
        ]
        self._failures: dict[str, list[str]] = {}

    @property
    def verified(self) -> frozenset[str]:
        return self._registered

    @property
    def bearing(self) -> frozenset[str]:
        return self._bearing

    @property
    def history(self) -> tuple[HistoryEvent, ...]:
        return tuple(self._history)

    @property
    def evidence(self) -> Mapping[str, StatementEvidence]:
        return dict(self._evidence)

    def failure_reasons(self, branch: str) -> tuple[str, ...]:
        return tuple(self._failures.get(branch, ()))

    def step(
        self,
        *,
        invalidated: frozenset[str],
        restored: frozenset[str],
        new: frozenset[str],
        registered: frozenset[str],
        evidence_updates: Mapping[str, StatementEvidence] | None = None,
    ) -> InvariantReport:
        """Apply one change only when expected, evidenced and registered sets agree."""
        proposed = dict(self._evidence)
        if evidence_updates:
            proposed.update(evidence_updates)
        reasons: list[str] = []
        try:
            algebraic = expected_verified(self._expected, invalidated, restored, new)
        except ValueError as exc:
            reasons.append(str(exc))
            algebraic = self._expected
        previously_invalidated = {
            statement_id
            for event in self._history
            if event.kind == "invalidated"
            for statement_id in event.statement_ids
        }
        if not restored <= previously_invalidated:
            reasons.append("A can only restore a statement that was invalidated earlier")
        if new & previously_invalidated:
            reasons.append("A previously invalidated statement returns through A, not N")
        for statement_id in sorted(invalidated):
            current = proposed.get(statement_id)
            if current is None or statement_holds(current):
                reasons.append(
                    f"{statement_id} still has a valid support path or lacks an evidence record"
                )
        for statement_id in sorted(restored | new):
            current = proposed.get(statement_id)
            if current is None or not statement_holds(current):
                reasons.append(f"{statement_id} needs documented evidence and a valid support path")
        evidenced = frozenset(
            statement_id
            for statement_id in algebraic
            if statement_id in proposed and statement_holds(proposed[statement_id])
        )
        if evidenced != algebraic:
            reasons.append("expected membership and evidence closure differ")
        registered_set = frozenset(registered)
        invariant_holds = not reasons and algebraic == evidenced == registered_set
        if not invariant_holds:
            report = _report(
                StepDecision.REVISE,
                invariant_holds=False,
                expected=(
                    algebraic
                    if not any(reason.startswith("D, A and N") for reason in reasons)
                    else self._expected
                ),
                evidenced=evidenced,
                registered=registered_set,
                reasons=tuple(reasons),
            )
            self._history.append(
                HistoryEvent(
                    "rejected",
                    tuple(sorted(invalidated | restored | new)),
                    _provenance_snapshot(self._evidence),
                    "; ".join(reasons) or "registered set differs from the expected set",
                )
            )
            return report
        kind = "accepted"
        if invalidated and not restored and not new:
            kind = "invalidated"
        elif restored and not new:
            kind = "restored"
        elif new:
            kind = "verified"
        self._evidence = proposed
        self._expected = algebraic
        self._registered = algebraic
        self._bearing = algebraic
        self._history.append(
            HistoryEvent(
                kind,
                tuple(sorted(invalidated | restored | new)),
                _provenance_snapshot(proposed),
                "Verified set updated from evidence and dependencies.",
            )
        )
        return _report(
            StepDecision.ACCEPT,
            invariant_holds=True,
            expected=algebraic,
            evidenced=evidenced,
            registered=registered_set,
        )

    def record_failed_patch(self, branch: str, reason: str) -> InvariantReport:
        """Count a failed attempt. The third failure stops that branch."""
        if not branch.strip() or not reason.strip():
            raise ValueError("branch and reason must be non-empty")
        reasons = self._failures.setdefault(branch, [])
        if len(reasons) >= MAX_PATCH_ATTEMPTS:
            return self._stop(branch)
        reasons.append(reason.strip())
        self._history.append(
            HistoryEvent(
                "patch_failure",
                tuple(sorted(self._bearing)),
                _provenance_snapshot(self._evidence),
                reason.strip(),
                branch,
            )
        )
        if len(reasons) < MAX_PATCH_ATTEMPTS:
            return _report(
                StepDecision.REVISE,
                invariant_holds=self._expected == self._registered == self._bearing,
                expected=self._expected,
                evidenced=self._expected,
                registered=self._registered,
                reasons=tuple(reasons),
            )
        return self._stop(branch)

    def attempt(
        self,
        branch: str,
        *,
        invalidated: frozenset[str],
        restored: frozenset[str],
        new: frozenset[str],
        registered: frozenset[str],
        evidence_updates: Mapping[str, StatementEvidence] | None = None,
    ) -> InvariantReport:
        """Try one patch. Three failures on the same branch stop and keep the bearing set."""
        if self.failure_reasons(branch) and len(self.failure_reasons(branch)) >= MAX_PATCH_ATTEMPTS:
            return self._stop(branch)
        report = self.step(
            invalidated=invalidated,
            restored=restored,
            new=new,
            registered=registered,
            evidence_updates=evidence_updates,
        )
        if report.decision == StepDecision.ACCEPT:
            self._failures[branch] = []
            return report
        reason = "; ".join(report.reasons) or "patch did not satisfy the invariant"
        return self.record_failed_patch(branch, reason)

    def _stop(self, branch: str) -> InvariantReport:
        self._expected = self._bearing
        self._registered = self._bearing
        logged = tuple(self._failures.get(branch, ()))
        self._history.append(
            HistoryEvent(
                "stop_rebuild",
                tuple(sorted(self._bearing)),
                _provenance_snapshot(self._evidence),
                "STOP after three failed patch attempts. Bearing set retained.",
                branch,
            )
        )
        return _report(
            StepDecision.STOP,
            invariant_holds=True,
            expected=self._bearing,
            evidenced=self._bearing,
            registered=self._bearing,
            reasons=logged,
        )
