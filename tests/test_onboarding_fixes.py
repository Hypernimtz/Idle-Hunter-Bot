"""
Onboarding redesign (2026-10-09) + the safeguards that must survive it.

A fresh account finishes the tutorial in four clicks — Start Hunting (a REAL hunt through run_hunt), Sell, buy the
Slingshot in the real Tools shop, pick a specialty — and lands in the normal game with one objective. Buttons only work
at their own step (stale clicks can't rewind or replay), rewards are one-time, skipping still offers a specialty, the old
Training Shortbow loan and forced Coyote fight are gone from the flow (the fight is an optional challenge), Rookie Goals and
Hunter's Path are one Beginner Track, and the three starter specialties are different but equal.

Runs without pytest:  python tests/test_onboarding_fixes.py
"""
import asyncio
import json
import os
import random
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_onb_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr            # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tt.run
U = "8401"


def _fresh_player():
    """A genuinely brand-new account (init_user creates it with onboarding active and 150 coins)."""
    tt._reset()
    app.FEATURE_ONBOARDING_V2 = True
    app.FEATURE_HUNTERS_PATH = True
    app.data.pop(U, None)
    app.init_user(U)
    d = app.data[U]
    d["verify"] = {"needed": False, "time": 10 ** 9, "code": "ABCD"}
    d["_hunt_times"] = []
    d["hunt_cd"] = 0
    return d


def _new_player(step="intro"):
    d = _fresh_player()
    d["onboarding"] = {"version": 2, "completed": False, "step": step, "starter_pack": None}
    return d


def _cid(cid, uid=U):
    it = tr.FakeInteraction(uid, cid)
    with tr.Harness() as h:
        run(app._dispatch_component_inner(it))
    return h


def _click(action, *extra):
    return _cid(":".join(["onb", action, *extra, U]))


def _md(comps):
    """Every text block, as the player reads it (no JSON around it)."""
    out = []
    for c in comps:
        out += [c["content"]] if c["type"] == 10 else _md(c.get("components", [])).split("\n")
    return "\n".join(out)


def _text(comps):
    return json.dumps(comps, ensure_ascii=False)


def _buttons(comps):
    out = []
    def walk(n):
        if isinstance(n, dict):
            if n.get("type") == 2:
                out.append(n)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(comps)
    return out


# ── the new flow ─────────────────────────────────────────────────────────────

def test_welcome_screen_is_tiny_and_has_no_feature_catalog():
    d = _fresh_player()
    comps = app.build_onboarding_components(U)
    txt = _text(comps)
    labels = [b["label"] for b in _buttons(comps)]
    assert labels == ["Go!", "Skip Tutorial"], labels          # not the same words as the welcome card before it
    for word in ("Tribes", "Mythical", "Crates", "Hunting Camp", "Quick Tour", "regions"):
        assert word not in txt, word
    assert len(comps[0]["components"][0]["content"]) < 500


def test_fresh_account_finishes_in_four_clicks_with_a_real_hunt_and_a_bought_slingshot():
    d = _fresh_player()
    assert app.onboarding_active(U) and d["money"] == 150
    lifetime_before = d["stats"].get("lifetime_hunts", 0)

    # click 1 — Start Hunting: the normal hunt path, shown with the normal hunt panel
    h = _click("hunt")
    assert d["onboarding"]["step"] == "sell"
    assert d["inv"] == [gd.ONBOARDING_FIRST_ANIMAL]
    assert d["stats"]["lifetime_hunts"] == lifetime_before + 1        # a real hunt, counted like any other
    assert d["record"][gd.ONBOARDING_FIRST_ANIMAL]["count"] == 1 and d["total_caught"] >= 1
    assert d["hunt_cd"] > 0 and d["level"] >= 1 and d["xp"] > 0 or d["level"] > 1
    assert "Sell Your Catch" in _text(h.panels[-1])

    # click 2 — Sell: lands straight in the Tools shop on the Slingshot, with enough to buy it
    h = _click("sell")
    assert d["onboarding"]["step"] == "upgrade" and d["inv"] == []
    price = gd.TOOLS["Slingshot"]["price"]
    assert d["money"] >= price
    shop = _text(h.panels[-1])
    assert "Slingshot" in shop and "Buy your first upgrade" in shop and "shop:tool_buy_acc:Slingshot" in shop

    # click 3 — Buy: the normal purchase; owned and equipped for good
    h = _cid(f"shop:tool_buy_acc:Slingshot:{U}")
    assert "Slingshot" in d["owned_tools"] and d["tool"] == "Slingshot"
    assert d["onboarding"]["step"] == "pack"
    assert [b["label"] for b in _buttons(h.panels[-1])] == [p["label"] for p in gd.STARTER_PACKS.values()]

    # click 4 — pick a specialty: tutorial over, normal game, ONE goal
    h = _click("pack", "trader")
    assert d["onboarding"]["completed"] and not app.onboarding_active(U)
    assert d["onboarding"]["starter_pack"] == "trader"
    done = _text(h.panels[-1])
    assert "Your goal" in done and "Hunt with your new tool" in done and done.count("Your goal") == 1
    assert [s for s in d["stats"]["tools_used"]] == ["Bare Hands"]    # the first hunt used the bare-hands path
    assert app.beginner_objective(U)["step"]["key"] == "hunt_with_tool"

    # and the normal game works right away: a real hunt with the new tool completes the next objective
    d["hunt_cd"] = 0
    random.seed(7)
    res = app.run_hunt(U)
    assert res.get("ok") or res.get("animal_fight_pending") or res.get("tracking_encounter") or res.get("myth_encounter")


