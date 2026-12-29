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
            if row:                                                 # (never saved = nothing happened to them)
                app.data[uid] = backend.migrate_user_dict(json.loads(row[0]))
    run(go())


def _click(uid, cid, values=None, guild=None, manager=False):
    async def follow(interaction, comps, **k):
        h.panels.append(comps)

    async def go():
        it = tr.FakeInteraction(uid, cid, values)
        it.guild, it.guild_id = guild, getattr(guild, "id", None)
        it.channel_id = 555
        it.permissions = types.SimpleNamespace(manage_guild=manager)
        await app._dispatch_component(it)
    with tr.Harness() as h:
        app.send_v2_followup = follow
        run(go())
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
        assert t.count("**You get:**") == 2 and t.count("Epic Crate") == 1 and t.count("Rare Crate") == 2 and "**Vote on both**" in t
        assert _count(comps) <= 40
        app.TOPGG_TOKEN = ""                                        # can't be checked: left out, nobody votes for nothing
        t = _blob(app.build_vote_components(A))
        assert "top.gg" not in t and "claimall" not in t and "Vote on both" not in t


def test_claim_all_pays_both_sites_once_even_when_pressed_twice():
    d = _user(A, money=0, gems=0, level=50)
    with _Votes(), tr.Harness():
        each = [app.vote_pay(A, "dbl"), app.vote_pay(A, "topgg", 1), app.vote_both_extra(A)]
        run(tr._double_click(A, f"vote:claimall:{A}"))
        want = (sum(p["money"] for p in each), sum(p["gems"] for p in each), {"Epic Crate": 1, "Rare Crate": 2}, 2)
        assert _loot(d) == want, (_loot(d), want)
        run(tr._click(A, f"vote:claimall:{A}"))                     # and later: nothing more
        assert _loot(d) == want


def test_both_sites_claimed_at_the_same_moment_pay_one_first_crate():
    d = _user(A, money=0, gems=0, level=50)

    async def both():
        await asyncio.gather(*(tr._click(A, f"vote:{a}:{A}") for a in ("claim", "claimtg", "claimall", "claim")))
    with _Votes(), tr.Harness():
        run(both())
    assert d["crate_inv"] == {"Epic Crate": 1, "Rare Crate": 2} and d["items"]["Scratch Pad"] == 2 and d["vote_day"]["n"] == 2


def test_a_claim_and_its_cooldown_are_saved_together():
    _user(A, money=0, gems=0)
    _user(B, money=0, gems=0)
    with _Votes(), tr.Harness():
        run(tr._click(A, f"vote:claimall:{A}"))
        money = app.data[A]["money"]
        _reload(A)
        run(tr._click(A, f"vote:claimall:{A}"))                     # after a restart: still claimed, nothing more
        assert app.data[A]["money"] == money > 0 and app.data[A]["crate_inv"] == {"Epic Crate": 1, "Rare Crate": 2}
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


def test_the_extra_for_both_sites_comes_once_per_round():
    d = _user(A, money=0, gems=0, level=50)
    real = time.time
    start = real()
    try:
        with _Votes():
            got = []
            for hours, site in ((0, "dbl"), (1, "topgg"), (12.1, "dbl"), (13.2, "topgg"), (40, "dbl"), (60, "topgg")):
                time.time = lambda h=hours: start + h * 3600
                pay = app._vote_grant(A, site)
                got.append(bool(pay and pay.get("both")))
            assert got == [False, True, False, True, False, False], got
            assert app._vote_grant(A, "topgg") is None
    finally:
        time.time = real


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
        app.VOTE_REWARDS["topgg"] = {"crate": "Legendary Crate", "crate_repeat": "Epic Crate", "hunts": 99, "gems": 1, "items": {}}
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


