# ÐLotto — how this design was chosen

**Status:** Decision record. The fold is [spec.md](spec.md) version 1, activation block 6,475,316. Dogex follows that file. This record is why. A Wesolowski delay proof is not in version 1: the public 60-hash seed is the whole draw, so a missing prover cannot forfeit a ticket or become a second code path.

**Credit:** The carrier and the seed below come from nowon ([@UsaRandom](https://x.com/UsaRandom)). nowon wrote them up as VLOT, a raffle whose entries are `OP_RETURN`s and whose seed is a window of Dogecoin AuxPoW hashes delayed by a verifiable delay function. We kept ÐLotto's game and its DOGE, and we took those two mechanisms.

---

## What we wanted

A Dogecoin lottery any indexer can recompute. Players pick numbers. The closest signature wins, so a table of two to ten players still has a winner. The prize is real DOGE. The rules are public. Nobody should be able to change the winner by editing a database.

The 0.1 draft tried to get there by making each ticket a Doginal the player holds.

## What the 0.1 draft does

[spec.md](spec.md) is that draft. A round, a ticket, a draw, a claim, and a burn are JSON inscriptions with `p: "Ð:LOTTO"`. On Dogecoin an inscription is a P2SH commit and then a reveal in the scriptSig. It is not a Bitcoin witness. There is no witness discount, so every ticket costs a commit transaction, a reveal transaction, and a postage output of 0.001 DOGE.

The player holds that output. The spec pays the current holder of the winning ticket, which means a sale of the ticket before the draw changes the payee. After the round, the holder can spend the ticket to an `OP_RETURN` and the indexer scores a Burners League point.

The draw is one future block hash, `launch_block + draw_block_offset`, passed through SHA-256 and a ChaCha20 Fisher–Yates shuffle. Anyone may inscribe the `draw`. The inscribed picks are checked against the chain. They are not an input.

The prize DOGE is paid to the round's `operator` address inside the ticket transaction. The operator sends the prize later. The spec says this in one sentence because it is the remaining trust: Dogecoin has no covenant that can hold the pot and pay the winner by itself. A claim inscription does not move DOGE.

## Why the ticket was an inscription

The aim was self-custody, as close to trustless as the chain allows. A coin you hold can be gifted or sold without the house. The indexer learns the payee by reading the UTXO set, the same way it learns who owns any other Doginal. Hand someone the ticket and the prize follows the coin. Burning that coin to `OP_RETURN` is a public retirement, and the league was going to count those burns.

That ownership is real. It is ownership of the claim. It is not ownership of the prize. The DOGE still sits on the operator's key until that key signs. Two honest indexers will agree on the holder. They cannot force the send.

## What nowon showed us

nowon's VLOT spec answers a different game with a harder seed.

VLOT entries are short `OP_RETURN`s. A ticket is a row an indexer folds: who signed `vin[0]`, and how many tickets they bought. The player does not receive a coin. The round id is a small integer, so the message fits in Dogecoin's 80-byte carrier.

The seed is not one Dogecoin block hash. Dogecoin's proof of work is scrypt over the 80-byte AuxPoW parent header. VLOT takes 60 of those parent hashes after sales close, checks each one against the block target, and commits to the sequence. A Wesolowski delay proof is then posted in a P2SH commit and reveal, because the proof is about 200 bytes and does not fit in an `OP_RETURN`. Until someone computes that delay, the winner is not known. The size of the pot is capped by how long the delay is, so grinding the window costs more than the pot is worth. If nobody posts a valid proof, VLOT forfeits the charged tickets into the jackpot.

VLOT also mints a ledger token, vDOGE, by burning DOGE, and pays the prize as a balance on that ledger. Redeeming vDOGE back to DOGE is outside that spec.

We read this against the inscription draft and kept a short list.

Taken from nowon:

- An entry that dies at the draw is an `OP_RETURN`, not a coin.
- The buyer is the key that signed `vin[0]`.
- The round id is a short integer, so a pick-set fits in the carrier.
- The seed is a window of AuxPoW parent scrypt hashes, not one display block hash.
- On a large pot, a delay proof can sit on that window, and the pot that depends on the delay can be bounded by it.

Left where nowon had them:

- vDOGE, `vmint`, and `vsend`. An account ledger is a second money, and the door back to DOGE was not specified.
- Forfeit when no proof arrives. A round that eats the tickets because a prover slept is a liveness bug with a prize attached.
- The raffle. VLOT sells a count of identical tickets and draws one. ÐLotto is the number game.

## The question that settled the carrier

If the indexer is what recomputes the draw, and the operator is who sends the DOGE, what is the self-custodied ticket for?

It is for a claim someone can gift or sell before the draw. The payee moves with the coin, and the house cannot quietly pay the original buyer after that. That feature is real. It does not make the prize trustless, and it only earns its UTXO if people actually pass tickets around.

They were not going to. Before the draw nobody knows if the ticket wins, so there is nothing to price and no reason to sell it. After the draw the round is over and the payee is already fixed. A gift is the same empty case: a pick-set for one round that ends in an hour or a week, handed to someone who could have bought their own. The transfer story was a feature we liked. A better carrier and a better seed outrank a feature with no moment in which anyone would use it. Once that is admitted, the inscription is a postage output with no second life.

That output then sits in the wallet as 0.001 DOGE until someone remembers to burn it. Wallets that do not burn fill up with dead tickets. The burn league was the incentive to clean them up, which means the draft mints objects so that a later `OP_RETURN` can destroy them. The `OP_RETURN` was already the right tool. It belongs on the entry, not on the cleanup.

The indexer is not the custodian in either design. A correct indexer only folds the chain. The inscription does not remove that fold. It adds a UTXO the fold has to follow. The `OP_RETURN` is the same fold with nothing left in the wallet.

## Bitcoin's split, and the Dogecoin form

Bitcoin already split this. A unique object you transfer rides a sat, and Casey put that object in the witness because the witness is cheap. A fungible or temporary event does not get an inscription. Runes are an `OP_RETURN` plus amounts on outputs, because an inscription per transfer bloated the chain and an account database is not how Bitcoin tracks coins.

Dogecoin cannot copy the witness half. There is no witness, the standard data carrier is about 80 bytes, dust is 0.001 DOGE, and an inscription is a P2SH commit followed by a reveal. Putting every temporary ticket there is the expensive half of Casey's design with none of the discount.

The covenant half is missing too. Bitcoin's prize, if it were this game, would still need a script that pays the winner without a trusted key. Dogecoin does not have that script. The honest form is an operator-held pot, published in the launch, and a payout anyone can check. A burned-in token with no redemption says the lottery holds no DOGE, and moves the trust into the token.

## The design we are moving to

ÐLotto stays the number game. nowon's carrier and seed replace the inscription entry and the single block hash.

### Game

Players pick numbers. Variants stay: Doge 69/420 (69 of 420), DogeMAX (7 of 52), ÐMOON (13 of 28), and operator customs such as ÐPUP (3 of 10) and BLAZE (4 of 20). A custom grid has to fit its pick-set in the carrier below.

Closest signature stays. The winner is the valid ticket with the most matches against the drawn set. A perfect match is not required. Ties break by chain order: earlier height, then earlier transaction index. A round with no valid ticket has no winner, and the pot rolls to the next round of the same series, as [spec.md](spec.md) §12.10 already says.

### Money

The prize is DOGE. Each buy pays the round's `operator` one output of exactly `ticket_price` koinu in the same transaction as the entry. `tip_pct` stays 0–10, locked at launch. `prize_pct` is the rest. The operator is the custodian. After the draw is final (default six confirmations), the operator pays the buying key. A claim message is not required and cannot redirect the payment.

There is no vDOGE. Burning DOGE to mint a balance the lottery then spends is a second protocol with a worse exit.

### Carrier

Buys and the launch are `OP_RETURN`. One carrier per transaction, the lowest `vout`, push of at most 80 bytes. The magic is this protocol's, so a VLOT message is not a ÐLotto message.

The launch locks the grid, the pick count, the price, the tip, the operator, and the sales window. Its round id is a short integer assigned from chain order, not a 64-character inscription id. That is what makes the ticket fit.

A ticket carries the round id and the picks. A 420-slot grid is a 53-byte bitset. With a 4-byte magic, a 1-byte op, and a 4-byte round id, a 69/420 ticket fits. The picks are a set: `pick_count` distinct numbers in range. The payment output is checked in that same transaction. The buyer, and the payee, is `vin[0]` when that input spends a compressed P2PKH key. Anything else is ignored. One buy transaction, one ticket.

Sales close before the entropy window starts. A buy confirmed inside or after that window is not a ticket.

### Draw

Sales close, then 60 entropy blocks. For each of those blocks the indexer takes the 80-byte AuxPoW parent header and computes scrypt with password and salt equal to that header, `N = 1024`, `r = 1`, `p = 1`, 32-byte output. That is the proof-of-work hash, not the RPC display hash of the Dogecoin header. A block in the window without the AuxPoW version bit, or a hash that misses the target, is a fatal input: the indexer stops rather than inventing entropy. This window is nowon's.

The public seed is SHA-256 over a domain tag, the round id, and those 60 hashes in order. Drawn picks are the Fisher–Yates in [spec.md](spec.md) §7, with this seed in place of `SHA-256(block_hash ‖ round_id)`. The shuffle and the sort stay, so two indexers still produce one canonical set.

A large pot may require a delay proof on top of that seed, posted as a P2SH commit and reveal because the proof does not fit in 80 bytes. The proof is a Wesolowski proof of sequential work, the construction nowon specified. The first valid proof in the reveal window mixes into the seed. Its poster may be paid a small share from the pot. The proof does not choose a different game, and it does not change who bought which picks.

If no valid proof is confirmed by the deadline, the public seed stands. Charged tickets are not forfeited. The round still draws and still pays. A missing prover is a delay this protocol refuses to punish.

A reorg of any entropy block changes the seed. Indexers roll back and replay. Nothing is final until the usual confirmation depth.

The single `draw_block` offset in the 0.1 draft was the weaker form of the same worry. [spec.md](spec.md) §12.1 already says a miner can discard a block, and that a large pot should wait longer. Sixty parent hashes plus an optional delay is that warning turned into the seed. One display hash remains only as the history of the 0.1 draft.

### Pot size and the delay

nowon's ceiling exists so a pot cannot grow past the cost of influencing the seed. We keep the principle. A round whose seed is the public window publishes a ceiling. A round that mixes in a delay proof may raise that ceiling with the delay. The numeric table and the retarget of the delay are nowon's, and they get copied into [spec.md](spec.md) when this record is folded in, as ÐLotto constants with his credit. They are not re-tuned here.

### What we do not do

- We do not inscribe the entry. A Doginal minted after the fact can be a receipt or a collectible. It is not the ticket, and holding it does not change the payee.
- We do not pay "the current holder." There is no ticket output to gift or sell. Selling before the draw means selling a ticket that might be worth nothing, and after the draw there is nothing left to sell. The payee is the buying key. A cleaner chain log beats that unused feature.
- We do not score Burners League by minting tickets and asking people to burn them. That was the junk drawer. A league can come back as its own object later. It is not part of buying a ticket.
- We do not keep a JSON inscription path beside the `OP_RETURN` for compatibility. Nothing here has a public userbase on the inscription draft. When the fold happens, the draft's wire is replaced.

### What the 0.1 text is for until then

[spec.md](spec.md), the schemas, and the vectors describe the inscription draft dogex and command.dog already speak. [AUDIT.md](AUDIT.md) is the studio hardening note for that draft. Follow those files to understand the code that is running. Follow this file for the design those programs should move to. Do not implement half of each.

## What two indexers must agree on

Given the same chain, two indexers that follow the folded spec must agree on:

- which launches and buys were valid
- the buying key and the picks on each valid ticket
- the 60 parent hashes and the public seed
- whether a delay proof was valid and in time, and the seed that follows
- the drawn set, the closest ticket, and the tie-break
- the payee, which is that ticket's buying key
- the prize share, the rollover share, and the series the rollover joins

They must not agree by trusting a website. The website can be wrong. The chain fold is the game.

## Still to write when this is folded into spec.md

The byte layout of launch and buy, the domain-separation tags, the delay-proof transaction, the ceiling table, and the retarget. Those constants should be taken from nowon's VLOT with this file's fallback and with closest signature left intact, and the fold should name him in the spec header next to the Doginals community. The 0.1 vectors prove the inscription draft. They will need replacements. They should not be silently reused against the new seed.
