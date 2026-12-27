"""
Better pay (2026-12-23): rare animals sell for more, every tool earns more than the one before it, bets do not grow, a won
Explore fight pays at least a normal Explore catch, the daily is worth 30 of your own hunts, and crates give extra items.

Runs without pytest:  python tests/test_better_pay.py
"""
import asyncio
import json
import os
import random
import re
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
        # up to the Tranq Gun in every region the old tool opens, the later ones (whose ammo costs more than a village animal) in the best two
        for biome in [b for b, _ in gd.BIOME_LEVELS if gd.BIOME_TOOL_TIER[b] <= gd.TOOLS[prev]["tier"]][-2 if gd.TOOLS[tool]["tier"] > 12 else 0:]:
            for sell, luck in ((0, 0), (50, 30), (100, 50), (200, 100), (300, 200), (500, 500)):
                if biome == "village" and sell:
                    continue                                          # nobody with boosts and a crossbow hunts there
                gain = _net_per_hunt(tool, biome, sell, luck) / _net_per_hunt(prev, biome, sell, luck)
                assert gain >= 1.01, (tool, biome, sell, gain)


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


# ── daily ────────────────────────────────────────────────────
def _day(ago):
    return (app.datetime.now(app.timezone.utc) - app.timedelta(days=ago)).strftime("%Y-%m-%d")


def _press(cid, times=1):
    async def go():
        await asyncio.gather(*(app._dispatch_component_inner(tr.FakeInteraction(U, cid)) for _ in range(times)))
    with tr.Harness():
        run(go())


def test_the_daily_is_worth_30_real_hunts_with_the_best_coin_ammo():
    for level, tool, vehicle in STAGES:
        d = _user(level, tool, vehicle, money=0)
        biome = next(b for b, lv in reversed(gd.BIOME_LEVELS) if level >= lv and gd.BIOME_TOOL_TIER[b] <= gd.TOOLS[tool]["tier"])
        real = _net_per_hunt(tool, biome)
        lo, hi = gd.daily_hunts(app.one_hunt_money(U))
        assert app.claim_daily(U)
        assert d["money"] >= lo * real * 0.6, (level, d["money"], real)          # real hunts pay up to 1.43x the estimate
        assert 5 <= lo < hi <= 50, (level, lo, hi)


def test_a_card_of_dailies_gives_as_many_gems_as_before_and_at_most_ten_percent_more():
    in_crates = sum(gd.crate_average_gems(c) for stamp in gd.DAILY_CARD for c in stamp)
    for level in (1, 50, 100, 250, 500, 1000, 1200):
        t = gd.get_daily_tier(level)
        for mult in (1.0, 1.07, 1.3, 1.5, 2.0, 2.75, 3.75):
            before = 7 * 0.5 * (t["gems_min"] + t["gems_max"]) / 2 * mult
            now = sum(gd.daily_card_gems(level, mult).values()) + in_crates
            assert before <= now <= before * 1.10, (level, mult, before, now)


def test_the_card_has_seven_stamps_and_never_resets():
    d = _user(1, crate_inv={})
    got = []
    for i in range(8):
        d["last_daily_date"] = _day(2 + i % 3) if i else ""          # days in between are missed
        before = dict(d["crate_inv"])
        assert app.claim_daily(U)
        got.append(sorted(c for c, n in d["crate_inv"].items() for _ in range(n - before.get(c, 0))))
    assert got == [sorted(c) for c in gd.DAILY_CARD] + [sorted(gd.DAILY_CARD[0])] and all(got)
    assert d["daily_streak"] == 8 and d["daily_card"] == 1


def test_missed_days_add_hunts_but_never_more_than_claiming():
    lowest = random.uniform
    random.uniform = lambda a, b: a
    try:
        for ago, hunts in ((1, 40), (2, 47), (4, 60), (400, 60)):
            d = _user(1, last_daily_date=_day(ago), daily_streak=40)
            app.claim_daily(U)
            assert d["daily_last"]["hunts"] == hunts and d["daily_streak"] == 41
    finally:
        random.uniform = lowest


def test_double_clicks_on_claim_and_gift_pay_once():
    d = _user(1, money=0, gems=0, items={}, healing_inv={}, crate_inv={})
    _press(f"daily:claim:{U}", 3)
    last = d["daily_last"]
    assert d["money"] == last["money"] > 0 and d["daily_streak"] == 1 and len(last["gifts"]) == 3
    names = [g[0] for g in last["gifts"]]
    assert "Fresh Tracks" in names and len(set(names)) == 3
    i = names.index("Fresh Tracks")
    _press(f"daily:gift:{last['tag']}:{i}:{U}", 3)
    _press(f"daily:gift:{last['tag']}:{(i + 1) % 3}:{U}")            # only one of the three
    assert d["_fresh_tracks"] and not d["items"] and not d["healing_inv"] and last["got"] == "Fresh Tracks"      # on at once, not in the bag
    text = json.dumps(app.build_daily_components(U))
    assert "It is on." in text and f"hunt:again:{U}" in text and "Use Fresh Tracks" not in text