# ── C3: the weekly server goal ────────────────────────────────
class _Goal:
    """A server, an interaction in it, and the messages posted there."""

    def __init__(self, gid, name="Cozy Corner"):
        self.guild = types.SimpleNamespace(id=gid, name=name, members=[])
        self.posts = []

    def hunt(self, uid, catches=1, times=1):
        async def go():
            results = []
            for _ in range(times):
                r = {"ok": True, "catches": [1] * catches}
                await app._guild_goal_contribute(types.SimpleNamespace(guild=self.guild), uid, catches, r)
                results.append(r.get("server_line", ""))
            return results
        return run(go())

    def state(self):
        return run(app.guild_goal_state(self.guild))

    def end_week(self, back="2020-W10"):
        """The running week becomes an old one; the next look at it pays and opens a new week."""
        async def go():
            tag = app._week_tag()
            for table in ("guild_progress", "guild_contributions"):
                await backend._pool.execute(f"UPDATE {table} SET week_tag=? WHERE guild_id=? AND week_tag=?", (back, str(self.guild.id), tag))
            await backend._pool.commit()
        run(go())
        app._guild_goal_seen.clear()
        return self.state()


def test_one_hunt_counts_one_whatever_it_catches_and_30_a_day():
    _user(A)
    g = _Goal(91001)
    g.hunt(A, catches=25)
    st = g.state()
    assert st["goal"] == 100 and st["progress"] == 1
    g.hunt(A, catches=25, times=40)
    app._guild_goal_seen.clear()                                    # a restart doesn't reset the daily limit
    g.hunt(A, times=3)
    assert g.state()["progress"] == 30

    async def yesterday():
        await backend._pool.execute("UPDATE guild_contributions SET day='2020-01-01' WHERE guild_id='91001'")
        await backend._pool.commit()
    run(yesterday())
    g.hunt(A, times=3)
    assert g.state()["progress"] == 33


def test_goal_size_follows_the_players_who_hunted_here_last_week():
    from datetime import datetime, timedelta, timezone
    y, w, _ = (datetime.now(timezone.utc) - timedelta(days=7)).isocalendar()
    got = {}
    for gid, n in ((92001, 1), (92003, 3), (92020, 20)):
        g = _Goal(gid)
        run(backend.guild_goal_set(str(gid), "2020-W01", 0, 1, {}, 1))
        for i in range(n):
            run(backend.guild_goal_contribute(str(gid), f"p{i}", f"{y}-W{w:02d}", 5))
        got[n] = g.state()["goal"]
    assert got == {1: 100, 3: 180, 20: 1200}, got


def test_a_week_that_began_under_the_old_rule_ends_under_it():
    _user(A)
    _user(B)
    g = _Goal(93001)
    run(backend.guild_goal_set("93001", app._week_tag(), 0, 50, {}, 0))          # a row from before: no rule saved
    g.hunt(A, catches=20, times=2)
    g.hunt(B, catches=20)
    app._guild_goal_seen.clear()                                    # restart in the middle of the week
    g.hunt(A, catches=5)
    st = g.state()
    assert st["progress"] == 65 and st["goal"] == 50 and "animals" in app.build_guild_goal_line(st)
    st = g.end_week()
    assert app.data[A]["crate_inv"] == {"Rare Crate": 1} and not app.data[B].get("crate_inv")     # 25 animals needed, B had 20
    assert st["data"]["rule"] == 2 and st["goal"] == 100 and "hunts" in app.build_guild_goal_line(st)
    g.hunt(A, catches=20)
    assert g.state()["progress"] == 1


