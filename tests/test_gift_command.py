"""
/gift: only a name is needed; money or gems, amount and message can be chosen with buttons. Every limit stays.

Runs without pytest:  python tests/test_gift_command.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_races as tr            # noqa: E402
import test_tribe_command as tc    # noqa: E402
import test_fight_command as tf    # noqa: E402
from test_market_command import modal   # noqa: E402
import app                         # noqa: E402

run, ids, text, check_caps = tr.run, tc.ids, tc.text, tc.check_caps
S, B, NEW = "300000000000000801", "300000000000000802", "300000000000000803"


def _setup(**k):
    tr._reset()
    app.gift_cache.clear()
    tr._mk_user(S, **{"level": 300, "joined_date": "2020-01-01", "money": 10 ** 9, "gems": 400, **k})
    tr._mk_user(B, level=300, joined_date="2020-01-01", money=0, gems=0)
    app.data.pop(NEW, None)


def cmd(uid, to, **kw):
    class M:
        id = int(to)
    return tf.go(lambda it: app.gift_cmd.callback(it, M(), **kw), uid)


def btn(p, start):
    return next(i for i in ids(p) if i.startswith(start))


def test_only_the_player_is_required():
    c = {c.name: c for c in app.bot.tree.get_commands()}["gift"]
    assert [(p.name, p.required) for p in c.parameters] == [("user", True), ("amount", False), ("what", False), ("message", False)]
    assert len(c.description) < 60


def test_choosing_with_buttons():
    _setup()
    (p, private), = cmd(S, B).posts
    top = app._gift_top(S, B, "money")
    assert f"{top:,}" in text(p) and top == app._gift_money_cap(S)
    assert {f"gift:new:money:{B}:{S}", f"gift:new:gems:{B}:{S}"} <= set(ids(p))
    m, p = modal(S, f"gift:new:money:{B}:{S}", amount="2.5K", message="line one\nline two")
    assert "◈ 2,500" in text(p) and "> line one\n> line two" in text(p) and app.data[B]["money"] == 0
    assert btn(p, "gift:cancel") and f"gift:new:money:{B}:{S}" in ids(p)          # change it, or don't
    with tr.Harness() as h:
        run(tr._double_click(S, btn(p, "gift:confirm")))
    assert app.data[B]["money"] == 2500 and app.data[S]["money"] == 10 ** 9 - 2500       # once
    assert "Gift sent" in text(h.panels[-1])
    assert app.data[B]["gift_mails"][0]["message"] == "line one\nline two"
    check_caps(app.build_mail_components(B, "gifts"))
    m, p = modal(S, f"gift:new:gems:{B}:{S}", amount="1", message="")
    assert "1 gem*" in text(p).replace("1 gem**", "1 gem*") and ">" not in text(p).split("\n", 1)[1].replace(f"<@{B}>", "").replace(app.emoji("gem"), "")
    with tr.Harness():
        run(tr._click(S, btn(p, "gift:confirm")))
    assert app.data[B]["gems"] == 1 and app.data[S]["gems"] == 399
    assert "No message" not in text(app.build_mail_components(B, "gifts")) and "__" not in text(app.build_mail_components(B, "gifts"))


def test_typing_everything_goes_straight_to_the_question():
    _setup()
    (p, _), = cmd(S, B, amount="50", what="gems", message="gl").posts
    assert "50 gems" in text(p) and "> gl" in text(p) and btn(p, "gift:confirm")
    (p, _), = cmd(S, B, amount="1K").posts
    assert "◈ 1,000" in text(p)


def test_what_isnt_allowed_is_explained_before_and_inside_the_form():
    _setup()
    for to, kw, why in ((S, {}, "yourself"), (NEW, {}, "hasn't started"), (B, {"amount": "abc"}, "not an amount"), (B, {"amount": "0"}, "not an amount"),
                        (B, {"amount": "401", "what": "gems"}, "only have"), (B, {"amount": "900M"}, "per day")):
        r = cmd(S, to, **kw)
        assert why in r.eph[0] and not r.posts and not app.gift_cache, kw
    for amount, why in (("x", "not an amount"), ("900M", "per day"), ("2B", "only have")):
        _, p = modal(S, f"gift:new:money:{B}:{S}", amount=amount, message="")
        assert why in text(p) and f"gift:new:money:{B}:{S}" in ids(p) and not app.gift_cache
    _setup(level=2)
    p = app.build_gift_new_components(S, B)
    assert "level 10" in text(p) and all(b["disabled"] for b in tc.walk(p) if b.get("custom_id", "").startswith("gift:new"))


def test_the_form_never_offers_more_than_the_limits_allow():
    _setup()
    for fmt in ("money", "gems"):
        for sent, got in ((0, 0), (100, 0), (0, 450), (10 ** 15, 0)):
            app.data[S]["money_gift_day"] = {"tag": app.today_utc(), "sent": sent}
            app.data[S]["gem_gift_day"] = {"tag": app.today_utc(), "sent": sent}
            app.data[B]["gift_recv_day"] = {"tag": app.today_utc(), "money": got, "gems": got}
            top = app._gift_top(S, B, fmt)
            assert top == 0 or app._gift_problem(S, B, fmt, top) == ""
            assert app._gift_problem(S, B, fmt, top + 1) != ""


def test_only_the_sender_can_use_the_buttons():
    _setup()
    r = tf.click(B, f"gift:new:money:{B}:{S}")
    assert r.eph and not r.modals
    assert app._cid_opens_modal(["gift", "new", "money", B, S], []) and not app._cid_opens_modal(["gift", "confirm", "ab"], [])


if __name__ == "__main__":
    tc.main(globals())
