"""
The One That Got Away: a Mythical that beat a player stays loose in that server, hurt, and whoever beats it gives the
first player their things back. Most of this file is about what must NOT happen: a creature paid twice, money returned
twice, two people in one fight, a beginner handed the bounty of the last region.

Runs without pytest:  python tests/test_got_away.py
"""
import asyncio
import json
import os
import random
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
app.DRAGON_EGG_MYTH_CHANCE = 0     # these tests count the messages in the inbox
import backend                     # noqa: E402

run = tr.run
JAY, MIKA, DUY = "9101", "9102", "9103"
HERE = 777


class _Play(tg._Clicks):
    """The bot is a member of servers 777 and 778. Clicks go through the real dispatcher."""

    def __enter__(self):
        super().__enter__()
        self.saved_guild = app.bot.get_guild
        app.bot.get_guild = lambda gid: types.SimpleNamespace(id=gid) if gid in (777, 778) else None
        run(tr._ensure_db())
        run(self._wipe())
        return self

    async def _wipe(self):
        await backend._pool.execute("DELETE FROM loose_creatures")
        await backend._pool.commit()

    def __exit__(self, *a):
        app.bot.get_guild = self.saved_guild
        super().__exit__(*a)

    def interaction(self, uid, cid, guild=HERE, private=False):
        it = tr.FakeInteraction(uid, cid)
        it.message = types.SimpleNamespace(id=55, flags=types.SimpleNamespace(ephemeral=private))
        it.guild_id, it.channel_id = guild, 42
        it.app_permissions = tr.discord.Permissions(view_channel=True, send_messages=True)
        return it

    def click(self, uid, cid, **k):
        self.out.clear()
        run(app._dispatch_component(self.interaction(uid, cid, **k)))
        return list(self.out)

    def together(self, *clicks):
        self.out.clear()

        async def go():
            await asyncio.gather(*(app._dispatch_component(self.interaction(u, c)) for u, c in clicks))
        run(go())
        return list(self.out)


def _player(uid, name, **over):
    d = tr._mk_user(uid, **{"level": 300, "money": 1_000_000, "gems": 0, "tool": "Musket",
                            "owned_tools": ["Bare Hands", "Musket"], **over})
    d["username"] = name
    d["stats"].update(myths_killed=3, lifetime_hunts=500)
    d["health"].update(hp=100, last_regen_ts=2 * 10 ** 10, rookie_revive_used=True)
    return d


def _fresh():
    tr._reset()
    app._loose.clear()
    app._ga_done.clear()
    app._active_sighting = None
    return _player(JAY, "jay"), _player(MIKA, "mika"), _player(DUY, "duy")


