# Refund Judge — small refund disputes decided by an AI jury on GenLayer

A buyer and a seller disagree over a refund. Either side opens a case, both
paste their evidence, and a GenLayer Intelligent Contract asks the validator
jury to rule under a short published refund policy. The verdict (`refund` /
`no_refund`) and the jury's reasoning are stored on-chain and shown publicly.

**Verdict-only on testnet: no escrow, no real money.** This version decides
who is right; the refund itself is still settled by the parties. Escrow is
the stated next step (see below), not part of this build.

## The problem

Small online sellers (Shopee / Tokopedia / WhatsApp shops) and their buyers
fight over refunds every day — wrong item, damaged goods, a package that
never arrives — and there is no neutral judge. Marketplaces decide
themselves, chat arguments go nowhere, and a normal smart contract cannot
judge "was the item actually broken?" because that needs judgment, not code.
That is exactly what GenLayer's Intelligent Contracts are for.

## How it works

### The contract — `contracts/refund_judge.py`

One Intelligent Contract, `RefundJudge`, deployed on StudioNet:

| Method | Type | What it does |
|--------|------|--------------|
| `open_case(seller, buyer, item, amount, policy_version)` | write | Opens a dispute, returns the case id |
| `submit_evidence(case_id, side, evidence_text)` | write | Pastes evidence for `"buyer"` or `"seller"` (appendable) |
| `rule(case_id)` | write | Triggers the on-chain jury ruling (validator consensus) |
| `get_case(case_id)` | view | Full case: both sides' evidence + verdict once ruled |
| `list_cases()` | view | All cases, keyed by id |
| `get_case_count()` | view | Number of cases |

The jury step (`rule`) builds a prompt from the published policy
(`policy.md`, embedded as `POLICY_TEXT`) plus both sides' evidence, then
calls `gl.nondet.exec_prompt(prompt, response_format="json")` inside
`gl.eq_principle.strict_eq(...)` — the docs' web+LLM pattern, but with
pasted text evidence instead of a URL fetch.

**Why the verdict is a fixed vocabulary, not free text:** `strict_eq`
requires every validator to produce the *exact same* output. A free-text
reason sentence can never match byte-for-byte across validators, so the
LLM returns a JSON object with exactly two fields — `verdict`
(`refund` | `no_refund`) and `reason_code` (one of `wrong_item`,
`damaged`, `never_arrived`, `as_described`, `buyer_damage`,
`no_evidence`, `other`). The human-readable reason sentence is then
generated deterministically in code from the reason code. The verdict
itself — the thing that matters — is what consensus decides.

### The frontend — `frontend/index.html`

One self-contained static page (inline CSS/JS, no build step):

- **File-a-case form** + one-click demo cases.
- **Case list** read live from `list_cases()`, with verdict badges.
- **Case detail**: both sides' evidence, the on-chain verdict and reason,
  a form to add evidence, and an "Ask the jury" button (`rule`).
- **Policy section** showing the exact rules the jury applies.
- Talks to the contract through `genlayer-js` 2.2.0 (loaded from the
  esm.sh CDN via an import map). The contract address and Studio RPC URL
  live in one clearly marked `CONFIG` block at the top of the script.
- Reads are free and need no wallet. Writes use a local demo account
  (auto-generated, kept in `localStorage` — the official boilerplate
  pattern) or MetaMask if you connect it.

### The policy — `policy.md`

Refund Policy v1.0: wrong item → refund; damaged → refund; never arrived
(no delivery proof) → refund; as described but buyer changed mind → no
refund; buyer damaged it → no refund; no usable evidence → no refund;
genuinely balanced evidence → no refund.

## Deploy (GenLayer Studio, StudioNet)

1. Open **https://studio.genlayer.com** and sign in to Studio.
2. Open (or create) a project and add the file
   `contracts/refund_judge.py` — paste the whole file in.
3. In the **Run and Debug** panel, set Execution Mode to
   **Normal (Full Consensus)**.
4. Click **Deploy**. The constructor takes no arguments — leave the
   constructor fields empty. Studio covers the deploy fee with its local
   account.
5. Wait about 60 seconds until the panel shows **Accepted / Finalized**
   and a "Deployed at 0x…" address. (If a deploy shows "Deploying…" but
   the state resets to "Not deployed yet" after a reload, deploy once more
   — that happened with the earlier Hello GenLayer deploy and the second
   attempt confirmed.)
6. Copy the contract address into `CONFIG.CONTRACT_ADDRESS` at the top of
   `frontend/index.html` (and into the README badge line below once the
   repo is public).
7. Serve the frontend from any static host — ES modules need HTTP(S), so
   run `python3 -m http.server` inside `frontend/` and open
   `http://localhost:8000`, or drop the folder on any static host.
8. To write (open cases / submit evidence / ask the jury) the account
   shown on the page needs test GEN on StudioNet. The page creates a local
   demo account for you; fund it from the Studio faucet (check the faucet
   entry in the Studio UI at deploy time) or connect MetaMask with a funded
   StudioNet account. Reading the case list needs no funds.

## Seeded demo cases (expected verdicts)

Create these from the frontend's one-click demo buttons (each opens the
case and submits both sides' evidence), then press "Ask the jury":

| # | Case | Expected verdict | Reason code |
|---|------|------------------|-------------|
| 1 | Buyer ordered a batik shirt size M, received a plain shirt size L; seller admits the warehouse mixed up orders | **refund** | `wrong_item` (R1) |
| 2 | Handmade ceramic mug arrived with a cracked handle; thin packaging, courier mishandling | **refund** | `damaged` (R2) |
| 3 | Novel never arrived after 10 days; tracking number does not resolve; seller has no valid proof of shipment | **refund** | `never_arrived` (R3) |
| 4 | White sneakers size 38 exactly as listed, buyer received them in good condition but changed their mind about the colour | **no refund** | `as_described` (R4) |

## Project structure

```
refund-judge/
├── contracts/
│   └── refund_judge.py      # the Intelligent Contract
├── frontend/
│   └── index.html           # single-page app (genlayer-js 2.2.0)
├── policy.md                # Refund Policy v1.0
├── README.md                # this file
└── SUBMISSION.md            # paste-ready Portal Projects form text
```

## Future step: escrow

v1 decides; v2 will hold the payment in escrow when a case is opened and
release it automatically per the verdict (refund → buyer, no refund →
seller), plus an appeal round. Escrow is intentionally out of this build
so the project stays free to run on testnet with no real funds.

## Honest notes

- Points are points, not cash: a Portal Projects submission earns
  20–4,000 PTS if accepted, and no points-to-token conversion has been
  published for Season 2.
- The jury is an LLM consensus, not a court of law. Verdicts are
  advisory on testnet.
- The contract dialect follows the official genlayer CLI template
  (`from genlayer import *`, `gl.Contract`, `@gl.public.write/view`) with
  `gl.nondet.exec_prompt(..., response_format="json")` +
  `gl.eq_principle.strict_eq` for the jury step. Studio does the final
  schema check at deploy; if Studio rejects a type (e.g. the `u256`
  TreeMap key), the fallback is string keys.
- The frontend loads `genlayer-js` 2.2.0 from the esm.sh CDN via an import
  map and has not been run end-to-end in a browser here; if the CDN import
  fails, use the official boilerplate (`npm install genlayer-js` + Vite)
  with the same `CONFIG` values, or use Studio's Run and Debug panel for
  writes. The MetaMask connect path is likewise written per the SDK docs
  and untested here.
