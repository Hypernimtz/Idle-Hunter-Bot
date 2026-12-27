"""
What the second round of test players stumbled over (everything but Team Hunt).

Runs without pytest:  python tests/test_playfix.py
"""
import asyncio
import json
import os
import re
import sys
import tempfile
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_playfix_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr            # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tr.run
U, V = "8801", "8802"


def _user(level=1, tool="Bare Hands", uid=U, **over):
    if uid == U:
        tr._reset()
        app._use_busy.clear()
    return tr._mk_user(uid, level=level, tool=tool, owned_tools=["Bare Hands", tool], **over)


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _btns(comps):
    """{custom_id: label} of every button that can be pressed."""
    return {c["custom_id"]: c.get("label", "") for c in _walk(comps) if c.get("type") == 2 and "custom_id" in c and not c.get("disabled")}


def _text(comps):
    return "\n".join(c["content"] for c in _walk(comps) if c.get("type") == 10)


def _press(cid, n=1, uid=U, values=None):
    """Press `cid` `n` times at once. Returns every panel, new message and private note that came back, in order."""
    out = []

    async def followup(interaction, comps, *, ephemeral=False, ping=None):
        out.append(("private" if ephemeral else "public", comps))
    with tr.Harness() as h:
        app.send_v2_followup = followup
        run(asyncio.wait_for(_all(tr._click(uid, cid, values) for _ in range(n)), 30))
        return [*(("panel", p) for p in h.panels), *out, *(("note", [{"type": 10, "content": m}]) for m in h.ephemerals)]


async def _all(coros):
    await asyncio.gather(*coros)


# ── 1. Fresh Tracks ──────────────────────────────────────────
def test_fresh_tracks_as_a_gift_are_on_at_once():
    d = _user(1, last_daily_date=app.today_utc())
    d["daily_last"] = {"tag": app.today_utc(), "hunts": 50, "money": 5, "gems": 0, "crates": ["Common Crate"], "late": "", "animals": 50,
                       "best": "House Sparrow", "gifts": [["Fresh Tracks", "items", 1], ["Bandage", "heal", 3]], "got": ""}
    _press(f"daily:gift:{app.today_utc()}:0:{U}", 2)
    assert d["_fresh_tracks"] and not d.get("items", {}).get("Fresh Tracks")
    panel = app.build_daily_components(U)
    assert "It is on." in _text(panel) and next(iter(_btns(panel))) == f"hunt:again:{U}"


def test_a_second_fresh_tracks_waits_in_the_bag():
    d = _user(1, items={})
    d["_fresh_tracks"] = True
    d["daily_last"] = {"tag": "x", "gifts": [["Fresh Tracks", "items", 1]], "got": ""}
    assert app.give_daily_gift(U, "x", 0, picked=True) == "Fresh Tracks" and d["items"] == {"Fresh Tracks": 1}


def test_use_fresh_tracks_is_one_press_and_offers_a_hunt():
    for old in (False, True):
        d = _user(1, items={"Fresh Tracks": 2})
        cid = f"use:card:Fresh Tracks:{U}" if old else app._use_btn(U, "Fresh Tracks", "Use Fresh Tracks")["custom_id"]
        _press(cid, 2)
        assert d["_fresh_tracks"] and d["items"] == {"Fresh Tracks": 1}
    card = app.build_use_card_components(U, "Fresh Tracks", "You found fresh tracks!")
    assert _btns(card)[f"hunt:again:{U}"] == "Hunt"


def test_fresh_tracks_always_put_their_animal_on_the_map():
    for i in range(150):
        d = _user(1)
        d["explore_mode"] = True
        app._ex_state(U)
        d["_fresh_tracks"] = True
        assert [a for a in app._ex_state(U)["animals"] if a.get("fresh") and a.get("gold")], i


# ── 2. first screen, Home, Explore, crate ────────────────────
def test_the_first_screen_names_its_own_button():
    _user()
    app.data[U]["onboarding"] = {"version": 2, "completed": False, "step": "intro", "starter_pack": None}
    comps = app.build_onboarding_components(U)
    said = re.search(r"Press \*\*(.+?)\*\*", _text(comps)).group(1)
    assert said in _btns(comps).values()