def _meet(uid, creature="Bigfoot", biome="village", left=100):
    """The player is in a normal fight with a creature they found themselves."""
    mx = app._myth_monster_hp(biome)
    app.data[uid]["_boss"] = {"creature": creature, "biome": biome, "eid": f"own{random.getrandbits(40):x}", "ts": time.time(),
                              "mhp": mx * left // 100, "mhp_max": mx, "turn": 1, "tell": {"m": "quick"}, "log": []}


def _press(c, uid, action, **k):
    b = app.data[uid]["_boss"]
    return c.click(uid, f"hunt:fight:{action}:{app._fight_ref(b)}:{uid}", **k)


def _lose(c, uid, **k):
    """One round that knocks the player out."""
    app.data[uid]["health"]["hp"] = 1
    app.data[uid]["_boss"].update(tell={"m": "heavy"})
    real, random.randint = random.randint, lambda a, b: 100 if (a, b) == (1, 100) else a       # the player misses
    try:
        out = _press(c, uid, "attack", **k)
    finally:
        random.randint = real
    assert app.data[uid]["_boss"] is None
    app.data[uid]["health"].update(hp=100, ko_until=0)
    return out


def _win(c, uid, **k):
    app.data[uid]["_boss"].update(mhp=1, tell={"m": "open"})
    out = _press(c, uid, "attack", **k)
    assert app.data[uid]["_boss"] is None
    return out


def _go(c, uid, cr=None, **k):
    return c.click(uid, f"loose:go:{(cr or _only())['id']}:{uid}", **k)


def _only():
    assert len(app._loose) == 1, app._loose
    return next(iter(app._loose.values()))


def _rows():
    async def q():
        async with backend._pool.execute("SELECT creature_id, data FROM loose_creatures") as cur:
            return {r[0]: json.loads(r[1]) for r in await cur.fetchall()}
    return run(q())


def _forget_waits(*uids):
    for u in uids:
        app.data[u].pop("_ga_wait", None)
        app.data[u]["health"].update(hp=100, ko_until=0)


# ── the story ─────────────────────────────────────────────────
def test_the_whole_story_jay_loses_mika_brings_everything_back():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY, left=60)
        out = _lose(c, JAY)
        cr, lost = _only(), 1_000_000 - jay["money"]
        assert lost == int(app.MYTHIC_CREATURES["Bigfoot"]["value"] * app.MYTH_DEATH_LOSS_VALUE) and cr["money"] == lost
        assert "still loose in this server" in out[0][1] and "80% HP" in out[0][1] and f"◈ {lost:,}" in out[0][1]
        assert _rows() == {cr["id"]: cr}                                    # saved together with the defeat
        out = _go(c, MIKA)
        assert out[0][0] == "edit" and "jay" in out[0][1] and "Walk away" in out[0][1]
        b = mika["_boss"]
        assert b["mhp"] == b["mhp_max"] * 80 // 100 and b["biome"] == "village"
        before = mika["money"]
        out = _win(c, MIKA)
        lo, hi = app.myth_repeat_bounty_range("Bigfoot")
        assert lo <= mika["money"] - before <= hi and 3 <= mika["gems"] <= 10     # a normal kill, no more
        assert "You finished what jay started" in out[0][1] and "jay gets it all back" in out[0][1]
        assert jay["money"] == 1_000_000 and jay["gems"] == 0                     # exactly what it cost
        assert jay["boots"] == {"n": 1, "last": ["Bigfoot", MIKA]}
        assert [n["t"] for n in jay["inbox"]] == [f"🥾 **mika** beat the **Bigfoot** that ate your boot. You get your boot back and your **◈ {lost:,}**."]
        assert not app._loose and not _rows()
        assert mika["myth_record"]["Bigfoot"]["kills"] == 1


def test_the_first_player_can_get_the_boot_back_alone_but_their_own_hits_have_healed():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY, left=40)
        _lose(c, JAY)
        out = _go(c, JAY)
        assert "knows your smell" in out[0][1] and not jay["_boss"]               # not at once
        _forget_waits(JAY)
        _go(c, JAY)
        assert jay["_boss"]["mhp"] == jay["_boss"]["mhp_max"]
        jay["_boss"]["mhp"] -= 60
        _lose(c, JAY)
        assert jay["money"] == 1_000_000 - _only()["money"]                       # the second defeat was free
        _go(c, MIKA)
        assert mika["_boss"]["mhp"] < mika["_boss"]["mhp_max"]                    # for a friend the hits count
        mika["_boss"]["mhp"] = mika["_boss"]["mhp_max"] // 2
        out = _lose(c, MIKA)
        assert "It ate your 🎩 hat too" in out[0][1] and "You lost no money" in out[0][1] and mika["money"] == 1_000_000
        _forget_waits(JAY)
        assert "mika's 🎩 hat" in _go(c, JAY)[0][1]
        assert jay["_boss"]["mhp"] < jay["_boss"]["mhp_max"]
        paid = jay["money"]
        out = _win(c, JAY)
        assert "You got your boot back" in out[0][1] and not jay.get("inbox")
        lo, hi = app.myth_repeat_bounty_range("Bigfoot")
        assert lo <= jay["money"] - paid - 675 <= hi


def _button(text, label):
    return next((b["custom_id"] for b in _walk(json.loads(text)) if b.get("label") == label), None)


