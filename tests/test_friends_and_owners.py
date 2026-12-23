"""
Friends and server owners: the vote panel and its reminders, the weekly server goal on hunt cards, the server's own
leaderboard, the screen for server owners and its money drop, /help, friendly duels, invite texts and first-catch cards.

Runs without pytest:  python tests/test_friends_and_owners.py
"""
import asyncio
import json
import os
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
import app                         # noqa: E402
import backend                     # noqa: E402
import game_data as gd             # noqa: E402

run = tr.run
A, B, C = "8701", "8702", "8703"


def _blob(x):
    return json.dumps(x, ensure_ascii=False)


_user = tr._mk_user


def _count(comps):
    """Components in a message, the way Discord counts them (40 at most)."""
    if isinstance(comps, list):
        return sum(_count(c) for c in comps)
    return (1 + _count(comps.get("components", [])) + (1 if comps.get("accessory") else 0)) if isinstance(comps, dict) else 0


def _reload(*uids):
    """What a restart finds: these players as the database has them."""
    async def go():
        for uid in uids:
            async with backend._pool.execute("SELECT data FROM users WHERE user_id=?", (uid,)) as cur:
                row = await cur.fetchone()
            app.data[uid] = backend.migrate_user_dict(json.loads(row[0]))
    run(go())


def _click(uid, cid, values=None):
    with tr.Harness() as h:
        run(tr._click(uid, cid, values))
    return _blob(h.ephemerals) + _blob(h.panels)


# ── C1: /vote ─────────────────────────────────────────────────
class _Votes:
    """Fake tokens in memory and a fake answer per site. Nothing ever reaches the vote sites."""

    def __init__(self, dbl=True, topgg=True, tokens=("a", "b")):
        self.answers, self.tokens, self.asked, self.dms = {"dbl": dbl, "topgg": topgg}, tokens, [], []

    def __enter__(self):
        async def check(site, uid, since):
            self.asked.append((site, since))
            await asyncio.sleep(0.01)
            return self.answers[site]

        async def dm(uid, comps, label):
            self.dms.append((uid, _blob(comps)))
        self.old = app.DBL_TOKEN, app.TOPGG_TOKEN, app.check_vote, app._dm_user_v2
        (app.DBL_TOKEN, app.TOPGG_TOKEN), app.check_vote, app._dm_user_v2 = self.tokens, check, dm
        return self

    def __exit__(self, *a):
        app.DBL_TOKEN, app.TOPGG_TOKEN, app.check_vote, app._dm_user_v2 = self.old


def _loot(d):
    return d["money"], d["gems"], dict(d.get("crate_inv", {})), d.get("items", {}).get("Scratch Pad", 0)


def test_vote_panel_shows_each_site_in_its_own_block():
    _user(A)
    with _Votes():
        comps = app.build_vote_components(A)
        t = _blob(comps)
        assert "**discordbotlist.com**" in t and "**top.gg**" in t and f"vote:claimall:{A}" in t and app.VOTE_URL in t
        assert t.count("**You get:**") == 2 and t.count("Epic Crate") == 1 and t.count("Rare Crate") == 1
        assert _count(comps) <= 40
        app.TOPGG_TOKEN = ""                                        # can't be checked: left out, nobody votes for nothing
        t = _blob(app.build_vote_components(A))
        assert "top.gg" not in t and "claimall" not in t


def test_claim_all_pays_both_sites_once_even_when_pressed_twice():
    d = _user(A, money=0, gems=0, level=50)
    with _Votes(), tr.Harness():
        each = [app.vote_pay(A, "dbl"), app.vote_pay(A, "topgg", 1)]
        run(tr._double_click(A, f"vote:claimall:{A}"))
        want = (sum(p["money"] for p in each), sum(p["gems"] for p in each), {"Epic Crate": 1, "Rare Crate": 1}, 2)
        assert _loot(d) == want, (_loot(d), want)
        run(tr._click(A, f"vote:claimall:{A}"))                     # and later: nothing more
        assert _loot(d) == want


def test_both_sites_claimed_at_the_same_moment_pay_one_first_crate():
    d = _user(A, money=0, gems=0, level=50)

    async def both():
        await asyncio.gather(*(tr._click(A, f"vote:{a}:{A}") for a in ("claim", "claimtg", "claimall", "claim")))
    with _Votes(), tr.Harness():
        run(both())
    assert d["crate_inv"] == {"Epic Crate": 1, "Rare Crate": 1} and d["items"]["Scratch Pad"] == 2 and d["vote_day"]["n"] == 2


def test_a_claim_and_its_cooldown_are_saved_together():
    _user(A, money=0, gems=0)
    _user(B, money=0, gems=0)
    with _Votes(), tr.Harness():
        run(tr._click(A, f"vote:claimall:{A}"))
        money = app.data[A]["money"]
        _reload(A)
        run(tr._click(A, f"vote:claimall:{A}"))                     # after a restart: still claimed, nothing more
        assert app.data[A]["money"] == money > 0 and app.data[A]["crate_inv"] == {"Epic Crate": 1, "Rare Crate": 1}
        real = backend._save_users_fn

        async def broken(only=()):
            raise backend.SaveFailed("disk full")
        backend._save_users_fn = broken                             # not saved = not paid, and the claim stays open
        try:
            run(tr._click(B, f"vote:claimall:{B}"))
        except backend.SaveFailed:
            pass
        finally:
            backend._save_users_fn = real
        d = app.data[B]
        assert d["money"] == 0 and not d.get("vote_cd") and not d.get("vote_cd_topgg") and not d.get("crate_inv")
        run(tr._click(B, f"vote:claimall:{B}"))
        assert app.data[B]["money"] > 0