def test_goal_reward_is_a_notice_not_a_dm_and_comes_from_two_servers_at_most():
    for u in (A, B, C):
        _user(u)
    with _Votes() as v:                                             # (it records DMs)
        for gid in (94001, 94002, 94003):
            g = _Goal(gid)
            run(backend.guild_goal_set(str(gid), app._week_tag(), 0, 20, {"rule": 2}, 0))
            g.hunt(A, times=16)
            g.hunt(B, times=14)
            g.end_week("2020-W10")
            g.state()
        assert not v.dms
    a = app.data[A]
    assert a["crate_inv"] == {"Rare Crate": 2} and len(a["inbox"]) == 2 and "weekly goal" in a["inbox"][0]["t"]
    assert not app.data[B].get("crate_inv") and not app.data[B].get("inbox")      # 14 of 15
    _reload(A)
    assert app.data[A]["crate_inv"] == {"Rare Crate": 2} and len(app.data[A]["inbox"]) == 2 and len(app.data[A]["sgoal_paid"]["2020-W10"]) == 2


def test_referral_reward_is_a_notice_saved_with_the_gems():
    _user(A, gems=0)
    _user(B, gems=0)

    async def go():
        code = await app._referral_get_code(A)
        ok, _m = await app._referral_bind(B, code)
        assert ok, _m
        real = app._referral_qualifies
        app._referral_qualifies = lambda d: True
        try:
            await app._referral_check_qualified(B)
        finally:
            app._referral_qualifies = real
        await app._referral_recover()
    with _Votes() as v:
        run(go())
        assert not v.dms
    for u in (A, B):
        d = app.data[u]
        assert len(d["inbox"]) == 1 and d["gems"] >= app.REFERRAL_QUALIFY_GEMS, (u, d.get("inbox"), d["gems"])


def test_hunt_cards_show_the_goal_every_5th_hunt_and_at_each_quarter():
    _user(A)
    _user(B)
    g = _Goal(95001)
    run(backend.guild_goal_set("95001", app._week_tag(), 0, 40, {"rule": 2}, 0))
    got = g.hunt(A, times=22)
    assert [i + 1 for i, t in enumerate(got) if t] == [5, 10, 15, 20]
    assert "Cozy Corner this week: **5** of 40 hunts." in got[4] and "A quarter done!" in got[9] and "Half done!" in got[19]
    got = g.hunt(B, times=8)
    assert [i + 1 for i, t in enumerate(got) if t] == [5, 8] and "Almost there!" in got[7]
    assert len(got[7]) < 160
    d = app.data[A]
    res = {"ok": True, "catches": [], "tool": d["tool"], "biome": "village", "biome_name": "Village", "xp": 0, "xp_needed": 10,
           "level": 1, "server_line": got[7]}
    assert "Almost there!" in _blob(app.build_hunt_components(A, res))


def test_goal_reached_posts_one_card_with_names_and_no_pings_even_with_hunts_at_once():
    for i, u in enumerate((A, B, C)):
        _user(u, username=f"hunter_{i}")
    g = _Goal(96001, "Cozy *Corner* @everyone")
    run(backend.guild_goal_set("96001", app._week_tag(), 0, 45, {"rule": 2}, 0))
    posts, real = [], app.send_v2_followup

    async def post(ix, comps, **k):
        if "45 hunts" in _blob(comps):                              # (cards of earlier tests may still be on their way)
            posts.append((_blob(comps), k))

    async def go():
        ix = types.SimpleNamespace(guild=g.guild)
        await asyncio.gather(*(app._guild_goal_contribute(ix, u, 3, {}) for u in [A] * 20 + [B] * 17 + [C] * 15))
        while app._kept_tasks:
            await asyncio.gather(*list(app._kept_tasks))
    app.send_v2_followup = post
    try:
        run(go())
    finally:
        app.send_v2_followup = real
    assert len(posts) == 1, len(posts)
    assert "<@" not in posts[0][0] and not posts[0][1].get("ephemeral")
    assert "hunter\\\\_0" in posts[0][0] and "hunter\\\\_2" in posts[0][0] and "45 hunts" in posts[0][0]


