"""
Crates & crafting: crafting is a real alternative to drops, the forge gets faster with level, rewards
that would do nothing (duplicate title, capped permanent boost) pay coins instead, and the Mythic
Crate no longer promises a trophy it can't give.

Runs without pytest:  python tests/test_crate_balance.py
"""
import asyncio
import os
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_crate_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr            # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tt.run
U = "7501"


def test_a_crafted_crate_costs_a_sane_number_of_shards():
    shards = gd.CRYSTAL_SHARD_COST * gd.CRATE_CRYSTAL_COST
    assert shards == 20 < 81
    # a drop is ~1 per 13-20 hunts; 20 shards at 10%/catch is ~200 catches of that rarity: slower, but reachable
    assert shards / gd.SHARD_DROP_CHANCE < 400


def test_the_forge_gets_faster_with_level_but_never_below_the_floor():
    assert gd.crystal_craft_seconds(1) == gd.CRYSTAL_CRAFT_SECONDS == 300
    assert gd.crystal_craft_seconds(500) < gd.crystal_craft_seconds(100) < 300
    assert gd.crystal_craft_seconds(1000) == gd.crystal_craft_seconds(5000) == gd.CRYSTAL_CRAFT_SECONDS_MIN
    tt._reset()
    d = tt._mk_user(U, level=1000)
    d["shards"] = {"common": 10}
    real, app.theme_craft_mult = app.theme_craft_mult, lambda *a, **k: 1.0      # Workshop Wednesday crafts faster
    try:
        r = app.queue_crystal_craft(U, "common")
    finally:
        app.theme_craft_mult = real
    assert r["ok"]
    import time
    assert abs((r["done_ts"] - time.time()) - gd.CRYSTAL_CRAFT_SECONDS_MIN) < 3


def test_duplicate_title_pays_coins_instead_of_nothing():
    tt._reset()
    d = tt._mk_user(U, level=300)
    d["earned_titles"] = ["Mythic Opener"]
    before = d["money"]
    rw = {"type": "title", "title": "Mythic Opener"}
    app._apply_reward_simple(U, rw, "crate")
    assert rw["type"] == "money" and rw["amount"] == gd.CRATE_DUPLICATE_PAYOUT_X * gd.crate_value_scale(300)
    assert d["money"] - before == rw["amount"] and "already own" in app._fmt_reward(rw)
    assert d["earned_titles"] == ["Mythic Opener"]
    rw2 = {"type": "title", "title": "Brand New"}
    app._apply_reward_simple(U, rw2, "crate")
    assert rw2["type"] == "title" and "Brand New" in d["earned_titles"]


def test_a_permanent_boost_at_the_cap_pays_coins_but_one_below_it_still_applies():
    tt._reset()
    d = tt._mk_user(U, level=300)
    d["boosts"]["sell"] = gd.MAX_PERSONAL_BOOST
    before = d["money"]
    rw = {"type": "perm_boost", "stat": "sell", "amount": 8}
    app._apply_reward_simple(U, rw, "crate")
    assert rw["type"] == "money" and d["money"] > before and d["boosts"]["sell"] == gd.MAX_PERSONAL_BOOST
    d["boosts"]["luck"] = gd.MAX_PERSONAL_BOOST - 3
    rw2 = {"type": "perm_boost", "stat": "luck", "amount": 8}
    app._apply_reward_simple(U, rw2, "crate")
    assert rw2["type"] == "perm_boost" and d["boosts"]["luck"] == gd.MAX_PERSONAL_BOOST


def test_mythic_crate_no_longer_promises_a_trophy():
    assert "trophy" not in gd.CRATE_TIERS["Mythic Crate"]["description"].lower()


def _old_crates(n=3, level=10, **over):
    tt._reset()
    app._market.clear()
    d = tt._mk_user(U, level=level, **over)
    d["crate_inv"] = {"Rare Crate": n}
    return d


def _level_to(d, level):
    d["level"] = level - 1
    d["xp"] = app.xp_for_level(level - 1)
    app.apply_level_ups(U)
    assert d["level"] == level


def _open(n=1):
    """Open crates the way /use does; returns the value scale each one paid at."""
    d = app.data[U]
    d["stats"]["crates_opened"] = max(1, d["stats"].get("crates_opened", 0))     # the very first crate has a fixed prize
    paid = []
    for lv in app.take_crate_levels(U, "Rare Crate", n):
        d["crate_inv"]["Rare Crate"] -= 1
        real = app.open_crate
        app.open_crate = lambda name, scale: (paid.append(scale), {"type": "money", "amount": 1})[1]
        try:
            app._resolve_crate_reward(U, "Rare Crate", lv)
        finally:
            app.open_crate = real
    return paid


def test_saved_crates_pay_what_they_were_worth_when_earned():
    d = _old_crates(2, level=10)
    app.apply_level_ups(U)                              # no level-up: nothing is recorded yet
    d["xp"] = app.xp_for_level(10)
    app.apply_level_ups(U)                              # level 11 records the two level-10 crates
    _level_to(d, 500)
    d["crate_inv"]["Rare Crate"] += 1                   # a new one, earned at 500
    low, high = gd.crate_value_scale(10), gd.crate_value_scale(500)
    assert low < high and _open(3) == [low, low, high]


