"""
The admin's tools: switches, "How it goes", what happened to a player, warnings, tribes, deleting an account.

Runs without pytest:  python tests/test_admin_tools.py
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_admin_tools_pytest.db"))

import test_races as tr   # noqa: E402
import test_team_hunt as tt   # noqa: E402
import app                # noqa: E402
import backend            # noqa: E402

run = tr.run
ADMIN, OTHER = "900", "901"


def _reset():
    tr._reset()
    for t in ("economy_log", "economy_daily", "economy_user_totals", "item_log", "analytics_events", "users", "tribes"):
        run(backend._pool.execute(f"DELETE FROM {t}"))
    run(backend._pool.commit())
    backend._item_buffer.clear()
    app._inv_touched.clear()
    app._inv_shadow.clear()
    app.maintenance_mode, app._data_loaded_ok = False, True
    if ADMIN not in app.BOT_ADMIN_ID:
        app.BOT_ADMIN_ID.append(ADMIN)
    for n in list(app._flag_saved):
        setattr(app, n, app._flag_normal[n])
    app._flag_saved.clear()
    tr._mk_user(ADMIN)
    tr._mk_user(OTHER)


class Desk:
    """The admin at the panel: presses and forms go through the real dispatcher; keeps what was shown and logged."""
    def __enter__(self):
        self.h = tr.Harness().__enter__()
        self.modals, self.log = [], []
        self.old_audit, app.admin_audit = app.admin_audit, lambda who, act, what: self.log.append((str(who), act, what))
        self.old_modal = tr._Resp.send_modal
        me = self

        async def send_modal(resp, m):
            resp.done = True
            me.modals.append(m)
        tr._Resp.send_modal = send_modal
        return self

    def __exit__(self, *a):
        app.admin_audit = self.old_audit
        tr._Resp.send_modal = self.old_modal
        self.h.__exit__(*a)

    def press(self, cid, values=None, uid=ADMIN):
        self.h.panels.clear()
        self.h.ephemerals.clear()
        run(tr._click(uid, cid, values))
        return self.text()

    def fill(self, *v, uid=ADMIN):
        m = self.modals[-1]
        for i, x in zip(m.inputs, v):
            i._value = x
        self.h.panels.clear()
        self.h.ephemerals.clear()
        run(m.on_submit(tr.FakeInteraction(uid, "x")))
        return self.text()

    def text(self):
        return json.dumps(self.h.panels, ensure_ascii=False) + " ".join(self.h.ephemerals)


def _check(comps):
    """Discord's limits for one message."""
    n, chars, ids = 0, 0, []

    def walk(x):
        nonlocal n, chars
        if isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            if "type" in x and "value" not in x:
                n += 1
            chars += len(x.get("content", "")) if x.get("type") == 10 else 0
            if x.get("custom_id"):
                ids.append(x["custom_id"])
                assert len(x["custom_id"]) <= 100, x["custom_id"]
            if x.get("type") == 1:
                assert 1 <= len(x["components"]) <= 5
            if x.get("type") == 3:
                assert 1 <= len(x["options"]) <= 25
                assert all(0 < len(o["label"]) <= 100 and len(o.get("description", "")) <= 100 for o in x["options"])
                assert len({o["value"] for o in x["options"]}) == len(x["options"])
            walk(x.get("components"))
            walk(x.get("accessory"))
    walk(comps)
    assert n <= 40 and chars <= 4000 and len(ids) == len(set(ids)), (n, chars, ids)
    return comps


# ── switches ──────────────────────────────────────────────────

def test_every_switch_screen_fits_and_every_flag_has_an_honest_entry():
    _reset()
    for page in app._SW_PAGES:
        _check(app.build_admin_switches(ADMIN, page, "x" * 200))
    shown = [n for p in app._SW_PAGES for n in app._sw_names(p)]
    assert sorted(shown) == sorted(n for n in app._flag_normal if n.startswith("FEATURE_"))                      # none is missing, none is there twice
    for n in shown:
        _check(app.build_admin_switch_card(ADMIN, n))
        _page, label, off, locked = app._sw_info(n)
        assert label and bool(off) != bool(locked), n
    unknown = [n for n in shown if n not in app._SW_INFO]
    if unknown:
        print("       not in _SW_INFO yet, so locked:", ", ".join(unknown))
    assert not [n for n in app._SW_INFO if n not in app._flag_normal], "an entry without a flag"


def test_a_switch_works_at_once_is_logged_and_goes_back():
    _reset()
    with Desk() as d:
        assert "Switches" in d.press(f"admin:navsel:{ADMIN}", ["switches"])
        t = d.press(f"admin:swpick:social:{ADMIN}", ["FEATURE_CROWN"])
        assert "Crowns is on" in t and f"admin:aform:off-FEATURE_CROWN:{ADMIN}" in t
        d.press(f"admin:aform:off-FEATURE_CROWN:{ADMIN}")
        assert app.FEATURE_CROWN is True                                   # opening the form changes nothing
        t = d.fill("crowns go to the wrong player")
        assert app.FEATURE_CROWN is False and "is off now" in t and "wrong player" in t
        assert d.log == [(ADMIN, "switch_off", "FEATURE_CROWN: crowns go to the wrong player")]
        rec = app._flag_saved["FEATURE_CROWN"]
        assert rec["by"] == ADMIN and rec["on"] is False and abs(rec["ts"] - time.time()) < 5
        d.press(f"admin:aform:on-FEATURE_CROWN:{ADMIN}")
        d.fill("fixed")
        assert app.FEATURE_CROWN is True and not app._flag_saved and d.log[-1][1] == "switch_on"