def test_ask_for_help_tell_everyone_and_thanks():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY, left=60)
        ask = _button(_lose(c, JAY)[0][1], "Ask for help")
        out = c.click(JAY, ask)
        assert out[0][0] == "public" and "My boot is in there" in out[0][1] and "80% HP" in out[0][1] and "<@" not in out[0][1]
        go = _button(out[0][1], "Go after it")
        assert "Already shared" in c.click(JAY, ask)[0][1]
        out = c.click(MIKA, go)                                                   # a new message of their own
        assert out[0][0] == "public" and mika["_boss"]["loose"] == _only()["id"]
        out = _win(c, MIKA)
        out = c.click(MIKA, _button(out[0][1], "Tell everyone"))
        assert "that had jay's boot" in out[0][1]
        assert "Too late" in c.click(DUY, go)[0][1]                               # the old post says who was faster
        # jay reads it at the next press, and one press says thanks
        it = c.interaction(JAY, "x")
        it.response.done = True
        c.out.clear()
        run(app.maybe_notify_inbox(it, JAY))
        assert c.out[0][0] == "private" and "You get your boot back" in c.out[0][1]
        thanks = _button(c.out[0][1], "Say thanks")
        c.click(JAY, thanks)
        assert [n["t"] for n in mika["inbox"]] == ["**jay** says thanks for the boot!"]
        assert "already said thanks" in c.click(JAY, thanks)[0][1] and len(mika["inbox"]) == 1
        c.click(DUY, f"loose:thanks:{MIKA}:{JAY}")                                # not theirs to press
        assert len(mika["inbox"]) == 1
        assert "**Boots that came back: 1**" in json.dumps(app.build_trophy_cabinet_components(JAY), ensure_ascii=False)
        # the post is limited, and a post for one that is gone is refused
        jay["stats"]["share_log"] = []
        _meet(JAY)
        ask = _button(_lose(c, JAY)[0][1], "Ask for help")
        app._loose.clear()
        assert "It is gone" in c.click(JAY, ask)[0][1]
        jay["stats"]["share_log"] = [[time.time() - 5000, "help"], [time.time() - 3000, "help"]]
        _meet(JAY)
        assert _button(_lose(c, JAY)[0][1], "Ask for help") is None


# ── abuse ─────────────────────────────────────────────────────
def test_two_accounts_passing_it_back_and_forth_gain_nothing():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY, left=100)
        _lose(c, JAY)
        start = jay["money"] + mika["money"]
        for _ in range(6):
            for u in (MIKA, JAY):
                _forget_waits(u)
                _go(c, u)
                app.data[u]["_boss"]["mhp"] = 2                                   # hit it as hard as they can
                _lose(c, u)
        cr = _only()
        assert jay["money"] + mika["money"] == start and not jay["gems"] and not mika["gems"]
        assert app.ga_hp_pct(cr) == app.GA_MIN_HP_PCT and app.ga_hp_pct(cr, JAY) > 50        # never below the floor
        assert len(cr["ate"]) == 2
        _forget_waits(MIKA)
        _go(c, MIKA)
        _win(c, MIKA)
        lo, hi = app.myth_repeat_bounty_range("Bigfoot")
        assert start + 675 + lo <= jay["money"] + mika["money"] <= start + 675 + hi           # one bounty, one refund
        assert not app._loose
        assert "Too late" in _go(c, JAY, cr)[0][1] and not jay["_boss"]


def test_running_away_on_purpose_costs_and_returns_nothing():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY)
        out = _press(c, JAY, "flee")
        cr = _only()
        assert cr["money"] == 0 and cr["ran"] and jay["money"] == 1_000_000 and "still loose" in out[0][1]
        assert "ran from it" in _go(c, MIKA)[0][1]
        hp = mika["health"]["hp"]
        real, random.randint = random.randint, lambda a, b: b                     # a normal flee would hurt now
        try:
            out = _press(c, MIKA, "flee")
        finally:
            random.randint = real
        assert mika["health"]["hp"] == hp and mika["money"] == 1_000_000 and "cost you nothing" in out[0][1]
        assert mika["stats"].get("myths_fled", 0) == 0 and app.ga_hp_pct(_only()) == 100
        wait = mika["_ga_wait"][cr["id"]] - time.time()
        assert 0 < wait <= app.GA_WAIT_WALKED_S                                   # looked and left: back soon
        _go(c, DUY)
        _win(c, DUY)
        assert jay["money"] == 1_000_000 and "made you run. You get your boot back." in jay["inbox"][0]["t"]


def test_two_people_starting_at_once_only_one_gets_it():
    jay, mika, duy = _fresh()
    with _Play() as c:
        _meet(JAY)
        _lose(c, JAY)
        cid = _only()["id"]
        out = c.together((MIKA, f"loose:go:{cid}:0"), (DUY, f"loose:go:{cid}:0"))
        assert bool(mika["_boss"]) != bool(duy["_boss"])
        assert sorted(k for k, _ in out) == ["private", "public"]                 # a new message for the winner of the race
        assert any("is fighting it right now" in t for _, t in out)
        who = MIKA if mika["_boss"] else DUY
        ref = f"hunt:fight:attack:{app._fight_ref(app.data[who]['_boss'])}:{who}"
        app.data[who]["_boss"].update(mhp=1, tell={"m": "open"})
        c.together((who, ref), (who, ref), (who, ref))                            # the last hit pressed three times
        lo, hi = app.myth_repeat_bounty_range("Bigfoot")
        assert lo <= app.data[who]["money"] - 1_000_000 <= hi and jay["money"] == 1_000_000 and len(jay["inbox"]) == 1