def test_crates_never_recorded_count_as_earned_now():
    _old_crates(1, level=500)
    assert _open() == [gd.crate_value_scale(500)]


def test_listing_a_crate_and_taking_it_back_does_not_reprice_it():
    d = _old_crates(2, level=10)
    app._market["x"] = {"seller": U, "kind": "crate", "item": "Rare Crate", "qty": 2}
    d["crate_inv"] = {}                                 # both are in escrow
    d["xp"] = app.xp_for_level(10)
    app.apply_level_ups(U)
    _level_to(d, 500)
    app._market.clear()
    d["crate_inv"] = {"Rare Crate": 2}                  # cancelled: they come back
    assert _open(2) == [gd.crate_value_scale(10)] * 2


def _buy_crafted(qty):
    async def go():
        m = app.CrateBuyModal(U, "Rare Crate")
        m.qty_input._value = str(qty)
        await m.on_submit(tr.FakeInteraction(U, "x"))
    with tr.Harness():
        run(go())


def test_old_shards_and_crystals_make_crates_of_the_level_they_were_earned_at():
    per_crate = gd.CRYSTAL_SHARD_COST * gd.CRATE_CRYSTAL_COST
    d = _old_crates(0, level=10)
    d["crate_inv"], d["shards"] = {}, {"rare": per_crate}                       # shards earned at level 10 ...
    d["crystals"] = {"rare": gd.CRATE_CRYSTAL_COST - 1, "uncommon": 5}          # ... and some crystals, and a craft running
    assert app.queue_crystal_craft(U, "rare")["ok"]
    _level_to(d, 11)
    _level_to(d, 500)
    for _ in range(gd.CRATE_CRYSTAL_COST - 1):
        assert app.queue_crystal_craft(U, "rare")["ok"]
    for e in d["craft_queue"]:
        e["done_ts"] = 0
    assert app.craft_tick(U) == gd.CRATE_CRYSTAL_COST and d["shards"]["rare"] == 0
    d["crystals"]["rare"] += gd.CRATE_CRYSTAL_COST + 1                          # new crystals, earned at 500
    _buy_crafted(2)
    assert d["crate_lv"]["Rare Crate"] == {"10": 2}
    _buy_crafted(1)
    assert d["crystals"]["rare"] == 0 and d["crate_lv"]["Rare Crate"] == {"10": 2, "500": 1}
    low, high = gd.crate_value_scale(10), gd.crate_value_scale(500)
    assert _open(3) == [low, low, high]


def test_one_old_crystal_makes_the_whole_crate_old_and_items_use_the_oldest():
    d = _old_crates(0, level=10)
    d["crate_inv"], d["crystals"] = {}, {"rare": 1, "legendary": 1}
    _level_to(d, 11)
    _level_to(d, 500)
    d["crystals"]["rare"] += gd.CRATE_CRYSTAL_COST - 1
    _buy_crafted(1)
    assert d["crate_lv"]["Rare Crate"] == {"10": 1}
    d["crystals"]["legendary"] += 1
    with tr.Harness():
        it = tr.FakeInteraction(U, f"craft:pick:{U}")
        it.data["values"] = ["Lucky Hammer"]
        run(app._dispatch_component(it))
    app.stamp_crates(U)
    assert d["items"].get("Lucky Hammer") == 1 and d["crystal_lv"]["legendary"] == {"500": 1}


def test_materials_held_before_levels_were_kept_count_as_earned_now():
    d = _old_crates(0, level=500)
    d["crate_inv"], d["crystals"] = {}, {"rare": gd.CRATE_CRYSTAL_COST - 1}
    d["craft_queue"] = [{"rarity": "rare", "done_ts": 0}]                       # queued by the old version
    app.craft_tick(U)
    _buy_crafted(1)
    assert d["crate_lv"]["Rare Crate"] == {"500": 1}


def test_a_sold_crate_keeps_the_sellers_level_and_never_exceeds_the_buyers():
    seller, buyer = "7601", "7602"
    for who, level in ((seller, 10), (buyer, 500)):
        tt._mk_user(who, level=level)["crate_inv"] = {}
    app._market.clear()
    app.data[seller]["crate_inv"] = {"Rare Crate": 1}
    levels = app.take_crate_levels(seller, "Rare Crate", 1)
    app.put_crate_levels(buyer, "Rare Crate", levels)
    app.data[buyer]["crate_inv"] = {"Rare Crate": 1}
    assert app.take_crate_levels(buyer, "Rare Crate", 1) == [10]
    tt._reset()
    d = tt._mk_user(U, level=10)
    d["crate_inv"], d["crate_lv"] = {"Rare Crate": 1}, {"Rare Crate": {"900": 1}}
    assert _open() == [gd.crate_value_scale(10)]


def _all_tests():
    return sorted(n for n in globals() if n.startswith("test_"))


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tt._ensure_db())
    failed = 0
    for name in _all_tests():
        try:
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    print()
    try:
        run(tt.backend.close_databases())
    except Exception:
        pass
    if failed:
        print(f"{failed} FAILED")
        sys.exit(1)
    print(f"all {len(_all_tests())} tests passed")
    sys.exit(0)
