"""
Better pay (2026-12-23): rare animals sell for more, every tool earns more than the one before it, bets do not grow, a won
Explore fight pays at least a normal Explore catch, the daily is worth 30 of your own hunts, and crates give extra items.

Runs without pytest:  python tests/test_better_pay.py
"""
import asyncio
import json
import os
import random
import sys
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_races as tr            # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tr.run
U = "7901"
TOOLS = [t for t, _ in gd.get_all_tools_sorted() if t != "Nuke Launcher"]
# (level, best tool and vehicle a player usually has there)
STAGES = [(1, "Bare Hands", "None"), (10, "Shortbow", "Bicycle"), (50, "Crossbow", "Pickup Truck"),
          (200, "Shotgun", "Helicopter"), (800, "Soul Snare", "Hovercraft"), (1000, "Cosmic RPG", "Hovercraft")]


def _user(level=1, tool="Bare Hands", vehicle="None", **over):
    tr._reset()
    return tr._mk_user(U, level=level, tool=tool, owned_tools=["Bare Hands", tool], vehicle=vehicle, **over)


def _net_per_hunt(tool, biome, sell=0, luck=0):
    """Average money of one real hunt, the best coin ammo bought and paid."""
    t = gd.TOOLS[tool]
    opts = [(0, 0, 0)]
    if t["ammo_type"]:
        opts = [(a["price"], a["boost_luck"], a["boost_sell"]) for a in gd.AMMO.values()
                if a["ammo_type"] == t["ammo_type"] and a["currency"] == "money"]
    return max(t["multi_catch"] * (gd.biome_catch_value(biome) * gd.ACTIVE_HUNT_SELL_MULT * gd.tool_pay(tool)
                                   * (1 + (sell + s) / 100) * (1 + 2 * app.rare_catch_chance(t["boost_luck"] + lk + luck)) - price)
               for price, lk, s in opts)


# ── animals, tools, hand hunting ─────────────────────────────
def test_every_tool_earns_more_than_the_one_before_it():
    assert set(gd.TOOL_PAY) == set(gd.TOOLS)
    for prev, tool in zip(TOOLS, TOOLS[1:]):
        for biome in [b for b, _ in gd.BIOME_LEVELS if gd.BIOME_TOOL_TIER[b] <= gd.TOOLS[prev]["tier"]][-2:]:
            for sell, luck in ((0, 0), (50, 30), (100, 50), (200, 100), (300, 200), (500, 500)):
                gain = _net_per_hunt(tool, biome, sell, luck) / _net_per_hunt(prev, biome, sell, luck)
                assert gain >= 1.015, (tool, biome, sell, gain)


def test_the_cheapest_rare_beats_an_average_perfect_common_in_every_region():
    for biome, roster in gd.BIOME_ANIMALS.items():
        by = lambda r: [gd.ANIMAL_DATA[a]["value"] for a in roster if gd.ANIMAL_DATA[a]["rarity"] == r]
        if by("common"):
            assert min(by("rare")) > 3 * sum(by("common")) / len(by("common")), biome


def test_tool_pay_changes_money_and_never_xp():
    def one(tool):
        random.seed(3)
        d = _user(1, tool)
        d["hunt_cd"] = 0
        r = app.run_hunt(U, forced_animal="House Sparrow")
        return r["catches"][0]
    real = app.rare_catch_chance
    app.rare_catch_chance = lambda luck: 0.0
    try:
        a, b = one("Bare Hands"), one("Spear")
    finally:
        app.rare_catch_chance = real
    assert 1.6 < b["sell_value"] / a["sell_value"] < 1.8 and b["xp_earned"] <= a["xp_earned"] * 1.1


def test_the_highest_bet_does_not_grow_with_the_new_pay():
    old = {1: 69_600, 50: 237_600, 200: 888_000, 450: 2_832_000, 900: 12_300_000}
    for level, before in old.items():
        _user(level)
        assert app.gamble_max_bet(U) <= before * 1.2, level
    d = _user(900, money=5_000_000_000)                   # the rich keep their 2% of what they own
    assert app.gamble_max_bet(U) == 100_000_000 and d["money"] == 5_000_000_000


def test_the_first_catch_after_the_update_is_a_silent_record():
    d = _user(1)
    d["record"] = {"House Sparrow": {"count": 5, "total_earned": 50, "tools": {}, "best": 1}}
    d["hunt_cd"] = 0
    first = app.run_hunt(U, forced_animal="House Sparrow")["catches"][0]
    assert not first["is_personal_best"] and d["record"]["House Sparrow"]["best"] > 1
    d["record"]["House Sparrow"]["best"] = 1
    d["hunt_cd"] = 0
    assert app.run_hunt(U, forced_animal="House Sparrow")["catches"][0]["is_personal_best"]


