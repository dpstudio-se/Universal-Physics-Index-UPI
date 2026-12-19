"""Software tests for relation likeness and the verified-set invariant.

verification_type: software_test. These tests do not establish physical
equivalence or experimental verification.
"""

import pytest

from upi.relation_preservation import (
    VERIFICATION_TYPE,
    HistoryEvent,
    Likeness,
    LikenessVerdict,
    RelationLedger,
    RelationSpec,
    StatementEvidence,
    StepDecision,
    SupportPath,
    compare_relations,
    expected_verified,
    statement_holds,
)

MASS = "h*f/c**2"
MASS_UNITS = (("f", "Hz"),)


def relation(name: str, expression: str, output_unit: str) -> RelationSpec:
    return RelationSpec(
        name,
        expression,
        MASS_UNITS,
        output_unit,
        frozenset({"multiplicative"}),
        ("declared-structure",),
    )


def evidence(
    statement_id: str,
    *paths: tuple[str, bool],
    provenance: tuple[str, ...] = ("source",),
    contradiction: bool = False,
) -> StatementEvidence:
    return StatementEvidence(
        statement_id,
        tuple(SupportPath(path_id, valid, (f"{path_id}-source",)) for path_id, valid in paths),
        provenance,
        contradiction,
    )


def ledger_of(*statements: StatementEvidence) -> RelationLedger:
    return RelationLedger(
        {statement.statement_id: statement for statement in statements},
        frozenset(statement.statement_id for statement in statements),
    )


def test_same_structure_with_different_names_is_not_physical_proof() -> None:
    verdict = compare_relations(
        relation("frequency_mass_equivalent", "h * f / c ** 2", "kg"),
        relation("inertial_mass_of_hf", MASS, "kg"),
    )
    assert verdict.likeness == Likeness.SAME_STRUCTURE
    assert verdict.status == "DER"
    assert verdict.verification_type == VERIFICATION_TYPE
    assert verdict.claims_experimental_verification is False
    assert verdict.physical_equivalence is False
    assert verdict.status != "EST"


def test_same_name_with_different_dimensions_is_not_one_relation() -> None:
    verdict = compare_relations(
        relation("mass", MASS, "kg"),
        relation("mass", "f", "Hz"),
    )
    assert verdict.likeness == Likeness.NAME_DIMENSION_CONFLICT
    assert verdict.status == "ERR"
    assert verdict.physical_equivalence is False


def test_physical_equivalence_claim_stops_even_when_expressions_match() -> None:
    verdict = compare_relations(
        relation("left_name", MASS, "kg"),
        relation("right_name", MASS, "kg"),
        claim_physical_equivalence=True,
    )
    assert verdict.status == "STOP"
    assert "physical equivalence" in verdict.stop_reason
    assert verdict.claims_experimental_verification is False


def test_different_expressions_remain_an_analogy() -> None:
    verdict = compare_relations(
        relation("energy", "h*f", "J"),
        relation("mass", MASS, "kg"),
    )
    assert verdict.likeness == Likeness.ANALOGY
    assert verdict.status == "SYM"


def test_software_verdict_cannot_assign_est() -> None:
    with pytest.raises(ValueError, match="cannot assign EST"):
        LikenessVerdict(
            Likeness.SAME_STRUCTURE,
            "EST",
            VERIFICATION_TYPE,
            False,
            False,
            "",
            "guard",
            (),
        )


def test_multiple_support_paths_survive_one_failed_path() -> None:
    alpha = evidence("alpha", ("path-a", True), ("path-b", True), provenance=("alpha-source",))
    book = ledger_of(alpha)
    weakened = evidence("alpha", ("path-a", False), ("path-b", True), provenance=("alpha-source",))
    refused = book.step(
        invalidated=frozenset({"alpha"}),
        restored=frozenset(),
        new=frozenset(),
        registered=frozenset(),
        evidence_updates={"alpha": weakened},
    )
    assert refused.decision == StepDecision.REVISE
    assert "alpha" in book.verified
    assert statement_holds(weakened)
    kept = book.step(
        invalidated=frozenset(),
        restored=frozenset(),
        new=frozenset(),
        registered=frozenset({"alpha"}),
        evidence_updates={"alpha": weakened},
    )
    assert kept.decision == StepDecision.ACCEPT
    assert book.verified == frozenset({"alpha"})


def test_direct_contradiction_is_still_reviewed() -> None:
    alpha = evidence("alpha", ("path-a", True), provenance=("alpha-source",))
    book = ledger_of(alpha)
    contradicted = evidence(
        "alpha",
        ("path-a", True),
        provenance=("alpha-source",),
        contradiction=True,
    )
    report = book.step(
        invalidated=frozenset({"alpha"}),
        restored=frozenset(),
        new=frozenset(),
        registered=frozenset(),
        evidence_updates={"alpha": contradicted},
    )
    assert report.decision == StepDecision.ACCEPT
    assert book.verified == frozenset()
    assert book.evidence["alpha"].provenance == ("alpha-source",)


