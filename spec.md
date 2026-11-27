# ÐLotto Protocol Specification

**Protocol:** ÐLotto — Dog's Chosen Casino  
**Wire magic:** `DLOT` (`44 4c 4f 54`)  
**Version:** 1  
**Status:** Launch draft, hardened  
**Activation:** block **6,475,316** inclusive (mainnet tip when this draft was cut). Earlier ÐLotto inscriptions are not part of this protocol.  
**Authors:** Doginals Community. The carrier and the AuxPoW entropy window are from nowon ([@UsaRandom](https://x.com/UsaRandom)), adapted from his VLOT notes. See [DECISIONS.md](DECISIONS.md).

Normative requirements use **MUST**, **MUST NOT**, **SHOULD**, and **MAY** per RFC 2119.

This version has one draw. It is the public seed in §7. A Wesolowski delay proof is not an opcode, not a second seed, and not a way to forfeit tickets. nowon's delay and pot ceiling stay recorded in [DECISIONS.md](DECISIONS.md) and are not consensus here.

---

## 1. What this is

Players pick numbers. The closest signature wins, so a small table still has a winner. The prize is DOGE. Any indexer that follows this text on the same chain computes the same tickets, the same draw, and the same payee.

**Custody is not trustless.** Each buy pays the round's `operator`. That key holds the pot and later pays the buying key. Dogecoin has no covenant that can do that send itself. A missing message does not forfeit the prize and cannot redirect it.

The entry is an `OP_RETURN`, not a Doginal. A ticket that dies at the draw is not a coin. Gifting or selling it before the draw was considered and dropped: before the draw the ticket has no price, and after the draw there is nothing left to sell. See [DECISIONS.md](DECISIONS.md).

---

## 2. Activation and abandonment

On mainnet, indexers MUST ignore every ÐLotto message confirmed before height 6,475,316. They MUST NOT index a `p: "Ð:LOTTO"` inscription at any height. Those objects are not tickets, not rounds, and not draws. Burners League is not part of this version.

Test networks MAY use a different activation height. The wire does not change.

---

## 3. Carrier

The carrier is the lowest-`vout` output whose script is `OP_RETURN` plus one push of at most 80 bytes. Later `OP_RETURN` outputs in the same transaction MUST be ignored. A push that does not start with `DLOT` is not ÐLotto.

| Offset | Size | Field |
| --- | --- | --- |
| 0 | 4 | Magic `DLOT` |
| 4 | 1 | Op: `0x01` launch, `0x02` ticket |
| 5 | 1 | Version `0x01` |

Any other op or version: the transaction is not a ÐLotto state change. A payload that is the right op and the wrong length is not a state change. The buyer of a ticket, and the signer of a launch, is `vin[0]` when its scriptSig is exactly two pushes, a signature and a 33-byte compressed pubkey, and no witness. Anyone else: ignore the op.

Integers on the wire are unsigned little-endian.

---

## 4. Games

| `game` byte | Name | `grid_size` | `pick_count` |
| --- | --- | --- | --- |
| `0x01` | `69420` | 420 | 69 |
| `0x02` | `dogemax` | 52 | 7 |
| `0x03` | `dmoon` | 28 | 13 |
| `0x04` | `custom` | on the wire | on the wire |

For `0x01`–`0x03` the wire grid and pick count MUST equal the table. For `0x04`, `pick_count` MUST be at least 1, `grid_size` MUST be at least `pick_count × 2`, and `grid_size` MUST be at most 420. Numbers are 1 through `grid_size`.

---

## 5. Launch (`0x01`)

Exactly 43 bytes:

| Offset | Size | Field |
| --- | --- | --- |
| 0 | 6 | Magic, op `0x01`, version `0x01` |
| 6 | 1 | `game` |
| 7 | 2 | `grid_size` |
| 9 | 1 | `pick_count` |
| 10 | 8 | `ticket_price` in koinu, at least 100,000,000 |
| 18 | 1 | `tip_pct`, 0 through 10. Prize percent is `100 − tip_pct` |
| 19 | 1 | `rollover_pct`, 0 through 80 |
| 20 | 21 | Operator: `0x00` ‖ hash160 for P2PKH, or `0x01` ‖ hash160 for P2SH |
| 41 | 2 | `sales_blocks`, at least 1 |

The round id is the first 8 bytes of the launch transaction's consensus txid (internal byte order, not the reversed RPC hex). On the wire and in APIs those 8 bytes are 16 lowercase hex characters. Equivalently, they are the last 16 hex characters of the RPC txid. A later launch with the same 8 bytes MUST be ignored.

Sales are open at heights `launch_height ≤ h < launch_height + sales_blocks`. The draw height is `launch_height + sales_blocks + 59`. Parameters are fixed once the launch is confirmed.

---

## 6. Ticket (`0x02`)

| Offset | Size | Field |
| --- | --- | --- |
| 0 | 6 | Magic, op `0x02`, version `0x01` |
| 6 | 8 | Round id, the 8 consensus bytes from §5 |
| 14 | `ceil(grid_size / 8)` | Pick bitset. Bit `(n − 1)`, little-endian inside each byte (bit 0 of byte 0 is number 1), means number `n` is picked |

The payload ends at the bitset. No trailing bytes. The number of set bits MUST equal `pick_count`. Set bits MUST fall inside the grid.

The same transaction MUST contain one output of exactly `ticket_price` koinu to the operator. A sum of smaller outputs is not that output. `tip_pct` is not a second output. One transaction, one ticket. A second ÐLotto carrier in the transaction is ignored with the rest of the higher outputs.

The ticket is valid only while sales are open for that round, the round exists, and the round is not yet drawn. The payee is the buying key from §3. There is no holder, no transfer, and no claim.

---

## 7. Draw

Entropy is the 60 blocks beginning at `launch_height + sales_blocks` and ending at the draw height in §5. For each of those blocks the indexer takes the 80-byte AuxPoW parent header and computes scrypt with password and salt equal to that header, `N = 1024`, `r = 1`, `p = 1`, and a 32-byte output. That is the parent proof-of-work hash, not the RPC display hash of the Dogecoin header. A block in the window with no AuxPoW parent does not yield a seed. The round stays open. The indexer of other protocols does not stop.

```
TAG  = ASCII "dlotto/1/seed"          # 13 bytes, no terminator
seed = SHA-256(TAG ‖ round_id_8 ‖ P_0 ‖ P_1 ‖ … ‖ P_59)
```

`P_i` is the 32-byte scrypt output in block order. Drawn picks are Fisher–Yates from that 32-byte seed:

```
ChaCha20 (RFC 8439): key = seed, 96-bit nonce = 0, counter = 0
pool = [1, 2, …, grid_size]
for i in 0 .. pick_count-1:
    rand = next 8 keystream bytes, big-endian
    j = rand % (grid_size - i)
    swap pool[j] and pool[grid_size - 1 - i]
drawn = sort(pool[grid_size - pick_count : grid_size])
```

The modulo bias is left as it is. Indexers MUST NOT "fix" it. No draw transaction is required. The draw exists when the last entropy block is confirmed and every parent hash in the window is known. A reorg of any of those blocks recomputes the seed.

---

## 8. Winner and money

`match_count` is the size of the intersection of the ticket's numbers and the drawn set. The winner is the valid ticket with the highest `match_count`. Ties break by earlier block height, then earlier transaction index in that block. A round with no valid ticket has no winner.

For each valid ticket, `prize_pct` percent of `ticket_price` is the prize share and `tip_pct` percent is the operator's tip, accounted inside the same output. The prize pool is the sum of the prize shares, floored once:

```
pool          = floor(ticket_price × valid_tickets × prize_pct / 100)
winner_share  = floor(pool × (100 − rollover_pct) / 100)
rollover_share = floor(pool × rollover_pct / 100)
```

Integer koinu, floor division. The operator pays `winner_share` to the buying key after the draw height has 6 confirmations. A host MAY wait longer. It MUST NOT pay before 1 confirmation. `rollover_share` is carried to the next round with the same operator and the same game byte, in launch-height order, then round id. If that round does not exist yet, the koinu waits. It is not paid to the house. An unwon pot, including dust, rolls the same way.

---

## 9. What indexers agree on

Given one chain, two indexers MUST agree on the valid launches, the valid tickets and their buying keys and picks, the 60 parent hashes, the seed, the drawn set, the winner, the payee, and the prize and rollover shares. They MUST NOT treat a website as that answer.

Reference parser and draw: `dogex` `src/dlotto_wire.rs`.
