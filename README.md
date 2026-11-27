# ÐLotto — Dog's Chosen Casino

**Canonical public spec:** [github.com/jonheaven/dlotto-spec](https://github.com/jonheaven/dlotto-spec) — MIT. This folder is the studio working copy. The private `dogenals` repo stays private.

**Current draft vs next design.** [spec.md](spec.md) is the 0.1 inscription draft the indexer follows. [DECISIONS.md](DECISIONS.md) is how that draft was weighed against nowon's VLOT notes, and how the next design works.

**Status:** Launch draft  
**Protocol identifier:** `p: "Ð:LOTTO"`  
**Pillar:** DogeTokens (prize pooling) / Cross-pillar (uses OP_RETURN DogeTags for signals)

---

## Overview

ÐLotto records each round, ticket, draw, claim, and burn as a Dogecoin inscription. Any indexer re-derives the drawn numbers and the closest-signature winner from the chain.

Prize DOGE sits at the round's `operator` address. That operator is the custodian of the pot. After the draw is final, the payee is the current holder of the winning ticket (spec §12.9). A `claim` inscription is optional. It does not move DOGE, it is not required for payment, and it does not redirect the payee. A host payout service is a separate program. Its ledger row becomes a payment when the chain confirms the operator's transaction (spec §1, §12.7).

The defining mechanic is **closest signature**: the winner is not the player who matches every drawn pick exactly, but the player whose picks are *closest* to the drawn picks. This makes ÐLotto feel fair even with 2–10 players while still delivering jackpot potential when the pool grows.

**Motto:** *"Dog is God backwards"* — a direct counter to any centralized casino using spiritual branding to grift players.

---

## Game Variants

| Variant | `game` value | Grid | Picks | Feel |
| --- | --- | --- | --- | --- |
| **Doge 69/420** | `"69420"` | 1–420 | 69 unique picks | Weekly cultural flagship |
| **DogeMAX** | `"dogemax"` | 1–52 | 7 unique picks | Daily classic lotto |
| **ÐMOON** | `"dmoon"` | 1–28 | 13 unique picks | Monthly lunar jackpot |
| **Custom** (ÐPUP, BLAZE, …) | `"custom"` | operator | operator | ÐPUP 3/10 ~30 min; BLAZE 4/20 hourly; other branded grids |

All variants use the closest signature mechanic.

---

## Core Rules (v0.1 Hardened)

1. **Atomic Mint + Payment** — Ticket inscription and DOGE payment are in the same transaction. A ticket without its payment output is invalid.
2. **Immutable Tips** — The operator commits a `tip_pct` (0–10%) at round `launch`. Tips are transparent and fixed for the life of the round.
3. **Closest Signature Wins** — Winner = player with the maximum number of matching picks vs. the drawn set. Ties broken by inscription number (lower number = earlier inscription = wins).
4. **Prize share** — `prize_pct` of each ticket price is the prize share. `rollover_pct` of that share, an unwon pot, and a burned winner's prize roll to the next round of the same lotto (spec §12.10). They are not sent to the house. If that round does not exist yet, the koinu is carried until it launches.
5. **Held funds** — An unknown or invalid holder keeps that ticket's winner share with no expiry. It is paid when the holder is readable. A burned ticket is a forfeit into the next round, not a substitute payee. `unclaimed_address` is not a payee. A missing claim does not forfeit the prize.
6. **Burners League** — An eligible burn earns 1 Burn Point. 10 Burn Points = 1 entry in the monthly Burners League bonus draw. The recorded Dogex adapter does not enforce that bonus (spec §11, §13).
7. **Custodial pot** — Ticket payment is one output of exactly `ticket_price` to `operator`. Payment, when the host sends it, goes to the current holder after draw finality (default 6 confirmations of `draw_block`). A claim does not move DOGE.

---

## Operations

| Operation | `op` value | Who inscribes | When |
| --- | --- | --- | --- |
| `launch` | `"launch"` | Operator | Opens a new round and locks all parameters |
| `ticket` | `"ticket"` | Player | Purchases a ticket; tx must include DOGE payment output |
| `draw` | `"draw"` | Anyone | After `draw_block` is confirmed; derives drawn picks from block hash |
| `claim` | `"claim"` | Winning ticket's holder | Optional record of the win. Not required for payment and does not redirect it. Does not move DOGE |
| `burn` | `"burn"` or spend ticket UTXO to `OP_RETURN` | Holder | After draw; 1 Burn Point. OP_RETURN removes it from circulating supply. |

---

## Quick Example

```json
{
  "p": "Ð:LOTTO",
  "op": "ticket",
  "game": "69420",
  "round_id": "abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890i0",
  "picks": [1, 7, 13, 42, 69, 100, 137, 200, 250, 300, 350, 400, 420]
}
```

(Abbreviated — full 69-pick array required for Doge 69/420.)

---

## Documentation

| File | Contents |
| --- | --- |
| [spec.md](spec.md) | Normative specification for the 0.1 inscription draft — all rules, algorithms, and indexer requirements |
| [DECISIONS.md](DECISIONS.md) | Why the next draft drops inscription tickets, and the carrier and seed it takes from nowon (@UsaRandom) |
| [schemas/](schemas/) | JSON Schemas for each operation |
| [vectors/conformance.json](vectors/conformance.json) | Structural vectors. Pass vectors are also checked for pick count, price, and draw derivation |
| [vectors/semantic.json](vectors/semantic.json) | Cases a shape schema accepts and the rules reject, including a 7-pick 69420 ticket |
| [vectors/draw.json](vectors/draw.json) | Seven Section 7 draw vectors, executed by [vectors/check_dlotto.py](vectors/check_dlotto.py) |
| [vectors/dogex_api/](vectors/dogex_api/manifest.json) | Undeployed Dogex round-summary fixtures (PR 25, `e5b0c0ee`). Not a winner proof |
| [examples/](examples/) | Valid operation examples, including a Section 7 draw |

---

*Normative text is in [spec.md](spec.md). This README is informational.*
