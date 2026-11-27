# ÐLotto — Dog's Chosen Casino

**Canonical public spec:** [github.com/jonheaven/dlotto-spec](https://github.com/jonheaven/dlotto-spec) — MIT. This folder is the studio working copy. The private `dogenals` repo stays private.

**Current protocol.** [spec.md](spec.md) version 1, from block 6,475,316. Entries are `OP_RETURN` (`DLOT`). The payee is the buying key. [DECISIONS.md](DECISIONS.md) is why the inscription draft was dropped. The schemas and vectors in this folder are that abandoned draft. They are not version 1.

**Status:** Launch draft, hardened  
**Wire:** `DLOT` version `0x01`  
**Pillar:** DogeTokens (prize pooling)

---

## Overview

From block 6,475,316 a round and a ticket are `OP_RETURN` payloads with magic `DLOT`. Any indexer re-derives the drawn numbers from 60 AuxPoW parent hashes and the closest-signature winner from the chain. Inscriptions before that height are not tickets.

Prize DOGE sits at the round's `operator` address. That operator is the custodian of the pot. After the draw height has 6 confirmations, the payee is the key that signed the buy (spec §8). There is no claim and no ticket coin.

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

## Core Rules (version 1)

1. **Atomic buy** — The `OP_RETURN` ticket and one output of exactly `ticket_price` to `operator` are the same transaction.
2. **Immutable tip** — `tip_pct` is 0–10, locked at launch. Prize percent is the rest.
3. **Closest signature** — Highest match count wins. Ties break by earlier block, then earlier transaction.
4. **Rollover** — `rollover_pct` of the prize pool, and an unwon pot, wait for the next round with the same operator and game. They are not sent to the house.
5. **Payee** — The buying key. Not a later holder.
6. **Seed** — 60 AuxPoW parent scrypt hashes after sales close. No delay proof in this version.
7. **No ticket coin** — Nothing to gift, sell, or burn. Burners League is not in this version.

---

## Operations

| Operation | Op byte | Who signs `vin[0]` | When |
| --- | --- | --- | --- |
| Launch | `0x01` | Operator | Opens the round. 43-byte payload |
| Ticket | `0x02` | Player | During `sales_blocks`. Payload is the round id plus the pick bitset. Same tx pays `operator` |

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
| [spec.md](spec.md) | Version 1 normative spec — `DLOT` wire, AuxPoW seed, closest signature |
| [DECISIONS.md](DECISIONS.md) | Why the next draft drops inscription tickets, and the carrier and seed it takes from nowon (@UsaRandom) |
| [schemas/](schemas/) | Abandoned inscription-draft JSON schemas |
| [vectors/conformance.json](vectors/conformance.json) | Structural vectors. Pass vectors are also checked for pick count, price, and draw derivation |
| [vectors/semantic.json](vectors/semantic.json) | Cases a shape schema accepts and the rules reject, including a 7-pick 69420 ticket |
| [vectors/draw.json](vectors/draw.json) | Seven Section 7 draw vectors, executed by [vectors/check_dlotto.py](vectors/check_dlotto.py) |
| [vectors/dogex_api/](vectors/dogex_api/manifest.json) | Undeployed Dogex round-summary fixtures (PR 25, `e5b0c0ee`). Not a winner proof |
| [examples/](examples/) | Valid operation examples, including a Section 7 draw |

---

*Normative text is in [spec.md](spec.md). This README is informational.*