# ── C4: /leaderboard ──────────────────────────────────────────
def test_leaderboard_opens_on_your_server_and_says_what_passes_the_next_player():
    app._LB_CACHE.clear()
    for u, lv in ((A, 5), (B, 8), (C, 50)):
        _user(u, level=lv, money=lv * 1000, username=f"name{u}")
    g = types.SimpleNamespace(id=97001, name="Cozy Corner", members=[types.SimpleNamespace(id=int(u)) for u in (A, B)])
    t = _blob(app.open_leaderboard(A, g))
    assert "Cozy Corner Leaderboard" in t and f"name{C}" not in t and '"label": "Global"' in t
    assert f"You are **#2**. You need **4** more levels to pass `name{B}`." in t, t
    assert "You are **#1**! Everybody is behind you." in _blob(app.open_leaderboard(B, g))
    assert f"You need **◈ 3,001** more to pass `name{B}`" in _blob(app.build_leaderboard_v2_components(A, g, "hunter", "server", "Money"))
    app.data[A]["level"] = 8
    app._LB_CACHE.clear()
    app.data[B]["xp"] = 5
    assert "a little more XP to pass" in _blob(app.open_leaderboard(A, g))
    assert "Global Leaderboard" in _blob(app.open_leaderboard(A, None))
    outside = types.SimpleNamespace(id=97002, name="X", members=[])       # Discord didn't tell us who is here
    assert "Global Leaderboard" in _blob(app.open_leaderboard(A, outside))


def test_the_server_list_works_where_only_the_player_has_the_bot():
    """Discord names nobody but the bot itself there, so the list is made of the people who hunted in that server."""
    app._LB_CACHE.clear()
    for u, lv in ((A, 5), (B, 8), (C, 50)):
        _user(u, level=lv, username=f"name{u}")
    only_bot = types.SimpleNamespace(id=97003, name=None, members=[types.SimpleNamespace(id=1)], chunked=False)
    page = _blob(app.build_leaderboard_v2_components(A, only_bot, "hunter", "server"))
    assert "Nobody hunted in this server yet" in page and "This server Leaderboard" in page
    assert "Nobody" in _blob(app.build_leaderboard_v2_components(A, only_bot, "tribe", "server"))
    app._LB_CACHE.clear()
    was = app._ix_guild.set("97003")
    try:
        app.crew_note(A), app.crew_note(B)
    finally:
        app._ix_guild.reset(was)
    page = _blob(app.open_leaderboard(A, only_bot))
    assert "This server Leaderboard" in page and f"name{A}" in page and f"name{B}" in page and f"name{C}" not in page
    app.crew_load()                                                                       # and still after a restart
    assert app.lb_people(only_bot) == {"1", A, B}


def test_members_that_are_missing_are_asked_for_and_a_slow_discord_does_no_harm():
    class G:
        id, name, chunked, members, asked = 97004, "Big", False, [], 0

        async def chunk(self):
            G.asked += 1
            G.members = [types.SimpleNamespace(id=int(C))]
            if G.asked > 1:
                raise RuntimeError("slow")
    _user(C, level=3, username=f"name{C}")
    real, app.bot.get_guild = app.bot.get_guild, lambda i: G() if i == 97004 else None
    try:
        app._LB_CACHE[("h", "server", 97004, "Level", "all", "all")] = (app.time.monotonic(), [])
        run(app.lb_load_members(G()))
        assert f"name{C}" in _blob(app.open_leaderboard(C, G())) and G.asked == 1
        run(app.lb_load_members(G()))
        assert G.asked == 2
    finally:
        app.bot.get_guild = real
    run(app.lb_load_members(None))


# ── C5: the screen for server owners ──────────────────────────
def test_owner_screen_opens_from_help_and_from_the_welcome_card():
    _user(A)
    assert f"owner:info:{A}" in _blob(app.build_help_start_components(A))
    assert "welcome:owners:go" in _blob(app.build_guild_welcome_components())
    t = _click(A, f"owner:info:{A}")
    for want in ("never @everyone", "Server Settings > Integrations", "/hunt", "Weekly goal", "Support Server"):
        assert want in t, want
    assert "—" not in t
    t = _click(B, "welcome:owners:go")                               # a stranger on the public card: their own screen
    assert f"nav:menu:{B}" in t and "For server owners" in t
    comps = app.build_owner_components(A, True)
    assert _count(comps) <= 40 and sum(len(c.get("content", "")) for c in comps[0]["components"]) < 4000