def test_the_first_hunt_goes_through_the_real_run_hunt():
    d = _new_player("intro")
    seen = []
    orig = app.run_hunt
    def spy(uid, guided=False):
        seen.append(guided)
        return orig(uid, guided=guided)
    app.run_hunt = spy
    try:
        _click("hunt")
    finally:
        app.run_hunt = orig
    assert seen == [True]


def test_the_first_hunt_is_beginner_safe_whatever_the_dice_say():
    d = _new_player("intro")
    orig_random, orig_chance, orig_enc = random.random, app.animal_encounter_chance, app.MYTH_ENCOUNTER_BASE
    random.random = lambda: 0.0                  # every roll succeeds: tips, mythics, dangerous encounters, drops
    app.animal_encounter_chance = lambda a: 1.0
    try:
        res = app.run_hunt(U, guided=True)
    finally:
        random.random, app.animal_encounter_chance = orig_random, orig_chance
    assert res["ok"] and [c["animal"] for c in res["catches"]] == [gd.ONBOARDING_FIRST_ANIMAL]
    assert res["catches"][0]["is_rare"]                                  # beginner's luck: a Perfect Catch
    assert not d.get("fight") and not d.get("_boss") and not app.tracking_active(U)
    assert not res.get("shard_drops") and not res.get("crate_drops") and not res.get("tip")
    assert res["animal_encounter"] is None and not res.get("myth_encounter")
    value = res["catches"][0]["sell_value"]
    assert value >= gd.TOOLS["Slingshot"]["price"] - 150               # the sale alone nearly always covers the upgrade


def test_selling_always_leaves_enough_for_the_slingshot():
    d = _new_player("sell")
    d["money"] = 0
    d["inv"] = ["House Sparrow"]
    d["_pending_sell"] = 45                                            # a tiny sale, e.g. under a nasty sell modifier
    _click("sell")
    price = gd.TOOLS["Slingshot"]["price"]
    assert d["money"] >= price and d["onboarding"]["step"] == "upgrade"
    # the top-up is capped at one tool's price over the account's lifetime — it can't be farmed
    d["onboarding"]["step"] = "sell"
    d["money"] = 0
    d["inv"] = ["House Sparrow"]
    d["_pending_sell"] = 45
    _click("sell")
    assert d["_onb_topup"] <= price


def test_the_shop_banner_only_shows_during_the_upgrade_step():
    d = _new_player("upgrade")
    assert "Buy your first upgrade" in _text(app.build_shop_components(U, "tools"))
    assert "Buy your first upgrade" in _text(app.build_shop_components(U, "boosts"))
    d["onboarding"] = {"version": 2, "completed": True, "step": "done", "starter_pack": None}
    assert "Buy your first upgrade" not in _text(app.build_shop_components(U, "tools"))


def test_an_upgrade_step_player_who_already_owns_a_tool_moves_on():
    d = _new_player("upgrade")
    d["owned_tools"] = ["Bare Hands", "Slingshot"]
    app.build_onboarding_components(U)
    assert d["onboarding"]["step"] == "pack"


# ── safeguards: steps, replays, rewards ──────────────────────────────────────

def test_a_stale_button_cannot_rewind_or_skip_ahead():
    d = _new_player("sell")
    d["inv"] = [gd.ONBOARDING_FIRST_ANIMAL]
    _click("hunt")                                           # the welcome screen's button, from an older panel
    assert d["onboarding"]["step"] == "sell" and d["inv"] == [gd.ONBOARDING_FIRST_ANIMAL]
    _click("pack", "scout")                                  # a specialty button, long before the pick
    assert d["onboarding"]["step"] == "sell" and not d["onboarding"]["starter_pack"]
    _click("shop")
    assert d["onboarding"]["step"] == "sell"
    _click("sell")                                           # the right one for this step
    assert d["onboarding"]["step"] == "upgrade"


def test_the_first_hunt_cannot_be_replayed():
    d = _new_player("intro")
    _click("hunt")
    assert d["onboarding"]["step"] == "sell"
    animals = list(d["inv"])
    hunts = d["stats"]["lifetime_hunts"]
    _click("hunt")                                           # double click / old panel
    assert d["inv"] == animals and d["stats"]["lifetime_hunts"] == hunts


def test_buttons_from_before_the_redesign_still_do_something_sensible():
    d = _new_player("intro")
    _click("track")                                          # the old 'Track It' → now Start Hunting
    assert d["onboarding"]["step"] == "sell" and d["inv"]
    d2 = _new_player("upgrade")
    _click("trial_hunt")                                     # the old 'Hunt With It' → the shop, not a loaner weapon
    assert d2["onboarding"]["step"] == "upgrade" and not d2.get("trial_tool")
    d3 = _new_player("trial")                                # a player saved mid-flow on a retired step
    app.build_onboarding_components(U)
    assert d3["onboarding"]["step"] == "upgrade"
    d4 = _new_player("danger")
    app.build_onboarding_components(U)
    assert d4["onboarding"]["step"] == "upgrade"
    d5 = _new_player("catch")
    app.build_onboarding_components(U)
    assert d5["onboarding"]["step"] == "intro"