def test_home_has_a_button_for_everything_that_is_ready():
    for path in (False, True):                                    # a beginner's step comes first, the rest is "also ready"
        d = _user(30, last_daily_date="", tribe_inv="")
        d["hunters_path"] = {} if path else {"completed": True}
        d["quests"] = [{"completed": True, "claimed": False, "progress": 1, "target": 1, "description": "x", "xp_reward": 1}]
        d["idle"].update(active=True, stacks=3, started_at=time.time() - 9 * 86400)
        panel = app.build_menu_components(U, "Dora")
        todo, cids = app.menu_todo(U), [c.get("custom_id") for c in _walk(panel) if c.get("type") == 2]
        assert len(todo) >= 3 and "Also ready:" in _text(panel)
        assert all(t[2]["custom_id"] in cids for t in todo), (cids, todo)
        assert len(cids) == len(set(cids)) and sum(1 for c in _walk(panel) if "type" in c) <= 40


def test_explore_says_how_far_the_tool_reaches():
    _user(5, "Spear")
    st = app._ex_state(U)
    st.update(animals=[{"id": 1, "name": "House Sparrow", "x": st["x"] + 3, "y": st["y"], "clue": 0, "mood": "calm"}])
    real = app._ex_visible
    app._ex_visible = lambda s: list(s["animals"])
    try:
        text = _text(app.build_explore_components(U))
        assert "out of reach" in text and f"Your **Spear** reaches **{app.tool_range('Spear')}** tile" in text and "Walk closer" in text
        st["animals"][0]["x"] = st["x"] + 1
        assert "reaches" not in _text(app.build_explore_components(U))
    finally:
        app._ex_visible = real
    assert "Walking bonus" not in open(app.__file__, encoding="utf-8").read()


# ── 3. Collection ────────────────────────────────────────────
def _caught(*names, **kw):
    return {n: {**{"count": 1, "total_earned": 5, "tools": {}, "best": 5}, **kw} for n in names}


def test_every_found_animal_counts_and_a_prestige_keeps_it():
    village = app._region_species("village")
    d = _user(5, record=_caught(*village[:6]))
    gc = app.guide_completion(U)
    assert gc["species_have"] == 6 and gc["world_pct"] == round(600 / (gc["species_total"] + gc["myths_total"]), 1) and gc["regions_have"] == 0
    assert f"Animals found: **6/{gc['species_total']}**" in _text(app.build_collection_components(U))
    app.apply_account_reset(U, prestige=True)
    d["record"] = _caught(village[0])
    assert app.guide_completion(U)["species_have"] == 6
    page = _text(app.build_collection_species_components(U, "village"))
    assert f"**6/{len(village)}** found" in page and "found before you prestiged" in page
    d["explore_record"] = {a: 1 for a in village}
    assert app.guide_completion(U)["regions_have"] == 1 and "⭐" in _text(app.build_collection_regions_components(U))


def test_home_leads_to_the_collection():
    _user(5)
    assert _btns(app.build_menu_components(U, "Dora"))[f"nav:guide:{U}"] == "Collection"


def test_the_first_sale_says_the_collection_stays_once():
    _user(1)
    sold = {"count": 2, "total": 40}
    assert "stay in your collection" in _text(app.build_hunt_sold_components(U, sold))
    assert "stay in your collection" not in _text(app.build_hunt_sold_components(U, sold))


def test_new_animals_from_the_camp_say_so():
    a, b = app._region_species("village")[:2]
    d = _user(5, record=_caught(a))
    d["idle"].update(active=True, stacks=1, started_at=time.time(), haul=[a, a, b])
    res = app.collect_idle_haul(U)
    panel = app.build_idle_haul_result_components(U, res)
    assert res["new_species"] == [b] and "**1 new animal** for your collection" in _text(panel) and _text(panel).count("new for you") == 1
    assert f"nav:guide:{U}" in _btns(panel)
    d["idle"]["haul"] = [a, b]
    assert "🆕" not in _text(app.build_idle_haul_result_components(U, app.collect_idle_haul(U)))