# ── C6: a drop from the starter's own money ───────────────────
class _Drops:
    """Records the drop cards; ``post=False``: the bot can't write in the channel."""

    def __init__(self, post=True):
        self.post, self.cards = post, []

    def __enter__(self):
        async def post(channel_id, comps, mentions=None, reply_to=None):
            await asyncio.sleep(0)
            assert not mentions
            self.cards.append(_blob(comps))
            return {"id": "777"} if self.post else None

        async def edit(g):
            self.cards.append(_blob(app._gw_card(g)))
            return True
        self.old = app._gw_post, app._gw_edit_card
        app._gw_post, app._gw_edit_card = post, edit
        for g in run(backend.giveaways_load()):                     # drops of earlier tests
            run(backend.giveaway_delete(g))
        app._giveaways.clear()
        return self

    def __exit__(self, *a):
        app._gw_post, app._gw_edit_card = self.old
        app._giveaways.clear()


GUILD = types.SimpleNamespace(id=98001, name="Cozy Corner", members=[])


def _host(money=100_000):
    return _user(A, level=50, money=money, joined_date="2020-01-01")


def _draft(share, n):
    app._own_drop_drafts[A] = {"id": "d1", "share": share, "n": n}


def _start(share=2_000, n=5):
    _draft(share, n)
    ok, msg = run(app.own_drop_start(A, GUILD.id, 555, "d1"))
    assert ok, msg
    return app.own_drop_running(GUILD.id)


def _total():
    """All money there is: every player plus what the running drops hold."""
    return sum(d["money"] for d in app.data.values()) + sum(
        g["prize"]["amount"] * (g["winners_n"] - len(g["winners"])) for g in app._giveaways.values() if g["status"] == "active")


def _restart():
    """Players and drops as the database has them, then what the bot does on start."""
    app._giveaways.clear()
    _reload(*list(app.data))
    app._giveaways.update({k: v for k, v in run(backend.giveaways_load()).items() if v.get("own_money")})
    return run(app.own_drops_recover())


def test_only_people_who_manage_the_server_see_and_start_a_drop():
    _host()
    _draft(1000, 5)
    with _Drops() as d:
        assert f"owner:drop:{A}" not in _click(A, f"owner:info:{A}", guild=GUILD)
        assert f"owner:drop:{A}" in _click(A, f"owner:info:{A}", guild=GUILD, manager=True)
        assert "Only people who can manage" in _click(A, f"owner:dropgo:d1:{A}", guild=GUILD) and not d.cards
        t = _click(A, f"owner:dropgo:d1:{A}", guild=GUILD, manager=True)
        assert "Your drop is live" in t and f"owner:dropstop:" in t and len(d.cards) == 1
    assert app._cid_opens_modal(["owner", "drop", A], [])


def test_start_pressed_twice_pays_once_and_one_drop_per_server():
    _host()
    _draft(2_000, 5)
    with _Drops() as d:
        async def twice():
            return await asyncio.gather(*(app.own_drop_start(A, GUILD.id, 555, "d1") for _ in range(4)))
        assert sorted(ok for ok, _m in run(twice())) == [False, False, False, True]
        assert app.data[A]["money"] == 90_000 and len(d.cards) == 1
        _draft(1_000, 5)
        ok, msg = run(app.own_drop_start(A, GUILD.id, 555, "d1"))
        assert not ok and "already running" in msg and app.data[A]["money"] == 90_000