def test_a_restart_in_the_middle_changes_nothing():
    jay, mika, duy = _fresh()

    def restart():
        async def go():
            async with backend._pool.execute("SELECT user_id, data FROM users") as cur:
                rows = {r[0]: json.loads(r[1]) for r in await cur.fetchall()}
            for u in (JAY, MIKA, DUY):
                if u in rows:
                    app.data[u] = rows[u]
            app._loose.clear()
            app._loose.update(await backend.loose_load())
            await app.ga_prune()
        run(go())
    with _Play() as c:
        _meet(JAY)
        _lose(c, JAY)
        _go(c, MIKA)
        restart()
        cr = _only()
        assert cr["fighter"] == MIKA and app._ga_fighter(cr) == MIKA
        assert "is fighting it" in _go(c, DUY)[0][1]                              # still taken
        app.data[MIKA]["_boss"]["ts"] -= app.COMBAT_IDLE_TIMEOUT_SEC + 5          # the bot was away longer than a fight waits
        assert "still loose here" in _press(c, MIKA, "attack")[0][1] and app.data[MIKA]["_boss"] is None
        _go(c, MIKA)
        app.data[MIKA]["_boss"]["ts"] -= app.COMBAT_IDLE_TIMEOUT_SEC + 5
        _go(c, DUY)
        assert app.data[DUY]["_boss"]["loose"] == cr["id"]
        out = _press(c, MIKA, "attack")                                           # the old button of the first fighter
        assert "waited too long" in out[0][1] and app.data[MIKA]["_boss"] is None and app.data[MIKA]["money"] == 1_000_000
        _win(c, DUY)
        restart()
        assert not app._loose and app.data[JAY]["money"] == 1_000_000 and app.data[DUY]["money"] > 1_000_000
        assert len(app.data[JAY]["inbox"]) == 1


def test_if_the_save_fails_nobody_is_paid_and_it_is_still_loose():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY)
        _lose(c, JAY)
        _go(c, MIKA)
        b, state = mika["_boss"], (jay["money"], mika["money"], mika["gems"])
        b.update(mhp=1, tell={"m": "open"})
        real = backend._flush_atomic

        async def broken(*a, **k):
            raise backend.SaveFailed("disk full")
        backend._flush_atomic = broken
        try:
            _press(c, MIKA, "attack")
        except backend.SaveFailed:
            pass
        finally:
            backend._flush_atomic = real
        assert (jay["money"], mika["money"], mika["gems"]) == state and not jay.get("inbox")
        assert _only()["fighter"] == MIKA and mika["_boss"]["mhp"] == 1
        _win(c, MIKA)
        assert jay["money"] == 1_000_000 and not app._loose


def test_money_from_before_a_prestige_does_not_come_back():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY)
        _lose(c, JAY)
        app.apply_account_reset(JAY, prestige=True)
        _go(c, MIKA)
        _win(c, MIKA)
        assert jay["money"] == 0 and jay["inbox"][0]["t"].endswith("You get your boot back.")
        _meet(JAY)                                                                # after it everything works as before
        jay["money"] = 10_000
        _lose(c, JAY)
        assert _only()["money"] == 200
        _go(c, MIKA)
        _win(c, MIKA)
        assert jay["money"] == 10_000
        # the fighter prestiges in the middle: the creature is free again
        _meet(JAY)
        _lose(c, JAY)
        _go(c, MIKA)
        app.apply_account_reset(MIKA, prestige=True)
        assert app._ga_fighter(_only()) == "" and _go(c, DUY)[0][0] == "edit" and app.data[DUY]["_boss"]


