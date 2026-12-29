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
import types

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
def test_money_a_player_hides_stays_hidden_from_others():
    tr._reset()
    d = tr._mk_user(V, money=7_654_321)
    tr._mk_user(U)
    see = lambda: json.dumps([app.build_balance_components(V, "Vee", viewer_id=U), app.build_statistics_components(V, "Vee", U)])
    app.data[V]["profile_show"] = None
    assert "7,654,321" in see()
    app.data[V]["profile_show"] = ["gear"]
    assert "7,654,321" not in see() and "private" in see()
    assert "7,654,321" in json.dumps(app.build_balance_components(V, "Vee"))          # your own /balance always shows it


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
    assert "Travel to Woods" not in buttons(app.build_world_components(U)) and "needs a tool with Power 3" in fits(app.build_world_components(U))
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
    assert "Landing <t:" in fits(panels[-1]) and f"nav:world:{U}" in ids(panels[-1])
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
    assert "Power 7" in fits(card) and f"nav:shop_tools:{U}" in ids(card)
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


# ───────── /profile ─────────
def test_profile_is_one_command_with_every_old_page_behind_a_tab():
    tr._reset()
    assert {"profile", "balance"} <= names() and not {"record", "log", "session"} & names()
    for d in (new(), maxed()):
        now = int(time.time())
        d["log"] = [{"ts": now - i, "biome": "forest", "tool": "Slingshot", "ammo": None, "total_xp": 50, "level_ups": 1,
                     "catches": [{"animal": "Red Fox", "sell_value": 100, "xp_earned": 50, "is_rare": True}]} for i in range(d["level"] // 100)]
        tabs = ids(app.build_profile_components(U, "Me"))
        for tab, word in (("main", "Profile"), ("statistics", "Stats"), ("records", "Records"), ("log", "Hunt log"),
                          ("leaderboard", "Rankings"), ("inventory", "Bag"), ("session", "ession")):
            assert f"profile:{tab}:{U}" in tabs
            panels, _ = click(U, f"profile:{tab}:{U}")
            assert word in fits(panels[-1]).split("\n")[0], tab
            assert f"profile:main:{U}" in ids(panels[-1]) and f"nav:menu:{U}" in ids(panels[-1])   # never a dead end
        fits(app.build_balance_components(U, "Me"))
    assert "Discord ID" in fits(app.build_statistics_components(U, "Me"))


def test_records_open_where_you_hunt_and_reach_every_region():
    tr._reset()
    d = new(level=30, biome="forest")
    d["record"]["Red Fox"] = {"count": 1234, "best": 9, "total_earned": 5000, "tools": {"Slingshot": 3, "Longbow": 9}}
    comps = app.build_record_components(U, None, "Me")
    assert "Forest" in fits(comps)
    sel = next(c for c in _walk(comps) if c["type"] == 3)
    assert [o["value"] for o in sel["options"]] == [b for b, _ in app.BIOME_LEVELS]
    panels, _ = click(U, f"profile:recsel:{U}", ["village"])
    text = fits(panels[-1])
    assert "×1,234" in text and "◈ 5K earned · Longbow" in text and "not caught yet" in text
    panels, _ = click(U, f"profile:recsel:{U}", ["jungle"])
    assert "Opens at level 200" in fits(panels[-1])


def test_hunt_log_pages_and_opens_one_hunt_even_after_new_ones_came_in():
    tr._reset()
    d = new()
    d["log"] = [{"ts": 1_700_000_000 - i, "biome": "village", "tool": "Slingshot", "ammo": None, "total_xp": 7, "level_ups": 0,
                 "catches": [{"animal": "Red Fox", "sell_value": 1000 + i, "xp_earned": 7, "is_rare": False}]} for i in range(12)]
    panels, _ = click(U, f"profile:log:{U}")
    sel = next(c for c in _walk(panels[-1]) if c["type"] == 3)
    assert len(sel["options"]) == 5 and "1/3" in buttons(panels[-1])
    pick = sel["options"][2]["value"]
    d["log"].insert(0, {"ts": 1_700_000_500, "biome": "village", "tool": "Slingshot", "catches": [], "total_xp": 0, "myth": "Bigfoot"})
    panels, _ = click(U, f"log:open:{U}", [pick])
    assert "◈ 1,002" in fits(panels[-1]) and f"log:back:{U}" in ids(panels[-1])
    for _ in range(5):
        panels, _e = click(U, f"log:next:{U}")
    assert "3/3" in buttons(panels[-1]) and buttons(panels[-1])["Older ▶"]["disabled"]
    assert "Met Bigfoot" in fits(click(U, f"profile:log:{U}")[0][-1])
    d["log"] = [{"ts": 5, "biome": "village", "tool": "Idle Camp", "idle": True, "total_xp": 5, "level_ups": 0,
                 "catches": [{"animal": a, "sell_value": 10 ** 9, "xp_earned": 10 ** 6, "is_rare": True} for a in gd.ANIMAL_DATA][:250]}]
    assert "Hunting Camp" in fits(app.build_log_entry_components(U, 0, "Me"))


def test_looking_at_someone_else_keeps_working_and_stays_private():
    tr._reset()
    d = maxed(U)
    d["session"] = {"started_ts": 1, "hunts": 1, "value_earned": 1}
    d["tribe_inv"] = "Secret Tribe"
    new(V)
    first = app.build_profile_components(U, "Star", viewer_id=V)
    assert "Star's Profile" in fits(first) and "Secret Tribe" not in fits(first) and not [i for i in ids(first) if "session" in i]
    for tab in ("main", "statistics", "records", "log", "leaderboard", "inventory"):
        panels, _ = click(V, f"profile:{tab}:{U}:{V}")
        fits(panels[-1])
        mine = [i for i in ids(panels[-1]) if i.split(":")[-1] != V]
        assert not mine, mine                                                           # every button stays with the viewer
    assert "×123,456" in fits(click(V, f"profile:recsel:{U}:{V}", ["jungle"])[0][-1])
    for act in ("session", "sess_start", "sess_stop-1", "bio", "sections"):
        panels, eph = click(V, f"profile:{act}:{U}:{V}", ["bio"])
        assert eph and not panels, act
    assert d["session"] and "profile_show" not in d
    d["profile_show"] = ["bio"]
    text = fits(app.build_profile_components(U, "Star", viewer_id=V))
    assert "987,654,321" not in text and "Celestial" not in text and "hunt at dawn" in text


def test_a_strangers_click_opens_their_own_profile():
    tr._reset()
    new(U)
    new(V)
    sent = []

    async def follow(interaction, comps, *, ephemeral=False):
        sent.append((comps, ephemeral))
    with tr.Harness() as h:
        app.send_v2_followup = follow
        run(tr._click(V, f"profile:records:{U}"))
    assert not h.panels and sent[0][1] is True and f"profile:main:{V}" in ids(sent[0][0])


def test_session_starts_and_stops_with_one_button():
    tr._reset()
    d = new()
    app._session_last.clear()
    panels, _ = click(U, f"profile:session:{U}")
    assert "Start session" in buttons(panels[-1])
    with tr.Harness():
        run(tr._double_click(U, f"profile:sess_start:{U}"))
    first = d["session"]["started_ts"]
    app.session_track_hunt(U, [{"animal": "Red Fox"}], 1_234_567)
    app.session_track_money(U, "coinflip bet", -500)
    stop = next(i for i in ids(app.build_session_components(U)) if "sess_stop" in i)
    click(U, f"profile:sess_start:{U}")                                                 # an old Start button doesn't wipe a running one
    assert d["session"]["started_ts"] == first and d["session"]["hunts"] == 1
    with tr.Harness() as h:
        run(tr._double_click(U, stop))
    text = fits(h.panels[-1])
    assert d["session"] is None and "finished" in text and "1,234,567" in text and "-◈ 500" in text   # the second click keeps the totals
    click(U, f"profile:sess_start:{U}")
    d["session"]["started_ts"] += 100
    click(U, stop)                                                                      # an old Stop button can't end a newer session
    assert d["session"]


def test_old_record_and_log_buttons_still_answer():
    tr._reset()
    maxed(U)
    new(V)
    for cid in (f"record:next:{U}", f"record_cmd:prev:{U}:{U}", f"log_cmd:next:{U}", f"log:prev:{U}"):
        panels, _ = click(U, cid)
        fits(panels[-1])
    panels, _ = click(V, f"record_cmd:next:{V}:{U}")                                    # looking at someone else's record
    assert "hunt3's Records" in fits(panels[-1])


# ───────── /camp (was /idle) ─────────
def test_camp_shows_everything_and_keeps_every_action():
    tr._reset()
    assert "camp" in names() and "idle" not in names()
    d = new()
    comps = app.build_idle_components(U)
    fits(comps)
    assert buttons(comps)["Hire hunter (◈ 5K)"]["style"] == 3 and f"idle:biome:{U}" in ids(comps)
    d = maxed()
    d["idle"].update(active=True, stacks=12, started_at=time.time(), camp_biome=app.BIOME_LEVELS[-1][0], capacity_upgrades=15,
                     haul=["Red Fox"] * 195, visitor={"name": "Pip the map-seller", "gift": "waves"}, visitors_met=15)
    d["lodge"] = 60
    comps = app.build_idle_components(U)
    text = fits(comps)
    assert "195/195" in text and "Full!" in text and "Campfire" in text
    assert buttons(comps)["Collect 195"]["style"] == 3
    for cid in (f"idle:collect:{U}", f"idle:visitor:{U}", f"idle:lodge:{U}", f"idle:how:{U}", f"idle:biome:{U}"):
        assert cid in ids(comps)
    for cid in (f"idle:how:{U}", f"idle:lodge:{U}", f"idle:camp:{U}", f"nav:idle:{U}"):
        fits(click(U, cid)[0][-1])
    panels, _ = click(U, f"idle:collect:{U}")
    assert "Collected 195 animals" in fits(panels[-1]) and not d["idle"]["haul"] and f"hunt:sell_all:{U}" in ids(panels[-1])
    panels, _ = click(U, f"idle:collect:{U}")
    assert "Nothing to collect" in fits(panels[-1])


def test_camp_double_clicks_buy_one_and_old_buttons_still_work():
    tr._reset()
    d = new(money=10 ** 12)
    with tr.Harness():
        run(tr._double_click(U, f"idle:hire:0:{U}"))
        assert d["idle"]["stacks"] == 1
        run(tr._double_click(U, f"idle:upgrade:0:{U}"))
        assert d["idle"]["capacity_upgrades"] == 1
        run(tr._click(U, f"idle:hire:{U}"))                                             # buttons on messages from before
        run(tr._click(U, f"idle:upgrade:{U}"))
    assert d["idle"]["stacks"] == 2 and d["idle"]["capacity_upgrades"] == 2
    d["money"] = 0
    _, eph = click(U, f"idle:hire:2:{U}")
    assert "short" in eph[0] and d["idle"]["stacks"] == 2


def test_camp_cannot_be_collected_on_the_road_but_can_be_seen():
    tr._reset()
    d = new(level=300, first_trip_used=True)
    d["idle"].update(active=True, stacks=1, started_at=time.time(), haul=["Red Fox"])
    d["travel"] = {"dest": "forest", "origin": "village", "depart_ts": 1, "arrive_ts": time.time() + 600, "mins": 10}
    panels, _ = click(U, f"idle:collect:{U}")
    assert "when you land" in fits(panels[-1]) and buttons(panels[-1])["Collect 1"]["disabled"] and d["idle"]["haul"]
    d["travel"] = None
    click(U, f"idle:collect:{U}")
    assert not d["idle"]["haul"]


# ───────── /settings ─────────
def test_settings_is_one_screen_and_a_double_click_flips_once():
    tr._reset()
    assert {"settings", "color"} <= names() and "cleardm" not in names()
    d = new()
    comps = app.build_settings_components(U)
    text = fits(comps)
    for _g, key, _i, name, _w in app.SETTINGS:
        assert name in text
        before = app.setting_on(U, key)
        cid = next(i for i in ids(app.build_settings_components(U)) if f":{key}:" in i)
        with tr.Harness() as h:
            run(tr._double_click(U, cid))
        assert app.setting_on(U, key) is (not before), key
        assert next(i for i in ids(h.panels[-1]) if f":{key}:" in i) != cid                     # the screen shows the new state
        click(U, f"settings:toggle:{key}:{U}")                                                 # a button from before the change
        assert app.setting_on(U, key) is before, key
    assert d["notif"]["daily_dm"] is False and app.explore_enabled(U) is False
    for cid in (f"settings:page:1:{U}", f"settings:nav:main:{U}", f"settings:tutorial:{U}", f"settings:cleardm:{U}", f"settings:color:{U}",
                f"nav:color:{U}"):
        assert click(U, cid)[0], cid


def test_a_picked_color_is_saved_and_every_screen_uses_it():
    tr._reset()
    d = new()
    saved, real = [], app.user_transaction

    def spy(uid, *a, **k):
        saved.append(uid)
        return real(uid, *a, **k)
    app.user_transaction = spy
    try:
        click(U, f"hunter_color_select:{U}", ["rainbow"])
    finally:
        app.user_transaction = real
    assert d["color"] == "rainbow" and U in saved
    for build in (app.build_settings_components, app.build_color_panel_components, app.build_equip_components):
        assert build(U)[0]["accent_color"] == 0xFFB9FF
    assert "Pink" in fits(app.build_color_panel_components(U))
    d["color"] = "colorless"
    assert app.build_settings_components(U)[0]["accent_color"] not in (0, 0x2ECC71)


def test_color_lives_in_settings():
    tr._reset()
    d = new()
    comps = app.build_color_panel_components(U)
    fits(comps)
    assert f"hunter_color_hex:{U}" not in ids(comps) and f"settings:nav:main:{U}" in ids(comps)
    key = list(app.COLORS)[3]
    panels, _ = click(U, f"hunter_color_select:{U}", [key])
    assert d["color"] == key and app.color_display_name(key) in fits(panels[-1])
    d["level"], d["color"] = 1200, "#FF69B4"
    comps = app.build_color_panel_components(U)
    assert "None" not in fits(comps) and f"hunter_color_hex:{U}" in ids(comps)


# ───────── /equip ─────────
def test_equip_shows_what_is_better_and_puts_it_on_in_one_tap():
    tr._reset()
    d = new()
    comps = app.build_equip_components(U)
    assert "Bare Hands" in fits(comps) and buttons(comps)["Hunt"]["style"] == 3 and "Equip best" not in buttons(comps)
    d.update(owned_tools=["Bare Hands", "Slingshot", "Longbow", "Musket"], owned_vehicles=["Bicycle", "Dirt Bike"], vehicle="Bicycle",
             ammo_inv={"Phantom Arrow": 5, "Iron Arrow": 7})
    comps = app.build_equip_components(U)
    assert "**Longbow** and **Dirt Bike**" in fits(comps)                               # the Musket is stronger but has no ammo
    with tr.Harness() as h:
        run(tr._double_click(U, f"tools:best:{U}"))
    assert (d["tool"], d["equipped_ammo"], d["vehicle"]) == ("Longbow", "Iron Arrow", "Dirt Bike")   # never the gem ammo by itself
    assert "Equip best" not in buttons(h.panels[-1]) and "Iron Arrow" in fits(h.panels[-1])
    d["equipped_ammo"] = "Phantom Arrow"
    assert app.best_gear(U)["equipped_ammo"] == "Phantom Arrow"                         # what you chose yourself stays
    d.update(owned_tools=list(gd.TOOLS), ammo_inv={"Nuke": 3, "Iron Arrow": 1}, equipped_ammo=None)
    assert app.best_gear(U)["tool"] == "Longbow"                                        # Nukes are never picked for you
    maxed()
    for t in gd.TOOLS:
        app.data[U]["tool"], app.data[U]["equipped_ammo"] = t, None
        fits(app.build_equip_components(U))


def test_equip_without_ammo_offers_the_fix_and_the_menus_still_work():
    tr._reset()
    d = new(owned_tools=["Bare Hands", "Longbow"], tool="Longbow")
    comps = app.build_equip_components(U)
    assert "You have no" in fits(comps) and f"nav:shop_ammo:{U}" in ids(comps)
    assert "Arrow" in fits(click(U, f"nav:shop_ammo:{U}")[0][-1])
    d["ammo_inv"] = {"Wooden Arrow": 4, "Iron Arrow": 4}
    panels, _ = click(U, f"tools:load:{U}")
    assert d["equipped_ammo"] == "Wooden Arrow" and "Wooden Arrow" in fits(panels[-1])
    click(U, f"tools:ammo_equip:{U}", ["Iron Arrow"])
    click(U, f"tools:load:{U}")
    assert d["equipped_ammo"] == "Iron Arrow"
    click(U, f"tools:equip:{U}", ["Bare Hands"])
    assert d["tool"] == "Bare Hands" and d["equipped_ammo"] is None
    click(U, f"tools:equip:{U}", ["Musket"])                                            # not owned
    assert d["tool"] == "Bare Hands"
    d["owned_vehicles"] = ["Bicycle"]
    click(U, f"tools:vehicle_equip:{U}", ["Bicycle"])
    assert d["vehicle"] == "Bicycle"


# ───────── /use ─────────
def test_use_lists_what_you_own_and_uses_it_once_per_click():
    tr._reset()
    d = new()
    assert "nothing to use" in fits(app.build_use_components(U)) and f"hunt:again:{U}" in ids(app.build_use_components(U))
    crate = list(app.CRATE_TIERS)[0]
    d.update(crate_inv={crate: 30}, healing_inv={"Bandage": 2}, items={"Lucky Hammer": 2, "Scratch Pad": 1}, crates_opened=0)
    app.refresh_health(U)
    d["health"]["hp"] = 10
    comps = app.build_use_components(U)
    fits(comps)
    for kind in ("crate", "heal", "item"):
        assert f"use:pick_{kind}:{U}" in ids(comps)
    card = click(U, f"use:pick_crate:{U}", [crate])[0][-1]
    fits(card)
    assert [b for b in buttons(card) if b.startswith("Open")] == ["Open 1", "Open 5", "Open 10", "Open All (30)"]
    with tr.Harness():
        run(tr._double_click(U, f"use:go:30:5:{crate}:{U}"))
    assert d["crate_inv"][crate] == 25
    d.update(crate_inv={crate: 25}, healing_inv={"Bandage": 2}, items={"Lucky Hammer": 2, "Scratch Pad": 1})   # (crates can hold items too)
    app._use_busy.clear()
    d["crate_inv"] = {crate: 40}
    opened = d["stats"].get("crates_opened", 0)
    click(U, f"use:go:40:40:{crate}:{U}")
    assert d["stats"]["crates_opened"] == opened + 40                  # the button opens as many as it says
    d.update(crate_inv={crate: 25}, healing_inv={"Bandage": 2}, items={"Lucky Hammer": 2, "Scratch Pad": 1})
    assert "Open All (25)" in buttons(app.build_use_card_components(U, crate))
    assert fits(click(U, f"nav:use:{U}")[0][-1])
    d["health"]["hp"] = 10
    app._use_busy.clear()
    with tr.Harness() as h:
        run(tr._double_click(U, f"use:go:2:1:Bandage:{U}"))
    app._use_busy.clear()
    assert d["healing_inv"] == {"Bandage": 1} and 35 <= d["health"]["hp"] < 50 and "You use a" in fits(h.panels[-1])   # (HP also comes back over time)
    with tr.Harness() as h:
        run(tr._double_click(U, f"use:go:2:1:Lucky Hammer:{U}"))
    app._use_busy.clear()
    assert d["items"]["Lucky Hammer"] == 1 and any("double" in json.dumps(p) for p in h.panels)
    panels, _ = click(U, f"use:go:1:1:Scratch Pad:{U}")
    assert d["scratch_pad"] and "Scratch Pad" not in d["items"] and fits(panels[-1])
    assert "Finish Scratch Pad" in buttons(app.build_use_components(U))


def test_use_fits_with_everything_owned_and_every_card_reads_well():
    tr._reset()
    d = maxed()
    d.update(crate_inv={c: 9999 for c in app.CRATE_TIERS}, healing_inv={c: 9999 for c in app.HEALING_ITEMS},
             items={c: 9999 for c in app.ITEMS}, myth_items={c: 9999 for c in app.TROPHY_EFFECTS})
    comps = app.build_use_components(U)
    fits(comps)
    assert f"collection:trophies:{U}" in ids(comps)
    for name in [*app.CRATE_TIERS, *app.HEALING_ITEMS, *app.ITEMS, *app.TROPHY_EFFECTS]:
        assert ":" not in name                                                       # the name travels in the button id
        fits(app.build_use_card_components(U, name))
        assert all(len(i) <= 100 for i in ids(app.build_use_card_components(U, name)))
    assert app._use_resolve("mythic") and app._use_resolve("medkit") == "Field Medkit" and app._use_resolve("nope") is None


# ───────── /guide (and what was /info) ─────────
def test_guide_finds_anything_by_name():
    tr._reset()
    new()
    assert "guide" in names() and "info" not in names()
    for q, cat, key in (("longbow", "tools", "Longbow"), ("Bigfoot", "myths", "Bigfoot"), ("Bandage", "items", "Bandage"),
                        ("Wooden Arrow", "ammo", "Wooden Arrow"), ("biomes|tundra", "biomes", "tundra")):
        fits(app.build_guide_search_components(U, q))
        assert (app._info_state[U]["category"], app._info_state[U]["name"]) == (cat, key), q
    many = app.build_guide_search_components(U, "wolf")
    assert "results for" in fits(many) and f"info:name:{U}" in ids(many)
    none = app.build_guide_search_components(U, "zzz *x*")
    assert "Nothing called" in fits(none) and f"info:find:{U}" in ids(none) and f"info:cat:{U}" in ids(none)
    assert app._cid_opens_modal(["info", "find", U], [])
    it = types.SimpleNamespace(user=types.SimpleNamespace(id=int(U)))
    for q in ("", "wo", "a"):
        got = run(app._guide_autocomplete(it, q))
        assert 0 < len(got) <= 25 and all(len(c.name) <= 100 and "|" in c.value for c in got)
        assert all(app._info_find(c.value) for c in got)


def test_every_page_of_the_look_up_fits_and_every_entry_can_be_reached():
    tr._reset()
    for setup in (new, maxed):
        setup()
        for cat in app._INFO_CATEGORIES:
            reach = set()
            for key, _ in app._info_entries(cat):
                comps = app.info_open(U, cat, key)
                fits(comps)
                for row in comps[0]["components"]:
                    for s in row.get("components", []) if row["type"] == 1 else []:
                        if s["custom_id"].startswith("info:name"):
                            reach |= {o["value"].partition("|")[2] for o in s["options"]}
            assert reach == {k for k, _ in app._info_entries(cat)}, cat                 # 17 badges used to be missing from the menu
    panels, _ = click(U, f"info:cat:{U}", ["myths"])
    lore = click(U, f"info:lore:{U}")[0][-1]
    assert "Diet" in fits(lore) and "Diet" not in fits(panels[-1]) and "Diet" not in fits(click(U, f"info:facts:{U}")[0][-1])
    app._info_state.clear()                                                              # after a restart an old menu still opens the right page
    assert "Longbow" in fits(click(U, f"info:name:{U}", ["tools|Longbow"])[0][-1])
    assert fits(click(U, f"info:grp:{U}", ["ammo|bolt"])[0][-1])
    app.data[U]["healing_inv"] = {"Bandage": 2}
    page = app.info_open(U, "items", "Bandage")
    assert f"use:go:2:1:Bandage:{U}" in ids(page)                                        # "Use it" uses one at once
    assert "Bandage" in fits(click(U, f"use:card:Bandage:{U}")[0][-1])                   # the card on old messages still opens


def test_collection_screens_put_progress_first_and_lead_to_the_pages():
    tr._reset()
    d = new()
    hub = app.build_collection_components(U)
    fits(hub)
    assert buttons(hub)["Search"]["style"] == 3
    a, m = gd.BIOME_ANIMALS["village"][0], gd.BIOME_MYTHS["village"][0]
    d["record"], d["explore_record"] = {a: {"count": 1234, "best": 5}}, {a: 1}
    d["myth_record"], d["myth_items"] = {m: {"kills": 2}}, {gd.MYTHIC_CREATURES[m]["drop"]: 1}
    for cid in ("species", "mythicals", "regions", "trophies", "trophies_all", "hub"):
        fits(click(U, f"collection:{cid}:{U}")[0][-1])
    sp = app.build_collection_species_components(U, "village")
    assert "1,234" in fits(sp) and f"info:name:{U}" in ids(sp)
    assert m in fits(app.build_collection_mythicals_components(U, "village"))
    assert "1,234" in fits(app.info_open(U, "animals", a))


# ───────── all of them ─────────
def test_commands_are_short_and_no_text_names_one_that_is_gone():
    gone = {"travel", "biomes", "record", "log", "session", "idle", "cleardm", "info"}
    assert not gone & names()
    for c in ("world", "profile", "balance", "camp", "settings", "color", "equip", "use", "guide", "id"):
        assert len(app.bot.tree.get_command(c).description) <= 60, c
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("app.py", "game_data.py", "event_data.py", "README.md"):
        with open(os.path.join(root, name), encoding="utf-8") as fh:
            text = "\n".join(line for line in fh if not line.strip().startswith("#"))
        assert not re.findall(r"(?<![\w/.:}])/(?:%s)(?![\w/])" % "|".join(gone), text), name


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