def test_many_presses_at_once_pay_each_hunter_once_and_no_money_appears():
    _host()
    people = [str(8800 + i) for i in range(12)]
    for u in people:
        _user(u, money=0)
    with _Drops() as d:
        before = _total()
        g = _start(2_000, 5)
        assert _total() == before

        async def storm():
            return await asyncio.gather(*(app.gw_grab(g["id"], u) for u in people for _ in range(3)), app.gw_grab(g["id"], A))
        won = [r for r in run(storm()) if r[0]]
        assert len(won) == 5 and sorted(app.data[u]["money"] for u in people) == [0] * 7 + [2_000] * 5
        assert g["status"] == "ended" and _total() == before and app.data[A]["money"] == 90_000
        assert run(app.own_drop_close(g["id"])) is False and _restart() == 0 and _total() == before
        assert "<@" in d.cards[-1] and "gw:grab" not in d.cards[-1]


def test_restart_time_up_and_stop_give_the_rest_back_once():
    _user(B, money=0)
    _user(C, money=0)
    for how in ("restart", "time", "stop", "cancel"):
        _host()
        app.data[B].update(money=0, gift_recv_day={})
        with _Drops() as d:
            g = _start(2_000, 5)
            assert run(app.gw_grab(g["id"], B))[0]
            assert app.data[A]["money"] == 90_000 and app.data[A]["money_gift_day"]["sent"] == 10_000
            if how == "restart":
                assert _restart() == 1 and _restart() == 0
            elif how == "time":
                g["ends_ts"] = time.time() - 1
                assert "over" in run(app.gw_grab(g["id"], C))[1]
                run(app.giveaway_task.coro())
                run(app.giveaway_task.coro())
            elif how == "stop":
                t = _click(A, f"owner:dropstop:{g['id']}:{A}", guild=GUILD, manager=True)
                assert "went back" in t
                _click(A, f"owner:dropstop:{g['id']}:{A}", guild=GUILD, manager=True)
            else:
                run(app.gw_cancel(g["id"]))
                run(app.gw_finish(g["id"]))
            assert app.data[A]["money"] == 98_000 and app.data[B]["money"] == 2_000 and app.data[C]["money"] == 0, how
            assert app.data[A]["money_gift_day"]["sent"] == 2_000 and len(app.data[A]["inbox"]) == 1, how
            assert "went back to" in d.cards[-1]


def test_a_failed_save_moves_no_money_at_all():
    _host()
    _user(B, money=0)
    real = backend._flush_atomic

    async def broken(*a, **k):
        raise backend.SaveFailed("disk full")
    with _Drops() as d:
        _draft(2_000, 5)
        backend._flush_atomic = broken
        try:
            run(app.own_drop_start(A, GUILD.id, 555, "d1"))
            raise AssertionError("must not start")
        except backend.SaveFailed:
            pass
        finally:
            backend._flush_atomic = real
        assert app.data[A]["money"] == 100_000 and not app._giveaways and not d.cards
        g = _start(2_000, 5)
        backend._flush_atomic = broken
        try:
            for step in (app.gw_grab(g["id"], B), app.own_drop_close(g["id"])):
                try:
                    run(step)
                    raise AssertionError("must fail")
                except backend.SaveFailed:
                    pass
        finally:
            backend._flush_atomic = real
        assert app.data[B]["money"] == 0 and app.data[A]["money"] == 90_000 and not g["winners"] and g["status"] == "active"
        assert run(app.gw_grab(g["id"], B))[0] and run(app.own_drop_close(g["id"])) and app.data[A]["money"] == 98_000