# ── 4. the hunt result of a beginner ─────────────────────────
def _hunt(animal="House Sparrow", **res):
    app.data[U]["hunt_cd"] = 0
    r = app.run_hunt(U, forced_animal=animal)
    r.update(res)
    return app.build_hunt_components(U, r)


def test_a_beginner_gets_five_buttons_and_never_more():
    tok = app._ix_public.set(True)
    try:
        d = _user(3, crate_inv={"Common Crate": 2})
        d["stats"]["lifetime_hunts"] = 4
        assert list(_btns(_hunt(crate_drops={})).values()) == ["Hunt Again", "Sell All", "Hunt together", "Explore: up to 2x", "Home"]
        d["quests"] = [{"completed": True, "claimed": False, "progress": 1, "target": 1, "description": "x", "xp_reward": 1}]
        got = list(_btns(_hunt(crate_drops={"Common Crate": 1})).values())
        assert len(got) == 5 and "Claim quest" in got and any(x.startswith("Open Crate") for x in got) and got[-1] == "Home"
        d["quests"], d["stats"]["lifetime_hunts"] = [], 400
        many = _btns(_hunt())
        assert len(many) > 5 and "Play too" in many.values()
        d["record"] = {}
        assert "Collection" in _btns(_hunt()).values()                       # something new was caught
    finally:
        app._ix_public.reset(tok)


def test_a_beginner_hears_one_new_thing_per_hunt():
    d = _user(3)
    d["stats"]["lifetime_hunts"] = 4
    app.season_state(U)["notes"] = ["season one", "season two"]
    first = _text(_hunt(shard_drops={"common": 1}))
    assert "small pieces" in first and "season one" not in first
    second, third = _text(_hunt()), _text(_hunt())
    assert "season one" in second and "season two" not in second and "season two" in third


def test_after_the_first_tool_explore_is_offered():
    d = _user(2, "Slingshot")
    d["onboarding"] = {"version": 2, "completed": False, "step": "done", "starter_pack": None}
    comps = app.build_onboarding_components(U)
    assert "Try Explore" in _text(comps) and f"explore:on:{U}" in _btns(comps)


def test_the_tribe_day_is_only_for_players_with_a_tribe():
    d, real = _user(30), app.theme_key
    app.theme_key = lambda *a: "tribe"
    try:
        assert not app.theme_useful(U)
        tr._mk_tribe("Wolves", U)
        assert app.theme_useful(U) and d["tribe"] == "Wolves"
    finally:
        app.theme_key = real


# ── 5. after a finished region ───────────────────────────────
def _finish(biome, level, tool, **over):
    order = [b for b, _ in gd.BIOME_LEVELS]
    found = [x for b in order[:order.index(biome) + 1] for x in app._region_species(b)]
    return _user(level, tool, biome=biome, record=_caught(*found), **over)


def test_after_a_region_nobody_is_sent_far_away():
    last = gd.BIOME_LEVELS[-1][0]
    d = _finish(last, 940, "Cosmic RPG")
    for a in app._region_species("village")[:3]:
        del d["record"][a]                                      # a veteran who never finished the first region
    assert app.region_next(U, last) == ("", "")
    line, btn = app.region_found_line(U, last), app._region_go_btns(U, last)
    n = len(gd.BIOME_MYTHS[last])
    assert "Village" not in line.split("\n")[1] and f"**0 of {n}** here" in line and btn[0]["custom_id"] == f"collection:mythicals:{U}"
    page = _text(app.build_collection_mythicals_components(U, last))
    assert f"**0 of {n}** beaten here" in page and "How to meet one" in page and re.search(r"1 of \d+ hunts", page)

    _finish("small_desert", 62, "Cosmic RPG")
    assert "Sunken Coast" not in app.region_found_line(U, "small_desert") and "Mythicals" in app.region_found_line(U, "small_desert")
    _finish("small_desert", 90, "Cosmic RPG")
    assert "opens at level 100" in app.region_found_line(U, "small_desert")
    _finish("village", 12, "Cosmic RPG")
    assert app.region_next(U, "village")[1] == "forest" and app._region_go_btns(U, "village")[0]["custom_id"] == f"world:go:forest:{U}"


