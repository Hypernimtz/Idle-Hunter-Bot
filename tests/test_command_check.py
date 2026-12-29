"""
The fixes from the check of all 43 commands: things that could cost a player or a server something, or that said something wrong.

Runs without pytest:  python tests/test_command_check.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fight_command as fc    # noqa: E402
import test_races as tr            # noqa: E402
import test_tribe_command as tc    # noqa: E402
import app                         # noqa: E402

run, ids, text, go = tr.run, tc.ids, tc.text, fc.go
A, B, ADMIN = fc.A, fc.B, "900"


def _setup(**k):
    fc._setup(**k)
    tr._mk_user(ADMIN, level=5)
    if ADMIN not in app.BOT_ADMIN_ID:
        app.BOT_ADMIN_ID.append(ADMIN)
    app._admin_pending.clear()


def _form(make, **values):
    """A filled-in form (it can only be made while the loop runs)."""
    def build():
        form = make()
        for k, v in values.items():
            getattr(form, k)._value = v
        return form
    return build


def _submit(build, uid):
    return go(lambda it: build().on_submit(it), uid)


# ── numbers ──────────────────────────────────────────────────
def test_amounts_are_read_the_way_people_write_them():
    for raw, want in (("5,000", 5000), ("5.000", 5000), ("1.234.567", 1234567), ("1,5k", 1500), ("1.5M", 1_500_000), ("1.001K", 1001),
                      ("2b", 2 * 10 ** 9), ("1.5", None), ("banana", None), ("", None), ("inf", None), ("9007199254740993", 9007199254740993)):
        assert app.parse_amount(raw) == want, raw


def test_the_big_crate_goals_follow_the_level():
    big = 100_000_000
    paid = [app.achievement_amount("crates_opened", "money", big, lvl) for lvl in (1, 50, 200, 1000)]
    assert paid == sorted(paid) and paid[0] < 100_000 and paid[-1] == big
    assert app.achievement_amount("crates_opened", "money", 5000, 1) == 5000            # the small steps stay
    assert app.achievement_amount("crates_opened", "gems", big, 1) == big
    assert app.achievement_amount("total_caught", "money", big, 1) == big


def test_a_buy_button_with_an_old_price_buys_nothing():
    _setup()
    now = app.ev_price(1000, currency="money")
    assert app._shop_price_moved(["shop", "buy", "X", str(now), A], 1000, "money") is None
    assert app._shop_price_moved(["shop", "buy", "X", A], 1000, "money") is None           # buttons from before had no price
    ok, why = app._shop_price_moved(["shop", "buy", "X", str(now - 1), A], 1000, "money")
    assert not ok and "nothing was bought" in why


# ── the staff panel ──────────────────────────────────────────
def test_a_ban_form_never_guesses_for_ever():
    _setup()
    def ban(days, who=ADMIN):
        app._admin_pending.clear()
        out = _submit(_form(lambda: app.AdminBanModal(ADMIN), uid_in=A, days_in=days, reason_in="spam"), who)
        return out, [p["params"].get("days") for p in app._admin_pending.values()]
    for typed, want in (("7", 7), ("7d", 7), ("7 days", 7), ("0", 0), ("", 0)):
        assert ban(typed)[1] == [want], typed
    for typed in ("a week", "-3", "7h", "1.5"):
        out, staged = ban(typed)
        assert not staged and "Nobody was banned" in text(out.panels[-1]), typed
    out, staged = ban("7", who=A)
    assert not staged and "Admins only" in out.eph[-1] and not out.panels
    assert not app.is_banned(A)


def test_giving_and_events_ask_first_and_a_wrong_id_makes_no_player():
    _setup(money=5)
    out = go(lambda it: app._admin_stage(it, ADMIN, "give_money", {"target": A, "amount": 100}, "Give 100"), ADMIN)
    assert app.data[A]["money"] == 5 and any(i.startswith("admin:confirm:") for i in ids(out.panels[-1]))
    app._admin_pending.clear()
    out = go(lambda it: app._admin_stage(it, ADMIN, "give_money", {"target": "123456", "amount": 100}, "Give 100"), ADMIN)
    assert "123456" not in app.data and not app._admin_pending and "never played" in text(out.panels[-1])
    out = _submit(_form(lambda: app.AdminUserIdModal(ADMIN, "lookup"), uid_in="123456"), ADMIN)
    assert "123456" not in app.data and "never played" in text(out.panels[-1])
    assert app.get_active_event() is None
    key = next(iter(app.EVENTS))
    go(lambda it: app._admin_stage(it, ADMIN, "event_start", {"key": key}, "Start"), ADMIN)
    assert app.get_active_event() is None and app._admin_pending                   # asked, not started


def test_wiping_all_crates_needs_the_word():
    _setup()
    app.data[A]["crate_inv"] = {"Common Crate": 3}
    p = run(app._adm_submit(ADMIN, "wipe", "", ["wipe", "a bug"]))
    assert app.data[A]["crate_inv"] == {"Common Crate": 3} and "Nothing was wiped" in text(p)
    p = run(app._adm_submit(ADMIN, "wipe", "", ["WIPE", "a bug"]))
    assert app.data[A]["crate_inv"] == {} and "Wiped crates" in text(p)


def test_the_message_to_all_players_is_shown_before_it_goes_out():
    _setup()
    old = app.DEV_MAIL
    try:
        app.DEV_MAIL = ""
        out = _submit(_form(lambda: app.AdminDevMailModal(ADMIN), msg_in="Hello hunters"), ADMIN)
        assert app.DEV_MAIL == "" and "Hello hunters" in text(out.panels[-1])
        token = next(iter(app._admin_pending))
        run(app._admin_apply("dev_mail", app._admin_pending[token]["params"], ADMIN))
        assert app.DEV_MAIL == "Hello hunters"
    finally:
        app.DEV_MAIL = old


def test_inspect_says_admin_panel_instead_of_form_names():
    assert app._insp_src("modal:AdminAmountModal") == app._insp_src("btn:admin:confirm") == "admin panel"
    assert app._insp_src("hunt") == "hunt" and app._insp_src("btn:adminx") == "btn:adminx" and app._insp_src("") == ""
    assert f"admin:home:{ADMIN}" in ids(app.build_inspect_home(ADMIN))


# ── answers that must arrive ─────────────────────────────────
def test_a_form_that_fails_gives_the_text_and_the_wait_back():
    _setup()
    app.data[A]["last_suggest"] = 0
    async def broken():
        raise RuntimeError("no channel")
    long = "Please add a very long river with many fish in it. " * 3
    out = go(lambda it: app._send_feedback(it, A, "last_suggest", lambda u, a: "", "A river", long, broken, "thanks"), A)
    assert long.strip() in out.eph[-1] and "thanks" not in out.eph[-1] and app.data[A]["last_suggest"] == 0


def test_an_answer_to_a_player_with_closed_dms_waits_for_them():
    _setup()
    said = {}
    saved = app._dm_user_v2
    try:
        for works in (True, False):
            async def dm(uid, container, label, works=works):
                return works
            app._dm_user_v2 = dm
            app.data[A]["inbox"] = []
            out = _submit(_form(lambda: app.SuggestionReplyModal(A, "555", "agree"), reply_input="Good idea"), ADMIN)
            said[works] = (out.eph[-1], json.dumps(app.data[A].get("inbox"), ensure_ascii=False))
    finally:
        app._dm_user_v2 = saved
    assert "was sent to" in said[True][0] and "Good idea" not in said[True][1]
    assert "takes no DMs" in said[False][0] and "Good idea" in said[False][1]


def test_a_guess_range_may_be_typed_the_other_way_round():
    assert app._gw_range("100 - 1") == (1, 100) and app._gw_range("5 to -5") == (-5, 5)


# ── what is on the screens ───────────────────────────────────
def test_deleting_all_mail_asks_first():
    _setup()
    app.data[A]["gift_mails"] = [{"id": "1", "from": B, "text": "hi", "read": True, "ts": time.time()}]
    first = ids(app.build_mail_components(A))
    assert f"mail:gifts:ask:{A}" in first and f"mail:gifts:clear:{A}" not in first
    p, _ = tc.press(A, f"mail:gifts:ask:{A}")
    assert f"mail:gifts:clear:{A}" in ids(p) and app.data[A]["gift_mails"]
    tc.press(A, f"mail:gifts:clear:{A}")
    assert not app.data[A]["gift_mails"]


def test_the_owner_page_names_the_missing_rights():
    class P:
        view_channel, send_messages, attach_files = True, False, True

    class It:
        guild_id, app_permissions = 77, P()
    line = app._missing_rights(It)
    assert "Send Messages" in line and "View Channel" not in line
    It.guild_id = 78                                                                      # a server the bot is not in
    line = app._missing_rights(It)
    p = app.build_owner_components(A, True, guild_id=78, rights=line)
    assert "Add to Server" in line and "Add to Server" in json.dumps(p) and not any("drop" in i for i in ids(p))
    It.guild_id = None
    assert app._missing_rights(It) == ""


def test_the_wanted_clues_use_the_names_of_the_world_map():
    for txt in (app._EV3_CLUE_HELP["wanted"], " ".join(app._THEME_HOWTO["wanted"])):
        for b, _lv in app.BIOME_LEVELS:
            assert app.BIOME_REGION[b]["region"].removeprefix("The ") in txt, b


def test_the_top_list_of_a_server_the_bot_is_not_in_starts_global_and_has_a_server_list_too():
    _setup()

    class Shell:                    # what Discord gives when only the player's own copy of the app is there
        id, name, members = 5, "", []
    app._LB_CACHE.clear()
    app._crew.pop("5", None)
    p = app.open_leaderboard(A, Shell())                                                 # nobody hunted there yet: the global list
    assert app.get_username(B) in text(p) and not [c for c in tc.walk(p) if c.get("label") == "Server"][0].get("disabled")
    assert "Nobody hunted in this server yet" in text(app.build_leaderboard_v2_components(A, Shell(), scope="server"))


if __name__ == "__main__":
    tc.main(globals())
