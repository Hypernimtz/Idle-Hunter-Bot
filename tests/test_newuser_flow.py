"""
What a new player runs into between two hunts: claiming quests on the hunt result, playing where friends can see it, the "Play too"
button, coming back after a day, finishing a region, and the small wrongs of the Explore map.

Runs without pytest:  python tests/test_newuser_flow.py
"""
import asyncio
import json
import os
import random
import re
import sys
import time
import types

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_races as tr            # noqa: E402
import test_growth as tg           # noqa: E402
import app                         # noqa: E402
import backend                     # noqa: E402

run, A, B = tr.run, "8701", "8702"
SERVER = {"guild": 777}


def _user(uid, **over):
    d = tr._mk_user(uid, **over)
    d["quests"], d["weekly_quests"] = [], []
    d["last_daily_date"] = app.today_utc()
    return d


def _quest(qid, done=True, **over):
    return dict({"id": qid, "template": app.QUEST_TEMPLATES[0]["id"], "stat": "x", "label": "Catch 3 animals", "goal": 3, "progress": 3 if done else 1, "completed": done, "claimed": False,
                 "xp_reward": 10, "money_reward": 100}, **over)


def _buttons(blob_or_comps):
    """custom_id -> button, and the length of every button row checked on the way."""
    comps = json.loads(blob_or_comps) if isinstance(blob_or_comps, str) else blob_or_comps
    out, n = {}, 0

    def walk(x):
        nonlocal n
        if isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            n += "type" in x and x.get("type") in (1, 2, 3, 9, 10, 11, 12, 14, 17)
            if x.get("type") == 1:
                assert 1 <= len(x["components"]) <= 5, x
            if x.get("type") == 2 and "custom_id" in x:
                assert x["custom_id"] not in out, x["custom_id"]          # Discord refuses a repeated custom_id
                out[x["custom_id"]] = x
            for y in x.values():
                walk(y)
    walk(comps)
    assert n <= 40, n
    return out


class _Map:
    """Explore panels as text, without drawing the picture."""

    def __enter__(self):
        self.shown, self.saved = [], app.explore_show

        async def show(interaction, uid, *, new=False, ephemeral=False, **kw):
            comps = kw.get("top", []) + app.build_explore_components(uid, image=False)
            self.shown.append(({"new": new, "ephemeral": ephemeral}, json.dumps(comps, ensure_ascii=False)))
        app.explore_show = show
        return self

    def __exit__(self, *a):
        app.explore_show = self.saved


# ── A1: claim on the hunt result ──────────────────────────────
def test_a_hunt_result_with_a_finished_quest_has_a_claim_button():
    with tg._InServer(), tg._Clicks() as c:
        tr._reset()
        d = _user(A)
        d["stats"]["lifetime_hunts"] = 500
        assert f"hunt:claim:{A}" not in _buttons(c.press(A, f"hunt:again:{A}", **SERVER)[0][1])
        d["quests"], d["weekly_quests"] = [_quest("q1"), _quest("q2", done=False)], [_quest("w1")]
        b = _buttons(c.press(A, f"hunt:again:{A}", **SERVER)[0][1])
        assert b[f"hunt:claim:{A}"]["label"] == "Claim 2 quests"
        money = d["money"]
        out = c.press(A, f"hunt:claim:{A}", **SERVER)
        assert d["money"] == money + 200 and [q["claimed"] for q in d["quests"] + d["weekly_quests"]] == [True, False, True]
        assert out[-1][0] == "edit" and "2 quests claimed" in out[-1][1] and "◈200" in out[-1][1] and f"hunt:again:{A}" in _buttons(out[-1][1])
        out = c.press(A, f"hunt:claim:{A}", **SERVER)                                 # a double click pays nothing and says so
        assert d["money"] == money + 200 and [k for k, _ in out] == ["private"] and "already claimed" in out[0][1]