def test_a_locked_or_unknown_switch_is_refused_even_with_an_old_button():
    _reset()
    with Desk() as d:
        t = d.press(f"admin:swpick:hunt:{ADMIN}", ["FEATURE_ONBOARDING_V2"])
        assert "can't switch this here" in t and "aform" not in t
        d.press(f"admin:aform:off-FEATURE_ONBOARDING_V2:{ADMIN}")
        assert "can't be switched" in d.fill("because") and app.FEATURE_ONBOARDING_V2 is True
        app._flag_normal["FEATURE_BRAND_NEW"] = True
        try:
            assert "nobody has checked" in json.dumps(app.build_admin_switch_card(ADMIN, "FEATURE_BRAND_NEW"))
            assert "can't be switched" in run(app.adm_switch("FEATURE_BRAND_NEW", False, ADMIN, "x"))
        finally:
            app._flag_normal.pop("FEATURE_BRAND_NEW")
        assert not d.log and not app._flag_saved


def _boot(features, env=None, ask="{}"):
    """What a freshly started bot thinks, with this in config.json."""
    code = (f"import sys, json; sys.path[:0] = [{os.path.dirname(HERE)!r}, {HERE!r}]\n"
            "import discord.ext.commands as c; c.Bot.run = lambda *a, **k: None\n"
            "import _isolate\n"
            f"open('config.json', 'w').write(json.dumps({{'features': {features!r}}}))\n"
            f"import app; print('ANSWER' + json.dumps({ask}))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=120,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})})
    assert "ANSWER" in r.stdout, r.stderr[-1500:]
    return json.loads(r.stdout.split("ANSWER")[1])


def test_a_switch_survives_a_restart():
    _reset()
    run(app.adm_switch("FEATURE_SEASON", False, ADMIN, "broken"))
    run(app.adm_switch("FEATURE_REMIND_ME", False, ADMIN, "too many"))
    run(asyncio.sleep(0.1))
    saved = json.load(open("config.json"))["features"]
    assert saved["FEATURE_SEASON"]["on"] is False and saved["FEATURE_SEASON"]["why"] == "broken"
    got = _boot(saved, {"FEATURE_CROWN": "0"},
                "[app.FEATURE_SEASON, app.FEATURE_REMIND_ME, app.FEATURE_CROWN, app.FEATURE_TEAM_HUNT, app._flag_normal['FEATURE_SEASON'],"
                " any(s[1] == 'vote_dm' for s in app.SETTINGS), app._flag_saved['FEATURE_SEASON']['by']]")
    assert got == [False, False, False, True, True, False, ADMIN]
    run(app.adm_switch("FEATURE_SEASON", True, ADMIN, "ok"))
    run(app.adm_switch("FEATURE_REMIND_ME", True, ADMIN, "ok"))
    run(asyncio.sleep(0.1))
    assert json.load(open("config.json"))["features"] == {}
    assert _boot("rubbish", None, "app.FEATURE_SEASON") is True              # a broken entry must not stop the bot


def test_team_hunt_off_in_the_middle_ends_the_hunt_and_pays_once():
    async def go():
        await tt._ready(tt.A, tt.B)
        with tt.Disc() as dc:
            p = await tt._running_pair(dc)
            a, b = app._tm_active(p)
            before = {u: app.data[u]["money"] for u in (a, b)}
            said = await app.adm_switch("FEATURE_TEAM_HUNT", False, ADMIN, "x")
            assert "ended and paid" in said, said
            assert p["phase"] == "over" and "closed for now" in p["note"]
            after = {u: app.data[u]["money"] for u in (a, b)}
            assert all(after[u] >= before[u] for u in after)
            await app._tm_finish(p)                                       # a late clock changes nothing
            assert {u: app.data[u]["money"] for u in (a, b)} == after
            await app.adm_switch("FEATURE_TEAM_HUNT", True, ADMIN, "x")
    _reset()
    run(go())
    assert app.FEATURE_TEAM_HUNT is True


def test_expeditions_get_the_lost_time_back():
    _reset()
    tr._mk_tribe("Wolves", OTHER)
    now = time.time()
    app.tribe_data["Wolves"]["expedition"] = {"key": "x", "stage": "active", "done": False, "ends_ts": now + 600, "vote_ends_ts": now - 50}
    run(app.adm_switch("FEATURE_EXPEDITIONS", False, ADMIN, "x"))
    app._flag_saved["FEATURE_EXPEDITIONS"]["ts"] = int(now) - 3600            # it was off for an hour
    app.tribe_data["Wolves"]["expedition"]["ends_ts"] = now - 3000            # ... and ran out in it
    assert "1 expedition" in run(app.adm_switch("FEATURE_EXPEDITIONS", True, ADMIN, "x"))
    e = app.tribe_data["Wolves"]["expedition"]
    assert abs(e["ends_ts"] - (now + 600)) < 5


def test_the_vote_reminder_setting_comes_and_goes():
    _reset()
    has = lambda: sum(s[1] == "vote_dm" for s in app.SETTINGS)              # noqa: E731
    order = list(app.SETTINGS)
    run(app._sw_vote_reminder(False, None))
    assert has() == 0
    run(app._sw_vote_reminder(True, None))
    run(app._sw_vote_reminder(True, None))
    assert has() == 1 and app.SETTINGS == order


# ── how it goes, errors, who uses what ────────────────────────

NOW = 1_900_000_000 // 86400 * 86400 + 10 * 3600             # 10:00 UTC on some day in 2030, far from the real one


def _ev(uid, event, days, hour=5):
    """An event so many days ago, at this hour."""
    run(backend._pool.execute("INSERT INTO analytics_events (user_id, event, metadata, created_at) VALUES (?, ?, '', ?)",
                              (uid, event, backend._utc(NOW - 10 * 3600 - days * 86400 + hour * 3600))))


def _eco(uid, cur, delta, source, days, hour=5, detail=""):
    at = NOW - 10 * 3600 - days * 86400 + hour * 3600
    run(backend._pool.execute("INSERT INTO economy_log (user_id, currency, delta, source, detail, created_at, balance_after) VALUES (?, ?, ?, ?, ?, ?, 0)",
                              (uid, cur, delta, source, detail, backend._utc(at))))


def _small_world():
    for u, days in {"1": (0, 1, 2), "2": (1,), "3": (0,), "4": (1,), "test": (0, 1)}.items():
        for d in days:
            _ev(u, "daily_active", d)
    _ev("5", "daily_active", 1, 20)                                       # yesterday evening: not part of "until this time"
    _ev("3", "user_created", 0)
    for u, joined, back in (("6", 3, 2), ("7", 3, None), ("8", 4, 2), ("9", 10, 9), ("test", 3, 2)):
        _ev(u, "user_created", joined)
        if back is not None:
            _ev(u, "day_1_return", back)
    for d in (0, 0, 0, 1):
        _ev("1", "hunt", d)
    _eco("1", "money", 500, "hunt sale", 0)
    _eco("1", "money", -200, "tool", 0)
    _eco("2", "money", 70, "hunt sale", 1, 20)
    _eco("1", "money", 9999, "admin give", 0)
    _eco("test", "money", 9999, "hunt sale", 0)
    _eco("1", "gems", 5, "vote", 1)
    _ev(None, "guild_added", 2)
    run(backend._pool.commit())


def test_the_numbers_are_right_on_a_small_database():
    _reset()
    _small_world()
    n = run(backend.admin_read(lambda c: backend.admin_numbers(c, NOW, ["test"])))
    assert n["active"] == [2, 3, 4] and n["new"] == [1, 0, 0] and n["hunts"] == [3, 1, 1]
    assert n["money_in"] == [500, 0, 70] and n["money_out"] == [200, 0, 0]
    assert n["gems_in"] == [0, 5, 5] and n["gems_out"] == [0, 0, 0]
    assert n["again"] == (4, 1)
    assert n["next_day"] == [(3, 2), (1, 1)] and n["guilds"] == {"guild_added": 1}
    u = run(backend.admin_read(lambda c: backend.admin_usage(c, NOW, ["hunt", "daily_active", "nothing"], ["test"])))
    assert u["hunt"] == [1, 3, 1, 4] and u["nothing"] == [0, 0, 0, 0]
    assert u["daily_active"] == [3, 3, 5, 7], u["daily_active"]             # 24 hours, so yesterday evening counts


def test_the_page_opens_and_counts_at_most_once_a_minute():
    _reset()
    app._adm_day_cache.clear()
    app._adm_day_cache["ts"] = 0
    app._adm_errors.clear()
    run(backend._pool.execute("INSERT INTO economy_log (user_id, currency, delta, source, balance_after) VALUES (?, 'money', 1234567, 'hunt sale', 0)", (OTHER,)))
    run(backend._pool.commit())
    calls, old = [], backend.admin_numbers
    backend.admin_numbers = lambda *a: calls.append(1) or old(*a)
    try:
        with Desk() as d:
            t = d.press(f"admin:nav:today:{ADMIN}")
            _check(d.h.panels[-1])
            assert "1.2M" in t and "Do they come back?" in t and "0 in the last hour" in t
            d.press(f"admin:nav:today:{ADMIN}")
            assert len(calls) == 1
            assert "Nobody" not in d.press(f"admin:usage:0:{ADMIN}")
            _check(d.h.panels[-1])
            run(app.adm_switch("FEATURE_CROWN", False, ADMIN, "x"))
            assert "Switched off:** Crowns" in d.press(f"admin:nav:today:{ADMIN}")
    finally:
        backend.admin_numbers = old


def test_errors_are_kept_without_secrets_and_the_same_one_is_one_line():
    _reset()
    app._adm_errors.clear()
    if os.path.exists(app.ADM_ERROR_FILE):
        os.remove(app.ADM_ERROR_FILE)
    app._ADM_SECRETS.append("sup3r-s3cret-token")

    async def go():
        for i in range(3):
            try:
                raise KeyError(f"sup3r-s3cret-token {i}")
            except KeyError as e:
                app.logger.exception("Button failed: hunt:go")
                app._adm_user_error("hunt:go", e, tr.FakeInteraction(OTHER, "x"))
        app.logger.error("POST https://discord.com/api/v10/webhooks/123/abcDEF-geh_im failed")
        app.print("world_condition_task error:", ValueError("boom"))
        app.print("⏱️ Event loop stalled ~2.5s at 10:00:00Z")
        app.print("everything is fine")
        await asyncio.sleep(1.6)
    try:
        run(go())
        assert len(app._adm_errors) == 5, list(app._adm_errors)
        assert {e["user"] for e in app._adm_errors if "hunt:go" in e["where"]} == {OTHER}
        g = app._adm_error_groups(app._adm_errors_since(60))
        assert sorted(n for _e, n, _p in g) == [1, 1, 3]
        with Desk() as d:
            t = d.press(f"admin:errors:0:{ADMIN}")
            _check(d.h.panels[-1])
        assert "**3x**, 1 player:" in t and "boom" in t and "KeyError" in t
        log = open(app.ADM_ERROR_FILE, encoding="utf-8").read()
        for text in (t, log, str(app._adm_errors)):
            assert "sup3r" not in text and "geh_im" not in text
        assert app._adm_stalls[-1][1] == 2.5
        app._adm_errors.clear()
        app._adm_trim_errors()                                            # after a restart they are still there
        assert len(app._adm_errors) == 5, list(app._adm_errors)
    finally:
        app._ADM_SECRETS.remove("sup3r-s3cret-token")
        app._adm_errors.clear()


def test_the_error_pages_fit_with_a_lot_of_trouble():
    _reset()
    app._adm_errors.clear()
    for i in range(40):
        app._adm_errors.append({"ts": int(time.time()) - i, "where": f"{chr(65 + i)}`" * 60, "text": f"{chr(65 + i)}`" * 150, "user": "1"})
    _check(app.build_admin_errors(ADMIN))
    app._adm_errors.clear()


# ── a lot of money at once ────────────────────────────────────

def test_a_jump_warns_the_staff_once_and_normal_play_does_not():
    _reset()
    app._adm_jump_told.clear()
    rich, poor, tester = "2001", "2002", "2003"
    for u in (rich, poor, tester):
        tr._mk_user(u, level=20)
    app.data[tester]["is_tester"] = True
    hour = app.hunt_income_per_min(rich) * 60
    big = int(max(app.ADM_JUMP_MONEY, app.ADM_JUMP_HOURS * hour) + 10)
    posts, old = [], app.status_post

    async def post(title, body, color, **k):
        posts.append(body)
        return True
    app.status_post = post

    def put(uid, cur, delta, source, ago=60):
        run(backend._pool.execute("INSERT INTO economy_log (user_id, currency, delta, source, balance_after, created_at) VALUES (?, ?, ?, ?, 0, ?)",
                                  (uid, cur, delta, source, backend._utc(time.time() - ago))))
        run(backend._pool.commit())
    try:
        put(poor, "money", int(big * .9), "sell all")                     # under the line
        put(poor, "money", big, "sell all", 2 * 3600)                     # too long ago
        put(poor, "money", big * 5, "slots")                              # bets and wins cancel out
        put(poor, "money", -big * 5, "slots")
        put(poor, "money", big * 5, "admin grant")
        put(tester, "money", big * 5, "sell all")
        put(ADMIN, "gems", 10 ** 6, "vote")
        put(poor, "gems", app.ADM_JUMP_GEMS - 1, "crate")
        assert run(app.adm_jump_check()) == 0 and not posts, posts
        # a prestige: what the old run won is wiped, and is not measured with the income of level 1
        new = "2004"
        tr._mk_user(new, level=1)
        app.data[new]["_ga_reset"] = time.time() - 600
        put(new, "money", big * 50, "sell all", 900)                      # before it
        put(new, "money", big * 50, "sell all", 590)                      # before it too, but written a moment later
        put(new, "money", -big * 100, "reset wipe", 590)
        put(new, "money", 5_000, "sell all", 60)
        assert run(app.adm_jump_check()) == 0 and not posts, posts
        put(new, "money", big, "gift receive", 30)                        # the new run is watched like everybody's
        assert run(app.adm_jump_check()) == 1 and new in posts[0] and f"{big + 5_000:,}" in posts[0], posts
        posts.clear()
        none = "2005"                                                     # had no money: there is no wipe in the log
        tr._mk_user(none, level=1)
        app.data[none]["_ga_reset"] = time.time() - 600
        put(none, "money", big * 50, "sell all", 590)
        assert run(app.adm_jump_check()) == 0 and not posts, posts
        put(rich, "money", big, "gift receive")
        put(rich, "gems", app.ADM_JUMP_GEMS, "crate")
        assert run(app.adm_jump_check()) == 2 and all(rich in p for p in posts)
        assert "gift ◈" in posts[0] and "hours** of hunting" in posts[0]
        assert run(app.adm_jump_check()) == 0 and len(posts) == 2          # not again
        app._adm_jump_told[(rich, "gems")] -= app.ADM_JUMP_QUIET + 1
        assert run(app.adm_jump_check()) == 1
        app.FEATURE_JUMP_WARNING = False
        app._adm_jump_told.clear()
        run(app.jump_warning_task.coro())
        assert len(posts) == 3
    finally:
        app.status_post, app.FEATURE_JUMP_WARNING = old, True
        app._adm_jump_told.clear()


# ── a tribe's name and text ───────────────────────────────────

def _tribe_world():
    _reset()
    app.tribe_data.clear()
    for u in ("3001", "3002", "3003", "3009"):
        tr._mk_user(u)
    td = tr._mk_tribe("Rude: Name", "3001", ("3002",), ("3003",))
    td["description"] = "something nasty"
    app.data["3009"]["tribe_inv"] = "Rude: Name"
    app._territory.update(influence={"forest": {"Rude: Name": {"pts": 5.0, "hunters": {"3001": 5.0}}}},
                          owners={"village": {"tribe": "Rude: Name", "until_ts": 1, "score": 1}}, pending=[{"tribe": "Rude: Name", "xp": 1, "text": ""}])

    async def save():
        async with app.multi_user_transaction("3001", "3002", "3003", "3009", atomic=True):
            pass
        async with app.tribe_only_transaction("Rude: Name"):
            pass
    run(save())
    return td


def _saved_tribes():
    async def go():
        async with backend._pool.execute("SELECT name FROM tribes") as c:
            tribes = {r[0] for r in await c.fetchall()}
        async with backend._pool.execute("SELECT data FROM users") as c:
            return tribes, {json.loads(r[0]).get("tribe") for r in await c.fetchall()}
    return run(go())


def test_a_new_tribe_name_moves_everybody_in_one_write():
    td = _tribe_world()
    td["treasury"]["money"] = 777
    tr._mk_tribe("Taken", OTHER)
    with Desk() as k:
        t = k.press(f"insp:tribe:3002:{ADMIN}")
        _check(k.h.panels[-1])
        assert "Rude: Name" in t and "something nasty" in t
        k.press(f"insp:aform:trname-3002:{ADMIN}")
        for bad in ("x", "Taken", "y" * 40):
            assert "is **" not in k.fill(bad, "rude") and "Rude: Name" in app.tribe_data
        assert "Write down why" in k.fill("Good Name", " ") and not k.log
        assert "**Good Name** now" in k.fill("  Good   Name ", "rude")
        assert "tribe is gone" in k.fill("Another", "rude")                 # the same form again
        assert len(k.log) == 1 and k.log[0][1] == "tribe_rename" and "3001" in k.log[0][2]
    new = app.tribe_data["Good Name"]
    assert "Rude: Name" not in app.tribe_data and new["treasury"]["money"] == 777 and new["roles"]["leader"] == "3001"
    assert {app.data[u]["tribe"] for u in ("3001", "3002", "3003")} == {"Good Name"} and app.data["3009"]["tribe_inv"] == "Good Name"
    assert "Rude" not in json.dumps(app._territory) and app.tribe_role_of("3002", "Good Name") == "officer"
    assert "Good Name" in app.data["3001"]["inbox"][-1]["t"]
    tribes, of = _saved_tribes()
    assert "Good Name" in tribes and "Rude: Name" not in tribes and "Rude: Name" not in of


def test_a_rename_that_cannot_be_saved_changes_nothing():
    _tribe_world()
    old = backend._flush_atomic

    async def broken(*a, **k):
        raise backend.SaveFailed("disk full")
    backend._flush_atomic = broken
    try:
        note = run(app.adm_tribe_rename("Rude: Name", "Good Name", ADMIN, "rude"))
    finally:
        backend._flush_atomic = old
    assert "nothing changed" in note and "Rude: Name" in app.tribe_data and "Good Name" not in app.tribe_data
    assert {app.data[u]["tribe"] for u in ("3001", "3002", "3003")} == {"Rude: Name"}
    assert app._territory["owners"]["village"]["tribe"] == "Rude: Name"


def test_the_tribe_text_goes():
    _tribe_world()
    with Desk() as k:
        k.press(f"insp:aform:trtext-3001:{ADMIN}")
        assert "text is gone" in k.fill("rude") and app.tribe_data["Rude: Name"]["description"] == ""
        assert "something nasty" in k.log[0][2]
        _check(k.h.panels[-1])


# ── deleting a player ─────────────────────────────────────────

def _everywhere(uid):
    """Tables that still hold this ID."""
    async def go():
        out = []
        async with backend._pool.execute("SELECT name FROM sqlite_master WHERE type = 'table'") as c:
            tables = [r[0] for r in await c.fetchall()]
        for t in tables:
            async with backend._pool.execute(f"SELECT * FROM {t}") as c:
                if uid in str(await c.fetchall()):
                    out.append(t)
        return out
    return run(go())


def _dump():
    """All rows of the tables beside users and tribes."""
    async def go():
        out = {}
        for flush in (backend.flush_item_buffer, backend.flush_economy_buffer, backend.flush_analytics_buffer):
            await flush()
        for t, by in (("item_log", "id"), ("analytics_events", "id"), ("guild_contributions", "user_id"), ("referral_codes", "user_id"),
                      ("referrals", "code"), ("economy_log", "id"), ("economy_user_totals", "user_id")):
            async with backend._pool.execute(f"SELECT * FROM {t} ORDER BY {by}") as c:
                out[t] = [tuple(r) for r in await c.fetchall()]
        return out
    return run(go())


def _no_copies():
    import shutil
    shutil.rmtree(app.ADM_DELETED_DIR, ignore_errors=True)


def test_deleting_a_player_leaves_nothing_behind_and_can_be_undone():
    _reset()
    _no_copies()
    app.tribe_data.clear()
    app._adm_errors.clear()
    friend = "223456789012345678"
    tr._mk_user(BIG, money=5)
    tr._mk_user(friend)
    td = tr._mk_tribe("Pack", BIG, members=(friend,))
    td["contrib_lifetime"] = {BIG: 5, friend: 7}
    td["treasury"]["deposited"] = {BIG: 100}
    app._tribe_log(td, f"<@{BIG}> did something")
    app._adm_error("Button failed", "x", BIG)

    async def fill():
        app.spend_money(BIG, 1, "gift send", f"to {friend}")
        app.add_money(friend, 1, "gift receive", f"from {BIG}")
        await asyncio.sleep(0.05)
        backend.log_item_event(BIG, "crate", "Rare Crate", 1, 1, "x")
        p = backend._pool
        await p.execute("INSERT INTO analytics_events (user_id, event, metadata) VALUES (?, 'hunt', '')", (BIG,))
        await p.execute("INSERT INTO guild_contributions (guild_id, user_id, week_tag) VALUES ('1', ?, 'w')", (BIG,))
        await p.execute("INSERT INTO referral_codes (user_id, code) VALUES (?, 'ABC')", (BIG,))
        await p.execute("INSERT INTO referrals (referred_id, referrer_id, code) VALUES (?, ?, 'ABC')", (friend, BIG))
        await p.execute("INSERT INTO referrals (referred_id, referrer_id, code) VALUES (?, ?, 'DEF')", (BIG, friend))
        for u, n in ((BIG, 40), ("deleted", 2)):
            await p.execute("INSERT INTO economy_user_totals (currency, source, user_id, earned, spent) VALUES ('money', 'sell', ?, ?, 0)", (u, n))
        await p.commit()
        async with app.user_tribe_transaction(BIG, "Pack"):
            pass
    run(fill())
    assert len(_everywhere(BIG)) >= 6
    app.data[BIG].update(money=5000, crate_inv={"Rare Crate": 1}, crate_lv={"Rare Crate": {"1": 1}}, level=40)
    app._market["L1"] = {"id": "L1", "seller": BIG, "kind": "crate", "item": "Rare Crate", "qty": 2, "price": 5, "lv": {"3": 2},
                         "created_ts": 0, "expires_ts": 0}
    old_lottery = dict(app.lottery_data)
    app.lottery_data.clear()
    app.lottery_data.update(tickets={BIG: 3}, pool=30_000)
    before = _dump()
    try:
        sec, note = run(app._admin_apply("delete_account", {"target": BIG}, ADMIN))
        assert "Deleted everything" in note and "start fresh" in note, note
        assert "Pack" in backend._dirty_tribes                             # the running bot writes these (no saver in a test)
        run(backend.bulk_save_tribes({"Pack": app.tribe_data["Pack"]}))
        assert BIG not in app.data and _everywhere(BIG) == [], _everywhere(BIG)
        assert app.tribe_role_of(friend, "Pack") == "leader" and BIG not in json.dumps(app.tribe_data["Pack"])
        assert app.tribe_data["Pack"]["contrib_lifetime"] == {friend: 7}
        assert BIG not in str(app._adm_errors)

        async def sums():
            async with backend._pool.execute("SELECT earned FROM economy_user_totals WHERE user_id = 'deleted'") as c:
                a = await c.fetchall()
            async with backend._pool.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id = ?", (friend,)) as c:
                return a, await c.fetchall()
        assert run(sums()) == ([(42,)], [(1,)])                           # the sums stay right
        run(backend.referral_undelivered())
        assert "L1" not in app._market and not app.lottery_data["tickets"]

        tr._mk_user(BIG, money=1, level=2)                                # they start again, then the owner undoes it
        with Desk() as k:
            t = k.press(f"admin:nav:deleted:{ADMIN}")
            _check(k.h.panels[-1])
            stem = app._adm_deleted_list()[0]["stem"]
            assert stem in t and BIG in t
            t = k.press(f"admin:dpick:0:{ADMIN}", [stem])
            _check(k.h.panels[-1])
            assert "new account (level 2)" in t and "Pack" in t and app.data[BIG]["level"] == 2
            k.press(f"admin:aform:undel-{stem}:{ADMIN}")
            assert "is back" in k.fill("wrong player")
            assert k.log[-1][1] == "bring_back" and "wrong player" in k.log[-1][2]
            assert "copy is gone" in k.fill("again")                       # once only
            _check(k.h.panels[-1])
        d = app.data[BIG]
        assert d["level"] == 40 and d["money"] == 5000 + 3 * app.LOTTERY_TICKET_COST
        assert d["crate_inv"] == {"Rare Crate": 3} and d["crate_lv"] == {"Rare Crate": {"1": 1, "3": 2}}
        assert d["tribe"] == "Pack" and app.tribe_role_of(BIG, "Pack") == "member" and app.tribe_role_of(friend, "Pack") == "leader"
        after = _dump()
        for t in ("item_log", "guild_contributions", "referral_codes", "referrals"):
            assert after[t] == before[t], t
        assert set(before["economy_log"]) <= set(after["economy_log"]) and set(before["analytics_events"]) <= set(after["analytics_events"])
        assert {r[2]: r[3] for r in after["economy_user_totals"]} == {BIG: 40, "deleted": 2}
        assert [b["level"] for b in app._adm_deleted_list()] == [2]       # the small new account has a copy of its own
    finally:
        run(backend._pool.execute("DELETE FROM referrals"))
        run(backend._pool.execute("DELETE FROM guild_contributions"))
        run(backend._pool.execute("DELETE FROM referral_codes"))
        run(backend._pool.commit())
        app._market.pop("L1", None)
        app.lottery_data.clear()
        app.lottery_data.update(old_lottery)
        app._adm_errors.clear()


def test_deleting_asks_twice_and_wants_the_name():
    _reset()
    _no_copies()
    tr._mk_user(BIG, username="Sam Smith", money=77)
    with Desk() as k:
        k.press(f"admin:act:danger:{ADMIN}", ["delete_account"])
        k.modals[-1].uid_in._value = BIG
        k.h.panels.clear()
        run(k.modals[-1].on_submit(tr.FakeInteraction(ADMIN, "x")))
        t = k.text()
        assert "Sam Smith" in t and BIG in app.data
        token = next(iter(app._admin_pending))
        t = k.press(f"admin:confirm:{token}:{ADMIN}")                      # the first yes
        _check(k.h.panels[-1])
        assert "Really delete Sam Smith" in t and "77" in t and BIG in app.data
        k.press(f"admin:confirm:{token}:{ADMIN}")
        assert BIG in app.data
        k.press(f"admin:aform:del-{BIG}:{ADMIN}")
        assert "Nothing was deleted" in k.fill("Sam", "asked") and BIG in app.data
        assert "Nothing was deleted" in k.fill("Sam Smith", " ") and BIG in app.data
        assert not k.log and app._adm_deleted_list() == []
        assert "Deleted everything" in k.fill("sam smith", "asked for it") and BIG not in app.data
        assert k.log == [(ADMIN, "delete_account", f"{BIG} (Sam Smith): asked for it")]
    assert app._adm_deleted_list()[0]["name"] == "Sam Smith"


def test_without_a_copy_nothing_is_deleted_and_old_copies_go():
    _reset()
    _no_copies()
    app.tribe_data.clear()
    tr._mk_user(BIG)
    tr._mk_tribe("Alone", BIG)
    old = app._write_text

    def full(path, *a, **k):
        if app.ADM_DELETED_DIR in path:
            raise OSError("disk full")
        return old(path, *a, **k)
    app._write_text = full
    try:
        _sec, note = run(app._admin_apply("delete_account", {"target": BIG}, ADMIN))
    finally:
        app._write_text = old
    assert "nothing was deleted" in note and BIG in app.data and app.data[BIG]["tribe"] == "Alone" and "Alone" in app.tribe_data
    app.tribe_data["Alone"]["treasury"]["money"] = 55
    run(app._admin_apply("delete_account", {"target": BIG, "why": "asked"}, ADMIN))
    assert BIG not in app.data and "Alone" not in app.tribe_data
    assert app._adm_deleted_list()[0]["why"] == "asked"
    _check(run(app.build_admin_undelete(ADMIN, app._adm_deleted_list()[0]["stem"])))
    assert "is back" in run(app.adm_bring_back(app._adm_deleted_list()[0]["stem"], ADMIN, "x"))
    assert app.tribe_role_of(BIG, "Alone") == "leader" and app.data[BIG]["tribe"] == "Alone" and app.tribe_data["Alone"]["treasury"]["money"] == 55
    run(app._admin_apply("delete_account", {"target": BIG}, ADMIN))
    stem = app._adm_deleted_list()[0]["stem"]
    aged = f"{int(time.time()) - app.ADM_DELETED_DAYS * 86400 - 60}-{BIG}"
    os.rename(app._adm_deleted_file(stem), app._adm_deleted_file(aged))
    assert app._adm_deleted_list() == [] and not os.listdir(app.ADM_DELETED_DIR)
    for bad in ("../config", "1-2/../../x", "", "abc"):
        assert app._adm_deleted_file(bad) == "" and "copy is gone" in run(app.adm_bring_back(bad, ADMIN, "x"))


def test_deleting_does_not_lift_a_ban_or_hurt_a_running_game():
    _reset()
    tr._mk_user(BIG, money=10 ** 9, ban={"active": True, "reason": "cheats", "expires_ts": None})
    _sec, note = run(app._admin_apply("delete_account", {"target": BIG}, ADMIN))
    assert "only the ban stays" in note and app.data[BIG]["ban"]["active"] and app.data[BIG]["money"] < 10 ** 6
    app._team_of[BIG] = "x"
    try:
        _sec, note = run(app._admin_apply("delete_account", {"target": BIG}, ADMIN))
        assert "Team Hunt" in note and BIG in app.data
    finally:
        app._team_of.pop(BIG, None)
    tr._mk_user("3005")                                                    # the last one in a tribe: the tribe goes too
    tr._mk_tribe("Alone", "3005")
    run(app._admin_apply("delete_account", {"target": "3005"}, ADMIN))
    assert "3005" not in app.data and "Alone" not in app.tribe_data


# ── who may press ─────────────────────────────────────────────

PRESSES = [f"admin:nav:switches:{ADMIN}", f"admin:swpage:hunt:{ADMIN}", f"admin:swpick:hunt:{ADMIN}",
           f"admin:aform:off-FEATURE_CROWN:{ADMIN}", f"admin:nav:today:{ADMIN}", f"admin:errors:0:{ADMIN}", f"admin:usage:0:{ADMIN}",
           f"insp:what:{OTHER}:0:{ADMIN}", f"insp:gback:{OTHER}:{ADMIN}", f"insp:aform:msg-{OTHER}:{ADMIN}", f"insp:aform:back-{OTHER}-e1:{ADMIN}",
           f"insp:aform:op-{OTHER}:{ADMIN}", f"insp:tribe:{OTHER}:{ADMIN}", f"insp:aform:trname-{OTHER}:{ADMIN}", f"insp:aform:trtext-{OTHER}:{ADMIN}",
           f"admin:nav:deleted:{ADMIN}", f"admin:dpick:0:{ADMIN}", f"admin:aform:del-{OTHER}:{ADMIN}", f"admin:aform:undel-1-1:{ADMIN}"]


# ── what happened to a player ─────────────────────────────────

BIG = "123456789012345678"


def _story():
    """A bad day: bought a tool, sent money away, lost crates."""
    _reset()
    app._adm_errors.clear()
    app._outages[:] = []
    d = tr._mk_user(BIG, money=1000, gems=5, level=30)
    d["crate_inv"] = {}

    async def go():
        for i in range(4):
            app.add_money(BIG, 10, "sell")
        app.spend_money(BIG, 300, "gift send", f"to {OTHER}")
        app.spend_gems(BIG, 2, "shop: boost")
        await asyncio.sleep(0.05)
        await backend.flush_economy_buffer()
        backend.log_item_event(BIG, "crate", "Rare Crate", -3, 0, "cmd:/use")
        await backend.flush_item_buffer()
    run(go())
    return d


def _refs():
    return {(r["kind"], r["source"]): r["ref"] for r in run(backend.admin_read(lambda c: backend.admin_events(c, BIG)))}


def test_what_happened_shows_it_all_in_words():
    _story()
    app._adm_error("Button failed: fight:shoot", "KeyError: 'hp'", BIG)
    app._adm_error("Button failed: somebody else", "KeyError: 'x'", OTHER)
    app._outages.append([int(time.time()) - 400, int(time.time()) - 200])
    app._append_line(app.ADMIN_LOG_FILE, json.dumps({"ts": int(time.time()), "admin": ADMIN, "action": "warn", "detail": f"{BIG} reason='rude'"}))
    app._append_line(app.ADMIN_LOG_FILE, json.dumps({"ts": int(time.time()), "admin": ADMIN, "action": "warn", "detail": f"9{BIG} reason='another player'"}))
    try:
        with Desk() as d:
            t = d.press(f"insp:user:{BIG}:{ADMIN}")
            _check(d.h.panels[-1])
            assert f"insp:what:{BIG}:0:{ADMIN}" in t
            t = d.press(f"insp:what:{BIG}:0:{ADMIN}")
            _check(d.h.panels[-1])
            assert "**+40** (4x): sell" in t and f"to user{OTHER} ({OTHER})" in t.replace(app.get_username(OTHER), f"user{OTHER}")
            assert "fight:shoot" in t and "somebody else" not in t and "offline** for 3" in t
            assert "rude" in t and "another player" not in t and "**-3** Rare Crate" in t
            d.press(f"insp:what:{BIG}:7:{ADMIN}")                          # an old button after rows went away
            _check(d.h.panels[-1])
    finally:
        app._outages[:] = []
        app._adm_errors.clear()


def test_give_back_needs_a_reason_and_works_once():
    d = _story()
    refs = _refs()
    money, gift = d["money"], refs[("money", "gift send")]
    with Desk() as k:
        t = k.press(f"insp:gback:{BIG}:{ADMIN}", [gift])
        _check(k.h.panels[-1])
        assert "who keeps it" in t and "In the same moment they got" in t and d["money"] == money
        k.press(f"insp:aform:back-{BIG}-{gift}:{ADMIN}")
        first, second = k.modals[-1], None
        assert "Write down why" in k.fill("  ") and d["money"] == money
        k.press(f"insp:aform:back-{BIG}-{gift}:{ADMIN}")
        second = k.modals[-1]
        assert second is not first
        assert "got back" in k.fill("sent to the wrong one", "Take care!")
        assert d["money"] == money + 300 and d["given_back"] == [gift] and "Take care!" in d["inbox"][-1]["t"]
        assert k.log == [(ADMIN, "give_back", k.log[0][2])] and "sent to the wrong one" in k.log[0][2] and BIG in k.log[0][2]
        k.modals.append(first)                                            # the first form, sent again later
        assert "already given back" in k.fill("again") and d["money"] == money + 300 and len(k.log) == 1
        assert "can't be given back" in k.press(f"insp:gback:{BIG}:{ADMIN}", [gift])
        for key in (("gems", "shop: boost"), ("crate", "cmd:/use")):
            k.press(f"insp:gback:{BIG}:{ADMIN}", [refs[key]])
            _check(k.h.panels[-1])
            assert "got back" in run(app.adm_give_back(BIG, refs[key], ADMIN, "crash"))
        assert d["gems"] == 5 and d["crate_inv"] == {"Rare Crate": 3}
        for bad in (refs[("money", "sell")], "e999999", "x1", "", "e1 OR 1=1"):     # not a loss, not there, rubbish
            assert "got back" not in run(app.adm_give_back(BIG, bad, ADMIN, "x"))
        assert "is gone" in run(app.adm_give_back(OTHER, gift, ADMIN, "x"))       # somebody else's loss
        t = k.press(f"insp:what:{BIG}:0:{ADMIN}")
        assert "admin give back" in t and "insp:gback" not in t                    # all is given back
    kept = backend.migrate_user_dict(json.loads(json.dumps(d)))
    assert len(kept["given_back"]) == 3                                   # it is still known after a restart


def test_two_admins_at_once_give_back_once():
    d = _story()
    money, gift = d["money"], _refs()[("money", "gift send")]

    async def both():
        return await asyncio.gather(*[app.adm_give_back(BIG, gift, ADMIN, "x") for _ in range(4)])
    got = run(both())
    assert sum("got back" in g for g in got) == 1 and d["money"] == money + 300


def test_write_to_a_player_and_the_filled_in_forms():
    d = _story()
    with Desk() as k:
        k.press(f"insp:aform:msg-{BIG}:{ADMIN}")
        assert "next command" in k.fill("Your crates are back.")
        assert "Your crates are back." in d["inbox"][-1]["t"] and k.log[-1][1] == "write_to"
        for op in app._ADM_PLAYER_OPS:
            k.modals.clear()
            k.press(f"insp:aform:op-{BIG}:{ADMIN}", [op])
            assert k.modals and k.modals[0].uid_in.default == BIG, op
        assert run(_form_of(app.AdminBanModal)).uid_in.default is None      # the usual form stays empty
        k.modals.clear()
        k.press(f"insp:aform:op-{BIG}:{ADMIN}", ["delete_account"])
        assert not k.modals
        assert "no longer exists" in k.press(f"insp:aform:msg-404:{ADMIN}")


async def _form_of(cls):
    return cls(ADMIN)


async def _form(what, arg):
    return app.AdminToolModal(ADMIN, what, arg)


def test_nobody_else_gets_anywhere():
    _reset()
    with Desk() as d:
        for cid in PRESSES:
            for c in (cid, cid[:-len(ADMIN)] + OTHER):                       # my panel, and one they made up
                t = d.press(c, ["FEATURE_CROWN"], uid=OTHER)
                assert "Admins only" in t and not d.h.panels and not d.modals, c
        for what in app._ADM_FORMS:                                          # a form that was open when the right was taken away
            m = run(_form(what, "FEATURE_CROWN"))
            d.modals.append(m)
            assert "Admins only" in d.fill("x", "x", "x", uid=OTHER) and not d.h.panels, what
        assert not d.log and app.FEATURE_CROWN is True


def test_no_function_of_the_bot_is_defined_twice():
    """In one big file a new helper can silently replace an old one with the same name (_pct did, and broke Slots)."""
    import ast
    import collections
    for file in ("app.py", "backend.py"):
        with open(os.path.join(os.path.dirname(HERE), file), encoding="utf-8") as f:
            names = collections.Counter(n.name for n in ast.parse(f.read()).body if hasattr(n, "name"))
        assert not [k for k, v in names.items() if v > 1], [k for k, v in names.items() if v > 1]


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
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    try:
        run(backend.close_databases())
    except Exception:
        pass
    print(f"{failed} FAILED" if failed else f"all {len(_all_tests())} tests passed")
    sys.exit(1 if failed else 0)
