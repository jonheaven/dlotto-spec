# ÐLotto Protocol Specification

**Protocol:** ÐLotto — Dog's Chosen Casino  
**Identifier:** `p: "Ð:LOTTO"`  
**Version:** 0.1  
**Status:** Launch draft  
**Activation:** Genesis Block 6,142,069  
**Authors:** Doginals Community  
**Next design:** [DECISIONS.md](DECISIONS.md) records the carrier and the seed we are moving to, and credits nowon (@UsaRandom) for both. This file is still the 0.1 inscription draft. Dogex follows this file until that record is folded in.

---

## 1. Overview

ÐLotto is an on-chain lottery protocol for Dogecoin L1. All game state — round parameters, ticket purchases, drawn results, winner claims, and burned tickets — derives from Dogecoin inscription data. The draw and the winner need no server, oracle, or key holder: any indexer re-derives both from the chain and must reach the same answer.

**Custody is not trustless.** Ticket payments go to the round's `operator` address, and the prize DOGE stays there until the operator pays the current holder of the winning ticket. A `claim` inscription is optional and informational. It does not move DOGE, it is not required before payment, and it does not change the payee. Players trust the operator to pay, and anyone can check whether it did.

The defining innovation is the **closest signature mechanic** (Section 6): the winner is the player whose picks are closest to the drawn set, not the player who achieves an exact match. This makes odds playable in small groups (2–10 players) while preserving jackpot growth potential via configurable rollover.

Normative requirements use **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** per RFC 2119.

---

## 2. Scope and Out of Scope

**In scope (structural — verifiable by any indexer from chain data):**
- Round launch parameters and immutability rules
- Ticket validity (picks format, payment linkage, round reference)
- Draw derivation algorithm from block hash
- Winner selection (closest signature, tie-breaking)
- Claim validity (within deadline, correct ticket reference)
- Burn validity (ticket expired, Burn Point crediting)

**Out of scope (runtime — indexer responsibility):**
- DOGE balance of prize pool address
- Payment routing correctness beyond the inscription transaction
- Burners League scheduling (monthly bonus rounds)

---

## 3. Protocol Identifier and Inscription Envelope

All ÐLotto operations MUST be inscribed as JSON under a Dogenals-compatible marker (`ord`, `dog`, or any future recognized marker).

The top-level JSON object MUST contain:

| Field | Type | Required | Value |
| --- | --- | --- | --- |
| `p` | string | MUST | `"Ð:LOTTO"` |
| `op` | string | MUST | One of: `launch`, `ticket`, `draw`, `claim`, `burn` |

All other fields are operation-specific (Sections 4.1–4.5).

Unknown top-level fields MUST be ignored by indexers (additive extensibility).

---

## 4. Game Variants

ÐLotto defines the variants in the table below. Custom variants MAY be used with operator-defined parameters; indexers MUST validate picks against the `grid_size` and `pick_count` declared at launch.

| Variant | `game` string | `grid_size` | `pick_count` | Description |
| --- | --- | --- | --- | --- |
| Doge 69/420 | `"69420"` | 420 | 69 | Cultural flagship — 69 picks from 420 slots |
| DogeMAX | `"dogemax"` | 52 | 7 | Classic lotto feel — 7 picks from 52 slots |
| ÐMOON | `"dmoon"` | 28 | 13 | Monthly lunar flagship — 13 picks from 28 slots |
| Custom | `"custom"` | operator-defined | operator-defined | Branded grids: **ÐPUP** (3/10, ~30 min), **BLAZE** (4/20, ~hourly), and other operator customs |

---

## 5. Operations

### 5.1 `launch` — Open a New Round

Creates a new lotto round and locks all parameters permanently. Parameters are immutable after the launch inscription is confirmed.

#### Hardware / Device Premium Fields (additive, ÐWatch integration)

Optional fields for operators who wish to give preferential economics or eligibility to verified hardware PoP (see ÐWatch spec for PoP formats, device models, dsig_draw + step_activity kinds):

| Field | Type | Description |
| --- | --- | --- |
| `hardware_premium` | boolean | `true` — this round recognizes device attestations for multipliers or bonus entries (policy documented in `description`) |
| `pop_gate` | object | e.g. `{"min_steps_24h":5000,"min_activity":"walk","has_dsig":true,"device_models":["dogewatch-ultra"]}` — backends apply when filtering eligible PoP-submitted entries |
| `device_multiplier` | number | 1.0–2.0 (example) — documented policy factor applied to qualifying hardware PoPs (does not alter core closest-signature math or on-chain ticket validity) |

A `dsig_draw` PoP (ÐWatch) from the same device that holds the active ÐSig is strong evidence for combined `dsig_gateway` + hardware premium. Quality `step_activity` PoPs (BHI260AP activity classification + sustained count + optional fused location) provide Sybil-resistant "proof of real human movement" for gated or premium rounds.

Operators MUST document exact premium mechanics, reward distribution, and verification sources (dogecoin.games, command.dog, etc.) in `description`. The on-chain `launch` only signals intent; actual rewards are off-chain or via separate ÐGift / airdrop flows.

#### Required Fields