def test_a_banned_or_deleted_first_player():
    jay, mika, duy = _fresh()
    ban = {"active": True, "reason": "", "expires_ts": 0, "issued_ts": 0, "appeals_used": 0, "appeals_max": 2}
    with _Play() as c:
        _meet(JAY)
        _lose(c, JAY)
        _go(c, MIKA)
        jay["ban"] = ban                                                          # banned while Mika fights
        assert _go(c, DUY)[0][0] == "private"
        _win(c, MIKA)                                                             # Mika's win still counts ...
        assert mika["money"] > 1_000_000 and jay["money"] == 1_000_000 - 675 and not jay.get("inbox")      # ... nothing goes to them
        jay["ban"] = {**ban, "active": False}
        _meet(JAY)
        _lose(c, JAY)
        cr = _only()
        jay["ban"] = ban
        assert not app.ga_list("777") and "It is gone" in _go(c, DUY, cr)[0][1]
        jay["ban"] = {**ban, "active": False}
        del app.data[JAY]
        assert not app.ga_list("777") and "It is gone" in _go(c, DUY, cr)[0][1]
        run(app.ga_prune())
        assert not app._loose and not _rows()


def test_the_bot_leaves_the_server():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY)
        _lose(c, JAY)
        _meet(DUY)
        _lose(c, DUY, guild=778)
        there = next(x for x in app._loose.values() if x["g"] == "778")
        _go(c, MIKA, next(x for x in app._loose.values() if x["g"] == "777"))
        money = mika["money"]
        ready, app._data_loaded_ok = app._data_loaded_ok, True
        run(app.on_guild_remove(types.SimpleNamespace(id=777, member_count=2)))
        app._data_loaded_ok = ready
        assert list(_rows()) == [there["id"]] == list(app._loose)
        out = _press(c, MIKA, "attack", guild=None)
        assert "It is gone" in out[0][1] and "You lost nothing" in out[0][1]
        assert mika["_boss"] is None and mika["money"] == money
        # and a creature never leaves its own server
        assert "It is gone" in _go(c, MIKA, there)[0][1] and not mika["_boss"]


def test_a_region_the_finder_has_not_opened():
    jay, mika, _ = _fresh()
    dragon = app.MYTHIC_CREATURES["Dragon"]["value"]
    with _Play() as c:
        cases = [(dict(level=12, tool="Shortbow", owned_tools=["Bare Hands", "Shortbow"]), "forest"),
                 (dict(level=1, tool="Bare Hands", owned_tools=["Bare Hands"]), "village"),
                 (dict(level=1050, tool="Bare Hands", owned_tools=["Bare Hands", "Dragon Cannon"]), "celestial_peaks"),
                 (dict(level=5, tool="Dragon Cannon", owned_tools=["Dragon Cannon"], prestige=2), "village")]
        for over, region in cases:
            _meet(JAY, "Dragon", "celestial_peaks")
            _lose(c, JAY)
            mika = _player(MIKA, "mika", **{"money": 0, **over})
            out = _go(c, MIKA)
            b = mika["_boss"]
            assert b["biome"] == region and b["mhp_max"] == app._myth_monster_hp(region)
            assert ("not opened its region" in out[0][1]) == (region != "celestial_peaks")
            xp = mika["stats"].get("total_xp_earned", 0)
            _win(c, MIKA)
            like = app.MYTHIC_CREATURES[app.BIOME_MYTHS[region][0]]
            lo, hi = app.myth_repeat_bounty_range(app.BIOME_MYTHS[region][0])
            got = mika["stats"]["money_earned"]
            assert lo <= got and (got <= hi or region != "celestial_peaks"), (region, got)
            assert mika["stats"]["total_xp_earned"] - xp == int(like["xp"] * app.MYTH_XP_MULT)
            if region != "celestial_peaks":
                assert got < dragon / 10
            assert mika["gems"] <= 10 or mika["level"] > over["level"]


def test_no_second_source_of_gems():
    """The big first-kill prize and a sighting bounty belong to creatures you found yourself."""
    jay, mika, _ = _fresh()
    mika["stats"]["myths_killed"] = 0
    with _Play() as c:
        app._active_sighting = {"id": "s", "creature": "Bigfoot", "biome": "village", "revealed": True, "ends_ts": time.time() + 999}
        try:
            _meet(JAY)
            _lose(c, JAY)
            _go(c, MIKA)
            _win(c, MIKA)
            assert mika["gems"] <= 10 and not app._active_sighting.get("bounty_claimed")
            assert mika["money"] - 1_000_000 <= app.myth_repeat_bounty_range("Bigfoot")[1]
        finally:
            app._active_sighting = None
        gems = mika["gems"]
        _meet(MIKA)
        _win(c, MIKA)
        assert mika["gems"] == gems + app.MYTH_FIRST_KILL_GEMS                    # helping did not use it up