def test_no_loan_weapon_remains():
    for name in ("TRIAL_TOOL", "TRIAL_TOOL_MIN"):
        assert not hasattr(gd, name) and not hasattr(app, name)
    assert not hasattr(app, "_onb_grant_trial_and_catches") and not hasattr(app, "trial_tool_active")
    d = _fresh_player()
    _click("hunt"); _click("sell")
    assert not d.get("trial_tool")


def test_skipping_still_offers_the_starter_specialty():
    d = _new_player("intro")
    _click("skip")
    assert d["onboarding"]["step"] == "pack" and not d["onboarding"]["completed"]
    _click("pack", "hunter")
    assert d["onboarding"]["completed"] and d["onboarding"]["starter_pack"] == "hunter"
    assert any(b["stat"] == "xp" for b in d.get("temp_boosts", []))                 # the specialty's boost really granted


def test_skipping_after_picking_a_pack_just_finishes():
    d = _new_player("intro")
    d["onboarding"]["starter_pack"] = "scout"
    _click("skip")
    assert d["onboarding"]["completed"]


def test_a_specialty_is_paid_once_and_a_bad_key_does_nothing():
    d = _new_player("pack")
    _click("pack", "nonsense")
    assert d["onboarding"]["step"] == "pack" and not d["onboarding"]["starter_pack"]
    _click("pack", "scout")
    items = dict(d.get("items", {}))
    boosts = len(d["temp_boosts"])
    assert app._onb_grant_pack(U, "trader") is False
    d["onboarding"].update(step="pack", completed=False)
    _click("pack", "hunter")                                  # a second pick can't stack another specialty
    assert d["onboarding"]["starter_pack"] == "scout" and len(d["temp_boosts"]) == boosts and dict(d.get("items", {})) == items


# ── the specialties ──────────────────────────────────────────────────────────

def test_the_three_specialties_are_different_but_equal():
    packs = gd.STARTER_PACKS
    assert set(packs) == {"scout", "hunter", "trader"}
    focus = {k: tuple(p["boosts"]) for k, p in packs.items()}
    assert len(set(focus.values())) == 3 and focus == {"scout": ("luck",), "hunter": ("xp",), "trader": ("sell",)}
    strengths = {sum(p["boosts"].values()) for p in packs.values()}
    assert len(strengths) == 1                                   # same size boost — no 'inferior' pick
    assert len({p["duration"] for p in packs.values()}) == 1
    assert max(packs[k]["duration"] for k in packs) <= 1800
    for p in packs.values():
        assert p.get("kit")                                      # each has a small playstyle kit


def test_each_specialty_grants_its_kit():
    for key, check in (("scout", lambda d: d["items"].get("Smoke Bomb", 0) == 1),
                       ("hunter", lambda d: d["healing_inv"].get("Bandage", 0) == 1),
                       ("trader", lambda d: d["money"] == 150 + 100)):
        d = _new_player("pack")
        d["items"] = {}; d["healing_inv"] = {}
        assert app._onb_grant_pack(U, key) is True and check(d), key
        stat = next(iter(gd.STARTER_PACKS[key]["boosts"]))
        assert any(b["stat"] == stat for b in d["temp_boosts"])


# ── Beginner Track: one list, one objective, one set of payouts ─────────────

def test_rookie_goals_and_hunters_path_are_one_track():
    assert not hasattr(gd, "ROOKIE_GOALS") and not hasattr(app, "ROOKIE_GOALS")
    assert not hasattr(app, "rookie_goals_block") and not hasattr(app, "_rookie_goal_progress")
    assert [s["key"] for s in gd.HUNTERS_PATH_STEPS][:2] == ["buy_tool", "hunt_with_tool"]
    d = tt._mk_user(U, level=1, money=0)
    d["hunters_path"] = {"completed": False, "rewarded": []}
    d["owned_tools"] = ["Bare Hands", "Slingshot"]               # step 1 is a live check on owning a tool
    assert app.hunters_path_current_step(U) == 1