| Field | Type | Constraints | Description |
| --- | --- | --- | --- |
| `p` | string | `"Ð:LOTTO"` | Protocol identifier |
| `op` | string | `"launch"` | Operation type |
| `game` | string | `"69420"`, `"dogemax"`, `"dmoon"`, or `"custom"` | Game variant |
| `ticket_price` | integer | ≥ 100000000 (1 DOGE) | Price per ticket in koinu |
| `tip_pct` | integer | 0–10 | Percentage of ticket price routed to `tip_address` |
| `prize_pct` | integer | 90–100; `prize_pct + tip_pct = 100` | Percentage of ticket price routed to prize pool |
| `draw_block_offset` | integer | ≥ 30 | Blocks after launch to the one block whose hash draws the round. **30 ≈ half-hour** at ~1 blk/min; **60 ≈ hourly**; use ≥100 for larger pots |
| `operator` | string | Valid Dogecoin address | Prize pool holding address. A launch whose `operator` is not a valid address MUST be ignored. |

#### Optional Fields

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `tip_address` | string | same as `operator` | Recipient of `tip_pct` of each ticket price |
| `unclaimed_address` | string | same as `operator` | Receives unclaimed prize after 30 days |
| `rollover_pct` | integer | 0 | 0–80; percentage of jackpot that rolls to next round |
| `max_tickets` | integer | unlimited | Maximum tickets accepted for this round |
| `grid_size` | integer | game default | Required if `game: "custom"` |
| `pick_count` | integer | game default | Required if `game: "custom"` |
| `description` | string | — | Human-readable round description (max 256 chars) |
| `metadata_inscription_id` | string | — | ÐMS metadata inscription ID |
| `dsig_gateway` | boolean | `false` | `true` — accept ÐSig auto-entries (game MUST be `"69420"`); see ÐSig spec |
| `dsig_price` | integer | `ticket_price` | Ticket price in koinu for ÐSig auto-entries when `dsig_gateway: true` |
| `hardware_premium` | boolean | `false` | `true` — recognize ÐWatch / device PoPs (dsig_draw, step_activity, etc.) for policy multipliers / gates (see ÐWatch spec) |
| `pop_gate` | object | — | Minimum hardware PoP requirements (e.g. steps + activity + device model); backend-enforced |
| `device_multiplier` | number | 1.0 | Example policy multiplier for qualifying device PoPs (documented in description; does not change on-chain rules) |
| `open_block` | integer | launch height | Absolute height when ticket sales open (schedule rounds in advance) |
| `open_block_offset` | integer | 0 | Blocks after launch before sales open (alternative to `open_block`) |
| `main_event` | boolean | false | `true` — official dApp main-event round (e.g. dogecoin.games). Indexers MUST keep at most one **sales-open** `main_event` per flagship slot (pup 3-of-10 / blaze 4-of-20 / dogemax / 69420 / dmoon 13-of-28). A later matching `main_event` launch MUST be indexed as `invalid` while another matching round is still sales-open (`status=open` and tip &lt; `launch_block + draw_block_offset`). Rounds past that height (`phase=awaiting_draw`) MUST NOT block a new flagship launch — draw/claim can still complete later. Community launches (`main_event: false`) are unaffected. `main_event` is a label, not proof: anyone can inscribe it. An indexer that a dApp trusts for its official rounds SHOULD honour `main_event` only from that dApp's published operator addresses, and a client MUST NOT pay a `main_event` round whose `operator` is not the dApp's published pot. |
| `host` | string | — | Free-text host label (`"dogecoin.games"`, `"community"`, …) for UI filtering |

#### Validation Rules

- `tip_pct + prize_pct` MUST equal 100.
- `tip_pct` MUST be 0–10.
- `prize_pct` MUST be 90–100.
- `rollover_pct` MUST be 0–80.
- If `game` is `"custom"`, both `grid_size` and `pick_count` MUST be present.
- `grid_size` MUST be ≥ `pick_count` × 2.
- `pick_count` MUST be ≥ 1.
- `ticket_price` MUST be ≥ 100000000 (1 DOGE).
- `draw_block_offset` MUST be ≥ 30 (~half-hour). 60 blocks is about one hour and is not a lower bound. Operators SHOULD use ≥ 100 for large prize pools (miner influence window).
- A sales-open height at or after `draw_block` leaves no height that is both in the sales window and before the draw (Section 5.2). This spec does not rewrite `open_block` to the launch height. Whether an indexer rejects that launch is an unresolved migration choice (Section 13).

The `round_id` for all subsequent operations is the inscription ID of the `launch` inscription in `<txid>i<vout>` format.

The round's **draw block** is fixed at launch: `draw_block = launch_block + draw_block_offset`.

#### Example

```json
{
  "p": "Ð:LOTTO",
  "op": "launch",
  "game": "69420",
  "ticket_price": 100000000,
  "tip_pct": 5,
  "prize_pct": 95,
  "draw_block_offset": 1440,
  "rollover_pct": 20,
  "operator": "DLottoOperatorAddr1234567890abcdef",
  "tip_address": "DLottoDevTipAddr1234567890abcdefg",
  "unclaimed_address": "DLottoUnclaimedAddr1234567890abcd",
  "max_tickets": 10000,
  "description": "Doge 69/420 — Round 1"
}
```

---

### 5.2 `ticket` — Purchase a Ticket

Inscribes a player's picks for a specific round. The inscription transaction MUST include a DOGE payment output to the round's `operator` address equal to `ticket_price` koinu.

#### Required Fields

| Field | Type | Constraints | Description |
| --- | --- | --- | --- |
| `p` | string | `"Ð:LOTTO"` | Protocol identifier |
| `op` | string | `"ticket"` | Operation type |
| `game` | string | MUST equal the round's `game` string | Game variant |
| `round_id` | string | Valid inscription ID | The `launch` inscription ID this ticket is for |
| `picks` | integer[] | Exactly `pick_count` unique integers, each in [1, `grid_size`] | Player's chosen numbers |

