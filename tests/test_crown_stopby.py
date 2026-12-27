"""
The Crown (the rarest catch of the day holds its region in that server) and Stop by (put wood on a friend's camp fire).
Most of this file is about what must NOT happen: a crown for two people, a veteran with every region, a ring of accounts
that visits itself rich, a camp above its storage.

Runs without pytest:  python tests/test_crown_stopby.py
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

import test_got_away as ga         # noqa: E402
import app                         # noqa: E402
import backend                     # noqa: E402

CROWN = app.emoji("crown")

run, tr = ga.run, ga.tr
JAY, MIKA, DUY = ga.JAY, ga.MIKA, ga.DUY
COYOTE, RABBIT = "Western Coyote", "House Sparrow"      # the Village: Rare and Common


def _of(biome, rarity):
    return next(a for a in app.BIOME_ANIMALS[biome] if app.ANIMAL_DATA[a]["rarity"] == rarity)


class _Play(ga._Play):
    async def _wipe(self):
        await super()._wipe()
        await backend._pool.execute("DELETE FROM server_crowns")
        await backend._pool.commit()

    def hunt(self, uid, *animals, biome="village", fight=False, **k):
        """A real hunt through the real button; only the dice are fixed. Returns the text of the card."""
        d = app.data[uid]
        d.update(biome=biome, hunt_cd=0, _hunt_times=[], hunts_since_fight=99, _boss=None, fight=None, tracking=None)
        d["quests"], d["weekly_quests"] = [], []
        app.RateLimiter._hunt_cooldowns.pop(uid, None)
        todo = list(animals)
        saved = (app.pick_biome_animal, app.animal_encounter_chance, app.hunters_path_myths_allowed, app.animal_combat_stats,
                 app._capture_lure)
        app._capture_lure = lambda u, b, rolled: rolled
        app.pick_biome_animal = lambda b: todo.pop(0) if todo else RABBIT
        app.animal_encounter_chance = lambda a: 1.0 if fight and a == animals[0] else 0.0
        app.hunters_path_myths_allowed = lambda u: False
        app.animal_combat_stats = lambda *a: {**saved[3](*a), "flee_chance": 0}
        try:
            out = self.click(uid, f"hunt:again:{uid}", **k)
        finally:
            (app.pick_biome_animal, app.animal_encounter_chance, app.hunters_path_myths_allowed, app.animal_combat_stats,
             app._capture_lure) = saved
        return next(t for kind, t in out if kind != "private" or k.get("private"))


def _fresh(**over):
    out = ga._fresh()
    app._crowns.clear()
    for uid in (JAY, MIKA, DUY):
        app.data[uid].update({"tool": "Slingshot", "owned_tools": ["Bare Hands", "Slingshot"], "tips_enabled": False,
                              "equipped_ammo": None, **over})
        app.data[uid]["tool"] = over.get("tool", "Bare Hands")
    return out


class _NoAmmo:
    def __enter__(self):
        self.real, app.tool_needs_ammo = app.tool_needs_ammo, lambda t: False

    def __exit__(self, *a):
        app.tool_needs_ammo = self.real


def _crown_rows():
    async def q():
        async with backend._pool.execute("SELECT guild_id, data FROM server_crowns") as cur:
            return {r[0]: json.loads(r[1]) for r in await cur.fetchall()}
    return run(q())


def _holder(biome="village", gid="777"):
    h = app.crown_of(gid, biome)
    return h and h[0]


# ═══ THE CROWN ════════════════════════════════════════════════
def test_the_story_of_a_crown():
    jay, mika, _ = _fresh()
    with _Play() as c:
        assert CROWN not in c.hunt(JAY, RABBIT) and not app._crowns                # a Common animal wins nothing
        card = c.hunt(JAY, COYOTE)
        assert CROWN + " **You hold the Village** with" in card and "New crowns every day" in card and CROWN + " jay" in card
        assert _holder() == JAY and jay["crowns"]["n"] == 1 and _crown_rows() == app._crowns     # saved with the player
        card = c.hunt(JAY, COYOTE)
        assert "You hold" not in card and CROWN + " jay" in card and jay["crowns"]["n"] == 1           # told once, the small crown stays
        card = c.hunt(MIKA, RABBIT)
        assert CROWN + " **jay holds the Village** with" in card and "Catch a Rare animal here and it is yours" in card
        assert "holds the Village" not in c.hunt(MIKA, RABBIT)                    # once a day, not on every card
        before = (jay["money"], jay["gems"], json.dumps(jay.get("items")))
        card = c.hunt(MIKA, COYOTE)
        assert "It was jay's" in card and _holder() == MIKA and mika["crowns"]["n"] == 1
        assert not jay.get("inbox") and not [m for m in c.out if "jay" in m[1] and m[0] == "public"]    # nobody is messaged
        card = c.hunt(JAY, RABBIT)
        assert CROWN + " **mika took the Village from you**" in card and CROWN + " jay" not in card
        assert "took the Village" not in c.hunt(JAY, RABBIT)
        assert jay["gems"] == before[1] and jay["crowns"]["n"] == 1               # no gems, and losing costs nothing


def test_a_loss_is_told_once_per_region_and_day():
    jay, mika, _ = _fresh()
    with _Play() as c:
        for i in range(4):
            c.hunt(JAY, COYOTE)
            c.hunt(MIKA, COYOTE)
            card = c.hunt(JAY, RABBIT)
            assert ("took the Village" in card) == (i == 0)
        assert jay["crowns"]["n"] == mika["crowns"]["n"] == 1                     # passing it back and forth counts once
        assert _crown_rows()["777"]["r"]["village"][0] == MIKA


def test_rarer_wins_same_rarity_newer_wins_lower_never():
    _fresh()
    epic, rare, unc = _of("jungle", "epic"), _of("jungle", "rare"), _of("jungle", "uncommon")
    with _Play() as c, _NoAmmo():
        for uid in (JAY, MIKA, DUY):
            app.data[uid]["owned_tools"] = list(app.TOOLS)
            app.data[uid]["tool"] = next(t for t, v in app.TOOLS.items() if v["tier"] >= 7 and v.get("multi_catch", 1) > 1)
        n = app.TOOLS[app.data[JAY]["tool"]].get("multi_catch", 1)
        c.hunt(JAY, *[rare] * n, biome="jungle")
        c.hunt(MIKA, *[unc] * n, biome="jungle")
        assert _holder("jungle") == JAY
        c.hunt(MIKA, *[epic] * n, biome="jungle")
        assert _holder("jungle") == MIKA
        c.hunt(JAY, *[rare] * n, biome="jungle")
        assert _holder("jungle") == MIKA
        c.hunt(JAY, *[epic] * n, biome="jungle")
        assert _holder("jungle") == JAY
        assert n > 1
        c.hunt(DUY, unc, *[epic] * (n - 1), biome="jungle")                       # only the first animal of a hunt counts
        assert _holder("jungle") == JAY
        c.hunt(DUY, *[epic] * n, biome="jungle", guild=778)                       # every server has its own
        assert _holder("jungle") == JAY and _holder("jungle", "778") == DUY


def test_a_dangerous_first_animal_counts_when_it_is_beaten():
    jay, _, _ = _fresh()
    with _Play() as c:
        c.hunt(JAY, COYOTE, fight=True)
        f = jay["fight"]
        assert f and f["lead"] and not app._crowns
        f["mhp"] = 1
        real, random.randint = random.randint, lambda a, b: 1 if (a, b) == (1, 100) else b
        try:
            out = c.click(JAY, f"hunt:afight:attack:{app._fight_ref(f)}:{JAY}")
        finally:
            random.randint = real
        assert not jay["fight"] and _holder() == JAY and "You hold the Village" in out[0][1]


def test_explore_counts_the_first_animal_of_a_shot():
    jay, _, _ = _fresh()
    with _Play():
        app._ix_guild.set("777")
        for shot, holder in (([RABBIT, COYOTE], None), ([COYOTE, RABBIT], JAY)):
            jay["hunt_cd"] = 0
            real, app.animal_encounter_chance = app.animal_encounter_chance, lambda a: 0.0
            try:
                res = app.run_hunt(JAY, forced_animal=shot)
            finally:
                app.animal_encounter_chance = real
            run(app.track_activity(JAY, "hunt", catches=2, biome="village", result=res))
            assert _holder() == holder


def test_three_crowns_at_once():
    jay, _, _ = _fresh(level=1000)
    jay["owned_tools"] = list(app.TOOLS)
    with _Play() as c:
        app._ix_guild.set("777")
        for i, b in enumerate(app.CROWN_REGIONS[:5]):
            run(app.crown_try(JAY, b, _of(b, "rare")))
            app._crowns["777"]["r"][b][2] -= 60 - i                              # one after the other
        assert [b for b, _, _ in app.crown_list("777")] == list(app.CROWN_REGIONS[2:5])
        assert jay["_crown_new"][3] == app.CROWN_REGIONS[1] and jay["crowns"]["n"] == 5
        assert "3 crowns at once, so the Forest is free again" in app._crown_news_line(JAY)[0]
        run(app.crown_try(MIKA, "village", COYOTE))
        assert _holder() == MIKA                                                  # free for the others


def test_a_new_day_starts_empty_and_the_old_row_goes():
    jay, mika, _ = _fresh()
    with _Play() as c:
        c.hunt(JAY, COYOTE)
        c.hunt(MIKA, COYOTE)
        real = app.today_utc
        app.today_utc = lambda: "2099-01-01"
        try:
            assert _holder() is None and CROWN not in c.hunt(JAY, RABBIT)           # yesterday's loss is not worth a line today
            run(app.crown_prune())
            assert not app._crowns and not _crown_rows()
            c.hunt(JAY, COYOTE)
            assert jay["crowns"] == {"n": 2, "day": "2099-01-01", "got": ["village"]} and _crown_rows()["777"]["day"] == "2099-01-01"
        finally:
            app.today_utc = real


def test_midnight_while_waiting_for_the_lock():
    jay, mika, _ = _fresh()
    with _Play() as c:
        c.hunt(JAY, COYOTE)
        real, day = app.today_utc, [app.today_utc()]
        app.today_utc = lambda: day[0]

        async def go():
            async with backend.get_user_lock(JAY):
                t = asyncio.ensure_future(app.crown_try(MIKA, "village", COYOTE))
                await asyncio.sleep(0.05)
                day[0] = "2099-01-01"
            await t
        try:
            app._ix_guild.set("777")
            run(go())
            assert app._crowns["777"] == _crown_rows()["777"] and app._crowns["777"]["day"] == "2099-01-01" and _holder() == MIKA
            assert "_crown_lost" not in jay and mika["_crown_new"][1] == ""
        finally:
            app.today_utc = real


def test_two_at_once_one_holder_and_a_failed_save_changes_nothing():
    jay, mika, duy = _fresh()
    with _Play() as c:
        app._ix_guild.set("777")

        async def race():
            await asyncio.gather(*(app.crown_try(u, "village", COYOTE) for u in (JAY, MIKA, DUY, JAY)))
        run(race())
        assert _holder() in (JAY, MIKA, DUY) and _crown_rows()["777"] == app._crowns["777"]
        c.hunt(JAY, COYOTE)
        before, had = json.dumps(app._crowns), json.dumps(mika.get("crowns"))
        real = backend._flush_atomic

        async def broken(*a, **k):
            raise backend.SaveFailed("disk full")
        backend._flush_atomic = broken
        try:
            run(app.crew_after_hunt(MIKA, "village", COYOTE))                     # the hunt itself must not break
        finally:
            backend._flush_atomic = real
        assert json.dumps(app._crowns) == before and _holder() == JAY and json.dumps(app.data[MIKA].get("crowns")) == had


def test_restart_ban_reset_and_leaving():
    jay, mika, _ = _fresh()
    with _Play() as c:
        c.hunt(JAY, COYOTE)
        app._crowns.clear()
        app._crowns.update(run(backend.crowns_load()))                            # what a restart does
        assert _holder() == JAY
        jay["ban"] = {"active": True, "expires_ts": 0}
        assert _holder() is None
        jay["ban"] = {"active": False}
        here = types.SimpleNamespace(id=777, chunked=True, get_member=lambda u: None if u == int(JAY) else object())
        real, app.bot.get_guild = app.bot.get_guild, lambda g: here
        assert _holder() is None                                                  # left the server
        here.chunked = False
        assert _holder() == JAY                                                   # half a member list says nothing
        app.bot.get_guild = real
        app.apply_account_reset(JAY)
        assert _holder() is None and jay["crowns"]["n"] == 1                      # free again, the count is a keepsake
        c.hunt(MIKA, COYOTE)
        assert _holder() == MIKA and "_crown_lost" not in jay
        app.data.pop(MIKA)
        assert _holder() is None and app.crown_list("777") == []
        run(app.crown_forget_server("777"))
        assert not app._crowns and not _crown_rows()


def test_testers_and_the_tutorial_win_nothing():
    jay, _, _ = _fresh()
    with _Play() as c:
        jay["is_tester"] = True
        c.hunt(JAY, COYOTE)
        assert not app._crowns
        jay["is_tester"] = False
        jay["onboarding"] = {"version": 2, "completed": False, "step": "intro", "starter_pack": None}
        app._ix_guild.set("777")
        run(app.crown_try(JAY, "village", COYOTE))
        assert not app._crowns


def test_crown_dms_and_switch():
    for guild in (None, 555):
        jay, mika, _ = _fresh()
        with _Play() as c:
            assert CROWN not in c.hunt(JAY, COYOTE, guild=guild) and not app._crowns
            c.hunt(MIKA, COYOTE)
            assert CROWN not in c.hunt(JAY, RABBIT, guild=guild)
            app._ix_guild.set(str(guild) if guild else None)
            for panel in (app.build_world_components(JAY), app.build_world_regions_components(JAY), app._travel_confirm_components(JAY, "village")):
                assert CROWN not in json.dumps(panel, ensure_ascii=False)
    jay, mika, _ = _fresh()
    app.FEATURE_CROWN = False
    try:
        with _Play() as c:
            c.hunt(MIKA, COYOTE)
            assert not app._crowns and CROWN not in c.hunt(JAY, RABBIT)
    finally:
        app.FEATURE_CROWN = True


def test_where_the_crown_shows():
    jay, mika, _ = _fresh(level=200)
    with _Play() as c:
        c.hunt(JAY, COYOTE)
        app._ix_guild.set("777")
        blob = lambda p: json.dumps(p, ensure_ascii=False)
        assert CROWN + " **jay** holds it today" in blob(app.build_world_components(MIKA))
        assert "· crown: jay" in blob(app._biome_select_row(MIKA))
        card = blob(app._travel_confirm_components(MIKA, "village"))
        assert CROWN + " **jay** holds it today with" in card
        assert "Nobody has the crown of this region today" in blob(app._travel_confirm_components(MIKA, "forest"))
        news = blob(app.build_world_regions_components(MIKA))
        assert "**Village:** jay" in news and "New crowns every day" in news
        assert "Holds the Village here today · 1 crown won" in blob(app.build_profile_components(JAY, "jay"))
        assert "Crowns you won: 1" in blob(app.build_trophy_cabinet_components(JAY))
        assert CROWN not in blob(app.build_profile_components(MIKA, "mika"))


def test_one_line_about_somebody_per_card():
    """A loose creature, a lost crown and a camp all wait: every card tells one of them."""
    jay, mika, duy = _fresh()
    with _Play() as c:
        c.hunt(JAY, COYOTE)
        ga._meet(DUY)
        ga._lose(c, DUY)
        card = c.hunt(MIKA, COYOTE)                                               # the crown of this very catch goes first
        assert "You hold the Village" in card and "is loose" not in card
        card = c.hunt(JAY, RABBIT)
        assert "is loose" in card and "took the Village" not in card
        card = c.hunt(JAY, RABBIT)
        assert "took the Village" in card and "is loose" not in card
        full = [{"components": [{"type": 10, "content": "x" * 6500}, {"type": 1, "components": []}]}]
        c.hunt(DUY, COYOTE)
        mika["_crown_told"] = {}
        assert app.ga_line(MIKA, full) is full and mika["_crown_lost"]            # no room: it waits for the next card


# ═══ STOP BY ══════════════════════════════════════════════════
def _camp(uid, hunters=1, haul=0, hours=0.0, gid="777", **over):
    """A camp of somebody who hunted here lately."""
    app.data[uid]["idle"] = {"active": hunters > 0, "stacks": hunters, "started_at": time.time() - hours * 3600 if hunters else 0,
                             "camp_biome": "village", "haul": [RABBIT] * haul, "capacity_upgrades": 0, **over}
    _here(uid, gid)


def _here(uid, gid="777"):
    app.data[uid]["_crew"] = {gid: int(time.time())}
    app.data[uid]["stats"]["lifetime_hunts"] = 500
    app.crew_load()


def _others(n, first=9700):
    out = []
    for i in range(n):
        u = str(first + i)
        ga._player(u, f"p{i}", money=0, level=1)
        _camp(u)
        out.append(u)
    return out


def _haul(uid):
    return len(app.data[uid]["idle"]["haul"])


def _goods(uid):
    d = app.data[uid]
    return d["money"], sum(d.get("items", {}).values()) + sum(d.get("healing_inv", {}).values())


def test_the_story_of_a_visit():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _camp(JAY, haul=2)
        _here(MIKA)
        card = c.hunt(MIKA, RABBIT)
        assert f"{app.emoji('idle_camp')} **jay's camp** is near: 2/15 animals" in card and f"crew:visit:{JAY}:{MIKA}" in card
        assert "is near" not in c.hunt(MIKA, RABBIT)                              # at most every half hour
        money, things = _goods(MIKA)
        out = c.click(MIKA, f"crew:visit:{JAY}:{MIKA}")
        assert out[0][0] == "private" and "You put wood on jay's fire" in out[0][1] and "**3** more animals" in out[0][1]
        assert "You have no camp yet" in out[0][1]                                # and what to do about it
        assert _haul(JAY) == 5 and jay["idle"]["visitors_met"] == 1 and not jay["idle"].get("visitor")
        m2, t2 = _goods(MIKA)
        assert (m2 > money) != (t2 > things) and m2 - money <= app.crate_value_scale(mika["level"]) and t2 - things <= 1       # one small gift
        assert "mika** put wood on the fire" in jay["inbox"][0]["t"] and "**3** more animals" in jay["inbox"][0]["t"]
        assert jay["gems"] == mika["gems"] == 0
        app._ix_guild.set("777")
        blob = json.dumps(app.build_idle_components(JAY), ensure_ascii=False)
        assert "**mika** helped here today: **+3** animals" in blob and "crew:camp" not in blob      # mika has no camp to visit
        out = c.click(JAY, f"loose:thanks:{MIKA}:{JAY}")
        assert "will see it" in out[0][1] and "thanks for your help at the camp" in mika["inbox"][0]["t"]
        assert "already said thanks" in c.click(JAY, f"loose:thanks:{MIKA}:{JAY}")[0][1]


def test_visit_back_from_the_camp_screen():
    jay, mika, duy = _fresh()
    with _Play() as c:
        for u in (JAY, MIKA, DUY):
            _camp(u)
        c.click(MIKA, f"crew:visit:{JAY}:{MIKA}")
        app._ix_guild.set("777")
        blob = json.dumps(app.build_idle_components(JAY), ensure_ascii=False)
        assert f"crew:camp:{MIKA}:{JAY}" in blob and "Stop by mika" in blob       # who helped you comes first
        assert "They helped you today" in app._camp_line(JAY)[0]
        out = c.click(JAY, f"crew:camp:{MIKA}:{JAY}")
        assert [k for k, _ in out] == ["edit", "private"] and f"crew:camp:{DUY}:{JAY}" in out[0][1]
        assert _haul(MIKA) == 3
        out = c.click(DUY, f"crew:camp:{MIKA}:{JAY}")                             # a stranger on jay's screen: private, jay's screen stays
        assert [k for k, _ in out] == ["private"] and _haul(MIKA) == 7            # 3.57 an hour: nothing is lost in between


def test_limits_per_visitor_per_camp_and_per_pair():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _camp(JAY, hunters=1)
        ps = _others(5)
        _here(MIKA)
        go = lambda u, h: c.click(u, f"crew:visit:{h}:{u}")[0][1]
        assert "put wood" in go(MIKA, JAY)
        n, goods = _haul(JAY), _goods(MIKA)
        assert "You helped at **jay's** camp today" in go(MIKA, JAY) and (_haul(JAY), _goods(MIKA)) == (n, goods)
        assert "own camp" in go(JAY, JAY)
        assert "put wood" in go(ps[0], JAY) and "put wood" in go(ps[1], JAY)
        assert "had 3 visitors today" in go(ps[2], JAY)
        assert "put wood" in go(MIKA, ps[0]) and "put wood" in go(MIKA, ps[1])
        goods = _goods(MIKA)
        assert "at 3 camps today" in go(MIKA, ps[2]) and _goods(MIKA) == goods and _haul(ps[2]) == 0
        app._ix_guild.set("777")
        mika["_camp_ask"] = 0
        assert app._camp_line(MIKA) is None                                       # no line about something that can't be done
        app.apply_account_reset(MIKA)
        _here(MIKA)
        assert "at 3 camps today" in go(MIKA, ps[3])                              # a reset does not start the day again
        jay["idle"]["haul"] = []
        app.apply_account_reset(JAY)
        _camp(JAY)
        assert "had 3 visitors" in go(ps[3], JAY)
        real = app.today_utc
        app.today_utc = lambda: "2099-01-01"
        try:
            assert "put wood" in go(MIKA, JAY)
        finally:
            app.today_utc = real


def test_double_click_and_two_visitors_at_once():
    jay, mika, duy = _fresh()
    with _Play() as c:
        _camp(JAY)
        ps = _others(5)
        _here(MIKA)
        c.together(*[(MIKA, f"crew:visit:{JAY}:{MIKA}")] * 4)
        assert _haul(JAY) == 3 and len(mika["_stopby"]["to"]) == 1 and len(jay["inbox"]) == 1
        c.together(*[(p, f"crew:visit:{JAY}:{p}") for p in ps])
        assert len(jay["_stopby"]["by"]) == 3 and len(jay["inbox"]) == 3 and _haul(JAY) == 10          # 3 hours x 3.57
        assert sum(bool(app.data[p].get("_stopby", {}).get("to")) for p in ps) == 2
        c.together((MIKA, f"crew:visit:{ps[0]}:{MIKA}"), (ps[0], f"crew:visit:{MIKA}:{ps[0]}"))       # both ways: no deadlock


def test_storage_is_the_limit():
    jay, mika, duy = _fresh()
    with _Play() as c:
        _camp(JAY, hunters=12, haul=14)
        _here(MIKA), _here(DUY)
        assert "**1** more animal." in c.click(MIKA, f"crew:visit:{JAY}:{MIKA}")[0][1] and _haul(JAY) == 15
        goods = _goods(DUY)
        assert "camp is full" in c.click(DUY, f"crew:visit:{JAY}:{DUY}")[0][1] and _goods(DUY) == goods and _haul(JAY) == 15
        _camp(JAY, hunters=1, haul=0, hours=48)                                   # full by itself, nobody has looked yet
        jay["_stopby"] = {}
        mika["_stopby"] = {}
        assert "camp is full" in c.click(MIKA, f"crew:visit:{JAY}:{MIKA}")[0][1]


def test_a_visit_is_exactly_one_hour():
    """However often and at whatever moment friends come: the camp has what its own hours and the visits earn, no more."""
    for hours in (0, 0.1, 0.27, 1.9):
        jay, mika, _ = _fresh()
        with _Play() as c:
            _camp(JAY, hunters=3, hours=hours, capacity_upgrades=10)
            for p in _others(3):
                c.click(p, f"crew:visit:{JAY}:{p}")
            rate = app.idle_catches_per_hour(JAY)
            assert _haul(JAY) == int((3 + hours) * rate) and "visitor" not in {k for k, v in jay["idle"].items() if v}


def test_who_can_not():
    jay, mika, duy = _fresh()
    with _Play() as c:
        _camp(JAY)
        _here(MIKA)
        go = lambda u=MIKA, h=JAY, **k: c.click(u, f"crew:visit:{h}:{u}", **k)[0][1]
        for guild in (None, 555, 778):                                            # DMs, no bot there, jay never hunted there
            assert "not here any more" in go(guild=guild)
        mika["stats"]["lifetime_hunts"] = 19
        assert "After 20 hunts" in go()
        mika["stats"]["lifetime_hunts"] = 20
        assert "Hunt here first" in go(DUY) and "not here any more" in go(MIKA, DUY)              # duy never hunted here
        assert "not here any more" in go(MIKA, "123") and "not here any more" in go(MIKA, "x")
        jay["ban"] = {"active": True, "expires_ts": 0}
        assert "not here any more" in go()
        jay["ban"] = {"active": False}
        jay["is_tester"] = True
        assert "not here any more" in go()
        jay["is_tester"] = False
        app._crew["777"][JAY] -= app.CREW_S                                       # a week without a hunt here
        assert "not here any more" in go()
        app.crew_load()
        real = app.bot.get_guild
        app.bot.get_guild = lambda g: types.SimpleNamespace(id=777, chunked=True, get_member=lambda u: None if u == int(JAY) else object())
        assert "not here any more" in go()                                        # left the server
        app.bot.get_guild = real
        app.apply_account_reset(JAY)
        assert "not here any more" in go()                                        # the camp is gone
        app.FEATURE_STOP_BY = False
        try:
            _camp(JAY)
            assert "not here any more" in go() and app._camp_line(MIKA) is None and app.camp_friends_lines(MIKA) == ([], [])
        finally:
            app.FEATURE_STOP_BY = True
        assert _haul(JAY) == 0 and "_stopby" not in mika
        ga.tg._new("9790")
        assert "onb:hunt:9790" in go("9790")                                      # a newcomer gets the tutorial


def test_no_camp_and_hidden_camp():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _camp(JAY, hunters=0)
        _here(MIKA)
        app._ix_guild.set("777")
        assert app.camps_here(MIKA) == [] and app._camp_line(MIKA) is None and "not here any more" in c.click(MIKA, f"crew:visit:{JAY}:{MIKA}")[0][1]
        _camp(MIKA)
        blob = json.dumps(app.build_idle_components(JAY), ensure_ascii=False)
        assert "- **mika**: 0/15 animals" in blob and "Visit a friend's camp" in blob and "When you have a hunter, friends can stop by" in blob
        assert f"crew:camp:{MIKA}:{JAY}" in blob                                  # no camp of your own: you can help all the same
        mika["profile_show"] = []
        assert "0/15" not in "".join(app.camp_friends_lines(JAY)[0]) and "0/15" not in app._camp_line(JAY)[0]


def test_a_failed_save_gives_nobody_anything():
    jay, mika, _ = _fresh()
    with _Play() as c:
        _camp(JAY)
        _here(MIKA)
        before, real = json.dumps([jay["idle"], _goods(MIKA)]), backend._flush_atomic

        async def broken(*a, **k):
            raise backend.SaveFailed("disk full")
        backend._flush_atomic = broken
        try:
            c.click(MIKA, f"crew:visit:{JAY}:{MIKA}")
            raise AssertionError("the save error was swallowed")
        except backend.SaveFailed:
            pass
        finally:
            backend._flush_atomic = real
        assert json.dumps([app.data[JAY]["idle"], _goods(MIKA)]) == before and "_stopby" not in app.data[MIKA] and not app.data[JAY].get("inbox")


def test_a_ring_of_accounts_gains_no_more_than_three_friends():
    """Eight accounts of one person press every possible visit, all day, for ten days. Compared with a camp nobody visits."""
    _fresh()
    random.seed(4)
    days, real, clock = 10, app.today_utc, [time.time()]
    real_time = app.time.time
    with _Play() as c:
        ring = _others(8)
        app._ix_guild.set("777")
        app.time.time = lambda: clock[0]
        try:
            for u in ring:
                app.data[u]["idle"].update(stacks=1, started_at=clock[0], capacity_upgrades=15)
            for day in range(days):
                app.today_utc = lambda: f"day{day}"
                for hour in range(24):
                    clock[0] += 3600
                    for u in ring:
                        app.data[u]["_crew"] = {"777": int(clock[0])}
                    app.crew_load()
                    for u in ring:
                        for h in ring:
                            run(app.stop_by(u, h))
            for u in ring:
                app.idle_tick(u)
            rate = app.idle_catches_per_hour(ring[0])
            for u in ring:
                d = app.data[u]
                assert _haul(u) <= app.idle_capacity(u)
                assert d["gems"] == 0 and d["idle"]["visitors_met"] <= 3 * days
                money, things = _goods(u)
                assert things <= 3 * days and money <= 3 * days * 0.8 * app.crate_value_scale(1)      # under three catches a day
            total = sum(app.data[u]["idle"]["visitors_met"] for u in ring)
            assert total <= 8 * 3 * days                                          # not 8 x 7 x 24 x 10
            free = app.data[ring[0]]
            free["idle"].update(haul=[], started_at=clock[0] - 24 * 3600)
            app.idle_tick(ring[0])
            own = _haul(ring[0])
            free["idle"].update(haul=[], started_at=clock[0])
            app.today_utc = lambda: "later"
            for h in ring[1:]:
                run(app.stop_by(h, ring[0]))
            assert _haul(ring[0]) == int(3 * rate) and _haul(ring[0]) <= own / 7                   # three hours on top of 24
        finally:
            app.time.time, app.today_utc = real_time, real


def test_the_cards_fit():
    jay, mika, _ = _fresh()
    with _Play():
        for u in (JAY, MIKA, DUY):
            app.data[u]["username"] = "W" * 32
        _camp(JAY, hunters=5, haul=9, visitor={"name": "Old Marta the trapper", "gift": "x", "ts": 1}, visitors_met=30)
        jay["lodge"] = 40
        ps = _others(6)
        for p in ps:
            app.data[p]["username"] = "M" * 32
        jay["_stopby"] = {"day": app.today_utc(), "to": [], "by": {p: 40 for p in ps[:3]}}
        app._crowns["777"] = {"day": app.today_utc(), "r": {b: [JAY, app.BIOME_ANIMALS[b][0], time.time()] for b in app.CROWN_REGIONS}}
        app._ix_guild.set("777")
        for p in (app.build_idle_components(JAY), app.build_world_regions_components(JAY), app.build_world_components(JAY),
                  app.build_camp_how_components(JAY), app._travel_confirm_components(JAY, "forest"), app.build_profile_components(JAY, "W" * 32)):
            n, chars = ga._size(p)
            assert n <= 40 and chars < 4000, (n, chars)
            for row in p[0]["components"]:
                assert row.get("type") != 1 or len(row["components"]) <= 5


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    names = sorted(n for n, f in globals().items() if n.startswith("test_") and callable(f))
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