def test_a_region_you_have_no_tool_for_leads_to_the_shop():
    _finish("village", 12, "Bare Hands")
    assert "Power 2" in app.region_found_line(U, "village") and list(_btns(app._region_go_btns(U, "village"))) == [f"nav:shop_tools:{U}"]


def test_after_the_mythicals_comes_the_crown_or_a_friend():
    _finish("small_desert", 62, "Cosmic RPG", myth_record={c: {"kills": 1} for c in gd.BIOME_MYTHS["small_desert"]})
    real = app.crown_here
    try:
        app.crown_here = lambda: ""
        assert "Hunt together" in app.region_found_line(U, "small_desert") and not app._region_go_btns(U, "small_desert")
        app.crown_here = lambda: "77"
        assert "crown" in app.region_found_line(U, "small_desert")
    finally:
        app.crown_here = real


# ── 6. shop ──────────────────────────────────────────────────
def test_tools_opens_at_the_next_tool_worth_buying():
    names = [n for n, _ in gd.get_all_tools_sorted()]
    _user(62, "Crossbow", biome="small_desert")
    t = app.next_worth_tool(U)
    assert app.tool_hunt_money(U, t) >= 1.1 * app.tool_hunt_money(U, "Crossbow") or gd.BIOME_TOOL_TIER["small_desert"] > gd.TOOLS["Crossbow"]["tier"]
    app._tool_shop_page[U] = 0
    panel = _press(f"shop:tab_dd:{U}", values=["tools"])[0][1]
    assert f"Page {names.index(t) // app.SHOP_PER_PAGE + 1}/" in json.dumps(panel) and f"**{t}**" in _text(panel)
    before = names.index(t) // app.SHOP_PER_PAGE
    _press(f"shop:tool_next:{U}")
    assert app._tool_page(U) == before + 1


def test_you_can_buy_is_only_for_real_upgrades_and_not_every_hunt():
    for tool in [n for n, _ in gd.get_all_tools_sorted() if n != "Nuke Launcher"][:-1]:
        d = _user(1000, tool, biome="village", money=10 ** 15, gems=10 ** 9)
        d["quests"], d["weekly_quests"] = [], []
        t = app.next_worth_tool(U)
        if t:
            opens = any(gd.BIOME_TOOL_TIER[b] > gd.TOOLS[tool]["tier"] for b, _ in gd.BIOME_LEVELS)
            assert opens or app.tool_hunt_money(U, t) >= 1.1 * app.tool_hunt_money(U, tool), (tool, t)
    d = _user(12, "Slingshot", money=10 ** 9)
    d["quests"], d["weekly_quests"] = [], []
    said = []
    for n in range(1, 21):
        d["stats"]["lifetime_hunts"] = n
        said.append("You can buy" in app.next_goal_line(U))
        assert said[-1] == ("You can buy" in app.next_goal_line(U))       # drawn again: the same
    assert said.count(True) == 2 and said[0] and said[10]


def test_buy_ammo_says_what_it_costs():
    d = _user(60, "Longbow", money=1_000_000, ammo_inv={})
    label = app.buy_ammo_label(U)
    ok, text = app.quick_buy_ammo(U)
    cost = 1_000_000 - d["money"]
    assert ok and cost > 0 and label == f"Buy Ammo: 50 for ◈ {cost:,}"
    d["money"] = 0
    assert app.buy_ammo_label(U) == "Buy Ammo"