def test_claim_all_with_one_vote_missing_pays_the_other_and_says_why():
    d = _user(A, money=0, gems=0)
    with _Votes(topgg=False):
        t = _click(A, f"vote:claimall:{A}")
    assert "You got" in t and "haven't seen your vote yet. Vote on top.gg" in t
    assert d["vote_cd"] > time.time() and not d.get("vote_cd_topgg") and d["crate_inv"] == {"Epic Crate": 1}


def test_vote_amounts_come_from_the_table_per_site():
    _user(A, level=1)
    old = gd.VOTE_REWARDS["topgg"]
    try:
        app.VOTE_REWARDS["topgg"] = {"crate": "Legendary Crate", "crate_repeat": "Epic Crate", "money_x": 99, "gems": 1, "items": {}}
        p = app.vote_pay(A, "topgg")
        assert p["crates"] == {"Legendary Crate": 1} and p["gems"] == 1 and not p["items"] and p["money"] > app.vote_pay(A, "dbl")["money"]
    finally:
        app.VOTE_REWARDS["topgg"] = old


# ── C1: the reminder ──────────────────────────────────────────
def test_vote_reminder_is_off_until_pressed_and_can_be_switched_off_again():
    d = _user(A)
    d["vote_cd"] = time.time() + 3600
    with _Votes(tokens=("a", "")) as v:
        assert f"remind:on:vote:{A}" in _blob(app.build_vote_components(A))
        d["vote_cd"] = time.time() - 5
        assert run(app.send_vote_reminders()) == 0                  # nobody asked for it
        assert f"remind:off:vote:{A}" in _click(A, f"remind:on:vote:{A}") and app.setting_on(A, "vote_dm")
        assert run(app.send_vote_reminders()) == 1 and f"nav:vote:{A}" in v.dms[0][1] and f"remind:dm-off:vote:{A}" in v.dms[0][1]
        assert "Vote reminder: off" in _click(A, f"remind:dm-off:vote:{A}") and not app.setting_on(A, "vote_dm")
        _click(B, f"remind:on:vote:{A}")                            # somebody else's button
        assert not app.setting_on(A, "vote_dm")
    assert "Vote reminder" in _blob(app.build_settings_components(A)) and _count(app.build_settings_components(A)) <= 40


def test_vote_reminder_sends_one_dm_per_12_hours_for_both_sites_and_survives_a_restart():
    d = _user(A)
    app.init_notif(A)
    d["notif"]["vote_dm"] = True
    now = time.time()
    with _Votes() as v:
        d["vote_cd"], d["vote_cd_topgg"] = now - 10, now + 600      # the second one follows in 10 minutes: wait for it
        assert run(app.send_vote_reminders()) == 0
        d["vote_cd_topgg"] = now - 5
        assert run(app.send_vote_reminders()) == 1 and run(app.send_vote_reminders()) == 0
        _reload(A)
        assert run(app.send_vote_reminders()) == 0
        app.data[A]["vote_dm_ts"] = now - 13 * 3600                 # didn't vote since the last DM: no second one
        app.data[A]["vote_cd"] = app.data[A]["vote_cd_topgg"] = now - 14 * 3600
        assert run(app.send_vote_reminders()) == 0
        app.data[A]["vote_cd"] = now - 60                           # voted again since: one more
        assert run(app.send_vote_reminders()) == 1 and len(v.dms) == 2


# ── C2: the daily reminder ────────────────────────────────────
def test_daily_reminder_button_switches_the_setting_and_the_dm_has_an_off_button():
    d = _user(A, last_daily_date=app.today_utc(), daily_streak=3)
    t = _blob(app.build_daily_components(A))
    assert f"remind:on:daily:{A}" in t
    assert f"remind:off:daily:{A}" in _click(A, f"remind:on:daily:{A}") and app.setting_on(A, "daily_dm")
    with _Votes() as v:
        run(app.daily_reminder_task.coro())
        assert not v.dms                                            # claimed today
        d["last_daily_date"] = "2020-01-01"
        assert "remind:" not in _blob(app.build_daily_components(A))  # ready: claim it, nothing to remind
        run(app.daily_reminder_task.coro())
        _reload(A)                                                  # restart
        run(app.daily_reminder_task.coro())
        assert len(v.dms) == 1 and f"nav:daily:{A}" in v.dms[0][1] and f"remind:dm-off:daily:{A}" in v.dms[0][1]
    assert "Daily reminder: off" in _click(A, f"remind:dm-off:daily:{A}") and not app.setting_on(A, "daily_dm")
    assert app.setting_on(A, "daily_dm") is False


def _all_tests():
    return [n for n in globals() if n.startswith("test_")]


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    backend.register_save_callbacks(app._flush_dirty_users, app._noop_save)     # the real save, so "restart" means the database
    failed = 0
    for name in _all_tests():
        try:
            tr._reset()
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    try:
        run(asyncio.sleep(0.3))
        run(backend.close_databases())
    except Exception:
        pass
    print(f"{failed} FAILED" if failed else f"all {len(_all_tests())} tests passed")
    sys.exit(1 if failed else 0)