#### Optional Fields

| Field | Type | Description |
| --- | --- | --- |
| `quick_pick` | boolean | `true` if picks were randomly generated by client software |
| `nonce` | string | Client-supplied nonce for deduplication |

#### Validation Rules

- `picks` MUST contain exactly `pick_count` integers as defined by the round's game variant.
- Each pick MUST be a unique integer in [1, `grid_size`].
- The inscription transaction MUST include one output of exactly `ticket_price` koinu to the `operator` address from the referenced round. A sum of smaller outputs is not that output. `tip_pct` is not a second required output and does not replace `ticket_price`. Indexers MUST invalidate tickets where this exact output is absent or the amount differs. Postage on a different output does not change the check.
- `game` MUST equal the round's `game`.
- One transaction carries at most one valid ticket. If a transaction holds more than one ticket envelope, only the first (by inscription order) can be valid: one payment output backs one ticket.
- Ticket MUST be inscribed at or after the round's sales-open height (`open_block`, default the launch block) and before the `draw_block` (= `launch_block + draw_block_offset`). Tickets inscribed at or after `draw_block` are INVALID.
- If `max_tickets` is set, tickets beyond that count MUST be rejected (ordered by inscription number).
- A single address MAY purchase multiple tickets per round.

#### Example

```json
{
  "p": "Ð:LOTTO",
  "op": "ticket",
  "game": "69420",
  "round_id": "abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890i0",
  "picks": [3, 7, 11, 42, 69, 88, 100, 137, 150, 175, 200, 222, 250,
             275, 300, 310, 320, 330, 340, 350, 360, 370, 380, 390, 400,
             1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19, 20,
             21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35,
             36, 37, 38, 39, 40, 41, 43, 44, 45, 46, 47, 48],
  "quick_pick": true
}
```

---

### 5.3 `draw` — Inscribe the Drawn Numbers

After `draw_block` is confirmed, anyone MAY inscribe the `draw` operation. Indexers MUST accept the first valid `draw` inscription by inscription number and reject all subsequent draws for the same round.

The `draw` inscription is a public record, not an input: its picks are fully determined by the chain. Indexers MUST check every field against their own copy of the chain and MUST NOT trust the inscribed `block_hash`.

The drawn picks MUST be derived from the `draw_block`'s block hash using the algorithm defined in Section 7.

#### Required Fields

| Field | Type | Constraints | Description |
| --- | --- | --- | --- |
| `p` | string | `"Ð:LOTTO"` | Protocol identifier |
| `op` | string | `"draw"` | Operation type |
| `round_id` | string | Valid inscription ID | The launch inscription ID |
| `draw_block` | integer | MUST equal `launch_block + draw_block_offset` | Block used to derive draws |
| `drawn_picks` | integer[] | Exactly `pick_count` unique integers, each in [1, `grid_size`] | Drawn numbers |
| `block_hash` | string | 64 hex chars, lowercase | `draw_block`'s block hash in RPC display order (as printed by `getblockhash`) |

#### Validation Rules

- `draw_block` MUST equal the round's `launch_block + draw_block_offset`. A draw naming any other block MUST be rejected; otherwise whoever inscribes the draw could choose among many block hashes.
- The `draw` inscription MUST be confirmed in a block after `draw_block`.
- `block_hash` MUST equal the hash of the block at height `draw_block` on the indexer's best chain. A draw with any other hash MUST be rejected; otherwise anyone could invent a hash that makes their own ticket win.
- `drawn_picks` MUST exactly match the deterministic derivation of the algorithm in Section 7 applied to `block_hash`. Indexers MUST re-derive and validate independently.
- A `draw` submitted with incorrect `drawn_picks` MUST be rejected. Indexers process the NEXT valid `draw` inscription.
- Only one `draw` per round is accepted (first valid by inscription number).

#### Example

DogeMAX uses grid 52 and 7 picks. These `drawn_picks` are the Section 7 output for this `block_hash` and `round_id` (vector `dogemax-7of52`). `draw_block` on a real inscription equals that round's `launch_block + draw_block_offset`. The height below is a well-formed integer in the example; it is not a claim that this hash is block 1030.

```json
{
  "p": "Ð:LOTTO",
  "op": "draw",
  "round_id": "f00dcafef00dcafef00dcafef00dcafef00dcafef00dcafef00dcafef00dcafei0",
  "draw_block": 1030,
  "drawn_picks": [5, 7, 13, 30, 35, 41, 52],
  "block_hash": "1a91e3dace36e2be3bf030a65679fe821aa1d6ef92e7c9902eb318182c355691"
}
```

---

### 5.4 `claim` — Optional record of the win

A `claim` inscription is optional. It records that the holder announced the win. It MUST NOT be required before payment, and it MUST NOT redirect payment to the claim recipient, the claim signer, or any address other than the payout snapshot in §12.9. A claim does not move DOGE.

#### Required Fields

| Field | Type | Constraints | Description |
| --- | --- | --- | --- |
| `p` | string | `"Ð:LOTTO"` | Protocol identifier |
| `op` | string | `"claim"` | Operation type |
| `round_id` | string | Valid inscription ID | The launch inscription ID |
| `ticket_inscription_id` | string | Valid inscription ID | The winning ticket inscription |