# ── 7. camp, crown, daily, duel ──────────────────────────────
def test_the_camp_shows_every_friend_and_why_one_cannot_be_helped():
    d = _user(20)
    for uid, haul in ((V, 15), ("8803", 3)):
        x = _user(20, uid=uid, username=f"u{uid}")
        x["idle"].update(active=True, stacks=1, started_at=time.time(), haul=["House Sparrow"] * haul)
    d["idle"].update(active=True, stacks=1, started_at=time.time())
    real = {n: getattr(app, n) for n in ("camps_server", "_in_crew")}
    app.camps_server, app._in_crew = (lambda: "77"), (lambda g, u: True)
    app._crew["77"] = {V: 1.0, "8803": 2.0}
    d["stats"]["lifetime_hunts"] = 100
    try:
        panel = app.build_idle_components(U)
        assert "camp full, 15 of 15 (no room for more animals until they empty it)" in _text(panel) and "3/15 animals" in _text(panel)
        assert {f"crew:camp:{V}:{U}", f"crew:camp:8803:{U}"} <= set(_btns(panel))
        assert all(len(r["components"]) <= 5 for r in _walk(panel) if r.get("type") == 1)
        app._crew["77"] = {}
        assert "You can visit the camps of friends" in _text(app.build_idle_components(U))
    finally:
        for n, f in real.items():
            setattr(app, n, f)
        app._crew.pop("77", None)


def test_the_daily_shows_its_factor_only_when_it_matters():
    for days, shown in ((0, False), (5, False), (30, True)):
        _user(5, last_daily_date="", daily_streak=days)
        assert bool(re.search(r"\+\d+%\*\* bonus", _text(app.build_daily_components(U)))) == shown, days


def test_sudden_death_gives_each_side_one_turn_as_the_hunter():
    d = {"a": U, "b": V, "first": U, "round": app.FD_ROUNDS + 1, "idle": 0, "scores": {U: 7, V: 4}}
    assert app._fd_next_state(d) == "next"
    first = app._fd_roles(d)[0]
    d["round"] += 1
    assert app._fd_roles(d)[0] != first and app._fd_next_state(d) == "a"
    d["scores"][V] = 7
    assert app._fd_next_state(d) == "draw"


# ── 8. prestige ──────────────────────────────────────────────
def test_prestige_says_first_what_stays_and_the_best_ever_survives():
    d = _user(1000, "Cosmic RPG", money=3 * app.prestige_cost(0), record=_caught("House Sparrow", best=900))
    text = _text(app.build_prestige_components(U))
    order = [text.index(x) for x in ("This stays", "You also get", "Others see", "faster", "Best ever", "This starts again")]
    assert order == sorted(order) and "You lose" not in text and "17% fewer hunts" in text
    app.apply_account_reset(U, prestige=True)
    assert d["level"] == 1 and not d["record"] and d["best_ever"]["level"] == 1000 and d["best_ever"]["catch"] == ["House Sparrow", 900]
    d["record"] = _caught("House Mouse", best=10)
    assert app.best_ever(U)["catch"][0] == "House Sparrow" and "level **1,000**" in app.best_ever_line(U)
    saved = app.backend.User.from_dict(json.loads(json.dumps(d))).to_dict()
    assert saved["best_ever"] == d["best_ever"] and saved["found_before"] == d["found_before"]


# ── 9. owner screen ──────────────────────────────────────────
def test_the_owner_page_says_where_the_drop_button_is_and_the_goal_leads_back():
    _user(5)
    boss, guest = app.build_owner_components(U, True), app.build_owner_components(U, False)
    assert "Press **Start a drop** below" in _text(boss) and "Start a drop" in _btns(boss).values()
    assert "only for people who can manage the server" in _text(guest) and "Start a drop" not in _btns(guest).values()
    assert "Everyone in the channel sees the card" in _text(boss) and len(_text(boss)) < 4000
    goal = _press(f"sgoal:view:owner:{U}")[0][1]
    assert f"owner:info:{U}" in _btns(goal) and f"nav:tribe:{U}" not in _btns(goal)
    assert f"nav:tribe:{U}" in _btns(_press(f"sgoal:view:{U}")[0][1])
    assert "Only you see that message" in _text(app._events_idle_panel(U))


# ── 10. a quiet chat ─────────────────────────────────────────
class _Web:
    """Discord as far as a command sees it: every request, and a message id for every new message."""
    def __init__(self):
        self.sent, self.gone, self.n = [], [], 100

    async def request(self, route, json=None, form=None, files=None, **kw):
        if route.method == "DELETE":
            self.gone.append(route.url.rsplit("/", 1)[-1])
            return None
        body = json if json is not None else __import__("json").loads(form[0]["value"])
        self.n += 1
        self.sent.append((str(self.n), bool(body.get("flags", 0) & 64), body["components"]))
        return {"id": str(self.n)}


