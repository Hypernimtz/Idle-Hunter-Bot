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
        for i, hunts in enumerate((25, 50, 100, 200, 400)):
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