#### Validation Rules

- The `claim` inscription MUST be from the current holder of the `ticket_inscription_id`: the address that receives the `claim` inscription MUST be the address holding the ticket inscription when the claim confirms.
- `round_id` MUST equal the ticket's round.
- The `draw` for `round_id` MUST already be inscribed.
- The `ticket_inscription_id` MUST be the ticket with the minimum signature distance (Section 6) for that round. Indexers MUST independently verify.
- The `claim` inscription block MUST be ≤ `draw_block + 43200` (≈30 days at 1 block/min). Claims after this deadline MUST be rejected as claim records. Rejection of a claim does not forfeit the prize and does not change the payee.
- Only the first valid `claim` per round is accepted as that optional record (by inscription number).
- Missing a claim does not forfeit the prize and does not send it to `unclaimed_address` or to anyone else.

#### Example

```json
{
  "p": "Ð:LOTTO",
  "op": "claim",
  "round_id": "abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890i0",
  "ticket_inscription_id": "fedcba0987654321fedcba0987654321fedcba0987654321fedcba0987654321i0"
}
```

---

### 5.5 `burn` — Retire an expired ticket (Burners League)

Inscription **content** is forever (anyone can re-index it). What Burners League scores is **retiring the live ticket** — the carrying UTXO must stop being a transferable, countable object.

Dogecoin has no protocol-level erase. The ord-aligned circulating burn is: **spend the ticket-carrying UTXO to a `scriptPubKey` that begins with `OP_RETURN`**. That output is unspendable at consensus; well-behaved indexers drop it from live ownership / collection / eligibility. Sending to a vanity “burn address” is **not** a burn (the UTXO stays spendable).

A ticket is eligible when: the round is **not** `open` (draw inscribed or settled) **and** the ticket is **not** the winner / claimed. A ticket MUST NOT earn points more than once.

#### 5.5.1 Canonical burn (required for circulating supply)

Spend the current ticket satpoint to an `OP_RETURN` output. Indexers that already follow inscription satpoints MUST treat that transfer as `burned` (same as ord’s burned charm). If the ticket is eligible (§5.5), award **1 Burn Point** to the spender (previous owner) and set ticket status `burned`.

Optional: the `OP_RETURN` MAY push a short UTF-8 tag (e.g. `ÐB`). Full `Ð:LOTTO` JSON **does not fit** the ~80-byte OP_RETURN budget — do not require it.

#### 5.5.2 Envelope burn (also valid — does not destroy the UTXO)

A holder MAY inscribe:

| Field | Type | Constraints | Description |
| --- | --- | --- | --- |
| `p` | string | `"Ð:LOTTO"` | Protocol identifier |
| `op` | string | `"burn"` | Operation type |
| `ticket_inscription_id` | string | Valid inscription ID | The expired ticket to burn |

Validation: MUST be inscribed by the current holder (the address receiving the `burn` inscription holds the ticket); ticket eligible per §5.5; once only.

This awards Burn Points the same as §5.5.1. It does **not** remove the ticket Doginal from the wallet. Wallets SHOULD also spend the ticket UTXO to `OP_RETURN` (same tx or follow-up) so the object leaves circulating supply.

#### Example (`op: burn` envelope)

```json
{
  "p": "Ð:LOTTO",
  "op": "burn",
  "ticket_inscription_id": "1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdefi3"
}
```

---

## 6. Closest Signature Mechanic

The closest signature mechanic ensures that every round has a winner, even with a small number of players.

### 6.1 Signature Distance

Given player picks set **A** and drawn picks set **B**, where both have exactly `pick_count` elements:

```
signature_distance(A, B) = |A △ B|
                         = |A ∪ B| − |A ∩ B|
                         = 2 × (pick_count − |A ∩ B|)
```

Equivalently: `signature_distance = 2 × (pick_count − match_count)`.

Minimum distance = 0 (perfect match). Maximum distance = `2 × pick_count` (no overlap).

### 6.2 Winner Selection

1. For each valid ticket in the round, compute `match_count(ticket.picks, drawn_picks)`.
2. The winning ticket is the one with the **maximum** `match_count` (= minimum distance).
3. **Tie-breaking:** If two or more tickets share the maximum `match_count`, the ticket with the **lower inscription number** wins (earlier inscription = priority).
4. If no valid tickets exist for a round, no winner is selected. The pot, including any incoming credit, rolls to the next round of the same lotto (Section 12.10). It is not a payment to another address.

### 6.3 Indexer Requirement

Indexers MUST compute the winner deterministically from chain data. Two independent indexers running the same spec MUST agree on the winner for any given round.

---

## 7. Draw Derivation Algorithm

The drawn picks MUST be derived deterministically from the block hash of `draw_block`. The algorithm ensures no party can manipulate the draw by controlling the inscription content.

### 7.1 Algorithm

```
INPUT:  block_hash (32 bytes: hex-decode of the RPC display string)
        round_id   (inscription ID string, UTF-8)
        grid_size  (integer)
        pick_count (integer)

1. seed_input = block_hash_bytes || round_id_utf8_bytes
2. seed = SHA-256(seed_input)              # 32-byte seed
3. Initialize ChaCha20 (RFC 8439): key = seed, 96-bit nonce = 0, initial block counter = 0
4. pool = [1, 2, 3, ..., grid_size]       # ordered pool
5. For i from 0 to pick_count-1:
     a. rand_bytes = next 8 keystream bytes (consumed in order, no skipping)
     b. rand_int = int.from_bytes(rand_bytes, 'big')
     c. j = rand_int % (grid_size - i)
     d. swap pool[j] and pool[grid_size - 1 - i]
6. drawn_picks = pool[grid_size - pick_count : grid_size]  # last pick_count elements
7. RETURN sort(drawn_picks)
```