def test_the_track_never_waits_on_a_level_and_reordering_kept_every_reward():
    keys = [s["key"] for s in gd.HUNTERS_PATH_STEPS]
    assert keys[-3:] == ["travel", "catch_new_region", "myth_lead"] and len(set(keys)) == 12
    # the old order, with someone who had finished everything up to "travel" (also travel itself) and been paid for it
    old = ["buy_tool", "hunt_with_tool", "claim_daily", "complete_quest", "discover_5", "open_crate", "travel"]
    d = tt._mk_user(U, level=11, money=0)
    d["hunters_path"] = {"completed": False, "rewarded": list(old)}
    d["owned_tools"], d["last_daily_date"], d["guide_seen"] = ["Bare Hands", "Slingshot"], "2026-12-01", ["village", "forest"]
    d["record"] = {a: 1 for a in gd.BIOME_ANIMALS["village"][:5]}
    d["stats"].update(tools_used=["Slingshot"], first_quest_claim_ts=1, crates_opened=1)
    d["stats"].pop("first_rare_ts", None)
    d["gems"] = 0
    out = app.hunters_path_maybe_complete(U)
    assert out["newly_done"] == [] and d["gems"] == 0 and d["money"] == 0            # nothing paid twice
    assert app.hunters_path_myths_allowed(U)                                         # they had Mythicals already: still do
    o = app.beginner_objective(U)
    assert o["step"]["key"] == "start_camp" and o["index"] == 7                      # still "7/12", not a step back
    assert "5,000" in o["hint"] and o["go"] == f"hunt:again:{U}"                     # can't pay for it yet: hunt
    d["money"] = 5000
    assert app.beginner_objective(U)["go"] == f"nav:idle:{U}"
    d["idle"].update(active=True, stacks=1, started_at=app.time.time(), haul=[])
    d["stats"]["first_rare_ts"] = 5                                                  # two steps at once, each paid once
    out = app.hunters_path_maybe_complete(U)
    assert [s["key"] for s, _ in out["newly_done"]] == ["start_camp", "first_rare"] and d["gems"] == 25
    assert not app.hunters_path_maybe_complete(U)["newly_done"] and d["gems"] == 25
    o = app.beginner_objective(U)
    assert o["step"]["key"] == "check_camp" and "15 minutes" in o["hint"] and o["go"] == f"hunt:again:{U}"
    d["idle"]["haul"] = ["Red Fox"]
    assert app.beginner_objective(U)["go"] == f"nav:idle:{U}"


def test_the_first_trip_of_an_account_takes_two_minutes_and_only_that_one():
    d = tt._mk_user(U, level=30, money=0)
    d.update(biome="village", travel=None, guide_seen=["village"], prestige=0)
    d.pop("first_trip_used", None)
    full = app.travel_time_min("village", "forest")
    assert full > 2
    assert "**2 min** away" in _text(app._travel_confirm_components(U, "forest")) and "first trip" in _text(app._travel_confirm_components(U, "forest"))
    opts = {o["value"]: o["description"] for o in app._biome_select_row(U)["components"][0]["options"]}
    assert "2 min away" in opts["forest"]
    assert app.start_travel(U, "forest")["mins"] == 2
    assert app.start_travel(U, "woods")["mins"] == 2                                  # changed their mind on the way
    d["travel"]["arrive_ts"] = 1
    assert app.travel_tick(U) == "woods"
    back = app.travel_time_min("woods", "village")
    assert app.trip_minutes(U, "village") == back and "first trip" not in _text(app._travel_confirm_components(U, "village"))
    app.apply_account_reset(U, prestige=True)
    assert not app.first_trip(U) and app.start_travel(U, "forest")["mins"] == full
    for old in ({"prestige": 1}, {"guide_seen": ["village", "forest"]}):              # had theirs before this existed
        d = tt._mk_user(U, level=30, money=0)
        d.update({"biome": "village", "travel": None, "prestige": 0, "guide_seen": ["village"], **old})
        d.pop("first_trip_used", None)
        assert not app.first_trip(U), old


def test_explore_mode_is_offered_once_after_ten_hunts():
    d = tt._mk_user(U, level=3, money=0)
    d.update(prestige=0, explore_mode=False, hunters_path={"completed": True}, onboarding={"completed": True})
    d.pop("explore", None)
    d.pop("feature_notes", None)
    d["stats"]["lifetime_hunts"] = 9
    assert app.next_feature_note(U, {}) is None
    d["stats"]["lifetime_hunts"] = 10
    assert app.next_feature_note(U, {"tip": "x"}) is None                            # one line at a time
    assert app.next_feature_note(U, {"hunters_path_result": {"newly_done": [1]}}) is None
    sent, real = [], app.send_v2_followup

    async def fake(interaction, comps, *, ephemeral=False):
        sent.append((comps, ephemeral))

    class Inter:
        class user:
            id = U
    app.send_v2_followup = fake
    try:
        for _ in range(5):
            run(app.maybe_send_hunt_tip(Inter, {"ok": True}))
            d["feature_notes"] = {k: 1 for k in d["feature_notes"]}                  # the ten-minute gap has passed
    finally:
        app.send_v2_followup = real
    assert len(sent) == 1 and sent[0][1] and _ids(sent[0][0]) == [f"explore:on:{U}"]
    assert "\n" not in _text(sent[0][0]).strip()                                     # one line
    for skip in ({"explore_mode": True}, {"prestige": 1}, {"stats": {"lifetime_hunts": 5000}}):
        d.update({"prestige": 0, "explore_mode": False, "stats": {"lifetime_hunts": 50}, "feature_notes": {}, **skip})
        assert app.next_feature_note(U, {}) is None, skip