def test_the_gifts_stay_the_same_after_a_restart_and_are_always_usable():
    d = _user(300, "Bare Hands")
    app.claim_daily(U)
    first = json.dumps(app.build_daily_components(U), ensure_ascii=False)
    app.data[U] = app.backend.User.from_dict(json.loads(json.dumps(d))).to_dict() if hasattr(app, "backend") else json.loads(json.dumps(d))
    assert json.dumps(app.build_daily_components(U), ensure_ascii=False) == first
    for tool in ("Bare Hands", "Nuke Launcher", "Longbow"):
        d = _user(300, tool)
        for i in range(120):
            opts = app.daily_gift_options(U, f"day {i}")
            assert opts == app.daily_gift_options(U, f"day {i}") and len(opts) == 3
            assert not any(n == "Camp Rations" or n == "Haul Wagon" for n, *_ in opts)
            for name, bag, qty in opts:
                if bag == "ammo":
                    assert tool == "Longbow" and gd.AMMO[name]["currency"] == "money" and qty == 100


def test_an_unpicked_gift_is_not_lost_and_yesterdays_button_still_works():
    d = _user(1, items={}, healing_inv={})
    app.claim_daily(U)
    old = d["daily_last"]
    old["tag"], d["last_daily_date"] = _day(1), _day(1)               # midnight passed
    assert app.give_daily_gift(U, _day(1), 1)                         # the open message still pays the pick ...
    app.claim_daily(U)
    assert not d["daily_last"]["late"]
    d["daily_last"]["tag"], d["last_daily_date"] = _day(1), _day(1)
    name = app._daily_gift_name(d["daily_last"]["gifts"][0])
    app.claim_daily(U)                                                # ... and with no pick the first one is yours
    assert d["daily_last"]["late"] == name and not app.give_daily_gift(U, _day(1), 0)


def test_a_daily_claimed_just_before_the_update():
    d = _user(1, last_daily_date=app.today_utc(), daily_streak=12)    # no card and no saved claim yet
    text = json.dumps(app.build_daily_components(U), ensure_ascii=False)
    assert "Daily reward claimed" in text and "daily:claim" not in text and "daily:gift" not in text
    assert not app.claim_daily(U) and d["daily_streak"] == 12
    d["last_daily_date"] = _day(1)
    assert app.claim_daily(U) and d["daily_card"] == 1 and d["daily_streak"] == 13


def test_an_old_streak_quest_counts_claims_now():
    d = _user(300)
    d["weekly_quests_last_roll"] = time.time()
    d["weekly_quests"] = [{"id": "s", "template": "maintain_streak", "stat": "daily_streak_reached", "target": 7, "progress": 6, "completed": False,
                           "claimed": False, "xp_reward": 1, "money_reward": 1, "requires": {}, "description": "old", "icon": "x",
                           "created_date": app.today_utc(), "created_ts": time.time()}]
    app.quest_weekly_roll_if_needed(U)
    q = d["weekly_quests"][0]
    assert q["target"] == 5 and q["progress"] == 4 and q["stat"] == "dailies_claimed_quest" and "5" in q["description"]


# ── crates ───────────────────────────────────────────────────
def test_the_first_crate_is_always_the_same_and_leads_to_a_new_animal():
    for name in ("Common Crate", "Rare Crate"):
        for seed in range(5):
            random.seed(seed)
            d = _user(1, money=0, items={}, healing_inv={}, crate_inv={name: 1})
            reward, extras, _ = app._resolve_crate_reward(U, name)
            assert d["money"] == reward["amount"] == 30 * gd.crate_value_scale(1) and extras["first"]
            assert d["items"] == {"Fresh Tracks": 1} and d["healing_inv"] == {"Bandage": 2}
    panel = json.dumps(app.build_crate_result_components(U, name, reward, extras), ensure_ascii=False)
    assert "Your first crate" in panel and "Use Fresh Tracks" in panel and "You can buy the **Hunting Knife** now" in panel
    assert not app._resolve_crate_reward(U, "Common Crate")[1]["first"]
    _user(1, prestige=1)
    assert not app._resolve_crate_reward(U, "Common Crate")[1]["first"]


def test_packed_crates_give_usable_items_as_often_as_the_page_says():
    for crate, (chance, pool) in gd.CRATE_PACKED.items():
        assert not set(pool) & (set(gd.ITEM_GEM_SHOP) | {"Forge Coal"}) and all(n in gd.ITEMS or n in gd.HEALING_ITEMS for n in pool)
        random.seed(1)
        _user(50, "Bare Hands")                                       # no camp, no ammo tool
        packs = [app._crate_pack(U, crate) for _ in range(4000)]
        assert abs(sum(map(bool, packs)) / 4000 - chance) < 0.03, crate
        assert all(sum(k for _, k in p) == 2 and not {"Camp Rations", "Ammo Pouch"} & {n for n, _ in p} for p in packs if p)
    page = json.dumps(app.build_howto_components(U, "crates"), ensure_ascii=False)
    assert "Packed: 25%" in page and len(page) < 3900


