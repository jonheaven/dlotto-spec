#!/usr/bin/env python3
"""ÐLotto model conformance. Standard library only.

    python3 spec/protocols/dlotto/vectors/check_dlotto.py

Recomputes Section 7 draw vectors, inscription rules a shape schema cannot
express, and the published Dogex / command.dog JSON models. It does not
execute dogex, command.dog Rust, an HTTP handler, or a payout worker, and it
does not close a financial race. A pass is not a security sign-off.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
DLOTTO = HERE.parent
SPEC_ROOT = DLOTTO.parents[1]

GAME_GRIDS = {
    "69420": (420, 69),
    "dogemax": (52, 7),
    "dmoon": (28, 13),
}
U64_MAX = 2**64 - 1
FALSE_FLAGS = (
    "claim_moves_doge",
    "dsig_gateway_enforced",
    "hardware_premium_enforced",
    "reputation_gate_enforced",
    "burners_league_enforced",
    "previous_round_rollover_credited",
    "unclaimed_transfer_executed",
)
AMOUNT_KEYS = (
    "prize_pool_koinu",
    "winner_payout_koinu",
    "ticket_revenue_koinu",
    "rollover_amount_koinu",
    "rounding_remainder_koinu",
)
REQUIRED_SEMANTIC_FAILS = {
    "ticket-69420-seven-picks",
    "ticket-dmoon-short",
    "draw-five-wrong-picks",
    "draw-right-count-wrong-values",
    "draw-height-not-equal",
    "launch-tip-prize-sum",
    "launch-offset-below-30",
    "launch-custom-grid-too-small",
}
SCHEMA_FN = Callable[[dict[str, Any], Any], list[str]]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_draw_module():
    path = HERE / "draw_vectors.py"
    spec = importlib.util.spec_from_file_location("dlotto_draw_vectors", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def prize_math(ticket_price: int, valid_tickets: int, prize_pct: int, rollover_pct: int) -> dict[str, Any]:
    """Dogex adapter integer summary. Not a consensus routing rule.

    Matches dogex `prize_math` at e5b0c0ee: u128 product, then the result is
    kept only when it fits in u64. Overflow omits the payout figures.
    """
    prize_pct = min(prize_pct, 100)
    rollover_pct = min(rollover_pct, 100)
    revenue = ticket_price * valid_tickets
    pool = revenue * prize_pct // 100
    winner = pool * (100 - rollover_pct) // 100
    rollover_amt = pool * rollover_pct // 100
    remainder = pool - winner - rollover_amt

    def fit(value: int) -> int | None:
        if 0 <= value <= U64_MAX:
            return value
        return None

    pool_u = fit(pool)
    winner_u = fit(winner)
    return {
        "ticket_revenue_koinu": fit(revenue),
        "prize_pool_koinu": pool_u,
        "winner_payout_koinu": winner_u,
        "rollover_amount_koinu": fit(rollover_amt),
        "rounding_remainder_koinu": fit(remainder),
        "overflow": pool_u is None or winner_u is None,
    }


def picks_ok(picks: Any, grid: int, count: int) -> bool:
    if not isinstance(picks, list) or len(picks) != count:
        return False
    if any(not _is_int(item) for item in picks):
        return False
    if len(set(picks)) != len(picks):
        return False
    return all(1 <= item <= grid for item in picks)


def launch_errors(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    needed = ("ticket_price", "tip_pct", "prize_pct", "draw_block_offset")
    if any(not _is_int(payload.get(key)) for key in needed):
        return ["integers"]
    tip = payload["tip_pct"]
    prize = payload["prize_pct"]
    if tip + prize != 100:
        errors.append("tip_prize_sum")
    if not (0 <= tip <= 10 and 90 <= prize <= 100):
        errors.append("pct_range")
    if payload["ticket_price"] < 100_000_000:
        errors.append("ticket_price")
    if payload["draw_block_offset"] < 30:
        errors.append("draw_block_offset")
    if "rollover_pct" in payload:
        rollover = payload["rollover_pct"]
        if not _is_int(rollover) or not (0 <= rollover <= 80):
            errors.append("rollover_pct")
    game = payload.get("game")
    if game == "custom":
        grid = payload.get("grid_size")
        count = payload.get("pick_count")
        if not _is_int(grid) or not _is_int(count) or count < 1 or grid < count * 2:
            errors.append("custom_grid")
    elif game not in GAME_GRIDS:
        errors.append("game")
    operator = payload.get("operator")
    if not isinstance(operator, str) or not (26 <= len(operator) <= 62):
        errors.append("operator")
    return errors


def ticket_errors(payload: dict[str, Any], rules: dict[str, Any] | None = None) -> list[str]:
    rules = rules or {}
    game = payload.get("game")
    if game in GAME_GRIDS:
        grid, count = GAME_GRIDS[game]
    elif game == "custom":
        grid = rules.get("grid_size")
        count = rules.get("pick_count")
        if not _is_int(grid) or not _is_int(count):
            return ["custom_grid"]
    else:
        return ["game"]
    if not picks_ok(payload.get("picks"), grid, count):
        return ["picks"]
    return []


def draw_errors(payload: dict[str, Any], rules: dict[str, Any], derive) -> list[str]:
    errors: list[str] = []
    grid = rules.get("grid_size")
    count = rules.get("pick_count")
    if not _is_int(grid) or not _is_int(count):
        return ["grid"]
    block_hash = payload.get("block_hash")
    round_id = payload.get("round_id")
    if not isinstance(block_hash, str) or not isinstance(round_id, str):
        return ["seed"]
    try:
        got = derive(block_hash, round_id, grid, count)
    except Exception as exc:  # noqa: BLE001 - surface derivation failures
        return [f"derive:{exc}"]
    if got != payload.get("drawn_picks"):
        errors.append("drawn_picks")
    if "launch_block" in rules or "draw_block_offset" in rules:
        launch = rules.get("launch_block")
        offset = rules.get("draw_block_offset")
        if not _is_int(launch) or not _is_int(offset):
            errors.append("draw_block")
        elif payload.get("draw_block") != launch + offset:
            errors.append("draw_block")
    return errors


def _case_errors(kind: str, payload: dict[str, Any], rules: dict[str, Any], derive) -> list[str]:
    if kind == "launch":
        return launch_errors(payload)
    if kind == "ticket":
        return ticket_errors(payload, rules)
    if kind == "draw":
        return draw_errors(payload, rules, derive)
    return [f"unknown kind {kind}"]


def check_draw_vectors(draw, errors: list[str], log: list[str]) -> None:
    draw._rfc8439_selftest()
    log.append("RFC 8439 ChaCha20 self-test passed")
    document = _load_json(HERE / "draw.json")
    file_vectors = document["vectors"]
    fresh = draw.vectors()
    if len(file_vectors) != 7 or len(fresh) != 7:
        errors.append(f"draw.json has {len(file_vectors)} vectors; generator has {len(fresh)}; expected 7")
    by_name = {item["name"]: item for item in fresh}
    for vector in file_vectors:
        got = draw.derive_drawn_picks(
            vector["block_hash"], vector["round_id"], vector["grid_size"], vector["pick_count"]
        )
        if got != vector["drawn_picks"]:
            errors.append(f"draw.json {vector['name']} does not match Section 7")
        generated = by_name.get(vector["name"])
        if generated is None or generated["drawn_picks"] != vector["drawn_picks"]:
            errors.append(f"draw.json {vector['name']} drifted from draw_vectors.py")
    tampered = json.loads(json.dumps(file_vectors[0]))
    tampered["drawn_picks"] = list(tampered["drawn_picks"])
    tampered["drawn_picks"][-1] = 1 if tampered["drawn_picks"][-1] != 1 else 2
    got = draw.derive_drawn_picks(
        tampered["block_hash"], tampered["round_id"], tampered["grid_size"], tampered["pick_count"]
    )
    if got == tampered["drawn_picks"]:
        errors.append("tampered draw vector was accepted")
    else:
        log.append("tampered draw vector rejected")
    if not any(item.startswith("draw.json") for item in errors):
        log.append(f"draw vectors: {len(file_vectors)}/7 match Section 7")


def check_semantic(draw, errors: list[str], log: list[str]) -> None:
    document = _load_json(HERE / "semantic.json")
    scope = document.get("scope", "")
    if "Not a chain winner proof" not in scope:
        errors.append("semantic.json scope must say it is not a chain winner proof")
    seen_fails: set[str] = set()
    for case in document["cases"]:
        kind = case["kind"]
        rules = {key: case[key] for key in ("grid_size", "pick_count", "launch_block", "draw_block_offset") if key in case}
        got = _case_errors(kind, case["payload"], rules, draw.derive_drawn_picks)
        expect = case["expect"]
        if expect == "fail":
            seen_fails.add(case["id"])
            if got:
                log.append(f"semantic {case['id']}: fail as expected ({', '.join(got)})")
            else:
                errors.append(f"semantic {case['id']} expected fail and was accepted")
        elif expect == "pass":
            if got:
                errors.append(f"semantic {case['id']} expected pass, got {got}")
            else:
                log.append(f"semantic {case['id']}: pass")
        else:
            errors.append(f"semantic {case['id']} has invalid expect")
    missing = REQUIRED_SEMANTIC_FAILS - seen_fails
    if missing:
        errors.append(f"semantic.json dropped required failing cases: {sorted(missing)}")


def check_examples(draw, schema_fn: SCHEMA_FN, errors: list[str], log: list[str]) -> None:
    schemas = {name: _load_json(DLOTTO / "schemas" / f"{name}.json") for name in ("launch", "ticket", "draw")}
    vectors = {item["name"]: item for item in _load_json(HERE / "draw.json")["vectors"]}
    for path in sorted((DLOTTO / "examples").glob("*.json")):
        payload = _load_json(path)
        op = payload.get("op")
        if op not in schemas:
            errors.append(f"examples/{path.name}: unknown op")
            continue
        schema_errors = schema_fn(schemas[op], payload)
        if schema_errors:
            errors.append(f"examples/{path.name}: schema {schema_errors}")
            continue
        if op == "draw":
            match = next(
                (
                    vector
                    for vector in vectors.values()
                    if vector["block_hash"] == payload.get("block_hash")
                    and vector["round_id"] == payload.get("round_id")
                ),
                None,
            )
            if match is None:
                errors.append(f"examples/{path.name}: draw is not tied to a Section 7 vector")
            elif payload.get("drawn_picks") != match["drawn_picks"]:
                errors.append(f"examples/{path.name}: picks are not the Section 7 vector {match['name']}")
            else:
                log.append(f"example {path.name}: matches vector {match['name']}")
            continue
        rules = payload if op == "launch" else {}
        got = _case_errors(op, payload, rules, draw.derive_drawn_picks)
        if got:
            errors.append(f"examples/{path.name}: {got}")
        else:
            log.append(f"example {path.name}: pass")


def check_conformance_passes(draw, errors: list[str], log: list[str]) -> None:
    """Shape-valid 'pass' vectors must also satisfy the semantic rules."""
    for vector in _load_json(HERE / "conformance.json")["vectors"]:
        if vector.get("expect") != "pass":
            continue
        payload = vector["payload"]
        op = payload.get("op")
        if op in {"claim", "burn"}:
            log.append(f"conformance {vector['id']}: shape only (no payout or burn-timing proof)")
            continue
        rules = vector.get("rules") or {}
        if op == "draw" and "grid_size" not in rules:
            errors.append(f"conformance {vector['id']} passes shape with no draw grid")
            continue
        got = _case_errors(op, payload, rules, draw.derive_drawn_picks)
        if got:
            errors.append(f"conformance {vector['id']} expected pass and failed semantics {got}")
        else:
            log.append(f"conformance {vector['id']}: semantics pass")


def _round_of(document: dict[str, Any]) -> dict[str, Any] | None:
    nested = document.get("round")
    if isinstance(nested, dict):
        return nested
    if "status" in document and "ticket_count" in document:
        return document
    return None


def _payee(winner: dict[str, Any]) -> str | None:
    for key in ("holder_address", "owner_address"):
        value = winner.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def check_dogex_api(draw, errors: list[str], log: list[str]) -> None:
    root = HERE / "dogex_api"
    manifest = _load_json(root / "manifest.json")
    scope = manifest.get("scope", "")
    if "Not a chain winner proof" not in scope:
        errors.append("dogex_api manifest must say it is not a chain winner proof")
    if "does not execute" not in scope.lower():
        errors.append("dogex_api manifest must say the Python checker does not execute dogex")
    reported = manifest.get("lib_test_reported", "")
    reported_lower = reported.lower()
    if "26/26" not in reported or "1.14.9" not in reported:
        errors.append("dogex_api manifest must record the Core 1.14.9 regtest 26/26 report")
    if "no prize" not in reported_lower:
        errors.append("dogex_api manifest must record that the regtest sent no prize transaction")
    if "not a security sign-off" not in reported_lower:
        errors.append("dogex_api manifest must refuse a security sign-off")
    if manifest.get("head") != "e5b0c0ee06b8909e9dc8563b84b9ce803b15bc1f":
        errors.append("dogex_api manifest head is not e5b0c0ee")
    guard = _load_json(root / "09-guardrails.json")
    flags = guard.get("api_flags_are_false", {})
    if not flags or any(value is not False for value in flags.values()):
        errors.append("09-guardrails api flags must all be false")
    for name in FALSE_FLAGS:
        if flags.get(name) is not False:
            errors.append(f"09-guardrails missing false flag {name}")
    if "atomic prize payment on claim" not in guard.get("not_implemented", []):
        errors.append("09-guardrails must list atomic prize payment as not implemented")
    if "scalars_be" in json.dumps(guard):
        errors.append("09-guardrails must not store derivation scalars")
    keys = guard["keys"]

    math_cases = [
        (100_000_000, 3, 95, 20, 300_000_000, 285_000_000, 228_000_000, 57_000_000, 0, False),
        (100_000_000, 0, 95, 20, 0, 0, 0, 0, 0, False),
        (1, 1, 100, 50, 1, 1, 0, 0, 1, False),
        (100_000_001, 3, 95, 0, 300_000_003, 285_000_002, 285_000_002, 0, 0, False),
        # rollover 0 still yields a 0 rollover and remainder inside the struct.
        # The published JSON omits every amount key when overflow is true (fixture 06).
        (U64_MAX, 2, 100, 0, None, None, None, 0, 0, True),
    ]
    for price, count, pct, roll, revenue, pool, winner, rollover_amt, remainder, overflow in math_cases:
        got = prize_math(price, count, pct, roll)
        want = {
            "ticket_revenue_koinu": revenue,
            "prize_pool_koinu": pool,
            "winner_payout_koinu": winner,
            "rollover_amount_koinu": rollover_amt,
            "rounding_remainder_koinu": remainder,
            "overflow": overflow,
        }
        if got != want:
            errors.append(f"adapter prize_math({price}, {count}, {pct}, {roll}) {got} != {want}")
    per_ticket = 3 * ((100_000_001 * 95) // 100)
    if per_ticket == prize_math(100_000_001, 3, 95, 0)["prize_pool_koinu"]:
        errors.append("adapter math collapsed to a per-ticket floor; fixtures use the aggregate floor")
    else:
        log.append("adapter prize math: aggregate floor, overflow omits amounts, remainder reported")

    for path in sorted(root.glob("[0-9]*.json")):
        if path.name == "09-guardrails.json":
            continue
        document = _load_json(path)
        round_obj = _round_of(document)
        if round_obj is None:
            errors.append(f"{path.name}: no round object")
            continue
        for flag in FALSE_FLAGS:
            if round_obj.get(flag) is not False:
                errors.append(f"{path.name}: {flag} is not false")
        if round_obj.get("custody") != "operator_pot":
            errors.append(f"{path.name}: custody is not operator_pot")
        count = round_obj.get("ticket_count")
        price = round_obj.get("ticket_price")
        pct = round_obj.get("prize_pct")
        roll = round_obj.get("rollover_pct")
        if not all(_is_int(item) for item in (count, price, pct, roll)):
            errors.append(f"{path.name}: prize inputs are not integers")
            continue
        math = prize_math(price, count, pct, roll)
        if round_obj.get("prize_math_overflow") is not math["overflow"]:
            errors.append(f"{path.name}: prize_math_overflow {round_obj.get('prize_math_overflow')} != {math['overflow']}")
        if math["overflow"]:
            present = [key for key in AMOUNT_KEYS if key in round_obj]
            if present:
                errors.append(f"{path.name}: overflow still has {present}")
            else:
                log.append(f"{path.name}: overflow omits amount fields")
        else:
            for key in AMOUNT_KEYS:
                if round_obj.get(key) != math[key]:
                    errors.append(f"{path.name}: {key} {round_obj.get(key)} != {math[key]}")
        if round_obj.get("valid_ticket_count") != count:
            errors.append(f"{path.name}: valid_ticket_count differs from ticket_count")
        if round_obj.get("rollover_pct_explicit") is False and roll != 0:
            errors.append(f"{path.name}: omitted rollover_pct must be 0")
        launch = round_obj.get("launch_height")
        offset = round_obj.get("draw_block_offset")
        if _is_int(launch) and _is_int(offset) and round_obj.get("draw_block") != launch + offset:
            errors.append(f"{path.name}: draw_block is not launch_height + draw_block_offset")
        if "indexed_ticket_count" in round_obj and round_obj["indexed_ticket_count"] != count:
            indexed_math = prize_math(price, round_obj["indexed_ticket_count"], pct, roll)
            if indexed_math["prize_pool_koinu"] == round_obj.get("prize_pool_koinu"):
                errors.append(f"{path.name}: prize followed indexed_ticket_count")
        if not any(item.startswith(path.name) for item in errors):
            log.append(f"{path.name}: adapter round checks passed")

    open_round = _load_json(root / "01-open-live.json")
    if open_round["phase"] != "live" or open_round["status"] != "open" or open_round["draw_inscription_id"] is not None:
        errors.append("01-open-live: expected status open, phase live, null draw id")
    if open_round["indexed_ticket_count"] == open_round["ticket_count"]:
        errors.append("01-open-live no longer shows indexed_ticket_count distinct from the prize count")
    awaiting = _load_json(root / "02-awaiting-draw.json")
    if not (
        awaiting["status"] == "open"
        and awaiting["phase"] == "awaiting_draw"
        and awaiting["draw_inscription_id"] is None
        and awaiting["chain_tip"] == awaiting["draw_block"]
        and awaiting["sales_open"] is False
    ):
        errors.append("02-awaiting-draw: cutoff shape is wrong")
    empty = _load_json(root / "05-zero-valid-tickets.json")
    if empty["ticket_count"] != 0 or empty["prize_pool_koinu"] != 0 or empty["winner_payout_koinu"] != 0:
        errors.append("05-zero-valid-tickets: zero pool must be present, not omitted")
    burned = _load_json(root / "07-burned-paid-included.json")
    composition = burned["eligible_composition"]
    if composition["ticket_count"] != 2 or composition["burned_paid"] != 1 or composition["active_paid"] != 1:
        errors.append("07-burned-paid-included: burned paid tickets must stay in the count")
    if prize_math(100_000_000, 1, 95, 20)["prize_pool_koinu"] == burned["round"]["prize_pool_koinu"]:
        errors.append("07-burned-paid-included: prize dropped the burned ticket")

    drawn = _load_json(root / "03-drawn-current-holder.json")
    winner = drawn["winner"]
    if drawn["round"]["status"] != "drawn" or winner["status"] != "winner":
        errors.append("03: drawn round must carry ticket status winner")
    if winner["holder_address"] != keys["current_holder"] or winner["owner_address"] != keys["current_holder"]:
        errors.append("03: holder_address and owner_address must both be the live holder")
    if winner["mint_owner_address"] != keys["mint_holder"] or winner["holder_address"] == winner["mint_owner_address"]:
        errors.append("03: mint owner must stay distinct from the live holder")
    unknown = _load_json(root / "04-unknown-holder-null.json")
    unknown_winner = unknown["winner"]
    if unknown_winner["holder_address"] is not None or unknown_winner["owner_address"] is not None:
        errors.append("04: unknown holder must null both holder_address and owner_address")
    if not isinstance(unknown_winner.get("mint_owner_address"), str):
        errors.append("04: mint_owner_address audit field missing")
    if _payee(unknown_winner) is not None:
        errors.append("04: mint_owner_address was accepted as a payee")
    if unknown["round"]["status"] != "drawn" or unknown_winner["status"] != "winner":
        errors.append("04: unknown holder is still a drawn-round winner, not a payment")
    settled = _load_json(root / "08-settled-round-claimed-ticket.json")
    if settled["round"]["status"] != "settled" or settled["winner"]["status"] != "claimed":
        errors.append("08: claim sets round settled and ticket claimed")
    if settled["round"]["claim_moves_doge"] is not False:
        errors.append("08: claim_moves_doge must stay false")

    scenario = drawn["round"]["drawn_picks"]
    derived = draw.derive_drawn_picks(
        drawn["round"]["block_hash"],
        drawn["round"]["round_id"],
        drawn["round"]["grid_size"],
        drawn["round"]["pick_count"],
    )
    if derived == scenario:
        errors.append("API fixture drawn_picks now match Section 7; stop treating them as scenario labels or retie them")
    else:
        log.append("dogex API drawn_picks kept as scenario labels, not Section 7 output")


def _doge_string_ok(text: Any, koinu: int) -> bool:
    if not isinstance(text, str) or any(mark in text for mark in "eE"):
        return False
    try:
        parsed = Decimal(text)
    except InvalidOperation:
        return False
    return parsed == (Decimal(koinu) / Decimal(100_000_000))


def check_commanddog(errors: list[str], log: list[str]) -> None:
    document = _load_json(HERE / "commanddog_payout.json")
    scope = document.get("scope", "")
    if "not an exactly-once payment" not in scope.lower() and "not an exactly-once" not in scope.lower():
        if "exactly-once" not in scope:
            errors.append("commanddog_payout.json must say a ledger row is not an exactly-once payment")
    if "3664dc02" not in scope:
        errors.append("commanddog_payout.json must cite commit 3664dc02")
    lowered_scope = scope.lower()
    if "does not execute" not in lowered_scope:
        errors.append("commanddog_payout.json must say the Python checker does not execute the host")
    if "1fa2905a" not in scope or "double-insert" not in lowered_scope:
        errors.append("commanddog_payout.json must record 1fa2905a and the open double-insert finding")
    if "not a security sign-off" not in lowered_scope:
        errors.append("commanddog_payout.json must refuse a security sign-off")
    if document.get("persist_signed_transaction_before_broadcast") is not True:
        errors.append("command.dog contract dropped persist-before-broadcast")
    if document.get("payout_key_equals_operator") is not True:
        errors.append("command.dog contract dropped payout key equals operator")
    if document.get("alreadyPaid_requires_core_confirmations") != 1:
        errors.append("command.dog contract dropped the 1-confirmation alreadyPaid rule")
    if document.get("claim_required") is not False or document.get("claim_redirects_payment") is not False:
        errors.append("command.dog contract must not require or redirect on a claim")
    if document.get("mint_owner_is_payee") is not False:
        errors.append("command.dog contract must not pay mint_owner")
    if document.get("draw_finality_confirmations_default") != 6:
        errors.append("command.dog contract must default draw finality to 6 confirmations")
    if document.get("unknown_or_invalid_holder") != "reserve_for_ticket":
        errors.append("command.dog contract must reserve an unknown or invalid holder for that ticket")
    if document.get("burned_winner") != "roll_to_next_same_series" or document.get("unwon_pot") != "roll_to_next_same_series":
        errors.append("command.dog contract must roll burned winners and unwon pots to the next same-series round")
    if document.get("held_prize_expires") is not False or document.get("house_receives_rollover") is not False:
        errors.append("command.dog contract must not expire a reserved prize or pay the house")
    if document.get("admin_can_retarget") is not False or document.get("next_round_missing") != "carry_until_launch":
        errors.append("command.dog contract must carry a missing next round and forbid retargeting")
    if document.get("payee") != "current_holder_at_draw_finality":
        errors.append("command.dog contract payee must be the current holder after draw finality")
    statuses = set(document.get("statuses") or [])
    if statuses != {"signed", "broadcast", "confirmed", "reorg", "review"}:
        errors.append(f"command.dog statuses {statuses}")
    for case in document["cases"]:
        problems: list[str] = []
        if case.get("status") not in statuses:
            problems.append("status")
        if case.get("payout_key") != case.get("operator"):
            problems.append("payout_key")
        amount = case.get("amount_koinu")
        if not _is_int(amount):
            problems.append("amount_koinu")
        elif not _doge_string_ok(case.get("amount_doge"), amount):
            problems.append("amount_doge")
        if case.get("alreadyPaid") is True and not (
            _is_int(case.get("confirmations")) and case["confirmations"] >= 1
        ):
            problems.append("alreadyPaid")
        expect = case["expect"]
        if expect == "pass" and problems:
            errors.append(f"command.dog {case['id']} expected pass, got {problems}")
        elif expect == "fail" and not problems:
            errors.append(f"command.dog {case['id']} expected fail and was accepted")
        elif expect == "pass":
            log.append(f"command.dog {case['id']}: pass")
        elif expect == "fail":
            log.append(f"command.dog {case['id']}: fail as expected ({', '.join(problems)})")
        else:
            errors.append(f"command.dog {case['id']} has invalid expect")


def _series_key(operator: str, game: str, grid: int, pick: int) -> str | None:
    operator = operator.strip()
    if not operator:
        return None
    game = game.strip().lower()
    if grid == 10 and pick == 3:
        product = "pup"
    elif grid == 20 and pick == 4:
        product = "blaze"
    elif game == "dmoon" or (grid == 28 and pick == 13):
        product = "dmoon"
    elif game == "dogemax" or (grid == 52 and pick == 7):
        product = "dogemax"
    elif game == "69420" or (grid == 420 and pick == 69):
        product = "69420"
    else:
        product = f"custom:{game}:{grid}:{pick}"
    return f"{operator}|{product}"


def _split_pot(pot: int, rollover_pct: int) -> tuple[int, int, int] | None:
    if rollover_pct > 100:
        return None
    winner = pot * (100 - rollover_pct) // 100
    roll = pot * rollover_pct // 100
    dust = pot - winner - roll
    return winner, roll, dust


def _assign_series(members: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    ordered = [m for m in members if m["fate"] != "excluded" and m["series_key"]]
    ordered.sort(key=lambda m: (m["series_key"], m["launch_height"], m["round_id"]))
    nxt: dict[str, str | None] = {}
    for index, member in enumerate(ordered):
        found = None
        for other in ordered[index + 1 :]:
            if other["series_key"] == member["series_key"]:
                found = other["round_id"]
                break
        nxt[member["round_id"]] = found
    carry: dict[str, int] = {}
    by_round: dict[str, dict[str, Any]] = {}
    for member in ordered:
        incoming = carry.get(member["series_key"], 0)
        fate = member["fate"]
        next_id = nxt[member["round_id"]]
        if fate == "overflow":
            row = {"incoming": 0, "payable": None, "reserve": 0, "rolled": 0, "disposition": "overflow"}
        elif fate == "pending":
            carry[member["series_key"]] = 0
            row = {"incoming": incoming, "payable": None, "reserve": 0, "rolled": 0, "disposition": "awaiting_round"}
        else:
            pot = member["prize_pool_koinu"] + incoming
            split = _split_pot(pot, member["rollover_pct"])
            if split is None:
                row = {"incoming": 0, "payable": None, "reserve": 0, "rolled": 0, "disposition": "overflow"}
            else:
                winner, roll, _dust = split
                if fate in ("unwon", "burned"):
                    carry[member["series_key"]] = pot
                    row = {
                        "incoming": incoming,
                        "payable": None,
                        "reserve": 0,
                        "rolled": pot,
                        "disposition": "rolled_unwon" if fate == "unwon" else "rolled_burned",
                    }
                elif fate == "held":
                    carry[member["series_key"]] = roll
                    row = {
                        "incoming": incoming,
                        "payable": None,
                        "reserve": winner,
                        "rolled": roll,
                        "disposition": "reserved_ticket",
                    }
                elif fate == "payable":
                    paid = member.get("paid_koinu")
                    if paid is None:
                        payable, extra = winner, 0
                    else:
                        payable = min(paid, winner)
                        extra = winner - payable
                    rolled = roll + extra
                    carry[member["series_key"]] = rolled
                    row = {
                        "incoming": incoming,
                        "payable": payable,
                        "reserve": 0,
                        "rolled": rolled,
                        "disposition": "payable",
                    }
                elif fate == "scheduled_only":
                    carry[member["series_key"]] = roll
                    row = {
                        "incoming": incoming,
                        "payable": None,
                        "reserve": 0,
                        "rolled": roll,
                        "disposition": "scheduled_rollover",
                    }
                else:
                    row = {"incoming": 0, "payable": None, "reserve": 0, "rolled": 0, "disposition": "overflow"}
        row["next"] = next_id
        by_round[member["round_id"]] = row
    for member in ordered:
        by_round[member["round_id"]]["carry"] = carry.get(member["series_key"], 0)
    carry = {key: amount for key, amount in carry.items() if amount > 0}
    return by_round, carry


def check_rollover(errors: list[str], log: list[str]) -> None:
    document = _load_json(HERE / "rollover.json")
    for row in document["series_keys"]:
        got = _series_key(row["operator"], row["game"], row["grid_size"], row["pick_count"])
        if got != row["expect"]:
            errors.append(f"rollover series key {row['operator']!r} {got!r} != {row['expect']!r}")
    for case in document["cases"]:
        by_round, carry = _assign_series(case["members"])
        expect = case["expect"]
        if carry != expect["carry"]:
            errors.append(f"rollover {case['id']} carry {carry} != {expect['carry']}")
            continue
        for round_id, row in expect["rounds"].items():
            got = by_round.get(round_id)
            if got != row:
                errors.append(f"rollover {case['id']} {round_id} {got} != {row}")
        if len(by_round) != len(expect["rounds"]):
            errors.append(f"rollover {case['id']} round count")
        if not any(item.startswith(f"rollover {case['id']}") for item in errors):
            log.append(f"rollover {case['id']}: pass")


def check_doc_locks(errors: list[str], log: list[str]) -> None:
    readme = (DLOTTO / "README.md").read_text(encoding="utf-8")
    lowered = readme.lower()
    if "trustless" in lowered or "keeper of the keys" in lowered:
        errors.append("README still describes the pot as trustless or without a key holder")
    audit = (DLOTTO / "AUDIT.md").read_text(encoding="utf-8")
    if "min 60" in audit or "minimum 60" in audit:
        errors.append("AUDIT still states a draw_block_offset minimum of 60")
    draw_schema = _load_json(DLOTTO / "schemas" / "draw.json")
    description = draw_schema["properties"]["draw_block"]["description"]
    if ">=" in description:
        errors.append("draw.json still describes draw_block as a minimum height")
    if "equal" not in description.lower():
        errors.append("draw.json does not describe draw_block as an exact height")
    ticket_schema = _load_json(DLOTTO / "schemas" / "ticket.json")
    if "dmoon" not in ticket_schema["properties"]["game"]["enum"]:
        errors.append("ticket.json game enum omits dmoon")
    spec = (DLOTTO / "spec.md").read_text(encoding="utf-8")
    if "5, 7, 13, 30, 35, 41, 52" not in spec:
        errors.append("spec.md draw example is not the dogemax-7of52 vector")
    if "26/26" not in spec or "1fa2905a" not in spec:
        errors.append("spec.md must record the regtest report and command.dog 1fa2905a")
    if "6 confirmation" not in spec or "COMMAND_DOG_LOTTO_DRAW_FINALITY" not in spec:
        errors.append("spec.md must state the default 6-confirmation draw finality")
    if "not required" not in spec.lower() or "must not redirect" not in spec.lower():
        errors.append("spec.md must say a claim is not required and must not redirect payment")
    if "open owner decision" not in spec.lower():
        errors.append("spec.md must keep the remaining open owner decisions")
    if "12.10" not in spec or "same series" not in spec.lower() and "same-lotto" not in spec.lower():
        errors.append("spec.md must define same-series rollover")
    if "not sent to the house" not in spec.lower() and "never sent to the house" not in spec.lower() and "the house is not a destination" not in spec.lower():
        errors.append("spec.md must keep rollover off the house")
    check_rollover(errors, log)
    if "does not execute" not in spec or "not a security sign-off" not in spec:
        errors.append("spec.md must say the Python checker does not execute the host and is not a security sign-off")
    if not any(item.startswith("README") or item.startswith("AUDIT") or item.startswith("draw.json") for item in errors):
        log.append("doc locks: custody wording, offset 30, exact draw height, dmoon enum")


def collect_errors(schema_fn: SCHEMA_FN | None = None) -> list[str]:
    errors: list[str] = []
    log: list[str] = []
    draw = _load_draw_module()
    check_draw_vectors(draw, errors, log)
    check_semantic(draw, errors, log)
    if schema_fn is not None:
        check_examples(draw, schema_fn, errors, log)
    else:
        errors.append("schema checker was not provided")
    check_conformance_passes(draw, errors, log)
    check_dogex_api(draw, errors, log)
    check_commanddog(errors, log)
    check_doc_locks(errors, log)
    print("ÐLotto executable conformance:")
    for line in log:
        print(f"- {line}")
    if errors:
        print("ÐLotto executable conformance failed:")
        for error in errors:
            print(f"- {error}")
    else:
        print(
            "ÐLotto model conformance passed. "
            "This Python run does not execute command.dog or a chain payout, "
            "and it is not a security sign-off."
        )
    return errors


def main() -> int:
    spec_scripts = SPEC_ROOT / "scripts"
    sys.path.insert(0, str(spec_scripts))
    from validate_repo import validate_schema_subset  # noqa: WPS433 - local script

    errors = collect_errors(validate_schema_subset)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