def test_five_a_day():
    jay, mika, duy = _fresh()
    with _Play() as c:
        for _ in range(app.GA_WINS_PER_DAY):
            _meet(JAY)
            _lose(c, JAY)
            _go(c, MIKA)
            _win(c, MIKA)
        _meet(JAY)
        _lose(c, JAY)
        assert "Leave some for your friends" in _go(c, MIKA)[0][1] and not mika["_boss"]
        assert app.ga_line(MIKA, [{"components": []}]) == [{"components": []}]
        mika["_ga_wins"][0] = "2020-01-01"
        _go(c, MIKA)
        assert mika["_boss"]


def test_three_per_server_and_three_days():
    jay, mika, duy = _fresh()
    with _Play() as c:
        for _ in range(3):
            _meet(JAY)
            _press(c, JAY, "flee")
        first = app.ga_list("777")[0]
        _meet(DUY)
        out = _press(c, DUY, "flee")
        assert len(app._loose) == 3 and "still loose" not in out[0][1] and "no money and no trophy" in out[0][1]
        _meet(DUY)                                                                # one that ate money may take the place of an old one
        _lose(c, DUY)
        assert len(app._loose) == 3 and first["id"] not in app._loose and set(_rows()) == set(app._loose)
        for x in app._loose.values():
            x["money"] = 5
        _meet(DUY)
        out = _lose(c, DUY)
        assert len(app._loose) == 3 and "still loose" not in out[0][1]            # everybody keeps their claim: this one just leaves
        _meet(DUY)
        _lose(c, DUY, guild=778)
        assert len(app.ga_list("778")) == 1                                       # another server has its own three
        here = app.ga_list("777")
        _go(c, MIKA, here[0])
        for x in here:
            x["ts"] -= app.GA_STAYS_S + 1
        assert app.ga_list("777") == [here[0]]                                    # never in the middle of a fight
        run(app.ga_prune())
        assert set(_rows()) == {here[0]["id"], app.ga_list("778")[0]["id"]}
        assert not any("inbox" in app.data[u] and app.data[u]["inbox"] for u in (JAY, DUY))       # it leaves quietly


# ── where nothing changes ─────────────────────────────────────
def test_dms_and_servers_without_the_bot_stay_as_they_were():
    for guild in (None, 555):                                                     # 555: only the player has the bot there
        jay, mika, _ = _fresh()
        with _Play() as c:
            _meet(JAY)
            out = _lose(c, JAY, guild=guild)
            assert jay["money"] == 1_000_000 - 675 and not app._loose and "loose" not in out[0][1]
            _meet(JAY)
            assert "no money and no trophy" in _press(c, JAY, "flee", guild=guild)[0][1] and not app._loose
            _meet(JAY)
            _lose(c, JAY)
            cr = _only()
            assert "It is gone" in _go(c, MIKA, cr, guild=guild)[0][1]
            app._ix_guild.set(str(guild) if guild else None)
            panel = [{"components": [{"type": 1, "components": []}]}]
            assert app.ga_line(MIKA, panel) is panel


def test_the_switch_turns_it_off():
    jay, mika, _ = _fresh()
    app.FEATURE_GOT_AWAY = False
    try:
        with _Play() as c:
            _meet(JAY)
            out = _lose(c, JAY)
            assert not app._loose and "loose" not in out[0][1] and jay["money"] == 1_000_000 - 675
    finally:
        app.FEATURE_GOT_AWAY = True


# ── the line on the hunt card ─────────────────────────────────
def test_the_line_comes_once_then_every_tenth_hunt():
    jay, mika, duy = _fresh()
    with _Play() as c, tg._InServer():
        app.bot.get_guild = lambda gid: object() if gid in (777, 778) else None
        _meet(JAY)
        _lose(c, JAY)
        cid = _only()["id"]
        for u in (JAY, MIKA, DUY):
            app.data[u]["tool"] = "Bare Hands"
        shown = lambda uid, **k: f"loose:go:{cid}:{uid}" in json.dumps(c.press(uid, f"hunt:again:{uid}", **{"guild": HERE, **k}))
        assert [shown(MIKA) for _ in range(12)] == [True] + [False] * 9 + [True, False]
        assert not shown(DUY, guild=778) and not shown(DUY, guild=None) and shown(DUY)
        assert not shown(JAY)                                                     # still waiting
        jay["_ga_wait"] = {}
        out = c.press(JAY, f"hunt:again:{JAY}", guild=HERE)
        assert "still has your boot" in out[0][1]
        new = _player("9104", "newbie", level=1)
        new["tool"], new["stats"]["lifetime_hunts"] = "Bare Hands", 3                                        # the very first hunts are left alone
        assert not shown("9104")
        # somebody is fighting it: no button to start, a link to watch once their message is known
        _go(c, DUY)
        jay["_ga_seen"] = {}
        assert "duy is fighting Bigfoot right now" in json.dumps(c.press(JAY, f"hunt:again:{JAY}", guild=HERE))
        c.click(DUY, f"hunt:fight:dodge:{app._fight_ref(duy['_boss'])}:{DUY}")
        jay["_ga_seen"] = {}
        assert "https://discord.com/channels/777/42/55" in json.dumps(c.press(JAY, f"hunt:again:{JAY}", guild=HERE))