def test_weekly_quests_pay_ten_minutes_of_your_own_hunting():
    d = _user(300, "Sniper Rifle")
    d["weekly_quests"], d["weekly_quests_last_roll"] = [], 0
    app.quest_weekly_roll_if_needed(U)
    want = 10 * app.hunt_income_per_min(U)
    assert d["weekly_quests"] and all(q["money_reward"] >= want * 0.94 for q in d["weekly_quests"])


# ── Explore fight ────────────────────────────────────────────
def test_a_won_explore_fight_pays_at_least_a_normal_explore_catch():
    animal = "Western Coyote"
    real = app.rare_catch_chance
    app.rare_catch_chance = lambda luck: 0.0
    try:
        for tool in ("Slingshot", "Spear", "Shotgun"):
            for hits in (1, 2):
                d = _user(300, tool)
                if gd.tool_needs_ammo(tool):
                    a = gd.get_ammo_for_tool(tool)[0]
                    d["ammo_inv"], d["equipped_ammo"] = {a: 999}, a
                d["hunt_cd"], gap = 0, app.FEATURE_ANIMAL_COMBAT
                app.FEATURE_ANIMAL_COMBAT = False
                try:
                    normal = app.run_hunt(U, forced_animal=[animal] * hits)["catches"][0]["sell_value"]
                finally:
                    app.FEATURE_ANIMAL_COMBAT = gap
                if d["health"]["hp"] > 1:
                    d["health"]["hp"] = 1                    # no bonus for finishing healthy
                d["fight"] = {"kind": "animal", "animal": animal, "biome": "village", "explore": True, "explore_hits": hits}
                won = app._animal_fight_win(U, animal, "village")
                assert won["sell_value"] >= normal * 0.99, (tool, hits, won["sell_value"], normal)
    finally:
        app.rare_catch_chance = real


# ── Fresh Tracks ─────────────────────────────────────────────
def _use(name):
    it = tr.FakeInteraction(U, "x")
    with tr.Harness() as h:
        run(app._use_generic_item_and_show(it, U, name))
    return " ".join(h.ephemerals)


def test_fresh_tracks_lead_a_quick_hunt_to_a_missing_species_as_a_perfect_catch():
    roster = gd.BIOME_ANIMALS["village"]
    real = app.animal_encounter_chance
    app.animal_encounter_chance = lambda a: 1.0                     # every animal would start a fight, but not this one
    try:
        for missing in (roster[-1], ""):
            d = _user(1, items={"Fresh Tracks": 2})
            d["explore_mode"] = False
            d["record"] = {a: {"count": 1, "total_earned": 1, "tools": {}, "best": 1} for a in roster if a != missing}
            assert "Perfect Catch" in _use("Fresh Tracks")
            _use("Fresh Tracks")                                        # a second one is not wasted
            assert d["items"]["Fresh Tracks"] == 1
            d["hunt_cd"] = 0
            c = app.run_hunt(U)["catches"][0]
            assert c["is_rare"] and not d.get("_fresh_tracks")
            assert c["animal"] == (missing or max(roster, key=lambda a: gd.ANIMAL_DATA[a]["value"]))
    finally:
        app.animal_encounter_chance = real


def test_fresh_tracks_put_the_animal_on_the_explore_map_until_you_catch_it():
    d = _user(1, items={"Fresh Tracks": 1})
    d["explore_mode"] = True
    app._ex_state(U)
    _use("Fresh Tracks")
    st = app._ex_state(U)
    assert [a for a in st["animals"] if a.get("fresh") and a.get("gold")]
    app._ex_state(U)
    assert sum(bool(a.get("fresh")) for a in st["animals"]) == 1
    st["animals"].clear()                                           # it ran away: its tracks turn up again
    a = next(a for a in app._ex_state(U)["animals"] if a.get("fresh"))
    c = app.run_hunt(U, forced_animal=[a["name"]], fresh=a["name"])["catches"][0]
    assert c["is_rare"] and not d.get("_fresh_tracks")


def test_fresh_tracks_are_never_sold():
    assert not gd.ITEMS["Fresh Tracks"]["tradable"]
    for shop in (gd.ITEM_GOLD_SHOP, gd.ITEM_GEM_SHOP, gd.ITEM_TRIBE_SHOP, gd.CRAFT_ITEM_RECIPES):
        assert "Fresh Tracks" not in json.dumps(shop)


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    failed = 0
    for name in sorted(k for k in dict(globals()) if k.startswith("test_")):
        try:
            globals()[name]()
            print("  ok  ", name)
        except Exception:
            import traceback
            failed += 1
            print("  FAIL", name)
            traceback.print_exc()
    print(f"\n{failed} FAILED" if failed else "\nall passed")
    sys.stdout.flush()
    os._exit(1 if failed else 0)