def test_old_crates_stay_locked_to_the_level_they_were_earned_at():
    d = _user(1, stats=dict(app.data[U]["stats"], crates_opened=5), crate_inv={"Common Crate": 1})
    app.stamp_crates(U)
    d["level"] = 900
    levels = app.take_crate_levels(U, "Common Crate", 1)
    assert levels == [1]
    real = app.open_crate
    app.open_crate = lambda name, scale: {"type": "money", "amount": scale}
    try:
        assert app._resolve_crate_reward(U, "Common Crate", levels[0])[0]["amount"] == gd.crate_value_scale(1)
    finally:
        app.open_crate = real


def test_a_sell_boost_says_what_it_is_worth():
    _user(50, "Crossbow")
    app.data[U]["stats"]["crates_opened"] = 3
    real = app.open_crate
    app.open_crate = lambda name, scale: {"type": "temp_boost", "stat": "sell", "amount": 15, "minutes": 30}
    try:
        reward = app._resolve_crate_reward(U, "Common Crate")[0]
    finally:
        app.open_crate = real
    assert "This is not money" in app._fmt_reward(reward) and "you earn about ◈" in app._fmt_reward(reward)


# ── what the player is told ──────────────────────────────────
def test_the_shop_shows_money_per_hunt_and_every_next_tool_is_a_plus():
    for level, tool, vehicle in STAGES:
        d = _user(level, tool, vehicle, money=10)
        up = app.next_upgrade_tool(U)
        if not up:
            continue
        line = app.tool_pay_line(U, up)
        assert f"your {tool}: ◈" in line and "+" in line and "+0%" not in line, line
        assert "Per hunt" in app.tool_pay_line(U, tool) and "your" not in app.tool_pay_line(U, tool)
    assert app.tool_pay_line(U, "Nuke Launcher") == ""
    for page in range(10):
        app._tool_shop_page[U] = page
        text = "".join(re.findall(r'"content": "(.*?)"', json.dumps(app.build_shop_components(U, "tools"), ensure_ascii=False)))
        assert len(text) < 3500 and ("Per hunt" in text or "Nuke" in text)
    app._tool_shop_page.pop(U)


def test_the_first_three_hunts_with_a_new_tool_compare_it_with_the_old_one():
    d = _user(10, "Slingshot", money=10_000_000)
    _press(f"shop:tool_buy_acc:Spear:{U}", 2)
    assert d["tool"] == "Spear" and d["owned_tools"].count("Spear") == 1
    lines = []
    with tr.Harness():
        for _ in range(60):
            if len(lines) == 4:
                break
            d["hunt_cd"] = 0
            for key in ("tracking", "_boss", "animal_fight", "danger"):
                d.pop(key, None)
            res = app.run_hunt(U)
            if "tool_line" not in res:                                # a mythical creature came by instead
                continue
            lines.append(res["tool_line"])
            if not res.get("animal_encounter"):
                assert (lines[-1] in json.dumps(app.build_hunt_components(U, res), ensure_ascii=False))
    assert all("Your Slingshot would earn" in ln and "The Spear" in ln for ln in lines[:3]) and lines[3] == "" and "_new_tool" not in d


def test_players_hear_that_explore_pays_up_to_twice():
    d = _user(5, stats=dict(app.data[U]["stats"], lifetime_hunts=20))
    d["hunt_cd"] = 0
    assert "up to 2x" in json.dumps(app.build_hunt_components(U, app.run_hunt(U)), ensure_ascii=False)
    assert "twice the money" in dict((n[0], n[2]) for n in app._feature_notes(U))["explore"]
    assert "up to 2x" in app._onb_tour_pages()[0] and "up to 2x" in next(s for s in app.SETTINGS if s[1] == "explore_mode")[4]


# ── vote ─────────────────────────────────────────────────────
def test_the_vote_table_pays_20_hunts_a_site_and_a_small_extra_for_both():
    _user(200, "Shotgun", "Helicopter")
    one = app.one_hunt_money(U)
    assert app.vote_money_for(U) == app.vote_money_for(U, "topgg") == int(gd.vote_hunts("dbl", one) * one) and app.vote_money_for(U, "both") == int(gd.vote_hunts("both", one) * one)
    assert gd.vote_hunts("dbl", 1) == 20 and gd.vote_hunts("both", 1) == 10
    for site in ("dbl", "topgg"):
        assert gd.vote_reward(site) == {"hunts": 20, "crates": {"Epic Crate": 1}, "gems": 5, "items": {"Scratch Pad": 1}}
        assert gd.vote_reward(site, 1)["crates"] == {"Rare Crate": 1} and gd.vote_reward(site, 1)["gems"] == 5
        assert gd.vote_reward(site, 2)["gems"] == 0
    assert gd.vote_reward("both", 1) == {"hunts": 10, "crates": {"Rare Crate": 1}, "gems": 0, "items": {}}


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
