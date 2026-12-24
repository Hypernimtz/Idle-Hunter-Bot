"""
Things to do for rich hunters: the tool ladder, tuning, the Mythical trail, and a Mythical as the boss of a team hunt.

Runs without pytest:  python tests/test_endgame.py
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

_loop = asyncio.new_event_loop()
asyncio.set_event_loop(_loop)
import test_races as tr            # noqa: E402
import test_team_hunt as th        # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tr.run
U, V = "7951", "7952"
TOOLS = [t for t, _ in gd.get_all_tools_sorted()]


def _rich(uid=U, level=940, tool="Cosmic RPG", **over):
    return tr._mk_user(uid, **{**dict(level=level, tool=tool, owned_tools=TOOLS[:TOOLS.index(tool) + 1], vehicle="Hovercraft",
                                      owned_vehicles=["Hovercraft"], money=10 ** 9, gems=10 ** 5), **over})


def _press(cid, uid=U, twice=False, values=None):
    with tr.Harness() as h:
        run((tr._double_click if twice else tr._click)(uid, cid, values))
    return h


def _text(comps):
    return json.dumps(comps, ensure_ascii=False)


def _shop_page(tool, uid=U):
    app._tool_shop_page[uid] = TOOLS.index(tool) // app.SHOP_PER_PAGE
    return app.build_shop_components(uid, "tools")


def _limits_ok(comps):
    txt = _text(comps)
    texts = [c for c in _walk(comps) if c.get("type") == 10]
    assert txt.count('"type":') <= 40 and sum(len(c["content"]) for c in texts) <= 4000, (txt.count('"type":'), txt)
    ids = [c["custom_id"] for c in _walk(comps) if c.get("custom_id")]
    assert len(ids) == len(set(ids)) and all(len(i) <= 100 for i in ids), ids
    assert all(len(c["components"]) <= 5 for c in _walk(comps) if c.get("type") == 1)
    assert "(s)" not in txt and "\u2014" not in txt


def _walk(x):
    if isinstance(x, dict):
        yield x
        x = list(x.values())
    if isinstance(x, list):
        for y in x:
            yield from _walk(y)


# ── 1. the tool ladder ───────────────────────────────────────

def test_a_gem_tool_needs_the_gravity_trap_or_level_450():
    tr._reset()
    for tool in [t for t in TOOLS if gd.TOOLS[t]["currency"] == "gems"]:
        d = _rich(level=320, tool="Plasma Caster")
        for cid, values in ((f"shop:tool_buy_acc:{tool}:{U}", None), (f"shop:tool_buy:{U}", [tool])):
            h = _press(cid, values=values)
            assert tool not in d["owned_tools"] and d["gems"] == 10 ** 5
            assert "First buy the **Gravity Trap** (◈ 100M), or reach level 450. You are level 320." in h.ephemerals[0]
    _press(f"shop:tool_buy_acc:Gravity Trap:{U}")
    assert "Gravity Trap" in d["owned_tools"]
    _press(f"shop:tool_buy_acc:Soul Snare:{U}")
    assert "Soul Snare" in d["owned_tools"] and d["gems"] == 10 ** 5 - 250
    d = _rich(level=450, tool="Shotgun")
    _press(f"shop:tool_buy_acc:Void Bow:{U}")
    assert "Void Bow" in d["owned_tools"]


def test_who_owns_a_gem_tool_already_keeps_it_and_goes_on():
    tr._reset()
    d = _rich(level=300, tool="Soul Snare", owned_tools=["Bare Hands", "Soul Snare"])
    assert app.tool_missing(U, "Void Bow") == "" and app.best_gear(U)["tool"]
    _press(f"shop:tool_buy_acc:Void Bow:{U}")
    assert {"Soul Snare", "Void Bow"} <= set(d["owned_tools"])


def test_the_shop_says_what_is_missing_and_the_goal_is_a_coin_tool():
    tr._reset()
    d = _rich(level=320, tool="Plasma Caster")
    comps = _shop_page("Soul Snare")
    assert "First buy the **Gravity Trap** (◈ 100M), or reach level 450." in _text(comps)
    assert next(c for c in _walk(comps) if str(c.get("custom_id", "")).startswith("shop:tool_buy_acc:Soul Snare"))["disabled"]
    _limits_ok(comps)
    assert app.next_worth_tool(U) == "Gravity Trap"
    app.FEATURE_TOOL_LADDER = False
    try:
        assert app.tool_missing(U, "Soul Snare") == ""
    finally:
        app.FEATURE_TOOL_LADDER = True
    d["prestige"], d["money"] = 1, 2 * 10 ** 9
    _press(f"shop:tool_buy_money:Celestial Lance:{U}")          # for coins, after a prestige: no gem tool rule
    assert "Celestial Lance" in d["owned_tools"]


def test_the_nuke_launcher_earns_more_than_the_cosmic_rpg():
    tr._reset()
    for level in (320, 940):
        _rich(level=level, tool="Nuke Launcher", owned_tools=TOOLS)
        assert app.tool_hunt_money(U, "Nuke Launcher") > 1.05 * app.tool_hunt_money(U, "Cosmic RPG")


# ── 2. tuning ────────────────────────────────────────────────

def _tune(tool, uid=U, twice=False):
    n, price = app.tune_steps(uid, tool), app.tune_price(uid, tool)
    return _press(f"shop:tune_pay:{tool}:{n}:{price}:{uid}", uid, twice)


def test_tuning_costs_own_hunts_and_pays_two_percent_a_step():
    tr._reset()
    for level, tool in ((320, "Gravity Trap"), (940, "Cosmic RPG")):
        d = _rich(level=level, tool=tool, money=10 ** 12)
        base, spent, one = app.tool_hunt_money(U, tool), 0, app.one_hunt_money(U)
        for i, hunts in enumerate(app.TUNE_HUNTS):
            before, price = d["money"], app.tune_price(U, tool)
            assert abs(price / (hunts * app.one_hunt_money(U)) - 1) < .01
            _tune(tool)
            assert d["money"] == before - price and d["tool_tune"] == {tool: i + 1}
        assert app.tune_price(U, tool) == 0 and abs(app.one_hunt_money(U) / one - 1.10) < .001
        assert app.tool_hunt_money(U, tool) > 1.09 * base
        _limits_ok(app.build_tune_components(U, tool))
        assert "fully tuned" in _text(app.build_tune_components(U, tool))


def test_tuning_pays_the_same_in_quick_hunt_explore_fights_and_team_hunt():
    tr._reset()
    animal = max(gd.BIOME_ANIMALS["swamp"], key=lambda a: gd.ANIMAL_DATA[a]["value"])

    def pays():
        out = []
        for forced in (None, [animal]):
            random.seed(5)
            _rich(level=320, tool="Gravity Trap", biome="swamp", equipped_ammo="Energy Cell", ammo_inv={"Energy Cell": 50}, tool_tune=tuned)
            app.data[U]["hunt_cd"] = 0
            old, app.FEATURE_ANIMAL_COMBAT = app.FEATURE_ANIMAL_COMBAT, False
            enc, app.MYTH_ENCOUNTER_BASE, app.MYTH_ENCOUNTER_LUCK = (app.MYTH_ENCOUNTER_BASE, app.MYTH_ENCOUNTER_LUCK), 0, 0
            try:
                r = app.run_hunt(U, forced_animal=forced)
            finally:
                app.FEATURE_ANIMAL_COMBAT = old
                app.MYTH_ENCOUNTER_BASE, app.MYTH_ENCOUNTER_LUCK = enc
            assert r["ok"], r
            out.append(sum(c["sell_value"] for c in r["catches"]))
        app.data[U]["fight"] = {"explore": True, "explore_hits": 1}
        random.seed(5)
        out.append(app._animal_fight_win(U, animal, "swamp")["sell_value"])
        out.append(app._tm_rates(U)[0])
        out.append(app.hunt_income_per_min(U))
        return out
    ammo = next(a for a, v in gd.AMMO.items() if v["ammo_type"] == "energy_cell" and v["currency"] == "money")
    global _rich
    keep = _rich
    _rich = lambda **k: keep(**{**k, "equipped_ammo": ammo, "ammo_inv": {ammo: 50}})
    try:
        tuned = {}
        a = pays()
        tuned = {"Gravity Trap": 5}
        b = pays()
    finally:
        _rich = keep
    assert all(x > 0 and abs(y / x - 1.10) < .002 for x, y in zip(a, b)), (a, b)


def test_a_tuning_step_is_paid_once_and_only_for_the_price_on_the_screen():
    tr._reset()
    d = _rich(level=320, tool="Gravity Trap")
    price = app.tune_price(U, "Gravity Trap")
    _tune("Gravity Trap", twice=True)
    assert d["money"] == 10 ** 9 - price and d["tool_tune"] == {"Gravity Trap": 1}
    old = f"shop:tune_pay:Gravity Trap:1:{app.tune_price(U, 'Gravity Trap')}:{U}"
    d["level"] = 940                                             # the hunts pay far more now: the old price is not taken
    before = d["money"]
    h = _press(old)
    assert d["money"] == before and d["tool_tune"] == {"Gravity Trap": 1} and "the price is new" in _text(h.panels[-1])
    for bad in (f"shop:tune_pay:Gravity Trap:1:0:{U}", f"shop:tune_pay:Gravity Trap:1:-5:{U}", f"shop:tune_pay:Dragon Cannon:0:5:{U}",
                f"shop:tune_pay:Shotgun:0:5:{U}", f"shop:tune:Nothing:{U}"):
        _press(bad)
        assert d["money"] == before and d["tool_tune"] == {"Gravity Trap": 1}, bad
    d["money"] = 5
    _tune("Gravity Trap")
    assert d["money"] == 5 and d["tool_tune"] == {"Gravity Trap": 1}


def test_tuning_is_in_the_shop_and_stays_after_a_prestige():
    tr._reset()
    d = _rich(level=1000, tool="Cosmic RPG", tool_tune={"Cosmic RPG": 2})
    comps = _shop_page("Cosmic RPG")
    _limits_ok(comps)
    assert "Tuned 2 of 5" in _text(comps) and f"shop:tune:Cosmic RPG:{U}" in _text(comps)
    h = _press(f"shop:tune:Cosmic RPG:{U}")
    page = _text(h.panels[-1])
    assert "You keep it after a Prestige" in page and d["money"] == 10 ** 9
    _limits_ok(h.panels[-1])
    _limits_ok(app.build_tune_components(U, "Tranq Gun"))
    assert "Your **Cosmic RPG** is better" in _text(app.build_tune_components(U, "Tranq Gun"))
    app.apply_account_reset(U, prestige=True)
    assert d["owned_tools"] == ["Bare Hands"] and d["tool_tune"] == {"Cosmic RPG": 2} and "tool tuning" in app._PRESTIGE_KEEPS
    assert app.tune_steps("nobody", "Cosmic RPG") == 0 and app.tune_price(U, "Shotgun") == 0


# ── 3. the Mythical trail ────────────────────────────────────

def _found_all(d, *regions):
    for b in regions:
        for a in app._region_species(b):
            d.setdefault("record", {})[a] = {"count": 1, "best": 1, "total_earned": 1, "tools": {}}


def _veteran(uid=U, level=940, regions=("forest", "swamp"), **kw):
    d = _rich(uid, level, **kw)
    _found_all(d, *regions)
    return d


def _buy_trail(region="forest", uid=U, twice=False):
    return _press(f"mtrail:buy:{region}:{app.trail_price(uid)}:{uid}", uid, twice)


class _Clock:
    def __enter__(self):
        self.real, self.off = time.time, 0.0
        time.time = lambda: self.real() + self.off
        return self

    def __exit__(self, *a):
        time.time = self.real


def _win(uid=U):
    app.data[uid]["_boss"]["mhp"] = 1
    app.data[uid]["_boss"]["tell"] = {"m": "open"}
    for _ in range(40):
        b = app.data[uid].get("_boss")
        if not b:
            return h
        app.data[uid]["health"]["hp"] = 100
        b["mhp"] = 1
        h = _press(f"hunt:fight:attack:{app._fight_ref(b)}:{uid}", uid)
    raise AssertionError("no win in 40 rounds")


def test_a_tuned_tool_shows_it_and_the_first_screen_says_the_whole_price():
    tr._reset()
    d = _rich(level=940, tool="Cosmic RPG")
    page = _text(app.build_tune_components(U, "Cosmic RPG"))
    assert "There are 5 steps, up to **+10% money**" in page and "All of them cost about" in page
    assert app.tuned_name(U, "Cosmic RPG") == "Cosmic RPG"
    d["tool_tune"] = {"Cosmic RPG": 3}
    assert app.tuned_name(U, "Cosmic RPG") == "Cosmic RPG +3" and app.tuned_name(U, "Gravity Trap") == "Gravity Trap"
    d["tool_tune"] = {"Cosmic RPG": 5}
    assert app.tuned_name(U, "Cosmic RPG").startswith("Cosmic RPG +5 ")


def test_the_trail_page_names_the_missing_animals_and_the_price():
    names = list(app._region_species("village"))
    text = app._missing_animals("village", set(names[4:]))
    assert sum(n in text for n in names[:4]) == 3 and "and 1 more" in text
    assert app._missing_animals("village", set(names[1:])).startswith(f"**{names[0]}** (")


def test_a_trail_is_paid_once_a_day_in_a_finished_open_region():
    tr._reset()
    d = _veteran()
    assert app.trail_regions(U) == ["swamp", "forest"]
    price = app.trail_price(U)
    assert abs(price / (app.TRAIL_HUNTS * app.one_hunt_money(U)) - 1) < .01
    for bad in (f"mtrail:buy:village:{price}:{U}", f"mtrail:buy:forest:0:{U}", f"mtrail:buy:forest:{price // 2}:{U}", f"mtrail:buy:nowhere:{price}:{U}"):
        _press(bad)
        assert d["money"] == 10 ** 9 and not d.get("mtrail"), bad
    _buy_trail(twice=True)
    assert d["money"] == 10 ** 9 - price and d["mtrail"]["r"] == "forest" and d["mtrail_day"] == app.today_utc()
    d["mtrail"] = None
    h = _buy_trail()
    assert not d["mtrail"] and d["money"] == 10 ** 9 - price and "trail for today" in _text(h.panels[-1])
    d["mtrail_day"] = "2020-01-01"
    d["level"], d["owned_tools"], d["tool"] = 1, ["Bare Hands"], "Bare Hands"                # after a prestige: only what is open again
    assert app.trail_regions(U) == [] and "First find all animals" in app.trail_blocked(U)
    app.data[U].update(level=940, money=5, owned_tools=TOOLS)
    _buy_trail()
    assert d["money"] == 5 and not d["mtrail"]


def test_a_trail_takes_ten_minutes_of_play_however_fast_somebody_presses():
    ammo = [a for a, v in gd.AMMO.items() if v["ammo_type"] == "cosmic_round" and v["currency"] == "money"][0]
    for step, hunts in ((4, 150), (8, 75), (60, 40)):
        tr._reset()
        d = _veteran(biome="swamp")
        with _Clock() as clock:
            _buy_trail()
            n = 0
            old = app.FEATURE_ANIMAL_COMBAT, app.BIOME_MYTHS["swamp"]
            app.FEATURE_ANIMAL_COMBAT, app.BIOME_MYTHS["swamp"] = False, []
            try:
                while d["mtrail"]["st"] == "run" and n < 400:
                    clock.off += step * random.uniform(.7, 1.3)
                    d["equipped_ammo"], d["ammo_inv"] = ammo, {ammo: 50}
                    d["verify"] = {"needed": False, "time": 10 ** 9, "code": "ABCD"}
                    r = app.run_hunt(U)
                    assert r["ok"], r
                    n += 1
            finally:
                app.FEATURE_ANIMAL_COMBAT, app.BIOME_MYTHS["swamp"] = old
            assert abs(n - hunts) <= hunts * .12, (step, n)
            assert "at its end" in app.next_goal_line(U) and app._hunt_claim_btns(U)[0]["custom_id"] == f"mtrail:open:{U}"
            assert app.menu_todo(U)[0][2]["custom_id"] == f"mtrail:open:{U}"


def test_explore_steps_tracking_and_team_hunts_count_too():
    tr._reset()
    d = _veteran(biome="forest")
    d["settings"] = {**d.get("settings", {}), "explore": True}
    with _Clock() as clock:
        _buy_trail()
        app.explore_new(U)
        clock.off += 10
        for way in "nsew":
            app.explore_move(U, way)
        s = d["mtrail"]["s"]
        assert 9 < s < 11
        app._tracking_start(U, "Kelpie", "forest")
        clock.off += 10
        app.tracking_choice(U, "observe")
        assert 19 < d["mtrail"]["s"] < 21
        d["tracking"] = None
        p = th._hunt([U])
        p["hunters"][U]["played"], p["hunters"][U]["moved"] = [5, 0, 0], [1, 0, 0]
        p.update(rounds=5, got=2)
        p["field_t0"] = time.time() - 50
        app._tm_bank_field(p)
        app._tm_pay_one(p, U)
        assert 68 < d["mtrail"]["s"] < 73


def _ready(**kw):
    d = _veteran(**kw)
    _buy_trail()
    app.trail_play(U, 600)
    assert d["mtrail"]["st"] == "ready"
    return d


def test_the_trail_ends_at_a_mythical_you_never_beat_and_a_win_is_the_normal_win():
    tr._reset()
    d = _ready()
    d["myth_record"] = {c: {"kills": 1, "first_kill_ts": 1, "best_hp_left": 1} for c in gd.BIOME_MYTHS["forest"][:3]}
    d["stats"]["myths_killed"] = 3
    last, money, gems = gd.BIOME_MYTHS["forest"][3], d["money"], d["gems"]
    _limits_ok(app.build_trail_components(U))
    h = _press(f"mtrail:fight:{U}", twice=True)
    b = d["_boss"]
    assert b["creature"] == last and b["biome"] == "forest" and d["mtrail"]["st"] == "fight" and d["mtrail"]["tries"] == 1
    assert "only the trail is gone" in _text(h.panels[-1])
    assert "Back to the fight" in _text(app.build_trail_components(U))
    end = _win().panels[-1]
    _limits_ok(end)
    assert "**4 of 34** Mythicals beaten" in _text(end) and "You beat every Mythical of the **Forest**" in _text(end)
    v = gd.MYTHIC_CREATURES[last]["value"]
    assert 1.6 * v <= d["money"] - money <= 2.4 * v and 3 <= d["gems"] - gems <= 10 and d["mtrail"] is None
    assert app.myth_marks(U) == ["forest"] and f"4 of 34 · all of {gd.BIOME_EMOJIS['forest']}" in app.myth_marks_line(U)
    assert "You beat every Mythical of the **Forest" in app.myth_beaten_text({"n": 4, "first": True, "region": "forest", "title": ""})
    assert app.trail_fight(U) == "You have no trail."


def test_losing_or_running_costs_the_trail_and_no_money():
    for action in ("lose", "flee"):
        tr._reset()
        d = _ready()
        _press(f"mtrail:fight:{U}")
        money = d["money"]
        if action == "lose":
            d["health"]["hp"] = 1
            d["_boss"]["tell"] = {"m": "quick"}
            for _ in range(60):
                if not d.get("_boss"):
                    break
                d["_boss"]["mhp"] = 10 ** 6
                d["health"]["hp"] = 1
                h = _press(f"hunt:fight:attack:{app._fight_ref(d['_boss'])}:{U}")
        else:
            h = _press(f"hunt:fight:flee:{app._fight_ref(d['_boss'])}:{U}")
        assert not d["_boss"] and d["mtrail"] is None and d["money"] == money, action
        assert "Your trail is over" in _text(h.panels[-1])
        _limits_ok(h.panels[-1])


def test_a_fight_that_ran_out_of_time_comes_back_once():
    tr._reset()
    d = _ready()
    for left in (True, False):
        _press(f"mtrail:fight:{U}")
        assert d["mtrail"]["st"] == "fight"
        d["_boss"]["ts"] -= 10 ** 5
        app.player_in_combat(U)
        assert bool(app.trail_state(U)) is left
    assert "trail for today" in app.trail_blocked(U)


def test_first_in_this_server_is_saved_with_the_win_and_only_one_player_has_it():
    tr._reset()
    app._myth_first.clear(), app._myth_first_read.clear()
    old, app._bot_server = app._bot_server, lambda: "55"
    try:
        a, b = _veteran(U), _rich(V)
        for uid, first in ((U, True), (V, False), (U, False)):
            app.data[uid].setdefault("myth_record", {}).setdefault("Kelpie", {"kills": 0})["kills"] += 1
            assert app.myth_beaten(uid, "Kelpie", "55")["first"] is first
        assert a["myth_first"] == {"55": {"Kelpie": ""}} and not b.get("myth_first")
        app._myth_first.clear(), app._myth_first_read.clear()              # a restart: read from the players again
        assert app.myth_first_of("55", "Kelpie") == [U] and app.myth_first_of("56", "Kelpie") == []
        page = app.build_trail_first_components(V)
        assert "Kelpie" in _text(page) and "33 are still free" in _text(page) and "Kraken" not in _text(page)
        _limits_ok(page)
        a["myth_first"] = {}                                               # the save failed and was rolled back
        assert app.myth_first_of("55", "Kelpie") == []
        for c in gd.MYTHIC_CREATURES:
            app.data[V]["myth_record"][c] = {"kills": 1}
            app.myth_beaten(V, c, "55")
        assert b["earned_titles"].count("Legend of the 34") == 1 and len(app.myth_marks(V)) == 13
        _limits_ok(app.build_trail_first_components(V))
        _limits_ok(app.build_trail_components(V))
        assert not app.myth_home_btns(V)
    finally:
        app._bot_server = old


def test_the_page_is_on_home_and_on_the_mythicals_page_for_veterans():
    tr._reset()
    _veteran()
    assert f"mtrail:open:{U}" in _text(app.build_menu_components(U, "x")) and f"mtrail:open:{U}" in _text(app.build_collection_mythicals_components(U))
    _limits_ok(app.build_menu_components(U, "x"))
    h = _press(f"mtrail:open:{U}")
    assert "You beat 0 of 34" in _text(h.panels[-1]) and "Pay ◈" in _text(h.panels[-1])
    _limits_ok(h.panels[-1])
    h = _press(f"mtrail:pick:{U}", values=["forest"])
    assert f"mtrail:buy:forest:{app.trail_price(U)}:{U}" in _text(h.panels[-1])
    _rich(V, level=30, tool="Spear")
    assert "mtrail" not in _text(app.build_menu_components(V, "x")) and "First find all animals of a region" in _text(app.build_trail_components(V))
    app.FEATURE_MYTH_TRAIL = False
    try:
        assert "mtrail" not in _text(app.build_menu_components(U, "x")) + _text(app.build_collection_mythicals_components(U))
        _press(f"mtrail:buy:forest:{app.trail_price(U)}:{U}")
        assert not app.data[U].get("mtrail")
    finally:
        app.FEATURE_MYTH_TRAIL = True


# ── 4. a Mythical as the boss of a team hunt ─────────────────

BOSS = ["7961", "7962", "7963", "7964"]


def _boss_hunt(n=2, level=300, region="forest", **kw):
    """The last field with a Mythical, everybody on an open field: it stands in the middle at 3,2."""
    for u in BOSS[:n]:
        th._user(u, level=level)
        app.data[u].update(json.loads(json.dumps(kw)))
    p = app._tm_new(region, chan=77, guild=55)
    p["boss_on"], p["field"] = True, 2
    for i, u in enumerate(BOSS[:n]):
        app._tm_enter_new(p, u, f"P{i + 1}")
    app._tm_new_field(p, random.Random(3))
    a = app._tm_boss(p)
    if a:
        p["st"]["seed"], p["st"]["strike"] = -1, []
        a.update(x=3, y=2)
    return p, a


def _at(p, *spots, dog=None):
    for u, (x, y) in zip(p["hunters"], spots):
        p["hunters"][u].update(x=x, y=y, role="quiet")
    if dog:
        p["dog"] = {"x": dog[0], "y": dog[1]}


def test_a_mythical_comes_only_when_the_team_asks_and_everybody_is_level_100():
    tr._reset()
    p, a = _boss_hunt()
    assert a and a["name"] in app.BIOME_MYTHS["forest"] and len(p["st"]["animals"]) == 1
    app.data[BOSS[1]]["level"] = 99
    app._tm_new_field(p, random.Random(1))
    assert app._tm_boss(p) is None and any(x["big"] for x in p["st"]["animals"]) and "level 100" in _text(app.build_team_components(p))
    app.data[BOSS[1]]["level"] = 100
    p["boss_on"] = False
    app._tm_new_field(p, random.Random(1))
    assert app._tm_boss(p) is None
    p["boss_on"], p["field"] = True, 1
    app._tm_new_field(p, random.Random(1))
    assert app._tm_boss(p) is None, "only on the last field"
    keep, app.FEATURE_TEAM_BOSS, p["field"] = app.FEATURE_TEAM_BOSS, False, 2
    try:
        app._tm_new_field(p, random.Random(1))
        assert app._tm_boss(p) is None and not app._tm_boss_btns({**p, "field": 0})
    finally:
        app.FEATURE_TEAM_BOSS = keep
    # one that most of them never beat comes first, and the one that got away comes back
    p, _ = _boss_hunt()
    here = app.BIOME_MYTHS["forest"]
    for u in BOSS[:2]:
        app.data[u]["myth_record"] = {c: {"kills": 1, "first_kill_ts": 1, "best_hp_left": 0} for c in here[:-1]}
    assert {app._tm_boss_pick(p, random.Random(i)) for i in range(20)} == {here[-1]}
    p["boss_rival"] = here[0]
    assert app._tm_boss_pick(p, random.Random(1)) == here[0]


def test_a_hit_needs_full_rings_and_two_sides():
    tr._reset()
    p, a = _boss_hunt()
    aid, hearts = a["id"], a["hp"]
    fire = {u: ["fire", aid] for u in BOSS[:2]}
    _at(p, (2, 5), (3, 5))                                                 # both below it
    assert len(app._tm_ringers(p, a)) == 1, "the last ring stays empty"
    assert "all on one side" in app._tm_hint(p)
    news = th._play(p, fire)
    assert a["hp"] == hearts and "two different sides" in _text(p["news"] or news)
    a.update(x=3, y=2)
    p["st"]["strike"] = []
    _at(p, (3, 5), (5, 2))
    assert len(app._tm_ringers(p, a)) == 2 and "Fire" in app._tm_hint(p)
    th._play(p, {BOSS[0]: ["fire", aid], BOSS[1]: ["stay"]})
    assert a["hp"] == hearts, "one alone does nothing"
    a.update(x=3, y=2)
    _at(p, (3, 5), (5, 2))
    th._play(p, fire)
    assert a["hp"] == hearts - 1 and p["got"] == 1 and (a["x"], a["y"]) != (3, 2), "a heart less, and it moved"
    # a Strong hunter fills two rings but still stands on one side
    p, a = _boss_hunt()
    _at(p, (3, 5), (0, 6))
    p["hunters"][BOSS[0]]["role"] = "strong"
    assert len(app._tm_ringers(p, a)) == 1
    th._play(p, {BOSS[0]: ["fire", a["id"]]})
    assert a["hp"] == a["hp_max"]
    # alone: the dog is the other side
    p, a = _boss_hunt(1)
    _at(p, (3, 5), dog=(2, 5))
    assert "your dog are not on two sides" in app._tm_hint(p)
    _at(p, (3, 5), dog=(5, 2))
    assert len(app._tm_ringers(p, a)) == 2
    th._play(p, {BOSS[0]: ["fire", a["id"]]})
    assert a["hp"] == a["hp_max"] - 1


def test_it_strikes_the_marked_squares_every_second_round():
    tr._reset()
    p, a = _boss_hunt()
    _at(p, (3, 5), (0, 6))
    p["st"]["strike"] = [[3, 5], [3, 6]]
    assert "stand" in app._tm_hint(p)
    th._play(p, {BOSS[0]: ["stay"], BOSS[1]: ["stay"]})
    assert p["hunters"][BOSS[0]]["down"] == 1 and p["hunters"][BOSS[1]]["down"] == 0 and p["st"]["strike"] == [], "then it rests"
    th._play(p, {BOSS[0]: ["fire", a["id"]], BOSS[1]: ["stay"]})
    assert p["hunters"][BOSS[0]]["down"] == 0 and p["st"]["strike"], "up again, and new squares are marked"
    p["st"]["strike"] = [[3, 5]]
    _at(p, (3, 5), (0, 6))
    th._play(p, {BOSS[0]: ["move", "s"], BOSS[1]: ["stay"]})
    assert not p["hunters"][BOSS[0]]["down"], "one step and you are safe"
    # there is always a free square one step away for everybody who stands in it
    for seed in range(60):
        rng = random.Random(seed)
        p, _ = _boss_hunt(1 + seed % 4, region=rng.choice(list(app.BIOME_MYTHS)))
        app._tm_new_field(p, rng)
        a, free = app._tm_boss(p), app._tm_free(p["st"]["seed"], p["st"]["biome"])
        crew, spots = app._tm_active(p), rng.sample(sorted(c for c in free if c != (a["x"], a["y"])), 4)
        _at(p, *spots)
        app._tm_boss_aim(p, a, rng)
        strike, taken = app._tm_strike(p), app._tm_taken(p)
        for u in crew:
            c = (p["hunters"][u]["x"], p["hunters"][u]["y"])
            near = {(c[0] + dx, c[1] + dy) for dx, dy in app._EX_NEIGHBOURS} & set(free) - taken
            assert c not in strike or near - strike or not near or app._ex_dist(*c, a["x"], a["y"]) <= 1, (seed, c)


def test_it_never_moves_into_a_corner_they_can_not_get_around():
    tr._reset()
    moved = 0
    for seed in range(80):
        rng = random.Random(seed)
        p, _ = _boss_hunt(1 + seed % 4, region=rng.choice(list(app.BIOME_MYTHS)))
        app._tm_new_field(p, rng)
        a, free = app._tm_boss(p), app._tm_free(p["st"]["seed"], p["st"]["biome"])
        _at(p, *rng.sample(sorted(c for c in free if app._ex_dist(*c, a["x"], a["y"]) == 3), 4))
        was, a["hit"] = (a["x"], a["y"]), True
        app._tm_boss_turn(p, a, app._tm_active(p), [], rng)
        now = (a["x"], a["y"])
        if now != was:
            moved += 1
            assert app._tm_boss_walk(p, free, now) <= app.TEAM_BOSS_WALK, seed
    assert moved > 40, moved


def _boss_plan(p, rng, slip):
    """Test players who follow a plan: two go to two sides, away from the marked squares. `slip`: how often one presses anything."""
    H, a, crew = p["hunters"], app._tm_boss(p), [u for u in app._tm_active(p) if not p["hunters"][u]["down"]]
    free, strike, wild = app._tm_free(p["st"]["seed"], p["st"]["biome"]), app._tm_strike(p), {(a["x"], a["y"])}
    team = {u: (H[u]["x"], H[u]["y"]) for u in crew}
    if p["dog"]:
        team["dog"] = (p["dog"]["x"], p["dog"]["y"])
    way = {u: app._tm_paths(free, c, wild) for u, c in team.items()}
    near = {u: sorted((c for c in way[u] if app._tm_sees(p, {"x": c[0], "y": c[1]}, a)), key=lambda c: (way[u][c], c))[:14] for u in team}
    best = min(((max(way[u][c], way[w][e]), way[u][c] + way[w][e], u, c, w, e) for u in team for w in team if u < w
                for c in near[u] for e in near[w] if c != e and app._tm_two_sides(a, (c, e))), default=None)
    goal = {best[2]: best[3], best[4]: best[5]} if best else {}
    full = len(app._tm_ringers(p, a)) >= a["need"]
    for u in crew:
        if rng.random() < slip:
            H[u]["act"] = rng.choice([["move", rng.choice(list(th.DIRS))], ["stay"]])
        elif full and app._tm_sees(p, H[u], a):
            H[u]["act"] = ["fire", a["id"]]
        else:
            back = app._tm_paths(free, goal.get(u) or (near[u] or [team[u]])[0], wild)
            steps = [(back[n] + 3 * (n in strike), k) for k, (dx, dy) in [("stay", (0, 0)), *app._EX_DIRS.items()]
                     if (n := (team[u][0] + dx, team[u][1] + dy)) in back and (k == "stay" or n not in app._tm_taken(p))]
            k = min(steps)[1] if steps else "stay"
            H[u]["act"] = ["stay"] if k == "stay" else ["move", k]


def _boss_trip(n, seed, slip, region):
    rng = random.Random(seed)
    p, _ = _boss_hunt(n, region=region)
    p["fields"] = []
    for u, t in zip(BOSS, rng.sample(list(th.TOOL), 4)):
        if u in app.data:
            app.data[u]["tool"] = th.TOOL[t]
    for f in range(3):
        p["field"] = f
        app._tm_new_field(p, rng)
        while not app._tm_field_over(p):
            if app._tm_boss(p):
                _boss_plan(p, rng, slip)
            else:
                th._choose(p, dict.fromkeys(BOSS, "team" if not slip else "near"), rng)
            app._tm_close_round(p, rng)
        app._tm_bank_field(p)
        p["fields"][-1]["secs"] = p["rounds"] * (9 if n > 1 else 4)
    return p


def test_a_good_team_can_win_alone_it_is_hard_and_the_pay_keeps_its_limits():
    tr._reset()
    for n, low, high in ((1, .3, .8), (2, .5, 1), (3, .4, 1), (4, .5, 1)):
        for slip in (0, .25):
            trips = [_boss_trip(n, s, slip, r) for s in range(9) for r in ("forest", "swamp", "celestial_peaks")]
            won = sum(bool(p["fields"][2].get("boss")) for p in trips) / len(trips)
            real = sum(sum(f["secs"] for f in p["fields"]) + 12 for p in trips) / 60
            pay = sum(app._tm_minutes(p, BOSS[0], 10 * (n - 1)) for p in trips) / real
            assert (low <= won <= high) if not slip else won <= .6, (n, slip, won)
            assert pay <= (1.45 if n > 1 else 1.18), (n, slip, pay)
            most = max(app._tm_minutes(p, BOSS[0], 40 if n > 1 else 0) / (sum(f["secs"] for f in p["fields"]) / 60) for p in trips)
            assert most <= 1.5 + 1e-6, (n, most)


def _paid_boss(n=2, **kw):
    p, a = _boss_hunt(n, **kw)
    a["hp"] = 1
    _at(p, (3, 5), (5, 2), (1, 2), (0, 6))
    th._play(p, {u: ["fire", a["id"]] for u in BOSS[:n]})
    assert app._tm_field_over(p) and p["boss_won"]["name"] == a["name"]
    rec = app._tm_field_record(p)
    p["fields"] = [{**rec, "got": 3, "max": 3, "secs": 60, "caught": [], "boss": None}] * 2 + [{**rec, "secs": 60, "got": rec["max"]}]
    p["phase"] = "pay"
    app._teams[p["id"]] = p
    return p, a["name"]


def test_the_win_counts_once_for_everybody_who_helped_and_pays_nothing_extra():
    async def go():
        await th._ready(*BOSS[:2], level=300)
        with th.Disc():
            p, name = _paid_boss(2, stats={}, myth_record={})
            gems = {u: app.data[u].get("gems") for u in BOSS[:2]}
            raw = json.loads(json.dumps(p))
            app._tm_over(p)
            assert p["won"] and p["title"] == f"🏆 You beat the {name}!" and p["rival"] is None
            await app._tm_finish(p)
            for u in BOSS[:2]:
                d = app.data[u]
                assert d["myth_record"][name]["kills"] == 1 and not d["stats"].get("myths_killed"), "the first own win keeps its bonus"
                assert d.get("gems") == gems[u] and d["level"] <= 305 and p["pay"][u]["money"] > 0
                assert name not in d.get("record", {})
            end = app.build_team_end_components(p)
            _limits_ok(end)
            assert "1 of 34" in _text(end) and "a new one!" in _text(end)
            # the bot died after paying: the old file pays and counts nothing twice
            app._teams.clear()
            q = json.loads(json.dumps(raw))
            app._teams[q["id"]] = q
            app._tm_over(q)
            await app._tm_finish(q)
            assert all(app.data[u]["myth_record"][name]["kills"] == 1 for u in BOSS[:2])
    tr._reset()
    run(go())


def test_who_did_not_help_or_is_under_level_100_gets_no_mark():
    tr._reset()
    p, a = _boss_hunt(3)
    app.data[BOSS[1]]["level"] = 60                                       # came in later
    a["hp"] = 1
    _at(p, (3, 5), (5, 2), (0, 6))
    th._play(p, {BOSS[0]: ["fire", 1], BOSS[1]: ["fire", 1]})
    assert p["boss_won"]["who"] == [BOSS[0]]


def test_a_team_is_first_in_the_server_together():
    tr._reset()
    for u in BOSS[:3]:
        th._user(u, level=300)
    app._myth_first.clear()
    c = "Bigfoot" if "Bigfoot" in app.MYTHIC_CREATURES else next(iter(app.MYTHIC_CREATURES))
    for u in BOSS[:3]:
        app.data[u]["myth_record"] = {c: {"kills": 1, "first_kill_ts": 1, "best_hp_left": 0}}
    assert app.myth_beaten(BOSS[0], c, "55", "t1.1")["first"] and app.myth_beaten(BOSS[1], c, "55", "t1.1")["first"]
    assert not app.myth_beaten(BOSS[2], c, "55", "t2.1")["first"] and not app.myth_beaten(BOSS[2], c, "55")["first"]
    assert app.myth_first_of("55", c) == BOSS[:2]
    app._myth_first.clear()


def test_it_got_away_and_comes_back():
    tr._reset()
    p, a = _boss_hunt()
    p["round"] = app.TEAM_BOSS_ROUNDS + 1
    p["fields"] = [{**app._tm_field_record(p)}] * 3
    app._tm_over(p)
    assert not p["won"] and p["rival"] is None and p["boss_rival"] == a["name"] and "got away" in p["title"]


def test_the_boss_cards_the_button_the_picture_and_the_text_field():
    async def go():
        await th._ready(*BOSS[:4], level=300)
        with th.Disc() as dc:
            p = await th._go(dc, BOSS[0])
            btn = [c for c in _walk(app.build_team_components(p)) if c.get("custom_id", "").startswith("team:boss:")]
            assert btn and btn[0]["label"] == "Mythical"
            await th._press(dc, p, BOSS[0], "boss")
            assert p["boss_on"] and "waits on the last field" in _text(app.build_team_components(p))
            await th._press(dc, p, BOSS[1], "boss")
            assert p["boss_on"], "only the people on the field"
            app.data[BOSS[0]]["level"] = 50
            assert not app._tm_boss_btns(p)
    tr._reset()
    run(go())
    for region in app.BIOME_MYTHS:
        p, a = _boss_hunt(4, region=region)
        app._tm_new_field(p, random.Random(5))
        comps = app.build_team_components(p)
        _limits_ok(comps)
        assert "❤️" in _text(comps) and "two different sides" in _text(comps)
        if app._PILImage:
            assert app._tm_render(app._tm_snapshot(p))[:4] == b"\x89PNG"
        assert "🟥" in app._tm_text_field(p)
    json.dumps(app._encode_runtime_state())


if __name__ == "__main__":
    run(tr._ensure_db())
    only, failed = sys.argv[1:], 0
    for name in [k for k in dict(globals()) if k.startswith("test_") and (not only or any(o in k for o in only))]:
        try:
            globals()[name]()
            print("  ok  ", name, flush=True)
        except Exception:
            import traceback
            failed += 1
            print("  FAIL", name, flush=True)
            traceback.print_exc()
    print(f"\n{failed} FAILED" if failed else "\nall passed")
    sys.stdout.flush()
    os._exit(1 if failed else 0)
