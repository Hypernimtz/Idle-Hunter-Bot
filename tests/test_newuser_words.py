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
    assert "max bet" in app._take_bet(U, "cf", 10 ** 8, "x") and d["money"] == 10 ** 9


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


if __name__ == "__main__":
    tc.main(globals())
