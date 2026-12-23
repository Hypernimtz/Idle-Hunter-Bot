"""
Growth features: the welcome card when the bot joins a server, where new players come from, and strangers who press
a button on somebody else's panel.

Runs without pytest:  python tests/test_growth.py
"""
import asyncio
import json
import os
import sys
import time
import types
from datetime import datetime, timedelta, timezone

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

discord = tr.discord
run = tr.run
A, B = "8601", "8602"              # A owns the panel, B is the one who presses


# ── fakes ─────────────────────────────────────────────────────
class _Chan:
    def __init__(self, cid, view=True, send=True):
        self.id, self.view, self.send = cid, view, send

    def permissions_for(self, me):
        return types.SimpleNamespace(view_channel=self.view, send_messages=self.send)


def _guild(gid, system=None, texts=(), joined=None):
    me = types.SimpleNamespace(joined_at=joined or datetime.now(timezone.utc))
    return types.SimpleNamespace(id=gid, me=me, system_channel=system, text_channels=list(texts), member_count=42, name="Secret name")


class _Live:
    """A running, lock-holding process whose posts are recorded instead of sent."""

    def __init__(self, fail=None, lock=True, loaded=True, lost=False):
        self.fail, self.lock, self.loaded, self.lost = fail, lock, loaded, lost
        self.posts, self.events = [], []

    def __enter__(self):
        async def request(route, json=None, **k):
            await asyncio.sleep(0)
            if self.fail:
                raise self.fail
            self.posts.append((route.url, json))

        async def refresh(instance_id):
            await asyncio.sleep(0)
            return self.lock

        self.saved = (app.bot.http.request, app.refresh_instance_lock, app._data_loaded_ok, app._lock_lost, app.analytics)
        app.bot.http.request, app.refresh_instance_lock = request, refresh
        app._data_loaded_ok, app._lock_lost = self.loaded, self.lost
        app.analytics = lambda uid, event, **meta: self.events.append((uid, event, meta))
        app._guild_welcomes.clear()
        backend.SAVES_DISABLED = False
        return self

    def __exit__(self, *a):
        (app.bot.http.request, app.refresh_instance_lock, app._data_loaded_ok, app._lock_lost, app.analytics) = self.saved


def _refused():
    return discord.Forbidden(types.SimpleNamespace(status=403, reason="Forbidden"), "Missing Access")


# ── 1. the welcome card ───────────────────────────────────────
def test_welcome_goes_to_the_system_channel_once():
    g = _guild(1, _Chan(10), [_Chan(11), _Chan(12)])
    with _Live() as lv:
        run(app.on_guild_join(g))
        run(app.on_guild_join(g))                                         # kicked and added again
        assert len(lv.posts) == 1 and "/channels/10/messages" in lv.posts[0][0]
        body = lv.posts[0][1]
        assert body["allowed_mentions"] == {"parse": []} and body["flags"] & app.V2_FLAGS
        blob = json.dumps(body, ensure_ascii=False)
        assert "Start Hunting" in blob and "announce:hunt:go" in blob and app.SUPPORT_SERVER_URL in blob
        assert "</menu:" in blob and "</help:" in blob and "—" not in blob
        app._guild_welcomes["1"] -= app.GUILD_WELCOME_GAP_S + 5           # a month later it may be greeted again
        run(app.on_guild_join(g))
        assert len(lv.posts) == 2


def test_welcome_picks_the_first_channel_it_can_write_in():
    with _Live() as lv:
        run(app.on_guild_join(_guild(2, None, [_Chan(21, view=False), _Chan(22, send=False), _Chan(23), _Chan(24)])))
        run(app.on_guild_join(_guild(3, _Chan(30, send=False), [_Chan(31)])))
        assert [p[0].split("/channels/")[1].split("/")[0] for p in lv.posts] == ["23", "31"]


def test_welcome_nowhere_to_write_does_nothing():
    with _Live() as lv:
        run(app.on_guild_join(_guild(4, None, [])))
        run(app.on_guild_join(_guild(5, _Chan(50, send=False), [_Chan(51, view=False)])))
        assert not lv.posts and not app._guild_welcomes