def _command(web, cmd, uid=U, guild=77, channel=42, **kw):
    """Type a slash command. Returns (was it private, [(id, private, panel)...])."""
    it = tr.FakeInteraction(uid, "")
    it.data, it.user.name, it.extras = {}, f"user{uid}", {}
    it.type, it.message = app.discord.InteractionType.application_command, None
    it.guild_id, it.channel_id, it.application_id, it.token = guild, channel, 1, f"tok{web.n}"
    it.client = type("C", (), {"http": web})()
    deferred = {}

    async def defer(**k):
        it.response.done = True
        deferred.update(k)
    it.response.defer = defer
    before, app._data_loaded_ok = len(web.sent), True
    run(asyncio.wait_for(cmd.callback(it, **kw), 30))
    return bool(deferred.get("ephemeral")), web.sent[before:]


def test_the_commands_about_yourself_answer_only_you_in_a_server():
    for cmd in (app.help_cmd, app.menu_cmd, app.settings_cmd, app.balance_cmd):
        web = _Web()
        _user(20, "Longbow", stats={"lifetime_hunts": 300}, theme_notice_day=app.today_utc())
        private, sent = _command(web, cmd)
        assert private and sent and all(p for _, p, _ in sent), cmd.name
        private, sent = _command(web, cmd, guild=None)
        assert not private and not sent[0][1], cmd.name


def test_a_newcomers_tutorial_is_private_and_a_real_hunt_is_public():
    web = _Web()
    d = _user(1)
    d["onboarding"] = {"version": 2, "completed": False, "step": "intro", "starter_pack": None}
    assert app.onboarding_active(U)
    private, sent = _command(web, app.hunt_cmd)
    assert private and sent[0][1] and d.get("_private_start")
    d["onboarding"] = {"version": 2, "completed": True, "step": "done", "starter_pack": None}
    assert not app.onboarding_active(U)
    private, sent = _command(web, app.hunt_cmd)
    assert not private and not sent[0][1]


def test_a_new_hunt_takes_away_your_last_card_unless_someone_used_it():
    web = _Web()
    d = _user(20, "Longbow", stats={"lifetime_hunts": 300}, theme_notice_day=app.today_utc())
    app._hunt_cards.clear()

    def hunt(**kw):
        _command(web, app.hunt_cmd, **kw)
        return app._hunt_cards.get(U, {}).get("id")
    from unittest import mock
    with mock.patch.object(app.RateLimiter, "can_hunt", side_effect=_yes), mock.patch.object(app, "explore_enabled", lambda u: False), \
            mock.patch.object(app, "player_in_combat", lambda u: False), mock.patch.object(app, "tracking_active", lambda u: False), \
            mock.patch.object(app, "run_hunt", lambda u: {"ok": False, "tracking_pending": True}), \
            mock.patch.object(app, "build_tracking_components", lambda u, *a, **k: [{"type": 17, "components": [{"type": 10, "content": "hunt"}]}]):
        first, second = hunt(), hunt()
        assert first and second and first != second and web.gone == [first]
        app._hunt_card_pressed(_on(second, U), ["hunt", "again", U])             # your own Hunt button: still your card
        third = hunt()
        assert web.gone == [first, second]
        app._hunt_card_pressed(_on(third, V), ["hunt", "join", U])               # a friend used it: it stays
        fourth = hunt()
        assert web.gone == [first, second]
        app._hunt_card_pressed(_on(fourth, U), ["team", "go"])                   # it is a team hunt now
        fifth = hunt()
        assert web.gone == [first, second]
        hunt(channel=43)                                                          # another channel
        assert web.gone == [first, second]
        sixth = hunt()
        app._hunt_cards[U]["ts"] -= app.HUNT_CARD_TTL + 1                         # too old
        seventh = hunt()
        assert web.gone == [first, second] and fifth and sixth
        with mock.patch.object(app, "player_in_combat", lambda u: True):          # a fight is running: hands off
            hunt()
        assert web.gone == [first, second] and seventh
        assert hunt(guild=None) and web.gone == [first, second]                   # not in a private chat