def test_a_stranger_cannot_claim_and_the_switch_works():
    with tg._InServer(), tg._Clicks() as c:
        tr._reset()
        d, _ = _user(A), _user(B)
        d["quests"] = [_quest("q1")]
        out = c.press(B, f"hunt:claim:{A}", **SERVER)
        assert "controlled by" in out[0][1] and not d["quests"][0]["claimed"]
        assert app._hunt_claim_btns(A)
        app.FEATURE_HUNT_CLAIM = False
        try:
            assert not app._hunt_claim_btns(A)
        finally:
            app.FEATURE_HUNT_CLAIM = True


def test_the_explore_map_claims_and_stays_on_the_map():
    with tg._InServer(), tg._Clicks() as c, _Map() as m:
        tr._reset()
        d = _user(A, explore_mode=True)
        d["stats"]["lifetime_hunts"] = 500
        d["quests"] = [_quest("q1")]
        c.press(A, f"hunt:again:{A}", **SERVER)
        assert _buttons(m.shown[-1][1])[f"hunt:claim:{A}"]["label"] == "Claim quest"
        c.press(A, f"hunt:claim:{A}", **SERVER)
        assert d["quests"][0]["claimed"] and "1 quest claimed" in m.shown[-1][1] and f"explore:fire:{A}" in _buttons(m.shown[-1][1])
        assert f"hunt:claim:{A}" not in m.shown[-1][1]


# ── A2: hunts of new players are seen in the channel ──────────
def test_a_new_players_hunt_from_a_private_message_goes_to_the_channel():
    with tg._InServer(), tg._Clicks() as c, _Map() as m:
        tr._reset()
        d = _user(A)
        for n, public in ((3, True), (98, True), (200, False)):
            d["stats"]["lifetime_hunts"] = n
            out = c.press(A, f"hunt:again:{A}", private=True, **SERVER)
            assert out[0][0] == ("public" if public else "edit"), n
            assert any("Your hunt is in the channel" in t for _, t in out) == public
        d["stats"]["lifetime_hunts"] = 3
        for kw in ({"guild": 555}, {}, {"guild": 777, "perms": app.discord.Permissions(view_channel=True)}):
            assert c.press(A, f"hunt:again:{A}", private=True, **kw)[0][0] == "edit", kw
        assert c.press(A, f"hunt:again:{A}", **SERVER)[0][0] == "edit"                 # on a public card nothing changes
        d["explore_mode"] = True
        for cid in (f"hunt:again:{A}", f"explore:on:{A}"):                             # the map moves the same way
            c.press(A, cid, private=True, **SERVER)
            assert m.shown[-1][0] == {"new": True, "ephemeral": False}, cid


# ── A3: "Play too" ────────────────────────────────────────────
def test_play_too_is_on_public_cards_only_and_fits_the_row():
    with tg._InServer(), tg._Clicks() as c, _Map() as m:
        tr._reset()
        d = _user(A)
        d["stats"]["lifetime_hunts"] = 500
        d["quests"] = [_quest("q1")]
        cid = f"hunt:join:{A}"
        for kw, want in ((SERVER, True), ({}, False), ({"guild": 777, "private": True}, False)):
            text = c.press(A, f"hunt:again:{A}", **kw)[0][1]
            assert (cid in _buttons(text)) == want and "Anyone can press" not in text, kw
        d["explore_mode"] = True
        for kw, want in ((SERVER, True), ({}, False)):
            c.press(A, f"hunt:again:{A}", **kw)
            assert (cid in _buttons(m.shown[-1][1])) == want, kw
        d["explore_mode"] = False
        d["stats"]["lifetime_hunts"] = 3       # a beginner's card has five buttons: friends get "Hunt together", also when it moves to the channel
        got = _buttons(c.press(A, f"hunt:again:{A}", private=True, **SERVER)[0][1])
        assert "team:go" in got and cid not in got