def test_help_opens_on_start_here_and_every_command_is_still_reachable():
    d = tt._mk_user(U, level=2, money=0)
    d["hunters_path"] = {"completed": False, "rewarded": []}
    start = app.build_help_start_components(U)
    assert "Start here" in _text(start) and "6. **World:**" in _text(start) and "`/" not in _text(start)      # six things
    ids = _ids(start)
    assert ids[:7] == [f"{x}:{U}" for x in ("hunt:again", "nav:inv", "nav:shop", "nav:quests", "nav:daily", "nav:world", "nav:hpath")]
    assert f"help:all:{U}" in ids and f"help:cat:{U}" not in ids and f"help:cat:{U}" in str(app.build_help_components(U))
    d["hunters_path"] = {"completed": True}
    assert f"nav:hpath:{U}" not in _ids(app.build_help_start_components(U))
    everything = [n for n, _ in app._help_commands()]
    assert len(app.HELP_CATEGORIES) == 6
    for i, (name, _, cmds) in enumerate(app.HELP_CATEGORIES):
        txt = _text(app.build_help_start_components(U, i))
        for c in cmds:
            assert c in everything, c                                                # no typo, no command that's gone
            assert f"`/{c}`" in txt
        assert sum(len(b.get("content", "")) for b in app.build_help_start_components(U, i)[0]["components"]) < 900
    pages = "".join(_text(app.build_help_components(U, p)) for p in range(20))
    assert all(f"`/{n}`" in pages for n in everything)
    first = _text(app.build_help_components(U, 0))
    assert "`/bot" not in first and "`/inspect" not in first                         # staff commands come last
    with tr.Harness() as h:
        for cid, vals in ((f"help:cat:{U}", ["3"]), (f"help:all:{U}", []), (f"help:next:{U}", []), (f"help:start:{U}", [])):
            run(app._dispatch_component(tr.FakeInteraction(U, cid, vals)))
        seen = [_text(p) for p in h.panels]
    assert "Tribe & friends" in seen[0] and "Page 1/" in seen[1] and "Page 2/" in seen[2] and "Start here" in seen[3]


def test_camp_trophies_and_parties_are_introduced_once_and_one_at_a_time():
    d = tt._mk_user(U, level=1, money=0)

    def reset(**kw):
        d.update({"prestige": 0, "explore_mode": False, "level": 1, "stats": {"lifetime_hunts": 500}, "feature_notes": {},
                  "myth_items": {}, "hunters_path": {"completed": True}, "onboarding": {"completed": True}, **kw})
        d["idle"]["stacks"] = 0
    reset()
    got = []
    for lvl in range(1, 60):
        d["level"] = lvl
        n = app.next_feature_note(U, {})
        if n:
            got.append((n[0], lvl))
            assert "\n" not in n[2] and len(n[2]) < 190 and "nav:" in n[4]
            assert app.next_feature_note(U, {}) is None                              # the next one waits
            d["feature_notes"] = {k: 1 for k in d["feature_notes"]}
    assert got == [("camp", 5), ("trophies", 15), ("party", 20)]
    reset(level=22, stats={"lifetime_hunts": 50})                                    # several fit at once: still only one now
    assert app.next_feature_note(U, {}) and len(d["feature_notes"]) == 1 and app.next_feature_note(U, {}) is None
    reset(level=300)
    assert app.next_feature_note(U, {}) is None                                      # an old hand isn't told the basics
    reset(level=6)
    d["idle"]["stacks"] = 1
    assert app.next_feature_note(U, {}) is None                                      # already has a camp


def test_the_first_tools_are_described_in_plain_words():
    assert set(gd.ROLE_PLAIN) == set(gd.ROLE_INFO)
    for n, info in gd.TOOLS.items():
        words = gd.tool_shop_blurb(n)
        if info["tier"] <= gd.ROLE_PLAIN_MAX_TIER:
            assert "%" not in words and "spook" not in words and len(words) < 70, n
        else:
            assert words == gd.tool_role_info(n)["blurb"]
    tt._mk_user(U, level=3, money=0)
    assert gd.tool_shop_blurb("Slingshot") in _text(app.build_shop_components(U, "tools"))


def test_the_menu_shows_a_single_objective_and_the_full_list_is_behind_a_button():
    d = tt._mk_user(U, level=1, money=0)
    d["hunters_path"] = {"completed": False, "rewarded": []}
    comps = app.build_menu_components(U, "Tester")
    txt = _text(comps)
    assert txt.count("Do this now") == 1 and "Buy your first real tool" in txt
    assert "Discover 5 species" not in txt                       # the rest of the list is not on the menu
    labels = [b["label"] for b in _buttons(comps)]
    assert "Beginner Track" in labels
    full = _text(app.build_hunters_path_components(U))
    assert "Beginner Track" in full and "Discover 5 species" in full and "Hunter's Path" not in full
    d["hunters_path"]["completed"] = True
    assert "Beginner Track" not in [b.get("label") for b in _buttons(app.build_menu_components(U, "Tester"))]


def test_track_payouts_are_rebalanced_together_and_paid_once():
    steps = gd.HUNTERS_PATH_STEPS
    step_gems = sum(s["reward"].get("gems", 0) for s in steps)
    total = step_gems + gd.HUNTERS_PATH_REWARD_GEMS
    assert gd.HUNTERS_PATH_REWARD_GEMS == 80 and total == 150        # was 85 + 100 + the Rookie Chest's 50
    d = tt._mk_user(U, level=1, money=0)
    d["gems"] = 0
    d["hunters_path"] = {"completed": False, "rewarded": [s["key"] for s in steps]}
    d["rookie_chest_claimed"] = False
    app.hunters_path_maybe_complete(U)                               # (flags are live; force them all true)
    orig = app._hunters_path_done_flags
    app._hunters_path_done_flags = lambda uid: [True] * len(steps)
    try:
        r = app.hunters_path_maybe_complete(U)
        again = app.hunters_path_maybe_complete(U)
    finally:
        app._hunters_path_done_flags = orig
    assert r["all_done"] and not again["all_done"]
    assert d["gems"] == gd.HUNTERS_PATH_REWARD_GEMS
    assert d["crate_inv"].get("Rare Crate", 0) == 1 and d["rookie_chest_claimed"]
    assert {"Path Walker", "Rookie Hunter"} <= set(d["earned_titles"])


