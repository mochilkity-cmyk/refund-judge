# Refund Policy v1.0 — the rules the Refund Judge jury applies

This is the published policy embedded in the Refund Judge contract
(`contracts/refund_judge.py`, `POLICY_TEXT`). The jury may apply **only**
these rules. If a situation is not covered, the jury picks the closest
rule; if the evidence is genuinely balanced, it rules **no refund** (R7).

## The rules

| Rule | Situation | Verdict |
|------|-----------|---------|
| R1 | Wrong item shipped — the buyer received a different item than ordered | **refund** |
| R2 | Item arrived damaged, defective, or not working | **refund** |
| R3 | Item never arrived and the seller cannot show delivery proof | **refund** |
| R4 | Item matches the order and works as described; the buyer simply changed their mind | **no refund** |
| R5 | The buyer damaged the item after delivery | **no refund** |
| R6 | Neither side provides usable evidence | **no refund** (the party claiming a refund must show evidence) |
| R7 | The evidence is genuinely balanced | **no refund** |

## How the jury works

- The verdict is **binary**: `refund` or `no_refund`. There is no partial
  refund in v1.0.
- The jury reads only the evidence submitted on-chain for the case
  (order details, chat excerpts, what was promised vs. what was delivered).
  It must not invent facts.
- The jury returns a verdict plus a reason code (one of `wrong_item`,
  `damaged`, `never_arrived`, `as_described`, `buyer_damage`,
  `no_evidence`, `other`). The reason code is decided by validator
  consensus (`strict_eq`); the human-readable reason sentence shown
  on-chain is generated deterministically from that code, so the verdict
  is checkable against this policy.
- A case can only be ruled once.

## Scope

- **Verdict-only (testnet).** This version decides who is right. It does
  not move any money and holds no escrow — the refund itself is still
  settled by the parties (or by a future escrow version of the contract).
- The policy is versioned (`policy_version`, currently `1.0`). If the
  policy changes, old cases keep the version they were opened under.
