"""
The reworked player and world screens: /world, /profile, /settings, /camp, /equip, /use, /guide.
Every old ability must still be reachable, old buttons must still answer, and no panel may break Discord's limits.

Runs without pytest:  python tests/test_you_world.py
"""
import asyncio
import json
import os
import re
import sys
import time

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_races as tr          # noqa: E402  (isolates the process, fake Discord, imports app)
import app                       # noqa: E402
import game_data as gd           # noqa: E402

run, U, V = tr.run, "8801", "8802"
_RAW_EMOJI = re.compile(r"<a?:\w*:\d*>")


def _walk(n):
    if isinstance(n, list):
        for c in n:
            yield from _walk(c)
    elif isinstance(n, dict):
        if "type" in n:
            yield n
        for k in ("components", "accessory"):
            if n.get(k):
                yield from _walk(n[k])


def fits(comps):
    """Discord's limits and the usual ways a panel looks broken. Returns the panel as text."""
    flat = list(_walk(comps))
    text = "\n".join(c["content"] for c in flat if c["type"] == 10)
    assert len(flat) <= 40, len(flat)
    assert len(text) <= 4000, len(text)
    ids = [c["custom_id"] for c in flat if c.get("custom_id")]
    assert len(ids) == len(set(ids)), ids
    for c in flat:
        if c["type"] == 10:
            assert c["content"].strip(), "empty text block"
        if c["type"] == 1:
            assert 1 <= len(c["components"]) <= 5, c
        if c["type"] == 2:
            label = c.get("label") or ""
            assert (label or c.get("emoji")) and len(label) <= 34 and not _RAW_EMOJI.search(label), label
        if c["type"] == 3:
            assert 1 <= len(c["options"]) <= 25 and len({o["value"] for o in c["options"]}) == len(c["options"])
            for o in c["options"]:
                for part in (o["label"], o.get("description") or "x"):
                    assert part and len(part) <= 100 and not _RAW_EMOJI.search(part), part
    for bad in ("None", "****", "[]", "{", "\n\n\n"):
        assert bad not in text, (bad, text)
    assert not re.search(r"(?<!\d)1 (animals|crates|hunts|hunters|gems|minutes)\b", text), text
    assert not re.search(r"(?<![\d,:.])\d{5,}(?![\d:>`])", _RAW_EMOJI.sub("", text)), text          # 12345 without a comma
    return text


def ids(comps):
    return [c["custom_id"] for c in _walk(comps) if c.get("custom_id")]


def buttons(comps):
    return {c["label"]: c for c in _walk(comps) if c["type"] == 2 and c.get("label")}


def new(uid=U, **over):
    return tr._mk_user(uid, username=f"user{uid}", _display_name=f"user{uid}", **over)


def maxed(uid=U):
    d = new(uid, level=2400, xp=5, money=987_654_321_987_654, gems=1_234_567, prestige=37, total_caught=98_765_432,
            biome=app.BIOME_LEVELS[-1][0], owned_tools=list(gd.TOOLS), tool="Celestial Lance",
            owned_vehicles=[v for v in gd.VEHICLES if v != "None"], vehicle="Military Jeep",
            ammo_inv={a: 9999 for a in gd.AMMO}, crate_inv={c: 9999 for c in gd.CRATE_TIERS},
            items={k: 99 for k in gd.ITEMS}, healing_inv={k: 99 for k in gd.HEALING_ITEMS},
            myth_items={k: 25 for k in gd.MYTH_DROPS}, bio="I hunt at dawn.\nI sell at noon.\nI sleep never.",
            badges={k: {"tier": 2} for k in gd.BADGES}, special_badges=list(gd.SPECIAL_BADGES),
            myth_record={k: {"kills": 1025} for k in gd.MYTHIC_CREATURES}, daily_streak=142)
    d["_display_name"] = d["username"] = "Wmwolfgang_the_unstoppable_hunt3"
    animals = [a for b in gd.BIOME_ANIMALS.values() for a in b]
    d["inv"] = animals * 30
    for a in animals:
        d["record"][a] = {"count": 123_456, "best": 987_654_321, "total_earned": 987_654_321_987_654, "tools": {"Celestial Lance": 9999}}
    return d


def click(uid, cid, values=None):
    """Clicks and returns (panels shown, ephemeral messages)."""
    with tr.Harness() as h:
        run(tr._click(uid, cid, values))
    return h.panels, h.ephemerals


def names():
    return {c.name for c in app.bot.tree.get_commands()}