def test_play_too_starts_the_friends_own_hunt():
    with tg._InServer(), tg._Clicks() as c:
        tr._reset()
        a, b = _user(A), _user(B)
        out = c.press(B, f"hunt:join:{A}", **SERVER)
        assert out[0][0] == "public" and f"hunt:again:{B}" in _buttons(out[0][1])
        assert b["stats"]["lifetime_hunts"] == 1 and a["stats"].get("lifetime_hunts", 0) == 0
        out = c.press(A, f"hunt:join:{A}", **SERVER)                                  # the owner: a short private line, no hunt
        assert [k for k, _ in out] == ["private"] and "for your friends" in out[0][1] and a["stats"].get("lifetime_hunts", 0) == 0
        app.data.pop(B)                                                               # someone brand new: the tutorial
        out = c.press(B, f"hunt:join:{A}", **SERVER)
        assert [k for k, _ in out] == ["private"] and f"onb:hunt:{B}" in out[0][1]


# ── A4: back after a day ──────────────────────────────────────
def _away(uid, hours):
    app.data[uid]["stats"]["last_active_ts"] = time.time() - hours * 3600
    app.track_play_time(uid)


def test_the_first_hunt_after_a_day_away_says_what_waits_once():
    with tg._InServer(), tg._Clicks() as c:
        tr._reset()
        d = _user(A)
        d["stats"]["lifetime_hunts"] = 500
        d["last_daily_date"], d["quests"] = "2020-01-01", [_quest("q1")]
        d["idle"]["haul"] = ["Rabbit"] * 7
        _away(A, 5)
        assert "Welcome back" not in c.press(A, f"hunt:again:{A}", **SERVER)[0][1]
        _away(A, 21)
        text = c.press(A, f"hunt:again:{A}", **SERVER)[0][1]
        assert "**Welcome back!** Waiting for you: your daily reward, 1 finished quest and 7 animals in your camp." in text
        assert json.loads(text)[0]["components"][1]["components"][0]["custom_id"] == f"daily:claim:{A}"
        _buttons(text)
        assert "Welcome back" not in c.press(A, f"hunt:again:{A}", **SERVER)[0][1]     # once


def test_the_return_line_only_says_what_is_true():
    tr._reset()
    d = _user(A)
    app.track_play_time(A)                                                            # a first visit is not a return
    assert not d.get("_back")
    panel = app.build_menu_components(A, "Ann")
    _away(A, 30)
    assert app.return_card(A, panel) is panel and not d.get("_back")                  # nothing waits: no line
    d["quests"] = [_quest("q1")]
    _away(A, 30)
    menu = app.return_card(A, app.build_menu_components(A, "Ann"), "quests:claimall")
    assert "Waiting for you: 1 finished quest." in json.dumps(menu) and len(menu) == 2
    _buttons(menu)                                                                    # the same button is not there twice
    d["quests"], d["idle"]["haul"] = [], ["Rabbit"]
    d["travel"] = {"dest": "forest", "arrive_ts": time.time() + 600}
    assert app.is_traveling(A)
    _away(A, 30)
    assert app.return_card(A, panel) is panel                                         # a camp nobody can empty on a trip


def test_the_return_line_is_on_the_explore_map_too():
    class Interaction:
        pass
    sent = []

    async def smart(interaction, comps):
        sent.append(comps)

    async def no_picture(uid):
        return None
    saved = app.smart_update_v2, app.explore_image
    app.smart_update_v2, app.explore_image = smart, no_picture
    try:
        tr._reset()
        d = _user(A, explore_mode=True)
        d["last_daily_date"] = "2020-01-01"
        _away(A, 21)
        run(app.explore_show(Interaction(), A))
        run(app.explore_show(Interaction(), A))
        assert "Waiting for you: your daily reward." in json.dumps(sent[0]) and len(sent[1]) == 1
        _buttons(sent[0])
    finally:
        app.smart_update_v2, app.explore_image = saved


# ── A5: every animal of a region found ────────────────────────
def _almost_all(uid, biome="village"):
    """Everything of the region caught before, except one animal: (the player, that animal)."""
    d = _user(uid)
    d["stats"]["lifetime_hunts"] = 500
    species = app._region_species(biome)
    d["record"] = {a: {"count": 1, "best": 1, "total_earned": 1, "tools": {}} for a in species[1:]}
    return d, species[0]


