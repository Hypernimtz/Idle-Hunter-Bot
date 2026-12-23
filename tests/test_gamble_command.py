"""
/gamble as one command: game buttons, bets with a tap, "Play again" that keeps the bet. Same odds and limits.

Runs without pytest:  python tests/test_gamble_command.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_races as tr            # noqa: E402
import test_tribe_command as tc    # noqa: E402
from test_market_command import modal   # noqa: E402
import app                         # noqa: E402

run, ids, text, walk, check_caps, press = tr.run, tc.ids, tc.text, tc.walk, tc.check_caps, tc.press
U = "300000000000000601"
CODES = [i[2] for i in app.GAMBLE_INFO.values()]
PLAY = {"cf": ["heads", "tails"], "slots": ["spin"], "rl": ["red", "black", "green"], "rps": ["rock", "paper", "scissors"],
        "dice": ["low", "seven", "high"], "hl": ["draw"], "bj": ["deal"]}
GAME = {i[2]: g for g, i in app.GAMBLE_INFO.items()}


def _setup(**k):
    tr._reset()
    app._bj_state.clear()
    return tr._mk_user(U, **{"money": 100_000, "level": 30, **k})


def buttons(p):
    return {c["custom_id"]: c for c in walk(p) if c["type"] == 2}


def _quick(p, code):
    return [int(i.split(":")[3]) for i in ids(p) if i.startswith(f"gamble:{code}:q:")]


def test_there_is_one_command_with_an_optional_game():
    c = {c.name: c for c in app.bot.tree.get_commands()}["gamble"]
    assert not hasattr(c, "commands") and len(c.description) < 60
    assert [p.name for p in c.parameters] == ["game"] and not c.parameters[0].required
    assert {ch.value for ch in c.parameters[0].choices} == set(app.GAMBLE_GAMES) == set(app.GAMBLE_INFO)
    _setup()
    for game in ("",) + app.GAMBLE_GAMES:
        seen = []
        with tr.Harness():
            async def follow(interaction, comps, *, ephemeral=False):
                seen.append(comps)
            app.send_v2_followup = follow
            run(app.gamble_cmd.callback(tr.FakeInteraction(U, "x"), game=game))
        check_caps(seen[0])
        want = f"gamble:{app.GAMBLE_INFO[game][2]}:setbet:{U}" if game else f"gamble:warn:{U}"
        assert want in ids(seen[0]), game


def test_every_game_is_one_tap_from_the_hub_and_the_warning_is_still_there():
    _setup()
    hub = app.build_gamble_menu(U)
    for g, info in app.GAMBLE_INFO.items():
        assert f"gamble:menu:{g}:{U}" in ids(hub)
        p, _ = press(U, f"gamble:menu:{g}:{U}")
        assert {f"gamble:{info[2]}:{x}:{U}" for x in PLAY[info[2]]} <= set(ids(p)) and f"gamble:back:{U}" in ids(p)
        old, _ = press(U, f"gamble:game_select:{U}", [g])           # the menu on old messages
        assert ids(old) == ids(p)
    p, _ = press(U, f"gamble:warn:{U}")
    assert "begambleaware.org" in text(p)
    p, _ = press(U, f"gamble:slots:chances:{U}")
    assert "Triple" in text(p) and f"gamble:menu:slots:{U}" in ids(p)


def test_a_bet_is_one_tap_and_stays_for_the_next_round():
    d = _setup()
    for code in CODES:
        d["money"], d["last_gamble"] = 100_000, 0
        d.pop(app._BET_KEYS[code], None)
        d.pop("_last_bet", None)
        p = app.gamble_game_panel(U, GAME[code])
        assert "Choose your bet" in text(p)
        assert all(buttons(p)[f"gamble:{code}:{x}:{U}"]["disabled"] for x in PLAY[code]), code
        q = _quick(p, code)
        assert q == sorted(q) and len(q) == 3 and q[-1] == min(100_000, app.gamble_max_bet(U))
        p, _ = press(U, f"gamble:{code}:q:{q[0]}:{U}")
        assert d[app._BET_KEYS[code]] == q[0] and d["money"] == 100_000     # choosing takes nothing
        assert not any(buttons(p)[f"gamble:{code}:{x}:{U}"].get("disabled") for x in PLAY[code]), code
        p, _ = press(U, f"gamble:{code}:{PLAY[code][0]}:{U}")
        if code == "hl":
            d["last_gamble"] = 0
            p, _ = press(U, f"gamble:hl:hi:{U}")
        if code == "bj":
            hid, d["last_gamble"] = app._bj_state[U]["hid"], 0
            if not app._bj_state[U]["done"]:
                p, _ = press(U, f"gamble:bj:stand:{hid}:{U}")
        assert d[app._BET_KEYS[code]] == q[0]
        again = [b for b in buttons(p).values() if b["label"].startswith("Play again")]
        assert len(again) == 1 and again[0]["style"] == 3 and len(again[0]["label"]) <= 20, (code, again)
        assert again[0]["custom_id"].startswith(f"gamble:{code}:{PLAY[code][0]}")


def test_a_new_game_starts_with_the_last_bet_you_used():
    d = _setup()
    press(U, f"gamble:cf:q:700:{U}")
    app.gamble_game_panel(U, "dice")
    assert d["_dice_bet"] == 700
    press(U, f"gamble:dice:q:50:{U}")
    app.gamble_game_panel(U, "coinflip")
    assert d["_cf_bet"] == 700                                       # a game keeps its own
    app.gamble_game_panel(U, "slots")
    assert not d.get("_slots_bet")                                   # under the slots minimum: choose one


def test_no_button_or_form_gets_past_the_limits():
    d = _setup(money=10 ** 9)
    cap = app.gamble_max_bet(U)
    for code in CODES:
        for bad in (cap + 1, 10 ** 9, 0):
            press(U, f"gamble:{code}:q:{bad}:{U}")
            assert not d.get(app._BET_KEYS[code]), (code, bad)
    press(U, f"gamble:slots:q:{app._slots_min_bet() - 1}:{U}")
    assert not d.get("_slots_bet")
    d["money"] = 300
    press(U, f"gamble:cf:q:301:{U}")
    assert not d.get("_cf_bet")
    # a bet that got too high later: the buttons are off, and a click on an old one is refused by the game itself
    d.update(money=10 ** 9, _cf_bet=cap * 5, last_gamble=0)
    p = app.gamble_game_panel(U, "coinflip")
    assert buttons(p)[f"gamble:cf:heads:{U}"]["disabled"] and "highest bet" in text(p)
    press(U, f"gamble:cf:heads:{U}")
    assert d["money"] == 10 ** 9


def test_the_form_sets_any_bet_and_explains_mistakes():
    d = _setup()
    for code in CODES:
        m, p = modal(U, f"gamble:{code}:setbet:{U}", bet_input="1.2K")
        assert d[app._BET_KEYS[code]] == 1200 and "1,200" in text(p), code
    with tr.Harness() as h:
        async def go(v):
            m = app.SetBetModal(U, "slots")
            m.bet_input._value = v
            await m.on_submit(tr.FakeInteraction(U, "x"))
        for v in ("abc", "5", "1B", "0"):
            run(go(v))
    assert len(h.ephemerals) == 4 and d["_slots_bet"] == 1200


def test_out_of_money_is_not_a_dead_end():
    d = _setup(money=0)
    for g, info in app.GAMBLE_INFO.items():
        p = app.gamble_game_panel(U, g)
        check_caps(p)
        assert f"hunt:again:{U}" in ids(p) and "Go hunting" in text(p), g
    d["money"] = 1
    p = app.gamble_game_panel(U, "coinflip")
    assert _quick(p, "cf") == [1]
    d.update(money=400, _cf_bet=500)
    assert "too low" in text(app.gamble_game_panel(U, "coinflip"))


def test_a_blackjack_hand_is_never_lost_by_changing_the_bet():
    d = _setup(_bj_bet=1000)
    app._bj_state[U] = {"hid": "h", "bet": 1000, "deck": ["2♠"] * 9, "player": ["10♠", "7♠"], "dealer": ["10♥", "9♥"], "done": False}
    press(U, f"gamble:bj:q:50:{U}")
    assert app._bj_state[U]["hid"] == "h" and d["_bj_bet"] == 1000
    p, _ = press(U, f"gamble:menu:blackjack:{U}")
    assert f"gamble:bj:hit:h:{U}" in ids(p)
    p, _ = press(U, f"gamble:bj:stand:h:{U}")
    assert f"gamble:bj:deal:{U}" in ids(p) and "1,000" in text(p)
    assert app._cid_opens_modal(["gamble", "bj", "setbet", U], []) and not app._cid_opens_modal(["gamble", "bj", "deal", U], [])


def test_choosing_a_bet_is_not_slowed_down_but_playing_is():
    import time
    d = _setup(_cf_bet=100, last_gamble=time.time())
    press(U, f"gamble:cf:q:200:{U}")
    assert d["_cf_bet"] == 200
    money = d["money"]
    press(U, f"gamble:cf:heads:{U}")
    assert d["money"] == money
    d["last_gamble"] = 0
    with tr.Harness():
        run(tr._double_click(U, f"gamble:cf:heads:{U}"))
    assert abs(d["money"] - money) == 200                            # one round, not two


def test_all_screens_fit_with_huge_numbers():
    d = _setup(money=987_654_321_987_654, level=900_000)
    top = app._bet_top(U)
    for k in app._BET_KEYS.values():
        d[k] = top
    d["_hl_n"] = 7
    r = {"bet": top, "payout": top * 2}
    for p in ([app.gamble_game_panel(U, g) for g in app.GAMBLE_INFO] + [app.build_gamble_menu(U),
              app.build_coinflip_panel(U, "result", {"won": True, "flip": "heads", "pick": "heads", **r}),
              app.build_slots_panel(U, "result", {"reels": ["Rabbit"] * 3, "kind": "triple", **r}),
              app.build_roulette_panel(U, "result", {"color": "red", "pick": "green", "won": False, **r}),
              app.build_dice_panel(U, "result", {"dice": (3, 4), "pick": "seven", "won": True, **r}),
              app.build_rps_panel(U, "result", {"pick": "scissors", "bot_pick": "rock", "outcome": "lose", **r})]):
        check_caps(p)
        for row in (c for c in walk(p) if c["type"] == 1):
            assert len(row["components"]) < 3 or all(len(b["label"]) <= 20 for b in row["components"]), row


if __name__ == "__main__":
    tc.main(globals())