def test_local_fault_preserves_an_independent_statement() -> None:
    alpha = evidence("alpha", ("path-a", True), provenance=("source-a",))
    beta = evidence("beta", ("path-b", True), provenance=("source-b",))
    book = ledger_of(alpha, beta)
    failed = evidence("beta", ("path-b", False), provenance=("source-b",))
    report = book.step(
        invalidated=frozenset({"beta"}),
        restored=frozenset(),
        new=frozenset(),
        registered=frozenset({"alpha"}),
        evidence_updates={"beta": failed},
    )
    assert report.decision == StepDecision.ACCEPT
    assert report.invariant_holds is True
    assert book.verified == frozenset({"alpha"})
    assert book.evidence["beta"].provenance == ("source-b",)


def test_new_verification_extends_the_expected_set() -> None:
    alpha = evidence("alpha", ("path-a", True), provenance=("source-a",))
    book = ledger_of(alpha)
    gamma = evidence("gamma", ("path-g", True), provenance=("source-g",))
    previous = book.verified
    pure = expected_verified(previous, frozenset(), frozenset(), frozenset({"gamma"}))
    report = book.step(
        invalidated=frozenset(),
        restored=frozenset(),
        new=frozenset({"gamma"}),
        registered=pure,
        evidence_updates={"gamma": gamma},
    )
    assert report.decision == StepDecision.ACCEPT
    assert report.expected == pure
    assert book.verified == frozenset({"alpha", "gamma"})


def test_restoration_keeps_the_earlier_invalidation() -> None:
    alpha = evidence("alpha", ("path-a", True), provenance=("source-a",))
    book = ledger_of(alpha)
    failed = evidence("alpha", ("path-a", False), provenance=("source-a",))
    removed = book.step(
        invalidated=frozenset({"alpha"}),
        restored=frozenset(),
        new=frozenset(),
        registered=frozenset(),
        evidence_updates={"alpha": failed},
    )
    assert removed.decision == StepDecision.ACCEPT
    repaired = evidence("alpha", ("path-a", True), provenance=("source-a", "repair"))
    restored = book.step(
        invalidated=frozenset(),
        restored=frozenset({"alpha"}),
        new=frozenset(),
        registered=frozenset({"alpha"}),
        evidence_updates={"alpha": repaired},
    )
    assert restored.decision == StepDecision.ACCEPT
    assert book.verified == frozenset({"alpha"})
    kinds = [event.kind for event in book.history]
    assert "invalidated" in kinds
    assert "restored" in kinds
    invalidated = next(event for event in book.history if event.kind == "invalidated")
    assert ("alpha", ("source-a",)) in invalidated.provenance


def test_expected_set_is_compared_with_registered_set_after_it_is_built() -> None:
    alpha = evidence("alpha", ("path-a", True), provenance=("source-a",))
    beta = evidence("beta", ("path-b", True), provenance=("source-b",))
    book = ledger_of(alpha, beta)
    pure = expected_verified(book.verified, frozenset(), frozenset(), frozenset())
    report = book.step(
        invalidated=frozenset(),
        restored=frozenset(),
        new=frozenset(),
        registered=frozenset({"alpha"}),
    )
    assert pure == frozenset({"alpha", "beta"})
    assert report.expected == pure
    assert report.false_removed == frozenset({"beta"})
    assert report.false_kept == frozenset()
    assert report.decision == StepDecision.REVISE
    assert book.verified == pure
    assert book.bearing == pure


def test_three_failed_patches_stop_and_keep_bearing_provenance() -> None:
    alpha = evidence("alpha", ("path-a", True), provenance=("source-a",))
    beta = evidence("beta", ("path-b", True), provenance=("source-b",))
    book = ledger_of(alpha, beta)
    branch = "rename-mass"
    reports = [
        book.attempt(
            branch,
            invalidated=frozenset(),
            restored=frozenset(),
            new=frozenset(),
            registered=frozenset({"alpha"}),
        )
        for _ in range(3)
    ]
    assert [report.decision for report in reports] == [
        StepDecision.REVISE,
        StepDecision.REVISE,
        StepDecision.STOP,
    ]
    assert book.failure_reasons(branch) == reports[2].reasons
    assert len(book.failure_reasons(branch)) == 3
    assert book.verified == frozenset({"alpha", "beta"})
    assert book.bearing == book.verified
    assert "ghost" not in book.verified
    fourth = book.attempt(
        branch,
        invalidated=frozenset(),
        restored=frozenset(),
        new=frozenset({"ghost"}),
        registered=frozenset({"alpha", "ghost"}),
    )
    assert fourth.decision == StepDecision.STOP
    assert book.failure_reasons(branch) == reports[2].reasons
    assert book.verified == frozenset({"alpha", "beta"})
    assert any(event.kind == "stop_rebuild" and event.branch == branch for event in book.history)
    assert all(isinstance(event, HistoryEvent) and event.provenance for event in book.history)


def test_change_sets_must_be_pairwise_disjoint() -> None:
    with pytest.raises(ValueError, match="pairwise disjoint"):
        expected_verified(
            frozenset({"alpha"}),
            frozenset({"alpha"}),
            frozenset({"alpha"}),
            frozenset(),
        )
