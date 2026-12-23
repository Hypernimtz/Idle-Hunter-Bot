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
        assert "👑" not in c.hunt(JAY, RABBIT) and not app._crowns                # a Common animal wins nothing
        card = c.hunt(JAY, COYOTE)
        assert "👑 **You hold the Village** with" in card and "New crowns every day" in card and "👑 jay" in card
        assert _holder() == JAY and jay["crowns"]["n"] == 1 and _crown_rows() == app._crowns     # saved with the player
        card = c.hunt(JAY, COYOTE)
        assert "You hold" not in card and "👑 jay" in card and jay["crowns"]["n"] == 1           # told once, the small crown stays
        card = c.hunt(MIKA, RABBIT)
        assert "👑 **jay holds the Village** with" in card and "Catch a Rare animal here and it is yours" in card
        assert "holds the Village" not in c.hunt(MIKA, RABBIT)                    # once a day, not on every card
        before = (jay["money"], jay["gems"], json.dumps(jay.get("items")))
        card = c.hunt(MIKA, COYOTE)
        assert "It was jay's" in card and _holder() == MIKA and mika["crowns"]["n"] == 1
        assert not jay.get("inbox") and not [m for m in c.out if "jay" in m[1] and m[0] == "public"]    # nobody is messaged
        card = c.hunt(JAY, RABBIT)
        assert "👑 **mika took the Village from you**" in card and "👑 jay" not in card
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
            assert _holder() is None and "👑" not in c.hunt(JAY, RABBIT)           # yesterday's loss is not worth a line today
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
            assert "👑" not in c.hunt(JAY, COYOTE, guild=guild) and not app._crowns
            c.hunt(MIKA, COYOTE)
            assert "👑" not in c.hunt(JAY, RABBIT, guild=guild)
            app._ix_guild.set(str(guild) if guild else None)
            for panel in (app.build_world_components(JAY), app.build_world_regions_components(JAY), app._travel_confirm_components(JAY, "village")):
                assert "👑" not in json.dumps(panel, ensure_ascii=False)
    jay, mika, _ = _fresh()
    app.FEATURE_CROWN = False
    try:
        with _Play() as c:
            c.hunt(MIKA, COYOTE)
            assert not app._crowns and "👑" not in c.hunt(JAY, RABBIT)
    finally:
        app.FEATURE_CROWN = True


def test_where_the_crown_shows():
    jay, mika, _ = _fresh(level=200)
    with _Play() as c:
        c.hunt(JAY, COYOTE)
        app._ix_guild.set("777")
        blob = lambda p: json.dumps(p, ensure_ascii=False)
        assert "👑 **jay** holds it today" in blob(app.build_world_components(MIKA))
        assert "· 👑 jay" in blob(app._biome_select_row(MIKA))
        card = blob(app._travel_confirm_components(MIKA, "village"))
        assert "👑 **jay** holds it today with" in card
        assert "Nobody holds it yet today" in blob(app._travel_confirm_components(MIKA, "forest"))
        news = blob(app.build_world_regions_components(MIKA))
        assert "**Village:** jay" in news and "New crowns every day" in news
        assert "Holds the Village here today · 1 crown won" in blob(app.build_profile_components(JAY, "jay"))
        assert "Crowns you won: 1" in blob(app.build_trophy_cabinet_components(JAY))
        assert "👑" not in blob(app.build_profile_components(MIKA, "mika"))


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