def test_no_channel_rights_means_money_back_and_limits_hold():
    _host()
    with _Drops(post=False):
        _draft(2_000, 5)
        ok, msg = run(app.own_drop_start(A, GUILD.id, 555, "d1"))
        assert not ok and "money back" in msg and app.data[A]["money"] == 100_000 and not app.own_drop_running(GUILD.id)
    with _Drops():
        block = lambda s, n: app.own_drop_block(A, GUILD.id, s, n)
        assert "too little" in block(50, 20) and "too little" in block(400, 2) and "2 to 20" in block(1000, 1) and "2 to 20" in block(1000, 21)
        assert "don't have that much" in block(90_000, 2) and block(1000, 5) == ""
        app.data[A]["money"] = 10 ** 12
        assert "per day" in block(10 ** 9, 20)                       # the /gift limit of the day
        app.data[A]["level"] = 3
        assert "level 10" in block(1000, 5)
        _host()
        _user(B, money=0, level=1)
        g = _start(2_000, 5)
        app.data[B]["gift_recv_day"] = {"tag": app.today_utc(), "money": app._gift_money_cap(B) - 100, "gems": 0}
        assert "as you can" in run(app.gw_grab(g["id"], B))[1] and app.data[B]["money"] == 0


# ── C8: friendly duels from level 1 ───────────────────────────
def test_friendly_duel_from_level_1_but_stakes_from_level_5():
    _user(A, level=1, money=50_000)
    _user(B, level=30, money=50_000)
    assert app._fd_check_challenge(A, B, 0) == "" and app._fd_check_challenge(B, A, 0) == ""
    assert "level 5" in app._fd_check_challenge(A, B, 1000) and "level 5" in app._fd_check_challenge(B, A, 1000)
    hub = _blob(app.build_fight_hub(A))
    assert f"fight:hub:pick:{A}" in hub and "Until level 5 your duels are practice" in hub
    for a, b in ((A, B), (B, A)):
        t = _blob(app.build_fight_stake(a, b))
        assert f"fight:go:{b}:0:{a}" in t and "fight:custom" not in t and t.count("fight:go") == 1 and "◈" not in t
    app.data[A]["level"] = 5
    assert "fight:custom" in _blob(app.build_fight_stake(A, B)) and app._fd_check_challenge(A, B, 1000) == ""


# ── C9: a message to send to a friend ─────────────────────────
def test_invite_and_refer_have_a_message_to_copy_with_the_code():
    _user(A)
    t = _blob(run(app._refer_panel(A)))
    code = run(app._referral_get_code(A))
    assert "sometimes bigfoot fights back" in t and code and f"type /refer {code} and we both get a reward when you reach level {gd.REFERRAL_QUALIFY_LEVEL}" in t
    assert "/refer" not in app.friend_message("") and "integration_type=1" in app.friend_message("")


# ── C10: Show Off for firsts ──────────────────────────────────
def _animal(rarity):
    return next(a for a, v in gd.ANIMAL_DATA.items() if v.get("rarity") == rarity)


def _catch(uid, animal):
    first = app.note_first(uid, animal)
    app.record_catch(uid, animal, "Bare Hands", 10)
    return first


def test_first_rare_and_epic_are_seen_once_and_not_for_players_who_had_one():
    _user(A)
    assert [_catch(A, _animal(r)) for r in ("common", "rare", "rare", "epic", "epic")] == ["", "rare", "", "epic", ""]
    d = _user(B)
    d["record"] = {_animal("rare"): {"count": 3, "total_earned": 9, "best": 3, "tools": {}}}      # had one before this existed
    assert _catch(B, _animal("rare")) == "" and _catch(B, _animal("epic")) == "epic"
    d["record"] = {}                                                 # a new run doesn't make it a first again
    assert _catch(B, _animal("epic")) == ""


