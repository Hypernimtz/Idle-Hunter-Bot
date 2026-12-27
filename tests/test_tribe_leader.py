"""A tribe leader who has not played for two months: asked once, a week to answer, then the right one takes over.

Runs without pytest:  python tests/test_tribe_leader.py
"""
import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_races as tr            # noqa: E402
import app                         # noqa: E402

run = tr.run
L, O1, O2, M1, M2, R = "8001", "8002", "8003", "8004", "8005", "8006"
DAY = 86400
NOW = app.LAST_PLAY_KNOWN + 300 * DAY


class World:
    """The clock, and Discord's answer to a DM."""
    def __init__(self, dm="ok", up=30 * DAY):
        self.t, self.dm, self.up, self.asked = NOW, dm, up, []

    def __enter__(self):
        self.old = app.time.time, app._ask_leader, app._boot_ts, app._data_loaded_ok, app._lock_lost
        app._data_loaded_ok, app._lock_lost = True, False
        app.time.time = lambda: self.t

        async def ask(uid, tname):
            self.asked.append(uid)
            return self.dm
        app._ask_leader = ask
        return self

    def check(self, days=0):
        self.t += days * DAY
        app._boot_ts = self.t - self.up
        run(app.tribe_leader_check())

    def __exit__(self, *a):
        app.time.time, app._ask_leader, app._boot_ts, app._data_loaded_ok, app._lock_lost = self.old


def played(uid, days_ago, now=NOW):
    app.data[uid].setdefault("stats", {})["last_active_ts"] = now - days_ago * DAY


def setup(officers=(O1, O2), members=(M1, M2), recruits=(R,), away=61):
    run(tr._ensure_db())
    tr._reset()
    td = tr._mk_tribe("Pack", L, officers, members, recruits)
    for i, u in enumerate((L, O1, O2, M1, M2, R)):
        if u in app.data:
            played(u, 1)
            td["member_since"][u] = NOW - (100 - i) * DAY
    played(L, away)
    return td


def leader():
    return app.tribe_data["Pack"]["roles"]["leader"]


def test_asked_once_then_the_longest_officer_leads_after_a_week():
    td = setup()
    td["member_since"][O1], td["member_since"][O2] = NOW - 10 * DAY, NOW - 50 * DAY
    td["week"]["contrib"][O2] = 40
    with World() as w:
        w.check()
        w.check(1)
        w.check(5)
        assert w.asked == [L] and leader() == L
        for u in (O1, O2, M1, M2):
            played(u, 0, w.t)
        w.check(1.1)
    assert leader() == O2 and w.asked == [L]
    roles = td["roles"]
    assert L in roles["members"] and O2 not in roles["officer"] and O1 in roles["officer"]
    assert sorted(u for u, _r in app.tribe_roster("Pack")) == sorted([L, O1, O2, M1, M2, R])          # nobody lost, nobody twice
    assert td["week"]["contrib"][O2] == 40 and td["member_since"][O2] == NOW - 50 * DAY and "lead_ask" not in td
    assert "You are the leader" in app.data[O2]["inbox"][-1]["t"] and "still a member" in app.data[L]["inbox"][-1]["t"]
    assert app.data[L]["tribe"] == "Pack"


def test_no_officer_the_longest_member_and_only_one_who_plays():
    td = setup(officers=())
    td["member_since"][M2] = NOW - 200 * DAY
    td["member_since"][M1] = NOW - 150 * DAY
    assert app.tribe_next_leader("Pack", NOW) == M2
    played(M2, 70)
    assert app.tribe_next_leader("Pack", NOW) == M1
    td = setup()
    for u in (O1, O2):
        played(u, 90)
    assert app.tribe_next_leader("Pack", NOW) == M1


def test_no_way_to_write_hands_over_at_once_and_trouble_at_discord_does_not():
    setup()
    with World(dm="closed") as w:
        w.check()
    assert leader() == O1
    td = setup()
    with World(dm="later") as w:
        w.check()
        assert leader() == L and "lead_ask" not in td
        w.dm = "ok"
        w.check(.1)
        assert leader() == L and td["lead_ask"]["who"] == L and len(w.asked) == 2


def test_playing_again_keeps_the_place():
    td = setup()
    with World() as w:
        w.check()
        played(L, 0, w.t + DAY)
        w.check(8)
        assert leader() == L and "lead_ask" not in td


def test_nobody_is_asked_when_it_makes_no_difference():
    for away, others in ((59, 1), (61, 80)):
        setup(away=away)
        for u in (O1, O2, M1, M2, R):
            played(u, others)
        with World() as w:
            w.check()
            assert not w.asked and leader() == L
    setup(officers=(), members=(), recruits=())
    with World() as w:
        w.check()
        assert not w.asked and leader() == L


def test_the_week_does_not_end_while_the_bot_was_off():
    setup()
    with World() as w:
        w.check()
        w.up = 3600                                       # just started again after a long time off
        for u in (O1, O2):
            played(u, 0, w.t + 9 * DAY)
        w.check(9)
        assert leader() == L
        w.up = 2 * DAY
        w.check(1)
        assert leader() == O1


def test_never_seen_since_the_bot_remembers_counts_from_that_day():
    setup()
    app.data[L]["stats"].pop("last_active_ts")
    assert app.last_played(L) == app.LAST_PLAY_KNOWN and app.time.gmtime(app.LAST_PLAY_KNOWN)[:3] == (2026, 12, 5)


def _press(uid, cid):
    with tr.Harness() as h:
        run(app._dispatch_component(tr.FakeInteraction(uid, cid)))
    return str(h.panels), h.ephemerals


def test_the_two_buttons_and_nobody_else():
    td = setup()
    now = time.time()
    for u in (L, O1, O2, M1, M2, R):
        app.data[u]["stats"]["last_active_ts"] = now
    td["lead_ask"] = {"who": L, "ts": int(now)}
    _panel, no = _press(O1, f"tlead:give:{L}")
    assert no and leader() == L
    panel, _ = _press(L, f"tlead:keep:{L}")
    assert "You stay the leader" in panel and "lead_ask" not in td and leader() == L
    panel, _ = _press(L, f"tlead:give:{L}")
    assert leader() == O1 and app.get_username(O1) in panel
    panel, _ = _press(L, f"tlead:give:{L}")                # the old message, pressed again
    assert "don't lead" in panel and leader() == O1


def test_what_discord_says_about_a_closed_dm():
    setup()
    old = app.bot.http.request

    def err(cls, status, code):
        e = cls(tp_resp(status), {"code": code, "message": "x"})
        return e

    def tp_resp(status):
        from types import SimpleNamespace as NS
        return NS(status=status, reason="x")
    try:
        for exc, want in ((err(app.discord.Forbidden, 403, 50007), "closed"), (err(app.discord.HTTPException, 400, 50278), "closed"),
                          (err(app.discord.HTTPException, 400, 50035), "later"), (err(app.discord.HTTPException, 503, 0), "later"),
                          (err(app.discord.HTTPException, 429, 0), "later"), (OSError("net"), "later"), (None, "ok")):
            async def req(route, **k):
                if exc is not None:
                    raise exc
                return {"id": "5"}
            app.bot.http.request = req
            assert run(app._ask_leader(L, "Pack")) == want, exc
    finally:
        app.bot.http.request = old


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    failed, names = 0, [n for n in list(globals()) if n.startswith("test_")]
    for name in names:
        try:
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            import traceback
            failed += 1
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    run(app.backend.close_databases())
    print(f"{failed} FAILED" if failed else f"all {len(names)} tests passed")
    sys.exit(1 if failed else 0)