def test_a_brand_new_player_gets_the_tutorial_and_a_busy_one_a_reason():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _meet(JAY)
        _lose(c, JAY)
        tg._new("9105")
        out = c.click("9105", f"loose:go:{_only()['id']}:0")
        assert out[0][0] == "private" and "onb:hunt:9105" in out[0][1] and not app.data["9105"].get("_boss")
        _meet(MIKA)
        assert "Finish that first" in _go(c, MIKA)[0][1] and not mika["_boss"].get("loose")
        mika["_boss"] = None
        mika["health"]["ko_until"] = time.time() + 100
        assert "knocked out" in _go(c, MIKA)[0][1]
        mika["health"]["ko_until"] = 0
        mika["travel"] = {"dest": "forest", "arrive_ts": time.time() + 500, "from": "village"}
        assert "trip" in _go(c, MIKA)[0][1] and not mika["_boss"]
        mika["travel"] = None
        mika["_boss"] = {"creature": "Bigfoot", "biome": "village", "eid": "x", "mhp": 5, "mhp_max": 5, "ts": 1}      # long over
        _go(c, MIKA)
        assert mika["_boss"]["loose"] == _only()["id"]
        ref = mika["_boss"]["eid"]
        _go(c, MIKA)                                                              # pressed again: the same fight
        assert mika["_boss"]["eid"] == ref


def _size(comps):
    n = len(list(_walk(comps)))
    return n, sum(len(x.get("content", "")) for x in _walk(comps))


def _walk(o):
    if isinstance(o, dict):
        if "type" in o:
            yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def test_screens_fit_and_speak_plainly():
    jay, mika, _ = _fresh()
    texts = []
    with _Play() as c:
        _meet(JAY, "Sea Serpent of Cape Ann", "sunken_coast", left=30)
        texts += [t for _, t in _lose(c, JAY)]
        cr = _only()
        cr["ate"] += [[str(9200 + i), "🎩", "hat"] for i in range(9)]
        for uid in (MIKA, DUY):
            texts += [t for _, t in _go(c, uid)]
            texts += [t for _, t in (_lose(c, uid) if uid == MIKA else _win(c, uid))]
            if app._loose:
                texts += [json.dumps(app.build_loose_help_components(cr["id"], u, "x" * 32), ensure_ascii=False) for u in (JAY, MIKA)]
        texts += [json.dumps(app.build_loose_gone_components(MIKA, cr["id"]), ensure_ascii=False)]
    for t in texts:
        low = t.lower()
        assert "nemesis" not in low and "vendetta" not in low and "<@" not in t and "(s)" not in t
        if t.startswith("["):
            n, chars = _size(json.loads(t))
            assert n <= 40 and chars < 4000, (n, chars)


# ── help a friend in a fight ──────────────────────────────────
def _card(uid, public=True, guild="777"):
    app._ix_public.set(public)
    app._ix_guild.set(guild)
    return json.dumps(app.build_myth_fight_components(uid), ensure_ascii=False)


def _hidden(uid, move="heavy", alt="quick"):
    app.data[uid]["_boss"]["tell"] = {"m": move, "alt": alt}


