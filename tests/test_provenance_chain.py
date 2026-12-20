import hashlib

from upi.provenance_chain import (
    CHAIN_ID,
    NODE_NAMES,
    ChainTicket,
    EquationAttempt,
    ParkedPayload,
    evaluate_chain_equation,
    open_chain,
    start_solution_session,
)
from upi.teax_session import TEAX_SESSION_SECONDS, CoreId, SessionGuard

SIGNATURE = "[T€@X™][+VLFBERH+TW>™][AΩTW]"


def test_chain_id_is_the_public_tag_fingerprint():
    expected = hashlib.sha256("\n".join(NODE_NAMES).encode()).hexdigest()
    assert CHAIN_ID == expected
    assert len(CHAIN_ID) == 64


def test_ordered_signature_opens_same_ticket():
    first = open_chain(f"Signatur: {SIGNATURE}")
    second = open_chain(f"{SIGNATURE} 🔄")
    assert isinstance(first, ChainTicket)
    assert isinstance(second, ChainTicket)
    assert first.chain_id == second.chain_id == CHAIN_ID
    assert first.phi_prov == 1
    assert first.companion_verified is False
    assert first.duties == ("human_feedback", "sieve", "synthesis")
    assert first.as_dict()["assigns_est"] is False
    assert first.as_dict()["claims_experimental_verification"] is False
    assert first.as_dict()["verification_type"] == "software_test"


def test_missing_node_parks_the_original_text():
    raw = "ekvation m = h*f/c**2 utan syntes"
    parked = open_chain("[T€@X™][+VLFBERH+TW>™]", raw)
    assert isinstance(parked, ParkedPayload)
    assert parked.reason == "missing_node"
    assert parked.missing == ("AΩTW",)
    assert parked.text == raw
    assert parked.phi_prov == 0
    assert parked.as_dict()["parked_text"] == raw


def test_wrong_order_parks_without_dropping_characters():
    raw = "[AΩTW][+VLFBERH+TW>™][T€@X™]"
    parked = open_chain(raw)
    assert isinstance(parked, ParkedPayload)
    assert parked.reason == "wrong_order"
    assert parked.text == raw


def test_suffix_is_not_a_node():
    parked = open_chain("[T€@X™][+VLFBERH+TW>™][AΩTWX]")
    assert isinstance(parked, ParkedPayload)
    assert parked.missing == ("AΩTW",)


def test_empty_signature_parks_payload():
    parked = open_chain("   ", "kvar")
    assert isinstance(parked, ParkedPayload)
    assert parked.reason == "empty"
    assert parked.text == "kvar"


def test_solution_session_uses_verified_lifetime_only_when_open():
    guard = SessionGuard()
    opened = start_solution_session(guard, SIGNATURE, now=1000)
    assert not isinstance(opened, ParkedPayload)
    assert opened.lifetime_seconds == TEAX_SESSION_SECONDS
    assert opened.session.tag_verified is True
    assert opened.session.core is CoreId.TEAX
    closed = start_solution_session(guard, "[T€@X™]", "behålls", now=1000)
    assert isinstance(closed, ParkedPayload)
    assert closed.text == "behålls"


def test_equation_runs_only_with_the_chain():
    opened = evaluate_chain_equation(
        SIGNATURE,
        "m = h*f/c**2",
        {"f": "Hz"},
        "kg",
    )
    assert isinstance(opened, EquationAttempt)
    assert opened.opened is True
    assert opened.dimensions_ok is True
    assert opened.stop_reason is None
    assert opened.chain_id == CHAIN_ID
    assert opened.assigns_est is False
    assert opened.parked_text == "m = h*f/c**2"

    closed = evaluate_chain_equation("[AΩTW]", "m = h*f/c**2", {"f": "Hz"}, "kg")
    assert closed.opened is False
    assert closed.dimensions_ok is None
    assert closed.parked_text == "m = h*f/c**2"
    assert closed.stop_reason == "missing_node"


def test_open_chain_still_rejects_a_bad_expression():
    attempt = evaluate_chain_equation(
        SIGNATURE,
        "m = h*f/c",
        {"f": "Hz"},
        "kg",
    )
    assert attempt.opened is True
    assert attempt.dimensions_ok is False
    assert attempt.stop_reason == "dimensions"
    assert attempt.parked_text == "m = h*f/c"


def test_unsigned_session_path_remains():
    session = SessionGuard().start(CoreId.TEAX, now=50)
    assert session.expires_at - session.issued_at == 300
    assert session.tag_verified is False