# ───────── /world ─────────
def test_world_is_one_command_and_says_where_you_can_go():
    tr._reset()
    assert "world" in names() and not {"travel", "biomes"} & names()
    new()
    text = fits(app.build_world_components(U))
    assert "You are in" in text and "Village" in text and "opens at level 10" in text
    assert buttons(app.build_world_components(U))["Hunt"]["style"] == 3                 # nowhere to go yet: hunting is the main button
    d = new(level=30, owned_tools=["Bare Hands", "Slingshot", "Hunting Knife"], tool="Hunting Knife")
    comps = app.build_world_components(U)
    fits(comps)
    assert buttons(comps)["Travel to Woods"]["style"] == 3 and buttons(comps)["Hunt"]["style"] == 2
    d["owned_tools"], d["tool"] = ["Bare Hands"], "Bare Hands"                          # no tool for it: don't send them there
    assert "Travel to Woods" not in buttons(app.build_world_components(U)) and "needs a tier 3 tool" in fits(app.build_world_components(U))
    maxed()
    fits(app.build_world_components(U))
    fits(app.build_world_map_components(U))


def test_travel_takes_two_clicks_in_the_same_message():
    tr._reset()
    d = new(level=300, owned_tools=list(gd.TOOLS), tool="Longbow", first_trip_used=True)
    for cid, values in ((f"world:go:forest:{U}", None), (f"biome:select:{U}", ["forest"])):
        panels, _ = click(U, cid, values)
        assert f"travel:confirm:forest:{U}" in ids(panels[-1]) and "min" in fits(panels[-1]) and not d["travel"]
    panels, _ = click(U, f"travel:confirm:forest:{U}")
    arrive = d["travel"]["arrive_ts"]
    assert "You land <t:" in fits(panels[-1]) and f"nav:world:{U}" in ids(panels[-1])
    d["travel"]["arrive_ts"] = arrive - 30
    click(U, f"travel:confirm:forest:{U}")                                              # a second click doesn't restart the trip
    assert d["travel"]["arrive_ts"] == arrive - 30
    text = fits(app.build_world_components(U))
    assert "On your way to" in text and f"hunt:again:{U}" not in ids(app.build_world_components(U))
    card = app._travel_confirm_components(U, "woods")                                   # changing your mind on the way still works
    assert "starts a new trip" in fits(card) and f"travel:confirm:woods:{U}" in ids(card)


def test_a_place_you_cannot_reach_says_why_and_offers_the_way():
    tr._reset()
    d = new(level=5)
    card = app._travel_confirm_components(U, "jungle")
    assert "level 200" in fits(card) and f"travel:confirm:jungle:{U}" not in ids(card) and f"hunt:again:{U}" in ids(card)
    _, eph = click(U, f"travel:confirm:jungle:{U}")                                     # an old button can't sneak past it
    assert "unlocks at Level 200" in eph[0] and d["travel"] is None
    d["level"] = 300
    card = app._travel_confirm_components(U, "jungle")
    assert "tier 7" in fits(card) and f"nav:shop_tools:{U}" in ids(card)
    d["owned_tools"] = ["Bare Hands", "Crossbow"]
    assert f"nav:equip:{U}" in ids(app._travel_confirm_components(U, "jungle"))


def test_world_news_map_and_old_buttons_answer():
    tr._reset()
    new(level=300)
    new(V)
    app._world_conditions["forest"] = {"key": next(iter(app.WORLD_CONDITIONS)), "started_ts": 1, "ends_ts": time.time() + 900}
    app._active_sighting = {"id": "x", "biome": "jungle", "creature": "Yeti", "revealed": True, "ends_ts": time.time() + 900, "clues": 50}
    try:
        for cid in (f"nav:allregions:{U}", f"nav:world:{U}", f"nav:biome:{U}", f"world:map:{U}", f"world:open:{U}", f"travel:cancel:{U}"):
            panels, _ = click(U, cid)
            fits(panels[-1])
        text = fits(app.build_world_regions_components(U, "goal line"))
        assert "Yeti" in text and "Forest" in text and "goal line" in text
        assert "Yeti" in fits(app.build_world_components(U))
    finally:
        app._world_conditions.pop("forest", None)
        app._active_sighting = None
    assert "calm" in fits(app.build_world_regions_components(U))
    panels, eph = click(V, f"travel:confirm:forest:{U}")                                # somebody else's button
    assert eph and not panels and not app.data[U]["travel"]


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    tests = [n for n in list(globals()) if n.startswith("test_") and callable(globals()[n])]
    failed = 0
    for name in tests:
        try:
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    try:
        run(app.backend.close_databases())
    except Exception:
        pass
    print(f"{failed} FAILED" if failed else f"all {len(tests)} tests passed")
    sys.exit(1 if failed else 0)