def test_a_first_is_posted_only_by_the_button_once_and_one_a_day():
    d = _user(A)
    row = app.first_share_row(A, "rare", _animal("rare"))
    again = app.first_share_row(A, "rare", _animal("rare"))          # a second button for the same first
    region = app.first_share_row(A, region="village")
    ids = [r["components"][0]["custom_id"] for r in (row, again, region)]
    t = _click(A, ids[0])
    assert "First Rare animal" in t and d["firsts"]["posted"] == ["rare"]
    assert "Already shared" in _click(A, ids[0]) and "already showed" in _click(A, ids[1]) and "limited to 1 a day" in _click(A, ids[2])
    assert app.first_share_row(A, "rare", _animal("rare")) is None and app.first_share_row(A, "epic", _animal("epic")) is None
    d["stats"]["share_log"] = [[time.time() - 90000, "first"]]       # the next day
    assert "Region finished" in _click(A, ids[2]) and d["firsts"]["posted"] == ["rare", "region:village"]
    assert app.first_share_row(A, "", "") is None


def test_the_hunt_card_offers_show_off_for_a_first():
    d = _user(A)
    a = _animal("epic")
    c = {"animal": a, "sell_value": 1, "xp_earned": 1, "is_rare": False, "first_of": "epic"}
    res = {"ok": True, "catches": [c], "tool": d["tool"], "biome": "village", "biome_name": "Village", "xp": 0, "xp_needed": 10, "level": 1}
    comps = app.build_hunt_components(A, res)
    assert "share:post" in _blob(comps) and _count(comps) <= 40
    c["first_of"] = ""
    assert "share:post" not in _blob(app.build_hunt_components(A, res))


# ── C12: back to an unfinished trip; one Claim all ────────────
async def _no_image(_uid):
    return None


def test_back_to_a_trip_after_half_an_hour_asks_go_on_or_new_trip():
    real, app.explore_image = app.explore_image, _no_image
    try:
        _trip_back()
    finally:
        app.explore_image = real


def _trip_back():
    d = _user(A, level=10)
    d["explore_mode"] = True
    st = app._ex_state(A)
    st.update(steps=9, seen=time.time() - 600)
    app._ex_reopen(A)
    assert "goon" not in _blob(app.build_explore_components(A, image=False))           # ten minutes: just the map
    st["seen"] = time.time() - 1900
    app._ex_reopen(A)
    t = _blob(app.build_explore_components(A, image=False))
    assert "Go on" in t and "New trip" in t and "explore:fire" not in t and "warning" not in t.lower() and "sure" not in t.lower()
    seed = st["seed"]
    _click(A, f"explore:goon:{A}")
    assert d["explore"]["seed"] == seed and not d["explore"].get("back") and time.time() - d["explore"]["seen"] < 5
    assert "explore:fire" in _blob(app.build_explore_components(A, image=False))
    st = d["explore"]
    st["seen"] = time.time() - 1900
    app._ex_reopen(A)
    _click(A, f"explore:new:{A}")                                    # one press, no second question
    assert d["explore"]["seed"] != seed and not d["explore"].get("back") and d["explore"]["steps"] == 0


def test_one_claim_all_for_quests_and_season():
    real, app.season_phase = app.season_phase, lambda *a: "live"      # whatever the date is
    try:
        _claim_both()
    finally:
        app.season_phase = real


def _claim_both():
    d = _user(A)
    app.quest_rolls_if_needed(A)
    q = d["quests"][0]
    q.update(completed=True, claimed=False, progress=q.get("target", 1))
    app.season_state(A)["xp"] = 10 ** 5
    assert app.season_ready(A)
    t = _blob(app.menu_todo(A))
    assert f"menu:claimall:{A}" in t and "season:claim" not in t and "quests:claimall" not in t
    assert f"menu:claimall:{A}" in _blob(app.build_menu_topic_components(A, "goals"))
    got = _click(A, f"menu:claimall:{A}")
    assert "claimed" in got and app.quests_ready(A) == 0 and app.season_ready(A) == 0
    before = (d["money"], d.get("gems", 0), json.dumps(d.get("crates", {})))
    assert "claimed already" in _click(A, f"menu:claimall:{A}") and before == (d["money"], d.get("gems", 0), json.dumps(d.get("crates", {})))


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