def test_a_player_who_already_took_the_old_rookie_chest_does_not_get_a_second_crate():
    d = tt._mk_user(U, level=1, money=0)
    d["gems"] = 0
    d["rookie_chest_claimed"] = True
    d["hunters_path"] = {"completed": False, "rewarded": [s["key"] for s in gd.HUNTERS_PATH_STEPS]}
    orig = app._hunters_path_done_flags
    app._hunters_path_done_flags = lambda uid: [True] * len(gd.HUNTERS_PATH_STEPS)
    try:
        app.hunters_path_maybe_complete(U)
    finally:
        app._hunters_path_done_flags = orig
    assert d["crate_inv"].get("Rare Crate", 0) == 0


def test_hunters_path_first_step_opens_the_tools_tab():
    step = gd.HUNTERS_PATH_STEPS[0]
    assert step["key"] == "buy_tool" and step["panel"] == "shop_tools"
    d = tt._mk_user(U, level=1, money=150)
    txt = _text(app.build_shop_components(U, "tools"))
    assert "Slingshot" in txt


def test_mythicals_are_not_held_back_forever_by_the_tutorial_path():
    d = tt._mk_user(U, level=1, money=150)
    d["hunters_path"] = {"completed": False, "rewarded": []}
    d["level"] = 5
    assert app.hunters_path_active(U) and not app.hunters_path_myths_allowed(U)
    d["level"] = app.HUNTERS_PATH_MYTH_LEVEL
    assert app.hunters_path_myths_allowed(U)


# ── the optional Coyote challenge ────────────────────────────────────────────

def test_the_coyote_fight_is_not_part_of_onboarding_any_more():
    d = _fresh_player()
    _click("hunt"); _click("sell"); _cid(f"shop:tool_buy_acc:Slingshot:{U}"); _click("pack", "scout")
    assert not d.get("fight") and not d["stats"].get("animal_fights_started")
    assert not d.get("_onb_danger_rewarded") and "Rookie Hunter" not in d["earned_titles"]


def test_the_coyote_challenge_is_optional_unlocked_later_and_pays_once():
    d = tt._mk_user(U, level=3, money=0)
    d["hunters_path"] = {"completed": False, "rewarded": []}
    assert app.beginner_challenge_status(U) == "locked"                 # needs the first tool + a hunt with it
    d["owned_tools"] = ["Bare Hands", "Slingshot"]
    assert app.beginner_challenge_status(U) == "locked"
    d["stats"]["tools_used"] = ["Slingshot"]
    assert app.beginner_challenge_status(U) == ""
    assert "Coyote Challenge" in [b["label"] for b in _buttons(app.build_hunters_path_components(U))]

    h = _cid(f"hpath:challenge:{U}")
    f = d["fight"]
    assert f["animal"] == gd.BEGINNER_CHALLENGE_ANIMAL and f["challenge"] and f["mhp"] < f["mhp_max"]
    assert app.beginner_challenge_status(U) == "busy"
    # win it through the real handler
    random.seed(3)
    for _ in range(25):
        if not d.get("fight"):
            break
        _cid(f"hunt:afight:attack:{app._fight_ref(d['fight'])}:{U}")
    if d.get("_onb_danger_rewarded"):                                   # the fight is winnable but not guaranteed
        assert d["money"] >= gd.BEGINNER_CHALLENGE_REWARD["money"]
        assert "Rookie Hunter" in d["earned_titles"] and d["healing_inv"].get("First Aid Kit", 0) == 1
    # the reward helper itself is strictly one-time
    d["_onb_danger_rewarded"] = False
    money = d["money"]
    assert app._grant_beginner_challenge_reward(U) and app._grant_beginner_challenge_reward(U) == ""
    assert d["money"] == money + gd.BEGINNER_CHALLENGE_REWARD["money"]
    assert app.beginner_challenge_status(U) == "claimed"


def test_the_challenge_cannot_be_started_by_a_stale_button_while_busy_or_hurt():
    d = tt._mk_user(U, level=3, money=0)
    d["hunters_path"] = {"completed": False, "rewarded": []}
    d["owned_tools"] = ["Bare Hands", "Slingshot"]
    d["stats"]["tools_used"] = ["Slingshot"]
    d["health"]["hp"] = 10
    d["health"]["last_regen_ts"] = app.time.time() + 10 ** 6
    assert app.beginner_challenge_status(U) == "hurt"
    _cid(f"hpath:challenge:{U}")
    assert not d.get("fight")


def test_a_player_stranded_in_the_old_forced_fight_is_routed_forward_and_paid_once():
    d = _new_player("danger")
    d["fight"] = None
    app._onb_after_scripted_danger(U, {"kind": "win"})
    first = d["healing_inv"].get("First Aid Kit", 0)
    assert first == 1 and d["onboarding"]["step"] == "upgrade"
    d["onboarding"].update(step="danger", completed=False)
    app._onb_after_scripted_danger(U, {"kind": "win"})
    assert d["healing_inv"].get("First Aid Kit", 0) == 1


# ── the tour lives elsewhere now ─────────────────────────────────────────────

