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
