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


# ── who may press ─────────────────────────────────────────────

PRESSES = [f"admin:nav:switches:{ADMIN}", f"admin:swpage:hunt:{ADMIN}", f"admin:swpick:hunt:{ADMIN}",
           f"admin:aform:off-FEATURE_CROWN:{ADMIN}"]


async def _form(what, arg):
    return app.AdminToolModal(ADMIN, what, arg)


def test_nobody_else_gets_anywhere():
    _reset()
    with Desk() as d:
        for cid in PRESSES:
            for c in (cid, cid.replace(ADMIN, OTHER)):                       # my panel, and one they made up
                t = d.press(c, ["FEATURE_CROWN"], uid=OTHER)
                assert "Admins only" in t and not d.h.panels and not d.modals, c
        for what in app._ADM_FORMS:                                          # a form that was open when the right was taken away
            m = run(_form(what, "FEATURE_CROWN"))
            d.modals.append(m)
            assert "Admins only" in d.fill("x", "x", "x", uid=OTHER) and not d.h.panels, what
        assert not d.log and app.FEATURE_CROWN is True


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