def test_the_last_animal_of_a_region_is_celebrated_once_with_the_next_step():
    tr._reset()
    d, last = _almost_all(A)
    res = app.run_hunt(A, forced_animal=last)
    assert res["region_found"] == "village"
    text = json.dumps(app.build_hunt_components(A, res), ensure_ascii=False)
    assert f"You found all {len(app._region_species('village'))} animals of the Village!" in text
    assert "opens at level 10. You are level" in text and "world:go:" not in text     # not open yet: the level, no trip
    d["hunt_cd"] = 0
    res = app.run_hunt(A, forced_animal=last)
    assert res["ok"] and not res["region_found"] and "You found all" not in json.dumps(app.build_hunt_components(A, res))


def test_an_open_next_region_gets_a_travel_button():
    tr._reset()
    d, last = _almost_all(A)
    d["level"], d["quests"], d["owned_tools"] = 12, [_quest("q1")], ["Bare Hands", "Longbow"]
    res = app.run_hunt(A, forced_animal=last)
    b = _buttons(app.build_hunt_components(A, res))
    assert b[f"world:go:forest:{A}"]["label"] == "Go to Forest"
    with tg._Clicks() as c:
        assert "Go now" in c.press(A, f"world:go:forest:{A}")[0][1]
    d["record"].update({a: {"count": 1, "best": 1, "total_earned": 1, "tools": {}} for a in app._region_species("forest")})
    assert "Woods** opens at level 25" in app.region_next(A, "village")[0]            # a finished region is skipped
    d["record"] = {a: {"count": 1} for k in app.BIOME_NAMES for a in app._region_species(k)}
    assert app.region_next(A, "village") == ("You have now found the animals of every region.", "")


def test_a_fight_or_a_shot_can_find_the_last_animal_too():
    tr._reset()
    d, last = _almost_all(A)
    d["level"], d["fight"], d["owned_tools"] = 12, {"eid": "x", "animal": last, "hp": 0}, ["Bare Hands", "Longbow"]
    out = app._animal_fight_win(A, last, "village")
    comps = app.build_animal_fight_outcome_components(A, out)
    assert "You found all" in json.dumps(comps) and f"world:go:forest:{A}" in _buttons(comps)
    d, last = _almost_all(B)
    d["explore_mode"] = True
    st = app._ex_state(B)
    st["animals"] = [dict(app._ex_make(st, last, st["x"], st["y"] + 1))]
    real = app._ex_hit_chance
    app._ex_hit_chance = lambda *a, **k: 1.0
    try:
        for _ in range(30):                                                           # (now and then the shot starts a fight)
            d["fight"], d["hunt_cd"] = None, 0
            if app.explore_fire(B)["kind"] == "caught":
                break
    finally:
        app._ex_hit_chance = real
    assert "You found all" in st["msg"] and "opens at level 10" in st["msg"], st["msg"]


# ── A6: no old news on the map ────────────────────────────────
def test_opening_the_map_again_does_not_repeat_the_last_catch():
    with tg._InServer(), tg._Clicks() as c, _Map() as m:
        tr._reset()
        d = _user(A)
        d["stats"]["lifetime_hunts"] = 500
        for cid in (f"hunt:again:{A}", f"explore:on:{A}"):
            d["explore_mode"] = True
            st = app._ex_state(A)
            st["msg"], st["confirm_new"] = "**You caught a Rabbit!**", True
            steps = st["steps"]
            c.press(A, cid, **SERVER)
            assert "You caught" not in m.shown[-1][1] and "Really start new?" not in m.shown[-1][1], cid
            assert app._ex_state(A) is st and st["steps"] == steps                    # the same trip goes on