This is a Fisher-Yates shuffle seeded from SHA-256 of block hash + round ID. The sort at step 7 produces a canonical, order-independent set. `round_id` is used exactly as the launch inscription ID string (lowercase txid, `i`, decimal index). The modulo in step 5c has a bias below 2^-50 for every grid in this spec; implementations MUST NOT "fix" it, or they will disagree with every other indexer.

### 7.2 Reference Implementation

Reference implementations: dogex `src/dlotto_draw.rs` (Rust) and `vectors/draw_vectors.py` (standalone Python, no dependencies). `vectors/draw.json` holds the seven vectors both produce; an implementation MUST reproduce every one, including the RFC 8439 ChaCha20 block self-test in the Python file. `spec/scripts/validate_repo.py` executes those vectors. Indexers MUST validate `drawn_picks` by re-running this algorithm against the chain's own hash at `draw_block`. Matching the inscribed picks to the inscribed hash, without the chain's hash at that height, is not a completed draw check.

---

## 8. Prize Pool and Payment

### 8.1 Ticket Payment

Each ticket inscription transaction MUST include one output to the round's `operator` address of exactly `ticket_price` koinu. Indexers MUST verify this output exists before counting the ticket as valid. A sum of smaller outputs does not satisfy it (Section 5.2).

### 8.2 Prize Pool Accumulation

For each valid ticket:
- `tip_pct%` of `ticket_price` is earmarked for `tip_address` (by convention — indexers track this; actual routing is operator responsibility).
- `prize_pct%` of `ticket_price` accumulates in the prize pool.

### 8.3 Jackpot and Rollover

- **Prize pool** = sum of `prize_pct%` of all valid ticket prices.
- **Winner payout** = prize_pool × (100 − rollover_pct) / 100.
- **Rollover amount** = prize_pool × rollover_pct / 100. It carries to the next round of the same lotto (Section 12.10).
- All arithmetic uses integer math (koinu); fractional koinu round down.

The floor can be applied once to `ticket_price × valid_ticket_count × prize_pct / 100`, or to each ticket before the tickets are summed. Those readings differ by at most `valid_ticket_count − 1` koinu. This spec does not choose. The Dogex summary in Section 11 uses the single aggregate floor and does not add a previous round's rollover into `prize_pool_koinu`. That credit is `incoming_rollover_koinu` (Section 12.10). Floor dust on a round that paid a holder is not given a destination. An unwon or burned pot includes that dust in the roll.

### 8.4 Held prize

A missing `claim` does not make the prize unclaimed and does not route it. The launch may still publish `unclaimed_address`. That address is not a payee. Unknown or invalid holders keep the winner share reserved for that ticket (Section 12.10). A burned winning ticket and a round with no winning ticket roll to the next round of the same lotto. None of those koinu are sent to `mint_owner_address`, `unclaimed_address`, or the house.

---

## 9. Burners League

### 9.1 Burn Points

Each successful eligible burn (§5.5.1 or §5.5.2) earns 1 Burn Point for the burning address. Burn Points are cumulative and **indexer-tracked** (not a dApp POST). Content remains extractable; circulating supply does not include OP_RETURN-located tickets.

Do not use a custodial burn-pile address as the scoring event. Vanity-address sends MAY be ignored.

### 9.2 Monthly Bonus Draw

Addresses with ≥ 10 Burn Points are eligible for the monthly Burners League bonus draw. Eligibility is determined at the time the bonus round's `draw_block` is confirmed. Each 10 Burn Points = 1 entry (floor division).

### 9.3 Burners League Round Format

A Burners League round is a standard ÐLotto `launch` with `game: "69420"` (or `"dogemax"`) and an additional field `burners_league: true`. The prize pool is funded from accumulated rollover and/or operator contribution. Eligibility replaces the `ticket` step: indexers compute eligible addresses directly; no ticket inscription is required from eligible participants.

---

## 10. Round State Machine

```
         launch
           │
        [open]
     ┌─────┴──────────────────┐
  ticket(s)               draw_block reached
  inscribed              (no draw yet)
     └─────┬──────────────────┘
           │
    draw inscribed
           │
        [drawn]
           │
    draw_block has the host finality depth (§12.9)
           │
    snapshot current holder → operator pays that holder
           │
    optional claim (informational only; does not move DOGE
    and does not change the payee)
```

Tickets are in state `active` until their round enters `settled` state. After settlement, tickets that were not winning tickets are `expired` and eligible to `burn`.

While `status` is `open` and the chain tip is at or past `draw_block`, with no draw indexed, a Dogex adapter reports `phase` `awaiting_draw` (Section 11). That phase is display. `open`, `drawn`, `settled`, and `invalid` remain the status values.

§5.5 treats a non-winning ticket as burn-eligible once the round is not `open`. The sentence above treats burn as eligible after settlement. Which timing applies is unresolved (Section 13).

---

## 11. Indexer Responsibilities

Indexers MUST:

1. Maintain a round registry keyed by `round_id` (launch inscription ID).
2. Validate all ticket pick arrays: correct count, unique integers, within grid range.
3. Verify ticket payment output exists in the inscription transaction.
4. Enforce `max_tickets` cap (ordered by inscription number).
5. Re-derive `drawn_picks` from `block_hash` using the algorithm in Section 7 and reject draws with incorrect picks.
6. Accept only the first valid `draw` inscription per round (by inscription number).
7. Compute the winner using the closest signature mechanic (Section 6).
8. Accept only the first valid `claim` inscription per round.
9. Enforce the 30-day (43200 block) claim deadline.
10. Track Burn Points per address from eligible burns: ticket satpoint moved to `OP_RETURN` (§5.5.1) and/or valid `op:"burn"` inscriptions (§5.5.2).
11. Expose round state, ticket list, drawn picks, winner, and Burn Points via indexer endpoints.

Indexers SHOULD expose at minimum the following capabilities. These paths are abstract names. They are not a required URL prefix.

- `GET /dlotto/rounds` — all rounds with state
- `GET /dlotto/rounds/{round_id}` — round detail, winner, prize pool
- `GET /dlotto/rounds/{round_id}/tickets` — all valid tickets with match counts
- `GET /dlotto/burn-points/{address}` — accumulated Burn Points for an address
- `GET /dlotto/burners` — Burners League ranking (points = eligible burns)

### 11.1 Dogex and command.dog HTTP adapters

A Dogex deployment that serves this protocol uses `GET /api/dogelotto/rounds`, `/api/dogelotto/tickets`, `/api/dogelotto/winners`, `/api/dogelotto/verify`, `/api/dogelotto/burners`, and `/api/dogelotto/burn-points/:address`. command.dog's host adapter uses `/v1/lotto/*` in front of that indexer. Both are product HTTP. Neither prefix is a consensus identifier.

The round JSON below is the undeployed Dogex adapter at commit `e5b0c0ee06b8909e9dc8563b84b9ce803b15bc1f` (which contains `df5879d1197afb4440d44e29cda6532227244d89`). Public fixtures are in [vectors/dogex_api/](vectors/dogex_api/manifest.json). [vectors/check_dlotto.py](vectors/check_dlotto.py) recomputes that JSON model in Python. It does not execute dogex, and it does not move DOGE. It is not a security sign-off.

The lib log attached with `e5b0c0ee` reports 769 passed, 0 failed, and 3 ignored. The ignored tests are preexisting AuxPow and legacy body tests. Twenty-three ÐLotto tests passed. An official isolated Dogecoin Core 1.14.9 chain regtest on that commit reported 26/26 passed for launch, payment, draw, holder transfer, claim, burn, and reorg. That regtest built, signed, and broadcast no prize transaction. This repository did not re-execute cargo or that regtest. The report is not a deployment record.

- `ticket_count` and `valid_ticket_count` count eligible paid tickets, including tickets later burned. Invalid tickets are not counted. The prize product uses this count.
- `indexed_ticket_count` is the stored counter. The prize product does not read it. The open-round fixture records the two counts as different numbers.
- `ticket_price` is integer koinu. `prize_pct` is an integer. `rollover_pct` is an integer and is 0 when the launch omitted it (`rollover_pct_explicit` is false).
- `draw_block` is `launch_height + draw_block_offset`.
- `operator` is the pot address. `custody` in this adapter is `operator_pot`.
- `status` is `open`, `drawn`, `settled`, or `invalid`.
- `phase` is display. `awaiting_draw` means `status` is `open` and the chain tip is at or past `draw_block`, so `draw_inscription_id` is null. `drawn` and `settled` use phase `finished`. Sales while the tip is still before `draw_block` use phase `live`.
- When `prize_pool_koinu` and `winner_payout_koinu` fit in an unsigned 64-bit integer, the adapter publishes:
  - `prize_pool_koinu = floor(ticket_price × ticket_count × prize_pct / 100)`
  - `winner_payout_koinu = floor(prize_pool_koinu × (100 − rollover_pct) / 100)`
  - `rollover_amount_koinu = floor(prize_pool_koinu × rollover_pct / 100)`
  - `rounding_remainder_koinu = prize_pool_koinu − winner_payout_koinu − rollover_amount_koinu`
  - Zero is present. A previous round's rollover is not added into these ticket-set fields (`previous_round_rollover_credited` is false). The separate credit is `incoming_rollover_koinu` (Section 12.10). When that key is absent, a consumer MUST NOT invent a credit.
- When either of those two payout figures does not fit in 64 bits, the amount keys are absent and `prize_math_overflow` is true. The absent keys are not published as 0 or as 2^64−1.
- `holder_address` is the current live holder. `owner_address` is that same address. When the live holder is unknown, both are JSON null. `mint_owner_address` is the mint-time address kept for audit. It is not a payee. A consumer that reads only `holder_address` and `owner_address` has no payee in that case.
- Indexing a draw sets the winning ticket's status to `winner` while the round status is `drawn`. An accepted claim sets the round status to `settled` and that ticket's status to `claimed`. `claim_moves_doge` is false. The claim records settlement state. It is not a payment.
- The adapter publishes these flags as false, and the listed behavior is not implemented: `dsig_gateway_enforced`, `hardware_premium_enforced`, `reputation_gate_enforced`, `burners_league_enforced`, `previous_round_rollover_credited`, `unclaimed_transfer_executed`, `claim_moves_doge`. The list is [vectors/dogex_api/09-guardrails.json](vectors/dogex_api/09-guardrails.json).

