"""
What the test players hit: the question before a big bet, the tutorial shop, plain words, plain tool numbers.

Runs without pytest:  python tests/test_newuser_words.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_races as tr            # noqa: E402
import test_tribe_command as tc    # noqa: E402
import app                         # noqa: E402

run, ids, text, walk, check_caps, press = tr.run, tc.ids, tc.text, tc.walk, tc.check_caps, tc.press
U, V = "300000000000000701", "300000000000000702"
PLAY = {"cf": "heads", "slots": "spin", "rl": "red", "rps": "rock", "dice": "low", "hl": "draw", "bj": "deal"}


def _setup(**k):
    tr._reset()
    for m in (app._bj_state, app._big_bet_ok, app._big_bet_ask):
        m.clear()
    return tr._mk_user(U, **{"money": 1000, "level": 5, **k})


def _find(p, start):
    return next((i for i in ids(p) if i.startswith(start)), None)


def _yes(p, code):
    return _find(p, f"gamble:{code}:yes:")


# ── B1: the question before a big bet ──
def test_half_your_money_or_more_is_asked_in_every_game_and_takes_nothing():
    for code, pick in PLAY.items():
        d = _setup(**{app._BET_KEYS[code]: 500})
        p, _ = press(U, f"gamble:{code}:{pick}:{U}")
        assert _yes(p, code) and f"gamble:{code}:no:{U}" in ids(p), code
        assert "Bet ◈ 500?" in text(p) and "50% of your money" in text(p) and d["money"] == 1000, code
        p, _ = press(U, f"gamble:{code}:no:{U}")
        assert f"gamble:{code}:setbet:{U}" in ids(p) and d["money"] == 1000 and U not in app._big_bet_ok, code
        d = _setup(**{app._BET_KEYS[code]: 499})
        p, _ = press(U, f"gamble:{code}:{pick}:{U}")
        assert not _yes(p, code), code                                    # under half: played at once


def test_a_yes_plays_once_and_keeps_quiet_for_ten_minutes():
    import time
    for code, pick in PLAY.items():
        d = _setup(**{app._BET_KEYS[code]: 1000})
        p, _ = press(U, f"gamble:{code}:{pick}:{U}")
        assert "all your money" in text(p)
        yes = _yes(p, code)
        press(U, yes)
        after, state = d["money"], dict(app._bj_state.get(U) or {})
        if code == "hl":
            assert d.get("_hl_n") and after == 1000
            d["last_gamble"] = 0
            p, _ = press(U, f"gamble:hl:hi:{U}")
            assert not _yes(p, "hl")                                      # asked before the card, not again after it
        d["last_gamble"] = 0
        after = d["money"]
        _, msgs = press(U, yes)                                           # the old question again
        assert d["money"] == after and "closed" in msgs[0], code
        if state:
            assert app._bj_state[U]["hid"] == state["hid"]
        app._bj_state.clear()
        d.update(money=1000, last_gamble=0)
        p, _ = press(U, f"gamble:{code}:{pick}:{U}")
        assert not _yes(p, code), code
        app._bj_state.clear()
        app._big_bet_ok[U] = time.time() - 1
        d.update(money=1000, last_gamble=0)
        p, _ = press(U, f"gamble:{code}:{pick}:{U}")
        assert _yes(p, code), code                                        # ten minutes later it asks again


def test_a_double_click_never_bets_twice():
    real, app.GAMBLE_COOLDOWN = app.GAMBLE_COOLDOWN, 0                    # even without the cooldown
    try:
        for code in ("cf", "rl", "dice", "slots", "rps"):
            d = _setup(**{app._BET_KEYS[code]: 600})
            seen, spend = [], app.spend_money
            app.spend_money = lambda u, a, s, *x: (seen.append(a), spend(u, a, s, *x))[1]
            try:
                with tr.Harness() as h:
                    run(tr._double_click(U, f"gamble:{code}:{PLAY[code]}:{U}"))
                assert not seen and d["money"] == 1000 and _yes(h.panels[0], code) == _yes(h.panels[-1], code)
                with tr.Harness() as h:
                    run(tr._double_click(U, _yes(h.panels[0], code) if h.panels else f"gamble:{code}:yes:{app._big_bet_ask[U]['id']}:{U}"))
            finally:
                app.spend_money = spend
            assert seen == [600] and len(h.panels) == 1 and "closed" in h.ephemerals[0], (code, seen)
    finally:
        app.GAMBLE_COOLDOWN = real


def test_the_yes_only_counts_for_what_the_question_showed():
    def ask(**k):
        d = _setup(_cf_bet=500, **k)
        p, _ = press(U, f"gamble:cf:heads:{U}")
        return d, _yes(p, "cf")
    d, yes = ask()
    d["money"] = 800                                                      # poorer now: 62%, so it asks again
    p, _ = press(U, yes)
    assert d["money"] == 800 and "62% of your money" in text(p) and _yes(p, "cf") != yes
    d, yes = ask()
    d["money"] = 400                                                      # not enough any more
    p, _ = press(U, yes)
    assert d["money"] == 400 and "too low" in text(p) and U not in app._big_bet_ok
    d, yes = ask()
    d["_cf_bet"] = 900                                                    # the bet was changed on another panel
    p, _ = press(U, yes)
    assert d["money"] == 1000 and "900" in text(p) and U not in app._big_bet_ok
    d, yes = ask()
    press(U, yes.replace(":cf:", ":dice:"))                               # another game's button
    assert d["money"] == 1000
    app._big_bet_ask.clear()                                              # after a restart
    _, msgs = press(U, yes)
    assert d["money"] == 1000 and "closed" in msgs[0]
    d, yes = ask()
    d["money"] = 10_000                                                   # richer: the yes is still good
    press(U, yes)
    assert d["money"] in (9500, 10_500)


def test_nobody_else_can_answer_and_the_lock_checks_again():
    d = _setup(_cf_bet=500)
    v = tr._mk_user(V, money=1000)
    p, _ = press(U, f"gamble:cf:heads:{U}")
    press(V, _yes(p, "cf"))
    assert d["money"] == 1000 == v["money"] and app._big_bet_ask[U] and not app._big_bet_ok

    async def slow(cid, **change):                                        # something else moves the money while the click waits
        lock = app.backend.get_user_lock(U)
        await lock.acquire()
        t = tr.asyncio.ensure_future(tr._click(U, cid))
        await tr.asyncio.sleep(0.05)
        d.update(change)
        lock.release()
        await t
    for change, word in (({"money": 150}, "balance changed"), ({"money": 50}, "Not enough"), ({"_cf_bet": 90}, "bet changed"),
                         ({"level": 1, "_cf_bet": 10 ** 7}, "bet changed")):
        d.update(money=1000, _cf_bet=100, last_gamble=0)
        if word == "Not enough":
            app._big_bet_ok[U] = 10 ** 12
        with tr.Harness() as h:
            run(slow(f"gamble:cf:heads:{U}", **change))
        assert d["money"] == change.get("money", 1000) and word in h.ephemerals[0], (word, h.ephemerals)
        app._big_bet_ok.clear()
    d.update(money=10 ** 9, _cf_bet=10 ** 8)
    assert "bet limit" in app._take_bet(U, "cf", 10 ** 8, "x") and d["money"] == 10 ** 9


# ── B2: the tutorial shop ──
def _labels(p):
    return [c["label"] for c in walk(p) if c["type"] == 2]


def test_the_tutorial_shop_is_one_tool_and_skip_is_always_last():
    for step in ("intro", "sell", "upgrade"):
        d = _setup(money=600, inv=["Rabbit"], onboarding={"version": 2, "completed": False, "step": step, "starter_pack": None})
        p = app.build_onboarding_components(U)
        check_caps(p)
        assert _labels(p)[-1] == "Skip Tutorial" and len(_labels(p)) == 2, step
    for tab in ("boosts", "tools", "ammo", "healing", "items", "vehicles"):       # an old shop screen can't lead away from it
        p = app.build_shop_components(U, tab)
        assert _labels(p) == ["Buy Slingshot", "Skip Tutorial"] and not any(c["type"] == 3 for c in walk(p))
    p, _ = press(U, f"shop:tool_buy_acc:Slingshot:{U}")
    assert d["tool"] == "Slingshot" and d["money"] == 600 - app._onb_tool_price(U) and "onb:pack" in str(ids(p))
    d.update(onboarding={"version": 2, "completed": False, "step": "upgrade", "starter_pack": None})
    assert "Buy Slingshot" not in _labels(app.build_shop_components(U, "tools"))   # owned already: the normal shop
    d.update(owned_tools=["Bare Hands"], money=100, _onb_topup=10 ** 6)
    p = app.build_shop_components(U, "tools")
    assert next(c for c in walk(p) if c.get("label") == "Buy Slingshot")["disabled"] and "more" in text(p)


# ── B3: words a beginner knows ──
HARD = r"—|–|\b(loop|edge|flavou?r|equal in strength|spook\w*|ambush\w*|lighter|haul|station|modest|speciality|bolted|cryptid|tier|all-rounder)\b"


def _beginner_screens():
    d = _setup(money=600, level=1, hunters_path={"completed": False, "rewarded": []})
    out = {}
    for step in ("intro", "sell", "upgrade", "pack", "done"):
        d["onboarding"] = {"version": 2, "completed": step == "done", "step": step, "starter_pack": "scout" if step == "done" else None}
        d["inv"] = ["Cottontail Rabbit"] if step == "sell" else []
        if step == "pack":
            d.update(owned_tools=["Bare Hands", "Slingshot"], tool="Slingshot")
        out[step] = app.build_onboarding_components(U)
    out["hunt"] = app.build_hunt_components(U, app.run_hunt(U, guided=True))
    d["hunt_cd"] = 0
    out["first hunt"] = app.build_hunt_components(U, app.run_hunt(U, guided=True), onboarding=True)
    for tab in ("tools", "ammo", "healing", "vehicles"):
        out["shop " + tab] = app.build_shop_components(U, tab)
    out.update(equip=app.build_equip_components(U), camp=app.build_idle_components(U), camp_how=app.build_camp_how_components(U),
               daily=app.build_daily_components(U), quests=app.build_quests_components(U), track=app.build_hunters_path_components(U),
               menu=app.build_menu_components(U, "Lea"))
    d["last_daily_date"] = app.today_utc()
    out["claimed"] = app.build_daily_components(U, True, "money", 500, 1)
    for i in range(len(app.TUTORIAL_GUIDE)):
        out[f"topic {i}"] = app.build_tutorial_guide_components(U, i)
    for i in range(4):
        out[f"tour {i}"] = app.build_tour_components(U, i)
    d["idle"].update(stacks=1, active=True)
    out["camp running"] = app.build_idle_components(U)
    app._start_beginner_challenge(U)
    out["fight"] = app.build_animal_fight_components(U, intro=True)
    for kind in ("win", "ko", "escape"):
        o = {"kind": kind, "animal": "Western Coyote", "hp": 40, "sell_value": 5, "xp": 5, "hurt": 4, "rookie_save": True}
        out["fight " + kind] = app.build_animal_fight_outcome_components(U, o)
    return out


def test_the_first_screens_have_no_hard_words_and_no_long_dashes():
    import re
    bad = []
    for name, p in _beginner_screens().items():
        check_caps(p)
        words = text(p) + " ".join(str(c.get("label", "")) for c in walk(p))
        bad += [(name, words[max(0, m.start() - 60):m.end() + 40]) for m in re.finditer(HARD, words, re.I)]
    assert not bad, bad


def test_every_line_of_a_fight_and_every_region_rule_is_plain():
    import re
    import game_data as gd
    said = [t["hint"] for t in gd.FIGHT_TELLS.values()] + [gd.FIGHT_BLUR_HINT] + list(app._ANIMAL_BONUS_BLURB.values())
    said += [r["blurb"] + r.get("fight_blurb", "") for r in gd.BIOME_RULES.values()] + [f'{s["label"]} {s["hint"]}' for s in gd.HUNTERS_PATH_STEPS]
    said += [p["blurb"] for p in gd.STARTER_PACKS.values()]
    for a in ("attack", "power", "defend", "dodge"):
        for m in gd.FIGHT_TELLS:
            said += [app._fight_hit_line(a, m, 5), app._fight_taken_line("x", a, m, 5), app._fight_taken_line("x", a, m, 0)]
    for s in said:
        assert not re.search(HARD + r"|\bsaps?\b", s, re.I), s


# ── B4: one plain line of numbers per tool ──
def test_a_tool_shows_the_same_numbers_before_and_after_buying():
    import game_data as gd
    assert gd.tool_stats("Spear") == "Luck +3%, XP +3%, Power 4 of 20"
    assert gd.tool_stats("Longbow").endswith("Power 6 of 20, 2 animals a hunt")
    d = _setup(money=10 ** 12, gems=10 ** 6, level=1000, prestige=50)
    for name in gd.TOOLS:
        line = gd.tool_stats(name)
        app._tool_shop_page[U] = [n for n, _ in app.get_all_tools_sorted()].index(name) // app.SHOP_PER_PAGE
        d["owned_tools"], d["tool"] = ["Bare Hands"], "Bare Hands"
        before = app.build_shop_components(U, "tools")
        d["owned_tools"], d["tool"] = ["Bare Hands", name], name
        after = app.build_shop_components(U, "tools")
        check_caps(before), check_caps(after)
        assert line in text(before) and line in text(after) and line in text(app.build_equip_components(U)), name
        assert line in str(app._info_render_tool(name)), name


def test_a_tool_is_praised_last_and_nothing_says_tier():
    import re
    import game_data as gd
    for role, words in {**gd.ROLE_PLAIN, **{k: v["blurb"] for k, v in gd.ROLE_INFO.items()}}.items():
        assert not re.search(r"weaker|lighter|spook|ambush|worse", words, re.I) and not words.rstrip(".").endswith("-25%"), role
    d = _setup(level=60, tool="Slingshot", owned_tools=["Bare Hands", "Slingshot"], biome="small_desert")
    need = gd.BIOME_TOOL_TIER["small_desert"]
    d["hunt_cd"] = 0
    said = [text(app.build_world_components(U)), text(app._travel_confirm_components(U, "small_desert")), app.idle_can_camp(U, "small_desert")[1],
            app._ex_shot_block(U)[1] if hasattr(app, "_ex_shot_block") else ""]
    assert all("tier" not in s.lower() for s in said) and all(f"Power {need}" in s or f"Power **{need}" in s for s in said[1:3]), said


# ── B5: nothing they can't use yet ──
def _as_theme(key, fn):
    real, t = app.current_theme, next(t for t in app.ED.DAILY_THEMES.values() if t["key"] == key)
    app.current_theme = lambda: t
    try:
        return fn()
    finally:
        app.current_theme = real


def test_a_beginner_is_not_told_about_what_opens_later():
    d = _setup(level=1, money=600)
    tips = " ".join(app.tips_for(U))
    assert "prestige" not in tips and "ammo" not in tips.lower() and "/camp" not in tips and len(app.tips_for(U)) >= 10
    friends, goals = app.build_menu_topic_components(U, "friends"), app.build_menu_topic_components(U, "goals")
    assert f"nav:fight:{U}" not in ids(friends) and f"nav:prestige:{U}" not in ids(goals)
    assert "Prestige:" not in app._howto_daily(U) and "level 5" in text(app.build_fight_hub(U))
    d.update(level=950, tool="Longbow", money=10 ** 7)
    tips = " ".join(app.tips_for(U))
    assert "/prestige" in tips and "ammo" in tips and "/camp" in tips
    friends, goals = app.build_menu_topic_components(U, "friends"), app.build_menu_topic_components(U, "goals")
    assert f"nav:fight:{U}" in ids(friends) and f"nav:prestige:{U}" in ids(goals)
    d.update(level=3, prestige=1)
    assert f"nav:prestige:{U}" in ids(app.build_menu_topic_components(U, "goals"))      # they know it already


def test_the_craft_theme_waits_for_shards_and_every_day_has_a_working_menu():
    d = _setup(level=1)
    menu = lambda: app.build_menu_components(U, "Lea")
    assert "Workshop" not in text(_as_theme("workshop", menu)) and "Explorer" not in text(_as_theme("explorer", menu))
    d["shards"] = {"common": 1}
    assert "Workshop" in text(_as_theme("workshop", menu))
    for t in app.ED.DAILY_THEMES.values():
        for d["level"] in (1, 60):
            check_caps(_as_theme(t["key"], menu))


def test_the_daily_says_when_the_new_day_starts():
    _setup(last_daily_date=app.today_utc())
    assert f"(new day at <t:{app.next_midnight_ts()}:t>)" in text(app.build_daily_components(U))


# ── B6: the beginner goals ──
def test_the_beginner_goals_say_any_order_and_what_the_numbers_mean():
    d = _setup(level=1, tool="Slingshot", owned_tools=["Bare Hands", "Slingshot"], hunters_path={"completed": False, "rewarded": []})
    d["stats"]["first_quest_claim_ts"] = 1                                      # goal 4 before goals 2 and 3
    track, menu = text(app.build_hunters_path_components(U)), text(app.build_menu_components(U, "Lea"))
    assert "any order" in track and "in order" not in track and "2 of 12 goals finished" in track
    assert "You finished 2 of 12 beginner goals" in menu and "(2/12)" not in menu
    assert app.beginner_objective(U)["step"]["key"] == "hunt_with_tool"
    assert app.hunters_path_maybe_complete(U)["newly_done"][1][0]["key"] == "complete_quest"      # and any order pays


# ── B7: from the veteran player ──
def test_rewards_limits_and_the_long_goal_are_named_for_what_they_are():
    d = _setup(level=12, hunters_path={"completed": False, "rewarded": []}, owned_tools=["Bare Hands"], tool="Bare Hands")
    menu = text(app.build_menu_components(U, "Lea"))
    assert "Buy your first real tool" in menu and "Reward: " in menu and "10 gems" in menu and "Long goal" not in menu
    assert "Bet limit" in text(app.build_gamble_menu(U)) and "ighest bet" not in text(app.build_gamble_menu(U))
    goals = text(app.build_menu_topic_components(U, "goals"))
    assert "Prestige** at level 1,000" in goals and "You are level 12" in goals
    for t in ("gear", "friends", "games", "me"):
        assert "Long goal" not in text(app.build_menu_topic_components(U, t))
    d["level"] = 1000
    assert "Long goal" not in text(app.build_menu_topic_components(U, "goals"))


if __name__ == "__main__":
    tc.main(globals())