def test_a_friend_sees_the_move_points_and_is_remembered():
    jay, mika, duy = _fresh()
    edits, real = [], app.edit_v2
    with _Play() as c:
        async def edit(it, comps):
            edits.append((it, json.dumps(comps, ensure_ascii=False)))
        app.edit_v2 = edit
        try:
            _meet(MIKA)
            _hidden(MIKA)
            look = _button(_card(MIKA), "Help mika")
            assert look and "points at" not in _card(MIKA)
            assert "for your friends" in c.click(MIKA, look)[0][1]                # the fighter gets no peek
            out = c.click(DUY, look)
            assert out[0][0] == "private" and "Next: Very hard hit" in out[0][1] and "mika can't tell" in out[0][1]
            dodge = _button(out[0][1], "Dodge")
            out = c.click(DUY, dodge, private=True)
            assert out[0][0] == "edit" and "You pointed at Dodge" in out[0][1]
            assert len(edits) == 1 and edits[0][0].data["custom_id"] == look      # mika's own card, through the first press
            assert "**duy** points at **Dodge** (never helped before)" in edits[0][1] and "Help mika" in edits[0][1]
            attack = dodge.replace(":dodge:", ":attack:")
            c.together((DUY, attack), (DUY, dodge))                               # one point per person per round
            assert mika["_boss"]["spot"] == {DUY: ["dodge", 0, 0]} and duy["stats"]["points"] == [1, 1] and len(edits) == 1
            money = {u: (app.data[u]["money"], app.data[u]["gems"], app.data[u]["xp"]) for u in (MIKA, DUY)}
            _press(c, MIKA, "dodge")
            assert "**duy** was right!" in _card(MIKA) and "spot" not in mika["_boss"] and mika["health"]["hp"] == 100
            # now a lie: it shows, and it counts
            _hidden(MIKA, "heavy")
            look = _button(_card(MIKA), "Help mika")
            out = c.click(DUY, look)
            c.click(DUY, _button(out[0][1], "Power Attack"), private=True)
            assert "**duy** points at **Power Attack** (right 1 of 1 times before)" in _card(MIKA)      # no hint that it is one
            old = _button(_card(MIKA), "Help mika")
            _press(c, MIKA, "power")
            assert "pointed you the wrong way" in _card(MIKA) and duy["stats"]["points"] == [1, 2]
            assert money == {u: (app.data[u]["money"], app.data[u]["gems"], app.data[u]["xp"]) for u in (MIKA, DUY)}
            # too late: the round is over, so they just see the next one
            late = c.click(DUY, old.replace("hunt:help:", "hunt:point:dodge:"), private=True)
            assert "spot" not in mika["_boss"] and "Best answer" in late[0][1] and duy["stats"]["points"] == [1, 2]
            mika["_boss"].update(mhp=1, tell={"m": "open"})
            c.click(DUY, f"hunt:point:attack:{app._fight_ref(mika['_boss'])}:{MIKA}", private=True)
            out = _win(c, MIKA)
            assert "**duy** told you the right last move" in out[0][1]
            assert "fight is over" in c.click(DUY, look)[0][1]
        finally:
            app.edit_v2 = real


def test_where_there_is_no_help_button():
    jay, mika, duy = _fresh()
    with _Play() as c:
        _meet(MIKA)
        assert "hunt:help" in _card(MIKA)
        assert "hunt:help" not in _card(MIKA, public=False) and "hunt:help" not in _card(MIKA, guild=None)
        assert "hunt:help" not in _card(MIKA, guild="555")                        # only the player has the bot there
        look = _button(_card(MIKA), "Help mika")
        app.set_setting(MIKA, "no_helpers", True)
        assert "hunt:help" not in _card(MIKA) and "wants to fight alone" in c.click(DUY, look)[0][1]
        app.set_setting(MIKA, "no_helpers", False)
        app.FEATURE_HELP_FRIEND = False
        try:
            assert "hunt:help" not in _card(MIKA)
            c.click(DUY, f"hunt:point:dodge:{app._fight_ref(mika['_boss'])}:{MIKA}")
            assert "spot" not in mika["_boss"]
        finally:
            app.FEATURE_HELP_FRIEND = True
        tg._new("9106")
        assert "onb:hunt:9106" in c.click("9106", look)[0][1]
        # the biggest card there is: loose, five helpers, every tool, a full log
        mika.update(owned_tools=list(app.TOOLS), healing_inv={"Bandage": 1})
        _hidden(MIKA)
        mika["_boss"].update(log=["x" * 160] * 6, cornered=True, spot={str(9300 + i): ["dodge", 99, 999] for i in range(5)})
        n, chars = _size(json.loads(_card(MIKA)))
        assert n <= 40 and chars < 4000 and _card(MIKA).count("points at") == 3


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    names = sorted(n for n in globals() if n.startswith("test_"))
    failed = 0
    for name in names:
        try:
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    run(backend.close_databases())
    print(f"\n{failed} FAILED" if failed else f"\nall {len(names)} tests passed")
    sys.exit(1 if failed else 0)