def test_the_quick_tour_is_available_from_tutorial_not_onboarding():
    d = tt._mk_user(U, level=1, money=150)
    assert "onb:tour:0" in _text(app.build_tutorial_guide_components(U, 0))
    h = _click("tour", "1")
    assert "Quick tour · 2/4" in _text(h.panels[-1])
    pages = "\n".join(app._onb_tour_pages())
    assert "turns the bag into ◈ money and XP" not in pages and "XP the moment you catch" in pages
    d2 = _fresh_player()
    assert "Quick Tour" not in _text(app.build_onboarding_components(U))


def test_a_scratch_card_never_pays_nothing():
    tt._reset()
    d = tt._mk_user(U, level=100, money=0)
    d["scratch_pad"] = {"cells": [None] * gd.SCRATCH_PAD_GRID_SIZE, "revealed": [False] * gd.SCRATCH_PAD_GRID_SIZE, "found": 0}
    last = None
    for i in range(gd.SCRATCH_PAD_MAX_PICKS):
        last = app.reveal_scratch_pad_cell(U, i)
    assert last["kind"] == "done" and len(last["all_prizes"]) == 1
    assert d["money"] == int(app.SCRATCH_PAD_CONSOLATION_X * app.crate_value_scale(100))
    # a card that DID find something gets no extra consolation
    d["money"] = 0
    cells = [None] * gd.SCRATCH_PAD_GRID_SIZE
    cells[0] = {"type": "money", "amount": 1_000}
    d["scratch_pad"] = {"cells": cells, "revealed": [False] * gd.SCRATCH_PAD_GRID_SIZE, "found": 0}
    for i in range(gd.SCRATCH_PAD_MAX_PICKS):
        last = app.reveal_scratch_pad_cell(U, i)
    assert d["money"] == 1_000 and len(last["all_prizes"]) == 1


# ── first-hour screens: each one has a button to the next thing (2026-12-22) ─

def _ids(comps):
    return [b.get("custom_id", "") for b in _buttons(comps)]


def _track(d, step_key):
    """Put the player on one Beginner Track step."""
    keys = [s["key"] for s in gd.HUNTERS_PATH_STEPS]
    d["hunters_path"] = {"completed": False, "rewarded": keys[:keys.index(step_key)]}
    app._hunters_path_done_flags = lambda uid: [k in keys[:keys.index(step_key)] for k in keys]


def test_the_beginner_track_button_goes_where_the_step_happens():
    real = app._hunters_path_done_flags
    d = tt._mk_user(U, level=3, money=0)
    try:
        _track(d, "hunt_with_tool")
        assert f"hunt:again:{U}" in _ids(app.build_hunters_path_components(U))       # a hunt, not the menu
        _track(d, "open_crate")
        d["crate_inv"] = {}
        assert app.beginner_objective(U)["go"] == f"hunt:again:{U}"                  # nothing to open yet
        d["crate_inv"] = {"Common Crate": 1}
        assert app.beginner_objective(U)["go"] == f"crate:open_menu:{U}"
        _track(d, "travel")
        o = app.beginner_objective(U)
        assert "level 10" in o["hint"] and o["go"] == f"hunt:again:{U}"              # not possible yet: say so
        d["level"] = 10
        assert app.beginner_objective(U)["go"] == f"nav:world:{U}"
        for s in gd.HUNTERS_PATH_STEPS:
            _track(d, s["key"])
            o = app.beginner_objective(U)
            assert "`/" not in o["hint"] and len(o["hint"]) < 90, s["key"]           # short, and no command to go and type
    finally:
        app._hunters_path_done_flags = real


def test_finishing_a_step_hands_you_the_button_for_the_next_one():
    real, send = app._hunters_path_done_flags, app.send_v2_followup
    d = tt._mk_user(U, level=3, money=0)
    sent = []

    async def fake(interaction, comps, *, ephemeral=False):
        sent.append((comps, ephemeral))
    app.send_v2_followup = fake
    try:
        _track(d, "claim_daily")
        run(app._hunters_path_notify(object(), U, {"newly_done": [(gd.HUNTERS_PATH_STEPS[1], "x")], "all_done": False}))
    finally:
        app._hunters_path_done_flags, app.send_v2_followup = real, send
    assert sent[0][1] is True and _ids(sent[0][0]) == [f"nav:daily:{U}"]


def test_crates_can_be_opened_from_where_you_find_them():
    d = tt._mk_user(U, level=3, money=0)
    d["crate_inv"], cid = {}, f"crate:open_menu:{U}"
    assert cid not in _ids(app.build_inventory_components(U, "T", standalone=True)) + _ids(app.build_craft_components(U))
    res = {"ok": True, "tool": "Slingshot", "biome": "village", "biome_name": "Village", "catches": [], "xp": 1,
           "xp_needed": 10, "level": 3, "crate_drops": {"Common Crate": 1}}
    d["crate_inv"] = {"Common Crate": 1}
    for comps in (app.build_inventory_components(U, "T", standalone=True), app.build_craft_components(U),
                  app.build_hunt_components(U, res)):
        assert cid in _ids(comps)
    assert cid not in _ids(app.build_hunt_components(U, {**res, "crate_drops": {}}))  # only when one just dropped
    h = _cid(f"crate:open_menu:{U}")
    assert "Common Crate" in _text(h.panels)