# ── A7: a rustling bush is a bush you can see ─────────────────
def test_a_rustling_bush_is_always_on_the_picture():
    tr._reset()
    d = _user(A, explore_mode=True)
    d["level"], said, fogged = 200, 0, 0
    random.seed(7)
    for trip in range(60):
        d["biome"] = ("village", "forest", "swamp", "sunken_coast", "small_desert")[trip % 5]
        d["explore"] = None
        st = app._ex_state(A)
        for _ in range(35):
            d["fight"], d["health"]["hp"], d["_boss"], d["tracking"] = None, 100, None, None
            if app.explore_move(A, random.choice("nsew"))["kind"] != "moved":
                continue
            snap = app._ex_snapshot(A)
            near = {(tx, ty) for ty, row in enumerate(snap["cells"]) for tx, k in enumerate(row) if k == "bush"
                    and app._ex_dist(tx, ty, snap["hx"], snap["hy"]) <= snap["sight"]}
            hidden = {(a["x"] - snap["cx"], a["y"] - snap["cy"]) for a in st["animals"] if a["clue"] > 0}
            fogged += snap["sight"] < 99
            if "bush nearby is rustling" in st["msg"]:
                said += 1
                assert near & hidden, (d["biome"], snap["sight"], st["msg"])
            if "Rustling bush" in json.dumps(app.build_explore_components(A, image=False)):
                assert near & hidden, (d["biome"], snap["sight"])
    assert said >= 10, said


def test_an_animal_in_the_fog_is_no_rustling_bush():
    tr._reset()
    _user(A, explore_mode=True)
    st = app._ex_state(A)
    st["animals"] = [app._ex_make(st, "Rabbit", st["x"], st["y"] + 3)]
    saved = app._ex_weather, app._ex_kind
    app._ex_kind = lambda s, x, y: "bush" if (x, y) == (st["x"], st["y"] + 3) else "grass"
    try:
        real = dict(saved[0](st))
        app._ex_weather = lambda s: dict(real, sight=99)
        assert app._ex_bush_shown(st, st["animals"][0])
        app._ex_weather = lambda s: dict(real, sight=2)
        assert not app._ex_bush_shown(st, st["animals"][0])
    finally:
        app._ex_weather, app._ex_kind = saved


# ── A8: the first trip, and grey arrows ───────────────────────
def test_the_very_first_expedition_starts_with_an_animal_in_sight():
    random.seed(3)
    near, sky = 0, app.weather_key
    for i in range(30):
        tr._reset()
        _user(A, explore_mode=True)
        app.weather_key = lambda *_a, k=("fog", "sandstorm", "rain")[i % 3]: k       # whatever the sky does that day
        st = app._ex_state(A)
        a = st["animals"][0]
        near += a in app._ex_visible(st) and 2 <= app._ex_dist(a["x"], a["y"], st["x"], st["y"]) <= 3
        assert app.animal_combat_stats(a["name"], "village")["behavior"] == "passive"
        later = app._ex_new(A, "village")["animals"][0]
        assert app._ex_dist(later["x"], later["y"], *app.EXPLORE_START) > app.EXPLORE_VIEW     # later trips as before
    app.weather_key = lambda *_a: "fog"
    assert app._ex_weather(st)["key"] == "clear" and app._ex_weather(app._ex_new(A, "village"))["key"] == "fog"
    app.weather_key = sky
    assert near == 30, near


def test_a_grey_arrow_says_what_is_in_the_way():
    tr._reset()
    _user(A, explore_mode=True)
    random.seed(5)
    seen = set()
    for _ in range(60):
        st = app._ex_new(A, "village")
        dirs = app._ex_blocked_dirs(st)
        line = app._ex_blocked_line(st, dirs)
        assert bool(line) == bool(dirs) and all((s in line) == (k in dirs) for k, s in zip("wnse", "◀▲▼▶"))
        text = json.dumps(app.build_explore_components(A, image=False), ensure_ascii=False)
        assert not line or line in text
        seen |= {p[2:] for p in line[9:].split(" · ")} if line else set()
    assert "end of the map" in seen and "maple tree" in seen, seen


def _all_tests():
    return [n for n in globals() if n.startswith("test_")]


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    failed = 0
    for name in _all_tests():
        try:
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception as e:
            import traceback
            failed += 1
            print(f"  FAIL {name}: {type(e).__name__}: {e}", flush=True)
            traceback.print_exc()
    try:
        run(asyncio.sleep(0.3))                                                   # let the last analytics writes land
        run(backend.close_databases())
    except Exception:
        pass
    print("all passed" if not failed else f"{failed} failed")
    sys.exit(1 if failed else 0)
