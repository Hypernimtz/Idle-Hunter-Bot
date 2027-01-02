"""
Christmas and New Year: they start by themselves on their dates, everybody adds to one picture, a fixed budget, only looks to win.

Runs without pytest:  python tests/test_holidays.py
"""
import datetime as dt
import io
import json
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
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_holidays_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_events_v3 as t3        # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import event_data as ED            # noqa: E402
import game_data as gd             # noqa: E402
import looks                       # noqa: E402

run, U, B = tt.run, t3.U, "e2"


def _start(key="christmas"):
    t3._reset()
    app.data.pop(B, None)
    app._event_scheduler.pop("holiday", None)
    app._event_scheduler.pop("hny", None)
    ev = app.start_event(key, "admin")
    assert app._ev3_st(U) is not None
    return ev, ED.HOLIDAY_SPECS[key]


def _ts(s):
    return dt.datetime.fromisoformat(s + "+00:00").timestamp()


class _At:
    """The bot's clock stands at `s` (UTC)."""
    def __init__(self, s):
        self.t = _ts(s)

    def __enter__(self):
        self.real, self.dt = app.time.time, app.datetime
        t = self.t
        app.time.time = lambda: t

        class D(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return dt.datetime.fromtimestamp(t, tz)
        app.datetime = D

    def __exit__(self, *a):
        app.time.time, app.datetime = self.real, self.dt


def _count(x):
    if isinstance(x, dict):
        return (1 if x.get("type") and x.get("type") != 3 or x.get("custom_id") else 0) + sum(_count(v) for k, v in x.items() if k in ("components", "accessory", "items"))
    return sum(_count(v) for v in x) if isinstance(x, list) else 0


def test_the_dates():
    w = lambda s: (ED.holiday_window(_ts(s)) or {}).get("key")
    assert w("2026-12-19T23:59") is None and w("2026-12-20T00:00") == "christmas" and w("2026-12-31T09:59") == "christmas"
    assert w("2026-12-31T10:00") == "newyear" and w("2027-01-04T09:59") == "newyear" and w("2027-01-04T10:00") is None
    assert w("2031-12-24T12:00") == "christmas" and w("2027-07-01T00:00") is None
    assert ED.holiday_window(_ts("2027-01-02T00:00"))["year"] == ED.holiday_window(_ts("2026-12-31T12:00"))["year"] == 2027


def test_only_looks_and_a_fixed_budget():
    for key, sp in ED.HOLIDAY_SPECS.items():
        blob = json.dumps(sp, ensure_ascii=False).lower()
        assert not any(b in blob for b in ("gems", "x2", "double", "discount", "% off", "half price", "—")), key
        assert sp["key"] == key and key in app.EVENTS and app.EVENTS[key]["holiday"] and sp["token_cap"] <= 60 and sp["crates"] == 1
        assert sum(i["cost"] for i in sp["shop"]) <= sp["token_cap"] and all(c["at"] <= sp["token_cap"] for c in sp["story"])
        for r in [r for _, r in sp["rewards"]] + sp["shop"]:
            assert r.get("keepsake", "candy_cane") in ED.KEEPSAKES and r.get("badge", "event_fog") in gd.SPECIAL_BADGES and not r.get("crate")
        assert all(i in gd.ITEMS or i in gd.HEALING_ITEMS for i in sp["items"]) and sp["chest_crate"] in gd.CRATE_TIERS
        assert f"badge_event_{key}" in gd.EMOJI and len(sp["stages"]) == 5


def test_the_panel_fits_on_every_day_and_for_everybody():
    real = app.current_theme
    try:
        for key, sp in ED.HOLIDAY_SPECS.items():
            for day in range(7):
                app.current_theme = lambda d=day: ED.DAILY_THEMES[d]
                for lvl in (1, 40, 1000):
                    t3._reset(level=lvl)
                    app.start_event(key, "admin")
                    for _ in range(2):
                        comps = app.build_events_components(U)
                        ids = [i for i in json.dumps(comps).split('"custom_id": "')[1:]]
                        ids = [i.split('"')[0] for i in ids]
                        assert len(ids) == len(set(ids)) and app._panel_text_len(comps) <= 4000, (key, day, lvl)
                        assert _count(comps) + 2 <= 40, (key, day, lvl, _count(comps))
                        assert sp["name"] in json.dumps(comps, ensure_ascii=False)
                    sub = app._hol_sub(sp)
                    assert f"ev3:{sub}:use-red:{U}" in ids and f"ev3:{sub}:send:{U}" in ids
    finally:
        app.current_theme = real
        app.stop_active_event()


def test_hunting_finds_ornaments_up_to_the_daily_cap_and_hanging_pays_cookies():
    ev, sp = _start()
    app._hol_body(U, ev, sp, app._ev3_st(U))
    st = app._ev3_st(U)
    assert st["carry"] == 3                                                       # something to press at once
    res = {}
    for _ in range(200):
        run(app._ev3_activity(U, "hunt", catches=1, biome="village", result=res))
    assert st["carry"] == 3 + sp["find_cap_day"] and len(res["event_lines"]) == sp["find_cap_day"]
    out = app._hol_use(U, ev, sp, "gold")
    assert st["carry"] == 0 and st["prog"] == 18 and st["hung"] == 18 and "+18 cookies" in out["msg"]
    assert ev["community"]["progress"] == 18 and ev["community"]["marks"] == ["gold"] * 18
    assert "Tree Trimmer" in app.data[U]["earned_titles"]
    assert "no ornaments" in app._hol_use(U, ev, sp, "red")["msg"] and app._hol_use(U, ev, sp, "pink")["msg"] == ""
    st["carry"] = 500                                                             # never more than the budget, the tree still grows
    app._hol_use(U, ev, sp, "red")
    assert st["prog"] == 60 and ev["community"]["progress"] == 518 and len(ev["community"]["marks"]) == app.HOL_MARKS
    assert app.look_owned(U, "xmas_night") and not app.look_owned(U, "new_year")
    app.stop_active_event()


def test_one_present_and_one_chest():
    ev, sp = _start()
    d = app.data[U]
    bag = lambda: sum((d.get("items") or {}).values()) + sum((d.get("healing_inv") or {}).values())
    n = bag()
    assert "Inside:" in app._hol_gift(U, ev, sp)["msg"] and bag() == n + 1
    assert "already" in app._hol_gift(U, ev, sp)["msg"] and bag() == n + 1
    ev["started_ts"] -= 86400                                                     # the next day (the same event for the player)
    d["event"]["started"] = ev["started_ts"]
    app._hol_gift(U, ev, sp)
    assert bag() == n + 2
    c = dict(d.get("crate_inv") or {})
    assert "first" in app._hol_chest(U, ev, sp)["msg"]
    app._ev3_st(U).update(carry=20)
    app._hol_use(U, ev, sp, "blue")
    app._hol_chest(U, ev, sp)
    app._hol_chest(U, ev, sp)
    assert d["crate_inv"]["Rare Crate"] == c.get("Rare Crate", 0) + 1
    app.stop_active_event()


def test_secret_santa_reaches_one_random_hunter_once_a_day():
    ev, sp = _start()
    out = run(app._hol_send(U, ev, sp))                                           # nobody else plays
    assert "forest" in out["msg"] and app._ev3_st(U)["carry"] == 4
    app._ev3_daily(U, ev).pop("sent")
    b = tt._mk_user(B, level=20)
    b["_last_hunt_ts"] = app.time.time() - 60
    out = run(app._hol_send(U, ev, sp, 2, 1))
    assert "on its way" in out["msg"] and b["_present_day"] and "Secret Santa" in json.dumps(b["inbox"], ensure_ascii=False)
    assert b["items"] == {"Smoke Bomb": 1} and "Smoke Bomb" in out["msg"] and sp["wishes"][1] in b["inbox"][-1]["t"] and sp["wishes"][1] in out["msg"]
    assert app.get_username(U) not in json.dumps(b["inbox"])
    got = sum((b.get("items") or {}).values()) + sum((b.get("healing_inv") or {}).values())
    assert "already" in run(app._hol_send(U, ev, sp))["msg"]
    app._ev3_daily(U, ev).pop("sent")
    assert "forest" in run(app._hol_send(U, ev, sp))["msg"]                         # B has one today already
    assert got == sum((b.get("items") or {}).values()) + sum((b.get("healing_inv") or {}).values())
    app.stop_active_event()


def test_wrapping_a_present_and_the_thank_you():
    import test_races as tr
    ev, sp = _start()
    U, B = "7001", "7002"                                                     # button presses need real ids
    d, b = tt._mk_user(U, level=30), tt._mk_user(B, level=20)
    b["_last_hunt_ts"] = app.time.time() - 60
    for u in (U, B):
        app.data[u]["onboarding_step"] = "done"
    text = lambda h: json.dumps(h.panels, ensure_ascii=False)
    sent = []

    async def followup(it, comps, *, ephemeral=False, **k):
        sent.append((json.dumps(comps, ensure_ascii=False), ephemeral))
    try:
        with tr.Harness() as h:
            app.send_v2_followup = followup                                                           # the harness puts the real one back
            run(app._dispatch_component(tr.FakeInteraction(U, f"ev3:hol:send:{U}")))
            screen, private = sent[-1]
            assert private and app.get_username(B) in screen and "What do you put in the box" in screen and "ev3:hol:box-4" in screen
            assert not app._ev3_daily(U, ev).get("sent") and not b.get("inbox")                       # nothing is sent yet
            to = app._ev3_daily(U, ev)["to"]
            run(app._dispatch_component(tr.FakeInteraction(U, f"ev3:hol:send:{U}")))
            assert app._ev3_daily(U, ev)["to"] == to == B                                              # opening it again does not change the hunter
            run(app._dispatch_component(tr.FakeInteraction(U, f"ev3:hol:box-2:{U}")))
            assert "What do you write on the card" in text(h) and "Smoke Bomb" in text(h)
            for _ in range(2):                                                                         # a double click sends one
                it = tr.FakeInteraction(U, f"ev3:hol:note-2:{U}")
                it.data["values"] = ["3"]
                run(app._dispatch_component(it))
            assert b["items"] == {"Smoke Bomb": 1} and "On the card" in text(h) and app._ev3_st(U)["carry"] == 7
            sent.clear()
            it = tr.FakeInteraction(B, "x")
            it.response.is_done = lambda: True
            run(app.maybe_notify_inbox(it, B))
            assert "Say thank you" in sent[-1][0] and U not in sent[-1][0] and app.get_username(U) not in sent[-1][0]      # still a secret
            assert "opened your present" in d["inbox"][-1]["t"]
            for _ in range(2):
                run(app._dispatch_component(tr.FakeInteraction(B, f"loose:thanks:santa:{B}")))
            assert sum("thank you" in n["t"] for n in d["inbox"]) == 1
            assert "Secret Santas brought 1 present so far" in json.dumps(app._build_ev3_panel(U, ev, sp), ensure_ascii=False)
    finally:
        app.stop_active_event()


def test_the_end_hands_over_what_was_earned_and_a_restart_gives_no_second_chest():
    for natural in (True, False):
        ev, sp = _start()
        d, b = app.data[U], tt._mk_user(B, level=20)
        for u, hung, carry in ((U, 17, 5), (B, 0, 3)):
            app._ev3_st(u).update(hung=hung, carry=carry, prog=hung, claimed=["rw10"])
        crates = (d.get("crate_inv") or {}).get("Rare Crate", 0)
        if natural:
            ev["ends_ts"] = app.time.time() - 1
            assert app.get_active_event() is None
        else:
            app.stop_active_event()
        note = d["inbox"][-1]["t"]
        assert d["crate_inv"]["Rare Crate"] == crates + 1 and "22" in note and "Rare Crate" in note and len(note) < 300
        assert not b.get("inbox") and not (b.get("crate_inv") or {}).get("Rare Crate")                       # never took part: no message
        app.start_event("christmas")                                                                       # an admin starts it again
        app._ev3_st(U)["hung"] = 25
        assert "already" in app._hol_chest(U, app.get_active_event(), sp)["msg"] and d["crate_inv"]["Rare Crate"] == crates + 1
        app.stop_active_event()
        assert d["crate_inv"]["Rare Crate"] == crates + 1


def test_a_full_bag_gets_something_that_fits_and_never_money():
    ev, sp = _start()
    d = app.data[U]
    d["items"] = {i: 10 for i in sp["items"] if i not in app.HEALING_ITEMS}
    d["healing_inv"], money = {}, d["money"]
    msg = app._hol_gift(U, ev, sp)["msg"]
    assert "**Bandage**" in msg and d["healing_inv"] == {"Bandage": 1} and d["money"] == money
    b = tt._mk_user(B, level=20)
    b["_last_hunt_ts"], b["items"] = app.time.time(), dict(d["items"])
    out = run(app._hol_send(U, ev, sp, 2, 0))["msg"]
    assert "no room for another Smoke Bomb" in out and "Bandage" in b["inbox"][-1]["t"] and b["healing_inv"] == {"Bandage": 1}
    app.stop_active_event()


def test_two_santas_and_one_hunter_the_second_finds_somebody_else():
    ev, sp = _start()
    for u in (B, "x3"):
        tt._mk_user(u, level=20)["_last_hunt_ts"] = app.time.time()
    app._hol_receiver(U, ev)
    first = app._ev3_daily(U, ev)["to"]
    app.data[first]["_present_day"] = app._hol_day(ev)                                    # somebody was faster
    other = ({B, "x3"} - {first}).pop()
    assert app.get_username(other) in run(app._hol_send(U, ev, sp))["msg"] and app.data[other]["inbox"]
    app.stop_active_event()


def test_old_messages_and_finds_nobody_sees():
    import test_races as tr
    ev, sp = _start("newyear")
    d = tt._mk_user("7001", level=30)
    d["onboarding_step"] = "done"
    real_png = app._send_png_panel

    async def no_png(*a, **k):
        return None
    app._send_png_panel = no_png
    with tr.Harness() as h:
        app._ev3_st("7001").update(carry=3, welcome=True)
        run(app._dispatch_component(tr.FakeInteraction("7001", "ev3:hol:use-red:7001")))
        assert app._ev3_st("7001")["carry"] == 3
        app._ev3_st("7001").update(tok=60, prog=60)
        for cid in ("ev3:buy:0:7001", "ev3:buy:0-christmas:7001"):
            run(app._dispatch_component(tr.FakeInteraction("7001", cid)))
            assert not app._ev3_st("7001")["bought"] and "older event" in json.dumps(h.panels[-1])
        run(app._dispatch_component(tr.FakeInteraction("7001", "ev3:buy:0-newyear:7001")))
        assert app._ev3_st("7001")["bought"] == [0]
    app._send_png_panel = real_png
    real = app.random.random
    app.random.random = lambda: 0.0
    try:
        run(app._ev3_activity("7001", "hunt"))                                             # a team hunt: no card to write on
    finally:
        app.random.random = real
    assert app._ev3_st("7001")["untold"] == 1 and "team hunt" in json.dumps(app._build_ev3_panel("7001", ev, sp))
    app.stop_active_event()


def test_the_picture_takes_the_place_of_thinking():
    """The next private note must not delete the panel: the mark of the public "thinking" is used up by the picture."""
    import test_races as tr
    it = tr.FakeInteraction("7001", "x")
    it.extras, it.token, it.application_id = {"public_wait": True}, "t", 1
    it.response.is_done = lambda: True

    class Http:
        async def request(self, *a, **k):
            return {"id": "5"}
    it.client = type("C", (), {"http": Http()})()
    run(app._send_png_panel(it, [{"type": 17, "components": [{"type": 10, "content": "x"}]}], b"png", "a.png", new=True))
    assert not it.extras.get("public_wait")


def test_a_private_note_right_after_thinking_is_tried_again():
    """Discord can say "Unknown Message" when the "thinking" message was deleted a moment ago: the player still gets the answer."""
    import discord
    import test_races as tr
    gone = lambda code: discord.NotFound(type("R", (), {"status": 404, "reason": "Not Found"})(), {"code": code, "message": "x"})
    waits, app.FOLLOWUP_RETRY_S = app.FOLLOWUP_RETRY_S, (0, 0)

    def send(errors):
        sent = []
        it = tr.FakeInteraction("7001", "x")
        it.extras, it.token, it.application_id = {"public_wait": True}, "t", 1
        it.response.is_done = lambda: True

        class Http:
            async def request(self, *a, **k):
                sent.append(k)
                if len(sent) <= len(errors):
                    raise gone(errors[len(sent) - 1])
                return {"id": "5"}
        it.client = type("C", (), {"http": Http()})()
        try:
            run(app.send_ephemeral_v2(it, "Hunt again soon."))
        except discord.NotFound:
            return len(sent), False
        return len(sent), True
    try:
        assert send([]) == (1, True) and send([10008]) == (2, True) and send([10008, 10008]) == (3, True)
        assert send([10008] * 3) == (3, False)                 # not for ever
        assert send([10015]) == (1, False)                     # another problem: no second try
    finally:
        app.FOLLOWUP_RETRY_S = waits


def test_a_new_title_is_a_private_message():
    ev, sp = _start()
    d = app.data[U]
    app._ev3_st(U)["carry"] = 12
    out = app._hol_use(U, ev, sp, "red")
    assert "Tree Trimmer" in d["earned_titles"] and "Tree Trimmer" not in json.dumps(out) and "Tree Trimmer" in d["inbox"][-1]["t"]
    app.stop_active_event()


def test_a_kept_resolution_and_midnight():
    ev, sp = _start("newyear")
    assert "Never miss" in app._hol_resolve(U, sp, "early")["msg"] and "Be kind" in app._hol_resolve(U, sp, "kind")["msg"]      # you may change it
    for _ in range(2):
        app._ev3_daily(U, ev).pop("sent", None)
        out = run(app._hol_send(U, ev, sp))
    assert "kept your resolution" in "".join(out["lines"]) and "resolution_page" in app.data[U]["keepsakes"]
    assert "already" in app._hol_resolve(U, sp, "hunt")["msg"]                                                                # ... until it is kept
    st = app._ev3_st(U)
    with _At("2026-12-31T23:00"):
        ev["ends_ts"] = app.time.time() + 9e5
        assert not any("Happy" in x for x in app._hol_activity(U, ev, sp, "daily"))
    with _At("2027-01-01T00:05"):
        had = st["carry"]
        assert any("Happy New Year 2027" in x for x in app._hol_activity(U, ev, sp, "daily")) and st["carry"] == had + 5
        assert not any("Happy" in x for x in app._hol_activity(U, ev, sp, "daily"))
    app.stop_active_event()


def test_they_start_and_end_by_themselves():
    posts = []

    async def fake(body, **kw):
        posts.append(json.dumps(body, ensure_ascii=False))
        return {"id": 1}
    t3._reset()
    app._event_scheduler.pop("holiday", None)
    app._event_scheduler.pop("hny", None)
    real, app._announce = app._announce, fake
    tick = lambda: run(app.holiday_event_task.coro())
    try:
        with _At("2026-12-27T20:00"):
            app.start_event("fog", "admin")
            tick()
            assert app.active_event_key() == "fog"                                # another event may finish first
            app.stop_active_event()
            tick()
            assert app.active_event_key() == "christmas" and app.get_active_event()["ends_ts"] == _ts("2026-12-31T10:00")
            tick()
            assert len(posts) == 1 and "Christmas" in posts[0]
            assert app.weather_key("village") in ("snow", "storm", "fog", "gale", "hail", "thunderbolt", "blizzard")
            app.stop_active_event()
            tick()
            assert app.active_event_key() != "christmas" and len(posts) == 1        # an admin stopped it: it stays off
        with _At("2026-12-31T10:01"):
            tick()
            assert app.active_event_key() == "newyear" and app.get_active_event()["ends_ts"] == _ts("2027-01-04T10:00")
        with _At("2027-01-01T00:01"):
            tick()
            tick()
            assert sum("Happy New Year 2027" in p for p in posts) == 1
        with _At("2027-01-04T10:01"):
            tick()
            assert app.get_active_event() is None
        app.FEATURE_HOLIDAYS = False
        app._event_scheduler.pop("holiday")
        with _At("2026-12-27T20:00"):
            tick()
            assert app.get_active_event() is None
    finally:
        app._announce, app.FEATURE_HOLIDAYS = real, True
        app.stop_active_event()


def test_started_early_it_goes_on_until_the_real_end():
    t3._reset()
    app._event_scheduler.pop("holiday", None)
    with _At("2026-12-30T12:00"):
        ev = app.start_event("newyear", "admin")
        assert ev["ends_ts"] == _ts("2027-01-03T12:00") and not app._event_scheduler.get("holiday")
    with _At("2026-12-31T10:01"):
        run(app.holiday_event_task.coro())
        assert app.get_active_event() is ev and ev["ends_ts"] == _ts("2027-01-04T10:00")
    app.stop_active_event()


def test_the_pictures():
    from PIL import Image
    for draw in (looks.tree_png, looks.fireworks_png):
        seen = set()
        for stage in range(5):
            png = draw({"marks": list(looks.HOL_COLORS) * 8, "n": 999, "stage": stage, "year": 2027})
            im = Image.open(io.BytesIO(png))
            assert im.size == (800, 450) and len(png) < 200_000
            seen.add(png)
        assert len(seen) == 5 and draw({"marks": ["nope"], "n": 0})
    ev, sp = _start()
    assert run(app._hol_png(ev, sp))[:4] == b"\x89PNG"
    assert app._pic_spec(U, "Fox", "common", "village")["snow"]
    app.stop_active_event()
    assert "snow" not in app._pic_spec(U, "Fox", "common", "village")


def test_every_button_answers_and_the_picture_comes_along():
    import test_races as tr
    ev, sp = _start("newyear")
    N = "7001"                                                                   # a Discord id is a number
    tt._mk_user(N, level=300)["onboarding_step"] = "done"
    sent = []

    async def png_panel(interaction, comps, png, fname, *, new, ephemeral=False):
        assert png[:4] == b"\x89PNG" and comps[0]["components"][0]["type"] == 12
        sent.append((fname, new, ephemeral))
    real, app._send_png_panel = app._send_png_panel, png_panel
    ids = ["ev3:open", "ev3:hny:use-red", "ev3:hny:gift", "ev3:hny:chest", "ev3:hny:res-hunt", "ev3:hny:nonsense", "nav:events",
           "announce:events:open"]
    try:
        with tr.Harness():
            for i, cid in enumerate(ids, 1):
                run(app._dispatch_component(tr.FakeInteraction(N, cid if cid.startswith("announce") else f"{cid}:{N}")))
                assert len(sent) == i, cid
        assert sent[-1] == ("newyear.png", True, True) and sent[0][1:] == (False, False)
        st = app._ev3_st(N)
        assert st["hung"] == 3 and st["carry"] == 4 and st["res"]["k"] == "hunt"
        app._send_png_panel = real                                                # no right to send files: the same screen as text

        async def broken(*a, **k):
            raise app.discord.HTTPException(type("R", (), {"status": 403, "reason": "no"})(), "no files")
        app._send_png_panel = broken
        with tr.Harness() as h:
            run(app._dispatch_component(tr.FakeInteraction(N, f"ev3:open:{N}")))
            assert h.panels and "attachment://" not in json.dumps(h.panels)
    finally:
        app._send_png_panel = real
        app.stop_active_event()


def test_chronicle_and_info_know_them():
    ev, sp = _start()
    app.build_events_components(U)
    assert sp["intro"][:40] in json.dumps(app.build_chronicle(U, "christmas"), ensure_ascii=False).replace('\\"', '"')
    for k in ED.HOLIDAY_SPECS:
        app.build_chronicle(U, k)
        head, _b, body, _i = app._info_render("events", k)
        assert "Every year" in body and ED.HOLIDAY_SPECS[k]["name"] in head
    app.stop_active_event()


if __name__ == "__main__":
    import asyncio
    import traceback
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tt._ensure_db())
    bad = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception:
                bad += 1
                print("FAIL", name)
                traceback.print_exc()
    try:
        run(tt.backend.close_databases())
    except Exception:
        pass
    sys.exit(1 if bad else 0)