### 11.2 Host payout

command.dog PR 1 commit `3664dc02` is the recorded host rule set. The fixtures in [vectors/commanddog_payout.json](vectors/commanddog_payout.json) are a Python model of those rules. `check_dlotto.py` does not execute command.dog Rust, the HTTP handler, or the payout worker. A passing Python run can leave a cross-process double insert and a backlog gap untouched. It is not a security sign-off.

Commit `1fa2905a` reported an API lib typecheck, 20 settlement tests, and 2 HTTP tests, with a sanitized dependency. Independent review then found a cross-process double-insert payout and loss of the newest 50 backlog rows. That repair is in progress. The host is undeployed.

The model checks these fields:

- The service persists the signed payout transaction before broadcast.
- The key that signs the payout is the round's `operator`.
- Ledger status is one of `signed`, `broadcast`, `confirmed`, `reorg`, `review`.
- `alreadyPaid` is true only when Core reports at least 1 confirmation. One confirmation does not by itself require the flag to be true.
- `amount_koinu` is an integer. `amount_doge` is a decimal string equal to `amount_koinu / 100000000`, not a JSON number.

A local ledger row is not an exactly-once payment. After a crash the signed transaction has to be recovered, and the payment counts when the chain confirms it. A reorganization removes that confirmation. Host settlement is not atomic with the inscription protocol.

---

## 12. Security Considerations

### 12.1 Block Hash Manipulation

The draw is seeded from `block_hash`, which miners can influence to a small degree (by discarding blocks). With a prize pool significantly smaller than the Dogecoin block reward, manipulation incentive is negligible. Large pools SHOULD use a delayed draw (higher `draw_block_offset`) to reduce this risk.

### 12.2 Front-Running Draw Inscription

Because anyone can inscribe the `draw` operation after `draw_block` is confirmed, and the `drawn_picks` must exactly match the algorithm output, there is no benefit to front-running the draw inscription. Incorrect draws are rejected; correct draws have identical output regardless of who inscribes them.

### 12.3 Ticket Flooding

Operators SHOULD set `max_tickets` to prevent a single actor from buying all tickets. The closest-signature mechanic limits but does not eliminate the advantage of buying many tickets.

### 12.4 Sybil Tickets

Multiple tickets from one address are allowed. Operators MAY add a Ð𝕏 reputation gate in the launch inscription (field: `reputation_gate`) using the same tier values as ÐLaunch and ÐFund.

### 12.5 Payment Verification

Indexers MUST verify that the ticket's inscription transaction contains one output of exactly `ticket_price` koinu to `operator` (Section 5.2). A matching inscription ID without that output is not a valid ticket.

### 12.6 Reorganizations

Rounds, tickets, draws and claims are indexer state derived from blocks. On a reorganization an indexer MUST roll back every change made in the disconnected blocks (ticket counts, draw results, winner and claim status) and re-apply the new blocks. A draw whose `draw_block` is reorganized out MUST be re-validated against the new chain's hash at that height.

### 12.7 Payout Custody

The prize DOGE is held by the round's `operator` until that operator sends it. Nothing on-chain forces payment. A `claim` inscription does not move DOGE. Host settlement is a separate service and is not atomic with these inscriptions.

An automatic host MUST pay the current holder under §12.9. It MUST publish the payout transaction once sent, and it SHOULD keep the pot in a wallet separate from any other bankroll. A `claim` is not required before that send.

A local payout ledger does not by itself prove the winner was paid. The send counts when it is confirmed on the chain the indexer follows. A reorganization removes that confirmation (Section 12.6).

### 12.8 Unclaimed Prize Transparency

The `unclaimed_address` is committed in the launch inscription and is publicly readable. Any player can read, before buying a ticket, the address named for an unclaimed prize. The inscription does not create the send.

---

### 12.9 Automatic holder payout (owner decision)

Jon decided: once the round is drawn, ÐLotto pays the **current holder** of the winning ticket automatically. No claim step is required to get paid.

The payee is the holder of the winning ticket inscription at a payout snapshot taken only after the draw is final. Finality is `tip - draw_block + 1` confirmations on the chain the indexer follows. The default depth is **6 confirmations**. That default is a host safety rule, not an inscription-validity rule. A host MAY set a greater depth. A depth below 1 is invalid and the host MUST NOT sign or send. command.dog's unset default is 6, via `COMMAND_DOG_LOTTO_DRAW_FINALITY` (an unparsable value fails closed).

Before that snapshot, a transfer of the winning ticket changes the payee to the new holder. After the host has signed a payout, a later transfer does not replace that transaction. `mint_owner_address` is never a payee. A `claim` inscription MUST NOT be required and MUST NOT redirect payment.

If the holder is unknown or invalid, the winner share stays **reserved for that ticket**. It does not expire. It is paid by this same path once the holder is cleanly readable and the draw is still final. It MUST NOT be sent to the mint-time owner, to `unclaimed_address`, to the house, or to a later round.

If the winning ticket is burned, that prize is forfeit. It rolls to the next round of the same lotto (Section 12.10). It is not held for a substitute payee.

Indexer status may still show `winner` before a claim and `claimed` / round `settled` after an optional claim. Those labels are not payment.

### 12.10 Same-lotto rollover (owner decision)

Jon decided the destination of every koinu that is not paid to a readable holder. The destination is a function of indexer fields. There is no operator choice and no admin override.

