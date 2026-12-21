import hashlib

from upi.provenance_chain import (
    CHAIN_ID,
    FUNCTION_TEXT,
    SIGNATURE,
    ChainTicket,
    EquationAttempt,
    ParkedPayload,
    evaluate_chain_equation,
    open_chain,
    start_solution_session,
)
from upi.teax_session import TEAX_SESSION_SECONDS, CoreId, SessionGuard


def test_chain_id_is_the_whole_block():
    assert CHAIN_ID == hashlib.sha256(SIGNATURE.encode()).hexdigest()
    assert SIGNATURE == "[T€@X™][+VLFBERH+TW>™][AΩTW]"
    assert len(CHAIN_ID) == 64


def test_whole_block_opens_and_explains_itself():
    first = open_chain(f"Signatur: {SIGNATURE}")
    second = open_chain(f"{SIGNATURE} 🔄")
    assert isinstance(first, ChainTicket)
    assert isinstance(second, ChainTicket)
    assert first.chain_id == second.chain_id == CHAIN_ID
    assert first.phi_prov == 1
    assert first.as_dict()["function"] == FUNCTION_TEXT
    assert first.as_dict()["signature"] == SIGNATURE
    assert "var för sig" in str(first.as_dict()["function"])
    assert first.as_dict()["assigns_est"] is False
    assert first.as_dict()["verification_type"] == "software_test"


def test_one_tag_does_not_open():
    for part in ("[T€@X™]", "[+VLFBERH+TW>™]", "[AΩTW]"):
        parked = open_chain(part, "behålls")
        assert isinstance(parked, ParkedPayload)
        assert parked.reason == "not_whole"
        assert parked.missing == (SIGNATURE,)
        assert parked.text == "behålls"
        assert parked.phi_prov == 0


def test_split_tags_do_not_open():
    split = "[T€@X™] [+VLFBERH+TW>™] [AΩTW]"
    parked = open_chain(split)
    assert isinstance(parked, ParkedPayload)
    assert parked.reason == "not_whole"
    assert parked.text == split

    apart = "T€@X™ sedan +VLFBERH+TW>™ sedan AΩTW"
    parked_apart = open_chain(apart)
    assert isinstance(parked_apart, ParkedPayload)
    assert parked_apart.reason == "not_whole"


def test_two_tags_and_wrong_order_stay_closed():
    pair = open_chain("[T€@X™][+VLFBERH+TW>™]", "ekvationen")
    assert isinstance(pair, ParkedPayload)
    assert pair.reason == "not_whole"
    assert pair.text == "ekvationen"
    wrong = open_chain("[AΩTW][+VLFBERH+TW>™][T€@X™]")
    assert isinstance(wrong, ParkedPayload)
    assert wrong.reason == "not_whole"
    assert wrong.text == "[AΩTW][+VLFBERH+TW>™][T€@X™]"


def test_suffix_is_not_the_block():
    parked = open_chain("[T€@X™][+VLFBERH+TW>™][AΩTWX]")
    assert isinstance(parked, ParkedPayload)
    assert parked.reason == "not_whole"
    assert parked.missing == (SIGNATURE,)


def test_empty_signature_parks_payload():
    parked = open_chain("   ", "kvar")
    assert isinstance(parked, ParkedPayload)
    assert parked.reason == "not_whole"
    assert parked.text == "kvar"
    assert "hela blocket" in str(parked.as_dict()["function"])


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


def test_equation_runs_only_with_the_whole_block():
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
    assert opened.as_dict()["function"] == FUNCTION_TEXT

    closed = evaluate_chain_equation("[AΩTW]", "m = h*f/c**2", {"f": "Hz"}, "kg")
    assert closed.opened is False
    assert closed.dimensions_ok is None
    assert closed.parked_text == "m = h*f/c**2"
    assert closed.stop_reason == "not_whole"
    assert closed.as_dict()["signature"] == SIGNATURE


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