def test_a_level_up_that_opens_a_region_says_so():
    d = tt._mk_user(U, level=10, money=0)
    d["owned_tools"], d["tool"] = ["Bare Hands"], "Bare Hands"
    note = app.region_unlock_note(U, 10, 1)
    assert "Forest" in note and "Power 2" in note
    d["owned_tools"].append("Slingshot")
    assert "Tier" not in app.region_unlock_note(U, 10, 1)
    assert app.region_unlock_note(U, 11, 1) == "" and app.region_unlock_note(U, 9, 3) == ""
    assert "Forest" in app.region_unlock_note(U, 12, 5)                              # several levels at once


def test_ammo_is_only_mentioned_for_tools_that_use_it():
    d = tt._mk_user(U, level=3, money=0)
    d["tool"], d["equipped_ammo"] = "Slingshot", None
    assert "No ammo" not in _text(app.build_menu_components(U, "T"))
    d["tool"] = "Shortbow"
    assert "No ammo" in _text(app.build_menu_components(U, "T"))
    app._ammo_shop_page.pop(U, None)
    assert "## Arrows" in _text(app.build_shop_components(U, "ammo"))                # opens on your own tool's ammo
    app._tool_shop_page[U] = [n for n, _t in app.get_all_tools_sorted()].index("Shortbow") // app.SHOP_PER_PAGE
    assert "needs **Arrows**" in _text(app.build_shop_components(U, "tools"))        # said before you buy


def test_no_text_sends_players_to_a_command_that_does_not_exist():
    src = open(app.__file__, encoding="utf-8").read()
    assert "Equip it with /title" not in src and "Use `/id` to get" not in src


def test_the_inventory_shows_sell_all_first_and_every_animal_is_one_press_away():
    d = tt._mk_user(U, level=50, money=0)
    animals = sorted({a for b in gd.BIOME_ANIMALS.values() for a in b})
    d["inv"] = [a for a in animals for _ in range(3)]
    comps = app.build_inventory_components(U, "T", standalone=True)[0]["components"]
    assert comps[1]["components"][0]["custom_id"] == f"hunt:sell_all:{U}"                      # right under the header
    assert f"nav:invall:{U}" in _ids([{"type": 17, "components": comps}])
    shown = _md([{"type": 17, "components": comps}])
    assert max(sum(a in ln for a in animals) for ln in shown.split("\n")) >= 2 and len(shown) < 4000
    seen, page = "", 0
    while True:
        panel = app.build_inventory_all_components(U, page)
        assert len(_md(panel)) < 4000
        seen += _md(panel)
        prev, nxt = panel[0]["components"][1]["components"][:2]
        assert prev["disabled"] is (page == 0)
        if nxt["disabled"]:
            break
        page += 1
    assert page > 0 and all(f"{a} ×3" in seen for a in animals)
    assert _md(app.build_inventory_all_components(U, 999)) == _md(app.build_inventory_all_components(U, page))
    d["inv"] = animals[:1]
    assert f"nav:invall:{U}" not in _ids(app.build_inventory_components(U, "T", standalone=True))


def test_the_shop_shows_four_tools_or_items_per_page_and_pages_stop_at_both_ends():
    tt._mk_user(U, level=50, money=10 ** 9)
    app._item_shop_page.pop(U, None)

    def press(sub):
        with tr.Harness():
            run(app._dispatch_component(tr.FakeInteraction(U, f"shop:{sub}:{U}")))

    def names(tab):
        panel = app.build_shop_components(U, tab)
        assert len(_md(panel)) < 4000
        buys = ["D100" if c["accessory"]["custom_id"].startswith("d100:") else c["accessory"]["custom_id"].split(":")[2] for c in panel[0]["components"] if c["type"] == 9]
        assert 0 < len(buys) <= app.SHOP_PER_PAGE
        return buys

    everything = [*gd.ITEM_GOLD_SHOP, *gd.ITEM_GEM_SHOP, "D100"]
    got = names("items")
    press("item_prev")
    assert names("items") == got                                                   # already on the first page
    for _ in range((len(everything) - 1) // app.SHOP_PER_PAGE):
        press("item_next")
        got += names("items")
    press("item_next")
    assert names("items") == got[-len(names("items")):]                            # and no page after the last one
    assert got == everything                                                       # nothing is lost, and the last page is the end
    for _ in range(9):
        press("item_prev")
    assert names("items") == everything[:app.SHOP_PER_PAGE]
    assert all(len(app._SHOP_ITEM_SHORT[n]) <= 50 for n in everything)
    app._tool_shop_page[U] = 0
    tools = []
    for page in range((len(gd.TOOLS) - 1) // app.SHOP_PER_PAGE + 1):
        app._tool_shop_page[U] = page
        tools += names("tools")
    assert sorted(tools) == sorted(gd.TOOLS)
    app._onb_focus_tool_page(U)
    assert app.ONBOARDING_TOOL in names("tools")


def _all_tests():
    return sorted(n for n in globals() if n.startswith("test_"))


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tt._ensure_db())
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
    print()
    try:
        run(tt.backend.close_databases())
    except Exception:
        pass
    if failed:
        print(f"{failed} FAILED")
        sys.exit(1)
    print(f"all {len(_all_tests())} tests passed")
    sys.exit(0)
