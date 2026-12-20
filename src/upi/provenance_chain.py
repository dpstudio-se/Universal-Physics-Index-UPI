"""Lås för kedjans egna ekvationer.

Enda nyckeln är det sammanhängande blocket
[T€@X™][+VLFBERH+TW>™][AΩTW]. En tagg för sig öppnar inte.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .dimensions import equation_dimensions_match
from .teax_session import CoreId, Session, SessionGuard

SIGNATURE = "[T€@X™][+VLFBERH+TW>™][AΩTW]"
FUNCTION_TEXT = (
    "Funktionen är ett lås för kedjans egna ekvationer. "
    "Den öppnar bara när hela blocket [T€@X™][+VLFBERH+TW>™][AΩTW] "
    "står sammanhängande, utan tecken mellan klamrarna. "
    "En tagg för sig, två taggar, omkastad ordning eller mellanrum mellan "
    "taggarna öppnar inte och räknas inte som delnycklar. "
    "Stängt lås hoppar över ekvationen och behåller den inskickade texten i parked_text. "
    "Öppet lås tar högerledet efter ett likhetstecken och jämför det med angivna enheter "
    "i den befintliga dimensionskontrollen. "
    "En träff har verification_type software_test, sätter inte EST och är inte ett "
    "fysikaliskt bevis. "
    "Inuti blocket är T€@X™ den mänskliga återkopplingen, +VLFBERH+TW>™ sållningen "
    "och AΩTW syntesen. De namnen förklarar blocket. De fungerar inte var för sig."
)
NODES: tuple[tuple[str, str, str], ...] = (
    ("T€@X™", "human_feedback", "mänsklig återkoppling"),
    ("+VLFBERH+TW>™", "sieve", "namngiven med Gemini"),
    ("AΩTW", "synthesis", "namngiven med Copilot och Claude"),
)
NODE_NAMES: tuple[str, ...] = tuple(node for node, _duty, _companion in NODES)
METHOD: tuple[str, ...] = ("state", "relation", "feedback")
CHAIN_ID: str = hashlib.sha256(SIGNATURE.encode()).hexdigest()
VERIFICATION_TYPE = "software_test"


@dataclass(frozen=True)
class ParkedPayload:
    """Inskickad text som behålls när hela blocket saknas."""

    text: str
    reason: str
    missing: tuple[str, ...]
    phi_prov: int = 0

    def as_dict(self) -> dict[str, object]:
        return {
            "function": FUNCTION_TEXT,
            "signature": SIGNATURE,
            "phi_prov": self.phi_prov,
            "opened": False,
            "reason": self.reason,
            "missing": list(self.missing),
            "parked_text": self.text,
            "verification_type": VERIFICATION_TYPE,
            "claims_experimental_verification": False,
            "assigns_est": False,
        }


@dataclass(frozen=True)
class ChainTicket:
    """Kort överlämning sedan hela signaturblocket har hittats."""

    chain_id: str
    nodes: tuple[str, ...]
    duties: tuple[str, ...]
    named_companions: tuple[str, ...]
    method: tuple[str, ...]
    phi_prov: int = 1
    companion_verified: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
            "function": FUNCTION_TEXT,
            "signature": SIGNATURE,
            "phi_prov": self.phi_prov,
            "chain_id": self.chain_id,
            "nodes": list(self.nodes),
            "duties": list(self.duties),
            "named_companions": list(self.named_companions),
            "companion_verified": self.companion_verified,
            "method": list(self.method),
            "verification_type": VERIFICATION_TYPE,
            "claims_experimental_verification": False,
            "assigns_est": False,
        }


def open_chain(signature: str, payload: str = "") -> ChainTicket | ParkedPayload:
    """Öppna bara för det sammanhängande blocket. Annars parkera texten."""
    kept = payload if payload != "" else signature
    if SIGNATURE in signature:
        return ChainTicket(
            chain_id=CHAIN_ID,
            nodes=NODE_NAMES,
            duties=tuple(duty for _node, duty, _companion in NODES),
            named_companions=tuple(companion for _node, _duty, companion in NODES),
            method=METHOD,
        )
    return ParkedPayload(kept, "not_whole", (SIGNATURE,))


@dataclass(frozen=True)
class SolutionSession:
    """Verifierad sessionstid finns bara medan hela signaturblocket är öppet."""

    session: Session
    ticket: ChainTicket

    @property
    def lifetime_seconds(self) -> float:
        return self.session.expires_at - self.session.issued_at


def start_solution_session(
    guard: SessionGuard,
    signature: str,
    payload: str = "",
    *,
    core: CoreId = CoreId.TEAX,
    now: float | None = None,
) -> SolutionSession | ParkedPayload:
    """Starta den befintliga verifierade sessionen när hela blocket finns."""
    gate = open_chain(signature, payload)
    if isinstance(gate, ParkedPayload):
        return gate
    session = guard.start(core, tag_verified=True, now=now)
    return SolutionSession(session, gate)


@dataclass(frozen=True)
class EquationAttempt:
    """En kedjeekvation. Stängt lås hoppar över dimensionskontrollen och behåller texten."""

    equation: str
    opened: bool
    phi_prov: int
    dimensions_ok: bool | None
    parked_text: str
    stop_reason: str | None
    chain_id: str | None
    verification_type: str = VERIFICATION_TYPE
    claims_experimental_verification: bool = False
    assigns_est: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
            "function": FUNCTION_TEXT,
            "signature": SIGNATURE,
            "equation": self.equation,
            "opened": self.opened,
            "phi_prov": self.phi_prov,
            "dimensions_ok": self.dimensions_ok,
            "parked_text": self.parked_text,
            "stop_reason": self.stop_reason,
            "chain_id": self.chain_id,
            "verification_type": self.verification_type,
            "claims_experimental_verification": self.claims_experimental_verification,
            "assigns_est": self.assigns_est,
        }


def evaluate_chain_equation(
    signature: str,
    equation: str,
    units: dict[str, str] | None = None,
    output_unit: str = "",
    *,
    payload: str = "",
) -> EquationAttempt:
    """Kontrollera en deklarerad ekvation efter att hela signaturblocket öppnat låset."""
    kept = payload if payload != "" else equation
    gate = open_chain(signature, kept)
    if isinstance(gate, ParkedPayload):
        return EquationAttempt(
            equation=equation,
            opened=False,
            phi_prov=0,
            dimensions_ok=None,
            parked_text=gate.text,
            stop_reason=gate.reason,
            chain_id=None,
        )
    if "=" not in equation:
        return EquationAttempt(
            equation=equation,
            opened=True,
            phi_prov=1,
            dimensions_ok=None,
            parked_text=kept,
            stop_reason="missing_equals",
            chain_id=gate.chain_id,
        )
    if not output_unit or units is None:
        return EquationAttempt(
            equation=equation,
            opened=True,
            phi_prov=1,
            dimensions_ok=None,
            parked_text=kept,
            stop_reason="missing_units",
            chain_id=gate.chain_id,
        )
    expression = equation.split("=", 1)[1].strip()
    ok = equation_dimensions_match(expression, units, output_unit)
    return EquationAttempt(
        equation=equation,
        opened=True,
        phi_prov=1,
        dimensions_ok=ok,
        parked_text=kept,
        stop_reason=None if ok else "dimensions",
        chain_id=gate.chain_id,
    )