async def _yes(*a, **k):
    return True, 0


def _on(mid, uid):
    return type("I", (), {"message": type("M", (), {"id": int(mid)})(), "user": type("P", (), {"id": int(uid)})()})()


def test_welcome_back_names_the_new_thing_once():
    d = _user(20, "Longbow", last_daily_date=app.today_utc())
    d["quests"], d["weekly_quests"] = [], []
    mark = app._ix_public.set(True)
    try:
        d["_back"] = True
        assert "New: **Hunt together**" in _text(app.return_card(U, []))
        d["_back"] = True
        assert "Hunt together" not in _text(app.return_card(U, []))
    finally:
        app._ix_public.reset(mark)


def test_home_names_the_mythicals_when_a_veteran_has_every_animal_here():
    biome = app.BIOME_LEVELS[-1][0]
    d = _user(1040, "Nuke Launcher", biome=biome, last_daily_date=app.today_utc(),
              record=_caught(*(a for b, _l in app.BIOME_LEVELS for a in app._region_species(b))))
    d["owned_tools"] = list(app.TOOLS)
    d["quests"], d["weekly_quests"] = [], []
    text, btn = app._menu_goal(U)
    assert "the Mythicals" in text and btn["custom_id"] == f"collection:mythicals:{U}"
    d["record"] = {}
    assert "Mythicals" not in app._menu_goal(U)[0]


# ── 11. easier words ─────────────────────────────────────────
def test_the_first_daily_ever_explains_itself_and_later_ones_do_not():
    d = _user(3, last_daily_date="", daily_card=0)
    first = _text(app.build_daily_components(U))
    assert "Daily reward · day 1" in first and "once a day" in first and "You fill one circle" in first
    d.update(last_daily_date="2026-01-01", daily_card=1)
    later = _text(app.build_daily_components(U))
    assert "Daily reward · day" in later and "once a day" not in later and "You fill one circle" not in later
    for text in (first, later, app._howto_daily(U), _text(app.build_daily_components(U, claimed=True))):
        assert "trap" not in text.lower() and " hunts" not in text            # a reward, not a second camp
        assert "tamp" not in text.replace("timestamp", "") and "Trail card" not in text


def test_the_hard_words_are_gone():
    texts = json.dumps([gd.ROLE_INFO, gd.ROLE_PLAIN, gd.BIOME_RULES], ensure_ascii=False)
    for word in ("Hauler", "No weak side", "Held Tracks", "extra point here", "surprise animals"):
        assert word not in texts, word


def test_a_command_answers_first_and_the_private_notices_come_after():
    """Discord shows the first message after a public "thinking" to everybody, also when it was meant to be private."""
    import discord
    _user(level=20)
    order, keep = [], {n: getattr(app, n) for n in ("_notices", "NOTICE_DELAY_S", "update_user_servers", "_data_loaded_ok", "maintenance_mode")}

    async def notices(_i, _u):
        order.append("notice")

    async def none(*_a, **_k):
        return None
    app._notices, app.NOTICE_DELAY_S, app.update_user_servers, app._data_loaded_ok, app.maintenance_mode = notices, .02, none, True, False
    try:
        for kind, want in ((discord.InteractionType.application_command, ["answer", "notice"]), (discord.InteractionType.component, ["notice", "answer"])):
            order.clear()

            async def go():
                it = tr.FakeInteraction(U, "hunt:go:" + U)
                it.type = kind
                it.user.name = "x"
                if kind == discord.InteractionType.application_command:
                    it.data = {}
                assert await app._common_init(it) == U
                order.append("answer")
                await asyncio.sleep(.08)
            run(go())
            assert order == want, (kind, order)
    finally:
        for n, v in keep.items():
            setattr(app, n, v)


def test_the_dearest_tool_earns_more_than_the_one_before_it():

    t = lambda name: gd.TOOLS[name]["multi_catch"] * gd.tool_pay(name) * (1 + 2 * app.rare_catch_chance(gd.TOOLS[name]["boost_luck"]))
    assert t("Nuke Launcher") > 1.04 * t("Cosmic RPG")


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