**Series.** `series_key` is the round's `operator` (trimmed, case-sensitive) plus a product label. The product is `pup` for grid 10 pick 3, `blaze` for grid 20 pick 4, `dmoon` when `game` is `dmoon` or the grid is 28×13, `dogemax` when `game` is `dogemax` or the grid is 52×7, `69420` when `game` is `69420` or the grid is 420×69, and otherwise `custom:{game}:{grid}:{pick}` with `game` lowercased. An empty operator is not a series. An `invalid` round is not a member.

**Order.** Members of one series sort by `launch_height`, then `round_id`. The next round is the following member. A later launch is the next round even when its `round_id` sorts earlier.

**Final.** A round exports only after its draw is indexed and final under the same confirmation rule as §12.9. The indexer publishes the credit at the default depth of 6. A host that sets a greater depth recomputes before it pays and does not pay early. A depth below 1 still fails closed.

**Pot.** `ticket_pool` is the Section 11 aggregate floor. It does not include a previous round, so `previous_round_rollover_credited` stays false. `pot = ticket_pool + incoming`. `winner_share = floor(pot × (100 − rollover_pct) / 100)`. `rollover_share = floor(pot × rollover_pct / 100)`. Dust is `pot − winner_share − rollover_share`.

**Export, once final:**

- No winning ticket (`winning_ticket_status` `none`, or a zero pool): the whole pot, including dust and any incoming credit, rolls forward.
- Winning ticket `burned`: the whole pot rolls forward. Nobody is paid.
- Winning ticket `winner` or `claimed` with a readable holder: the holder is paid `winner_share` by the §12.9 path. `rollover_share` rolls forward. Dust is not given a destination.
- Winning ticket `winner` or `claimed` with an unknown or invalid holder: `winner_share` stays reserved for that ticket. It has no expiry. It is not rolled and not swept. `rollover_share` rolls forward. When the holder later reads cleanly, §12.9 pays the reserved share. A signed payout is not replaced.
- Overflow, or a ticket pool that disagrees with the floor: that round neither absorbs nor exports. The carry skips it. Nothing is paid.

**No next round.** The carry stays associated with the series until a later round of that series is indexed. It is held, not swept, and not sent to the house or to `unclaimed_address`.

**Window.** Dogex's public round list is the newest 10,000 rounds. If `raw_total` is larger, incoming from an older round is not invented and is not swept. A round that is inside the window still exports its own pot to the next visible round of its series.

**Frozen payout.** A signed payout amount is not rewritten. Any later increase in that round's winner share stays on the series carry. It is not a second payment.

The Python checker recomputes `vectors/rollover.json`. It does not execute command.dog or a chain payout, and it is not a security sign-off.

## 13. Unresolved decisions

The following remain open. An indexer choice or a host ledger is not a consensus rule, and this section does not add a send.

1. **Rollover destination.** Decided in Section 12.10. The next round is the same series. The house is not a destination. `prize_pool_koinu` still omits the credit (`previous_round_rollover_credited` stays false).
2. **Held and unclaimed funds.** Decided in Section 12.10. Unknown or invalid holders stay reserved for that ticket. Burned winners and unwon pots roll forward. `unclaimed_address` is not a payee. A missing claim is not a forfeit.
3. **Burn timing.** §5.5 allows a burn once the round is not `open`. Section 10 allows it after settlement. Both sentences remain. This spec does not pick one. This remains an open owner decision.
4. **Unenforced signals.** Virtual Burners League picks, ÐSig auto-entries, `dsig_price`, hardware premium fields, and the behavior of `reputation_gate` when an address has no tier are unresolved. The adapter flags for those features are false. Publishing them as enforced features is unsupported.
5. **Sequence assignment.** Tie-break baseline remains the lower inscription number (§6.2). How a sequence number is assigned inside a block or transaction, and whether two indexers may order providers differently, is unresolved.

### 13.1 Historical indexer eligibility — owner decision, not a reindex order

Dogex PR 25 contains three eligibility differences from the indexer that preceded commit `df5879d1197afb4440d44e29cda6532227244d89`. Applying them to an existing index changes which rounds and tickets are stored. The owner has not approved that migration. This spec does not order a reindex and does not declare an existing index's history invalid.

1. **`main_event` allowlist.** §5.1 remains the baseline: the field defaults to false, a host string is a label, and an indexer a dApp trusts SHOULD limit official rounds to that dApp's published operator addresses. The undeployed indexer instead grants the official slot only when the launch says `main_event: true` and the operator is on `DOGEX_DLOTTO_MAIN_EVENT_OPERATORS`. An unset or empty list grants the slot to nobody. The previous indexer could infer the flag from `host`. The owner has not chosen which rule a reindex uses.
2. **Open height at or after the draw.** The previous indexer rewrote that open height to the launch height and stored the round as `open`. PR 25 does not store the launch (event `dlotto.round_rejected`, reason `invalid_schedule`). This spec does not choose rewrite or reject.
3. **Exact ticket output.** §5.2 already requires one output of exactly `ticket_price` to `operator`. The previous indexer could accept a sum of operator outputs, a zero price, or a configured tip slice in place of the full price. A reindex under §5.2 would drop those tickets from the eligible set. Exact-price tickets stay. The owner has not approved that migration. The inscription rule is unchanged.

`dsig_gateway`, `hardware_premium`, `pop_gate`, `device_multiplier`, `reputation_gate`, `burners_league`, and `dsig_price` may appear on a launch as signals. The recorded HTTP adapter does not enforce them.

---
