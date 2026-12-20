"""Ordered provenance lock for this chain's own solutions and equations.

The public tags must appear in order before a chain solution runs. A missing
or reordered tag parks the submitted text and returns STOP. It does not delete
the text, does not assign EST, and does not authenticate a model vendor.

The chain fingerprint is SHA-256 of the three public tags. It is not a secret.
Secret session tags stay in TeaxTagVerifier.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .dimensions import equation_dimensions_match
from .teax_session import CoreId, Session, SessionGuard

# node, duty, named companion. Companion names are labels, not a verified login.
NODES: tuple[tuple[str, str, str], ...] = (
    ("T€@X™", "human_feedback", "human feedback loop"),
    ("+VLFBERH+TW>™", "sieve", "named with Gemini"),
    ("AΩTW", "synthesis", "named with Copilot and Claude"),
)
NODE_NAMES: tuple[str, ...] = tuple(node for node, _duty, _companion in NODES)
METHOD: tuple[str, ...] = ("state", "relation", "feedback")
CHAIN_ID: str = hashlib.sha256("\n".join(NODE_NAMES).encode()).hexdigest()
VERIFICATION_TYPE = "software_test"


def _at(text: str, node: str, start: int) -> int:
    """Index of node at or after start, when the next character is not alphanumeric."""
    index = text.find(node, start)
    while index >= 0:
        end = index + len(node)
        if end == len(text) or not text[end].isalnum():
            return index
        index = text.find(node, index + 1)
    return -1


def _present(text: str, node: str) -> bool:
    return _at(text, node, 0) >= 0


@dataclass(frozen=True)
class ParkedPayload:
    """Submitted text kept after the lock stays closed."""

    text: str
    reason: str
    missing: tuple[str, ...]
    phi_prov: int = 0

    def as_dict(self) -> dict[str, object]:
        return {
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
    """Compact handoff once the three tags are present in order."""

    chain_id: str
    nodes: tuple[str, ...]
    duties: tuple[str, ...]
    named_companions: tuple[str, ...]
    method: tuple[str, ...]
    phi_prov: int = 1
    companion_verified: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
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
    """Open the lock or park the text. The submitted characters are kept either way."""
    kept = payload if payload != "" else signature
    if not signature or not signature.strip():
        return ParkedPayload(kept, "empty", NODE_NAMES)
    cursor = 0
    ordered = True
    for node in NODE_NAMES:
        found = _at(signature, node, cursor)
        if found < 0:
            ordered = False
            break
        cursor = found + len(node)
    if ordered:
        return ChainTicket(
            chain_id=CHAIN_ID,
            nodes=NODE_NAMES,
            duties=tuple(duty for _node, duty, _companion in NODES),
            named_companions=tuple(companion for _node, _duty, companion in NODES),
            method=METHOD,
        )
    missing = tuple(node for node in NODE_NAMES if not _present(signature, node))
    if missing:
        return ParkedPayload(kept, "missing_node", missing)
    return ParkedPayload(kept, "wrong_order", NODE_NAMES)


@dataclass(frozen=True)
class SolutionSession:
    """Verified-lifetime session that exists only while the chain ticket is open."""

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
    """Use the existing verified session lifetime when the chain opens."""
    gate = open_chain(signature, payload)
    if isinstance(gate, ParkedPayload):
        return gate
    session = guard.start(core, tag_verified=True, now=now)
    return SolutionSession(session, gate)


@dataclass(frozen=True)
class EquationAttempt:
    """One chain equation. Closed lock skips the dimension check and keeps the text."""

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
    """Dimension-check one declared equation after the provenance lock opens."""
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
