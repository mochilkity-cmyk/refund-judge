# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
"""
Refund Judge — small refund disputes decided by an AI jury on GenLayer.

A buyer and a seller disagree over a refund (wrong item, damaged goods,
never arrived, changed mind). Either side opens a case and both paste their
evidence. A GenLayer Intelligent Contract then asks the validator jury to
rule under a short published refund policy (see policy.md, POLICY_TEXT
below). The verdict (refund / no_refund) and the jury's reasoning are
stored on-chain and readable by anyone.

Verdict-only on testnet: no escrow, no real money moves. A future version
can escrow the payment and release it automatically per the verdict.

Flow:
    1. open_case(seller, buyer, item, amount, policy_version) -> case_id
    2. submit_evidence(case_id, side, evidence_text)  # side: "buyer"|"seller"
    3. rule(case_id) -> {"verdict", "reason_code", "reason"}  (on-chain jury)
    4. get_case(case_id) / list_cases() / get_case_count()  (read-only views)

Consensus design (why the verdict is a fixed vocabulary, not free text):
    rule() runs the jury prompt under gl.eq_principle.strict_eq, which
    requires every validator to produce the *exact same* output. A free-text
    "reason" sentence can never match byte-for-byte across validators, so
    the LLM is asked for a JSON object with exactly two fields:
        {"verdict": "refund" | "no_refund",
         "reason_code": one of the fixed REASON_CODES}
    The human-readable "reason" sentence is then produced deterministically
    in code from the reason code (REASON_SENTENCES). The verdict itself —
    the thing that matters — is what consensus decides.

Dialect (GenVM v0.4, GenLayer Studio v0.123.7 — the CURRENT dialect):
    This file was rewritten from the old CLI-template dialect after Studio
    rejected it ("Could not load contract schema" / GenVM
    "invalid_contract runner malformed"). The old dialect
    (`from genlayer import *`, `gl.Contract`, `@allow_storage`,
    bare `TreeMap`, header `py-genlayer:test`) no longer loads: the
    schema loader executes the module, so any import-time failure
    surfaces as "Could not load contract schema". Ground truth is the
    built-in Studio example plus the v0.3.0/v0.4.0 SDK migration guides
    (sdk.genlayer.com) and contracts actually deployed on Studio:
      - header pins the v0.4 runner
        `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0`
        (v0.3.0 used `5jycge4q8k23462jtb0b9fyey1s9qz928sz2nbrd9mg4sxqg2qng`
        with a `# v0.3.0` line above it; v0.3 is gone from Studio v0.123.x
        — v0.3 contracts no longer even read back. `py-genlayer:test` and
        `:latest` are rejected on-network.)
      - `import genlayer as gl` + `from genlayer.types import *`
      - base class `gl.contract.Contract` (not `gl.Contract`)
      - storage struct decorator `@gl.storage.allow` (renamed from
        `@allow_storage` / `@gl.storage.allow_storage`)
      - storage types via `gl.storage.TreeMap` (not a bare `TreeMap`)
      - `gl.public.write` / `gl.public.view` decorators unchanged
      - `gl.nondet.exec_prompt(..., response_format="json")` unchanged;
        in v0.3+ it returns a parsed dict, not a string — see _parse_reply
      - `gl.eq_principle.strict_eq` unchanged (migration guide:
        "The high-level equivalence principles (gl.eq_principle.*) are
        unaffected")
      - errors are `raise gl.vm.UserError("...")` (the new error type)
      - `gl.message.sender_address` / `.as_hex` unchanged
      - u256 etc. are `Annotated[int, ...]` in v0.3+, NOT callable:
        store plain ints, never `u256(0)` wrapping
    Storage adaptation (public API unchanged): the cases map is keyed by
    STRING (`gl.storage.TreeMap[str, Case]`, key `str(case_id)`). Every
    deployed v0.3/v0.4 contract observed uses string TreeMap keys, and
    the migration guide's own example is `TreeMap[str, u32]`; the old
    `TreeMap[u256, Case]` key type is unproven on the new runner. All
    public methods still take a u256 case_id and list_cases() still
    returns a dict keyed by the case id as a string, exactly as the
    frontend expects.
    Deploy in GenLayer Studio v0.123.7 on StudioNet (chain 61999).
"""

import json
from dataclasses import dataclass

import genlayer as gl
from genlayer.types import *

POLICY_VERSION = "1.0"