def test_a_failed_welcome_never_raises_and_may_be_tried_on_a_later_join():
    g = _guild(6, _Chan(60))
    with _Live(fail=_refused()) as lv:
        run(app.on_guild_join(g))
        assert "6" not in app._guild_welcomes
        lv.fail = OSError("connection reset")                             # it may have arrived: don't risk a second one
        run(app.on_guild_join(g))
        assert "6" in app._guild_welcomes
        lv.fail = None
        run(app.on_guild_join(g))
        assert not lv.posts


def test_two_join_events_at_once_post_one_card():
    g = _guild(7, _Chan(70))

    async def both():
        await asyncio.gather(app.on_guild_join(g), app.on_guild_join(g))
    with _Live() as lv:
        run(both())
        assert len(lv.posts) == 1


def test_a_standby_process_never_posts():
    g = _guild(8, _Chan(80))
    for state in ({"loaded": False}, {"lost": True}, {"lock": False}):
        with _Live(**state) as lv:
            run(app.on_guild_join(g))
            assert not lv.posts and not app._guild_welcomes, state
    with _Live() as lv:
        backend.SAVES_DISABLED = True                                     # refused the lock at start
        try:
            run(app.on_guild_join(g))
        finally:
            backend.SAVES_DISABLED = False
        assert not lv.posts


def test_an_old_server_coming_back_is_not_welcomed():
    with _Live() as lv:
        run(app.on_guild_join(_guild(9, _Chan(90), joined=datetime.now(timezone.utc) - timedelta(days=3))))
        assert not lv.posts


def test_the_welcome_memory_survives_a_restart():
    with _Live() as lv:
        run(app.on_guild_join(_guild(10, _Chan(100))))
        app._guild_welcomes["old"] = time.time() - app.GUILD_WELCOME_GAP_S - 5
        run(app._save_runtime_now())
        app._guild_welcomes.clear()
        app.load_runtime_state()
        assert set(app._guild_welcomes) == {"10"}                         # expired entries are dropped
        run(app.on_guild_join(_guild(10, _Chan(100))))
        assert len(lv.posts) == 1


# ── strangers ─────────────────────────────────────────────────
class _Clicks(tr.Harness):
    """Records every message with its privacy: ("edit" | "public" | "private", text)."""

    def __enter__(self):
        super().__enter__()
        self.out = []

        async def smart(interaction, comps):
            self.out.append(("edit", json.dumps(comps, ensure_ascii=False)))

        async def follow(interaction, comps, *, ephemeral=False, ping=None):
            self.out.append(("private" if ephemeral else "public", json.dumps(comps, ensure_ascii=False)))

        async def eph(interaction, msg, color=0):
            self.out.append(("private", msg))
        app.smart_update_v2, app.send_v2_followup, app.send_ephemeral_v2 = smart, follow, eph
        return self

    def press(self, uid, cid, *, private=False, guild=None, perms=None):
        it = tr.FakeInteraction(uid, cid)
        it.message = types.SimpleNamespace(flags=types.SimpleNamespace(ephemeral=private))
        it.guild_id = guild
        it.app_permissions = perms or discord.Permissions(view_channel=True, send_messages=True)
        self.out.clear()
        if uid in app.data:
            app.data[uid]["hunt_cd"] = 0
            app.data[uid]["_hunt_times"] = []
        run(app._dispatch_component(it))
        return list(self.out)


def _new(uid):
    """A brand-new account, still in the tutorial."""
    app.data.pop(uid, None)
    app.init_user(uid)
    app.data[uid]["verify"] = {"needed": False, "time": 10 ** 9, "code": "ABCD"}


def test_start_hunting_on_a_public_card_teaches_a_new_player():
    tr._reset()
    _new(B)
    with _Clicks() as c:
        out = c.press(B, "announce:hunt:go")
        assert [k for k, _ in out] == ["private"] and f"onb:hunt:{B}" in out[0][1]
        assert app.data[B]["stats"].get("lifetime_hunts", 0) == 0                 # no bare hunt ran
        tr._mk_user(A)
        out = c.press(A, "announce:hunt:go")                                      # an existing player hunts, in public
        assert out[0][0] == "public" and app.data[A]["stats"].get("lifetime_hunts", 0) == 1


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