# The published refund policy the jury applies. Keep in sync with policy.md.
POLICY_TEXT = """Refund policy v1.0 — the jury must apply ONLY these rules:
R1. Wrong item shipped (buyer received a different item than ordered) -> refund.
R2. Item arrived damaged, defective, or not working -> refund.
R3. Item never arrived and the seller cannot show delivery proof -> refund.
R4. Item matches the order and works as described, buyer simply changed their mind -> no refund.
R5. Buyer damaged the item after delivery -> no refund.
R6. Neither side provides usable evidence -> no refund (the party claiming a refund must show evidence).
R7. If the evidence is genuinely balanced, rule no refund.
The verdict is binary: "refund" or "no_refund". There is no partial refund."""

# Fixed reason vocabulary — the only values the jury may return. Each maps
# to one deterministic sentence stored on-chain (see REASON_SENTENCES).
REASON_CODES = (
    "wrong_item",
    "damaged",
    "never_arrived",
    "as_described",
    "buyer_damage",
    "no_evidence",
    "other",
)

REASON_SENTENCES = {
    "wrong_item": "The buyer received a different item than ordered, so the refund is granted.",
    "damaged": "The item arrived damaged or defective, so the refund is granted.",
    "never_arrived": "The item never arrived and no delivery proof was shown, so the refund is granted.",
    "as_described": "The item matches the order and works as described, so no refund is due.",
    "buyer_damage": "The damage happened after delivery, so no refund is due.",
    "no_evidence": "No usable evidence was provided to support the refund claim, so no refund is due.",
    "other": "The jury decided under the published policy; see the case evidence for details.",
}

MAX_EVIDENCE_CHARS = 4000


@gl.storage.allow
@dataclass
class Case:
    id: u256
    seller: str
    buyer: str
    item: str
    amount: str
    policy_version: str
    status: str  # "open" | "ruled"
    buyer_evidence: str
    seller_evidence: str
    verdict: str  # "" until ruled, then "refund" | "no_refund"
    reason_code: str  # "" until ruled, then one of REASON_CODES
    reason: str  # "" until ruled, then the deterministic sentence
    opened_by: str  # hex address that opened the case


def _case_to_dict(case: Case) -> dict:
    """Plain-dict view of a case, safe for the frontend to render."""
    return {
        "id": int(case.id),
        "seller": case.seller,
        "buyer": case.buyer,
        "item": case.item,
        "amount": case.amount,
        "policy_version": case.policy_version,
        "status": case.status,
        "buyer_evidence": case.buyer_evidence,
        "seller_evidence": case.seller_evidence,
        "verdict": case.verdict,
        "reason_code": case.reason_code,
        "reason": case.reason,
        "opened_by": case.opened_by,
    }


def _append_evidence(existing: str, new_text: str) -> str:
    if not existing:
        return new_text
    return existing + "\n\n---\n\n" + new_text


def _case_key(case_id: u256) -> str:
    """TreeMap key for a case id. The map is keyed by string (see header
    comment); the public API still takes a u256 case id."""
    return str(int(case_id))


class RefundJudge(gl.contract.Contract):
    cases: gl.storage.TreeMap[str, Case]
    case_count: u256

    def __init__(self):
        self.case_count = 0

    @gl.public.write
    def open_case(
        self, seller: str, buyer: str, item: str, amount: str, policy_version: str
    ) -> u256:
        """Open a refund dispute. Returns the new case id."""
        seller = seller.strip()
        buyer = buyer.strip()
        item = item.strip()
        amount = amount.strip()
        policy_version = policy_version.strip() or POLICY_VERSION
        if not seller:
            raise gl.vm.UserError("Seller must not be empty")
        if not buyer:
            raise gl.vm.UserError("Buyer must not be empty")
        if not item:
            raise gl.vm.UserError("Item must not be empty")
        if not amount:
            raise gl.vm.UserError("Amount must not be empty")

        case_id = self.case_count
        case = Case(
            id=case_id,
            seller=seller,
            buyer=buyer,
            item=item,
            amount=amount,
            policy_version=policy_version,
            status="open",
            buyer_evidence="",
            seller_evidence="",
            verdict="",
            reason_code="",
            reason="",
            opened_by=gl.message.sender_address.as_hex,
        )
        self.cases[_case_key(case_id)] = case
        self.case_count = case_id + 1
        return case_id

    @gl.public.write
    def submit_evidence(self, case_id: u256, side: str, evidence_text: str) -> None:
        """Paste evidence for one side of a case. Either side may add more
        than once; later submissions are appended to the earlier ones."""
        side = side.strip().lower()
        if side not in ("buyer", "seller"):
            raise gl.vm.UserError('Side must be "buyer" or "seller"')
        if _case_key(case_id) not in self.cases:
            raise gl.vm.UserError("Case not found")
        evidence_text = evidence_text.strip()
        if not evidence_text:
            raise gl.vm.UserError("Evidence must not be empty")
        if len(evidence_text) > MAX_EVIDENCE_CHARS:
            raise gl.vm.UserError("Evidence too long (max 4000 characters)")

        case = self.cases[_case_key(case_id)]
        if case.status == "ruled":
            raise gl.vm.UserError("Case already ruled")
        if side == "buyer":
            case.buyer_evidence = _append_evidence(case.buyer_evidence, evidence_text)
        else:
            case.seller_evidence = _append_evidence(
                case.seller_evidence, evidence_text
            )
        self.cases[_case_key(case_id)] = case

    def _parse_reply(self, reply) -> dict:
        """Normalise the jury model's reply to a dict. In v0.3+,
        exec_prompt(..., response_format="json") returns a parsed dict,
        not a string — json.loads() on it would raise TypeError. Accept
        dict / str / bytes so the same code is correct either way."""
        if isinstance(reply, dict):
            return reply
        if isinstance(reply, bytes):
            reply = reply.decode("utf-8")
        if isinstance(reply, str):
            return json.loads(reply)
        raise gl.vm.UserError("Jury returned an unexpected reply type")

    def _jury_rule(self, case: Case) -> dict:
        """Ask the validator jury to rule. Runs under strict_eq consensus:
        every validator must return the exact same JSON verdict object."""
        buyer_evidence = case.buyer_evidence or "(no evidence submitted by buyer)"
        seller_evidence = case.seller_evidence or "(no evidence submitted by seller)"
        prompt = f"""You are the jury of Refund Judge, a small-claims refund court.
Decide ONE refund dispute under the policy below. Use ONLY the evidence
given; do not invent facts.

POLICY:
{POLICY_TEXT}

CASE:
Item: {case.item}
Amount: {case.amount}
Seller: {case.seller}
Buyer: {case.buyer}

BUYER'S EVIDENCE:
{buyer_evidence}

SELLER'S EVIDENCE:
{seller_evidence}

Respond with ONLY this JSON object, no other text:
{{
  "verdict": "refund" or "no_refund",
  "reason_code": one of {", ".join(REASON_CODES)}
}}
Pick the reason_code that matches the policy rule you applied:
wrong_item = R1, damaged = R2, never_arrived = R3, as_described = R4,
buyer_damage = R5, no_evidence = R6 or R7, other = none of the above fits.
"""

        def ask_jury() -> str:
            # Canonical JSON string so strict_eq compares identical text.
            verdict = self._parse_reply(
                gl.nondet.exec_prompt(prompt, response_format="json")
            )
            return json.dumps(verdict, sort_keys=True)

        raw = gl.eq_principle.strict_eq(ask_jury)
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise gl.vm.UserError("Jury returned an invalid verdict")
        verdict = str(result.get("verdict", "")).strip().lower()
        reason_code = str(result.get("reason_code", "")).strip().lower()
        if verdict not in ("refund", "no_refund"):
            raise gl.vm.UserError("Jury returned an invalid verdict")
        if reason_code not in REASON_CODES:
            reason_code = "other"
        return {"verdict": verdict, "reason_code": reason_code}

    @gl.public.write
    def rule(self, case_id: u256) -> dict:
        """Trigger the on-chain jury ruling for a case. The verdict and the
        deterministic reason sentence are stored on the case. A case can
        only be ruled once."""
        if _case_key(case_id) not in self.cases:
            raise gl.vm.UserError("Case not found")
        case = self.cases[_case_key(case_id)]
        if case.status == "ruled":
            raise gl.vm.UserError("Case already ruled")

        verdict = self._jury_rule(case)
        case.verdict = verdict["verdict"]
        case.reason_code = verdict["reason_code"]
        case.reason = REASON_SENTENCES[verdict["reason_code"]]
        case.status = "ruled"
        self.cases[_case_key(case_id)] = case
        return {
            "verdict": case.verdict,
            "reason_code": case.reason_code,
            "reason": case.reason,
        }

    @gl.public.view
    def get_case(self, case_id: u256) -> dict:
        """Full details of one case, including both sides' evidence and the
        verdict once ruled."""
        if _case_key(case_id) not in self.cases:
            raise gl.vm.UserError("Case not found")
        return _case_to_dict(self.cases[_case_key(case_id)])

    @gl.public.view
    def list_cases(self) -> dict:
        """All cases, keyed by case id (as a string)."""
        return {k: _case_to_dict(v) for k, v in self.cases.items()}

    @gl.public.view
    def get_case_count(self) -> u256:
        """How many cases exist (also the id the next case will get)."""
        return self.case_count
