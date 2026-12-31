"""
The everyday screens after the big rework: menu, quests, daily, season, vote, mail, lottery, progression, prestige, events, updates.
One command each, nothing lost, old buttons still work, one click is one action.

Runs without pytest:  python tests/test_everyday_rework.py
"""
import asyncio
import json
import os
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_everyday_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr           # noqa: E402
import test_tribe_treasury as tt  # noqa: E402
import app                        # noqa: E402
import backend                    # noqa: E402

run = tr.run
U, V = "9101", "9102"


def _fresh(uid=U, **over):
    tr._reset()
    app.maintenance_mode = False
    app._data_loaded_ok = True
    app.lottery_data.update(tickets={}, pool=0, last_winner=None)
    tt._mk_user(V)
    return tt._mk_user(uid, **over)


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _ids(comps):
    return [c["custom_id"] for c in _walk(comps) if "custom_id" in c and not c.get("disabled")]


def _js(comps):
    return json.dumps(comps, ensure_ascii=False)


def _fits(comps):
    """What Discord accepts: 4,000 characters, 40 components, 5 buttons a row, 25 options, 80-character labels, unique ids."""
    parts = [c for c in _walk(comps) if isinstance(c.get("type"), int)]
    assert sum(len(c.get("content", "")) for c in parts if c["type"] == 10) <= 4000
    assert len(parts) <= 40, len(parts)
    ids = [c["custom_id"] for c in parts if "custom_id" in c]
    assert len(ids) == len(set(ids)), sorted(ids)
    for c in parts:
        assert c["type"] != 1 or 1 <= len(c["components"]) <= 5
        assert c["type"] != 10 or c["content"].strip()
        assert len(c.get("custom_id", "")) <= 100
        if c["type"] == 2:
            assert len(c.get("label", "")) <= 80 and "<:" not in c.get("label", "")
        if c["type"] == 3:
            assert 1 <= len(c["options"]) <= 25
            assert len({o["value"] for o in c["options"]}) == len(c["options"])
            for o in c["options"]:
                assert 1 <= len(o["label"]) <= 100 and "<:" not in o["label"] and len(o.get("description", "")) <= 100
    txt = _js(comps)
    assert "None" not in txt and "{" + "name}" not in txt
    return txt


def _quests(d, done=2, weekly=1):
    """Real rolled quests, the first few of each list finished."""
    app.build_quests_components(U)
    for key, n in (("quests", done), ("weekly_quests", weekly)):
        assert len(d[key]) > n
        for q in d[key][:n]:
            q["progress"], q["completed"], q["claimed"] = q["target"], True, False


def test_every_everyday_topic_is_one_command():
    cmds = {c.name: c for c in app.bot.tree.get_commands()}
    for name in ("menu", "quests", "daily", "vote", "season", "progression", "prestige", "events", "mail", "lottery", "updates"):
        c = cmds[name]
        assert not isinstance(c, app.app_commands.Group), name
        assert not c.parameters and 10 < len(c.description) < 60, (name, c.description)
    assert "update" not in cmds                                     # staff write the log in /bot > Update log


def test_menu_reaches_every_screen_and_each_topic_button_opens_its_own_screen():
    d = _fresh(level=50, money=10 ** 9)
    _quests(d)
    menu = app.build_menu_components(U, "Hunter")
    _fits(menu)
    topics = [i for i in _ids(menu) if i.startswith("menu:topic:")]
    assert len(topics) == len(app._MENU_TOPICS) == 5
    with tr.Harness() as h:
        for cid in topics:
            run(tr._click(U, cid))
            page = h.panels[-1]
            _fits(page)
            navs = [i for i in _ids(page) if i.startswith("nav:") and i != f"nav:menu:{U}"]
            assert navs, cid
            for nav in navs:
                if nav.split(":")[1] in ("season", "fight"):          # a picture upload / another command's own screen
                    continue
                run(tr._click(U, nav))
                assert not any(i.startswith("menu:topic:") for i in _ids(h.panels[-1])), nav      # not a fall back to the menu
        n = len(h.panels)
        run(app._dispatch_component(tr.FakeInteraction(V, topics[0])))
        assert len(h.panels) == n or U not in _js(h.panels[-1])                                    # never someone else's screen


def test_quests_claim_all_pays_every_finished_quest_once():
    d = _fresh(level=5, money=0)
    _quests(d)
    txt = _fits(app.build_quests_components(U))
    assert f"quests:claimall:{U}" in txt
    with tr.Harness() as h:
        run(tr._double_click(U, f"quests:claimall:{U}"))
        assert sum("claimed!" in e for e in h.ephemerals) == 1, h.ephemerals
    assert all(q["claimed"] == q["completed"] for q in d["quests"] + d["weekly_quests"])
    assert sum(q["claimed"] for q in d["quests"] + d["weekly_quests"]) >= 3
    paid = (d["money"], d["xp"], d["level"], d["gems"])
    with tr.Harness() as h:
        for old in (f"quests:claimall:{U}", f"wquests:claimall:{U}", f"quests:claim:{d['quests'][0]['id']}:{U}"):       # buttons on old messages
            run(tr._click(U, old))
    assert (d["money"], d["xp"], d["level"], d["gems"]) == paid
    _fits(app.build_quests_components(U))


def test_every_how_it_works_page_opens_and_goes_back():
    _fresh(level=50, money=10 ** 9)
    for key in app._HOWTO:
        page = app.build_howto_components(U, key)
        _fits(page)
        assert any(i.startswith("nav:") and i != f"nav:menu:{U}" for i in _ids(page)), key
    with tr.Harness() as h:
        run(tr._click(U, f"how:lottery:{U}"))
        assert "how it works" in _js(h.panels[-1])


def test_lottery_quick_buy_is_one_purchase_per_click_and_never_overdraws():
    d = _fresh(level=50, money=25 * app.LOTTERY_TICKET_COST)
    view = app.build_lottery_components(U)
    _fits(view)
    ten = next(i for i in _ids(view) if ":10:0:" in i)
    with tr.Harness() as h:
        run(tr._double_click(U, ten))
        assert app.lottery_data["tickets"][U] == 10 and d["money"] == 15 * app.LOTTERY_TICKET_COST
        run(tr._click(U, ten))                                        # an old message: its ticket count is stale
        assert app.lottery_data["tickets"][U] == 10
        run(tr._click(U, next(i for i in _ids(h.panels[-1]) if i.startswith("lottery:q:10:10:"))))
        assert app.lottery_data["tickets"][U] == 20 and app.lottery_data["pool"] == 20 * app.LOTTERY_TICKET_COST
        assert not any(i.startswith("lottery:q:10") for i in _ids(h.panels[-1]))                    # can't afford 10 more
        run(tr._click(U, f"lottery:q:10:20:{U}"))
        assert app.lottery_data["tickets"][U] == 20 and "You need" in h.ephemerals[-1]
        run(tr._click(U, f"lottery:q:9999:20:{U}"))                   # only the offered amounts
        run(tr._click(V, f"lottery:q:1:20:{U}"))                      # someone else's button
    assert app.lottery_data["tickets"] == {U: 20} and d["money"] == 5 * app.LOTTERY_TICKET_COST
    assert run(app.lottery_purchase(U, 6)) and run(app.lottery_purchase(U, 5)) is None and d["money"] == 0
    assert "Hunt and sell first" in _fits(app.build_lottery_components(U))


def test_the_new_year_letter_opens_at_midnight_and_is_new_once():
    import datetime as dt
    d = _fresh(level=50, money=0)
    at = lambda *a: dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()
    real, clock = app.ED.letter_now, [0]
    app.ED.letter_now = lambda ts: real(clock[0])
    letter = app.ED.LETTERS[0]
    was, letter["approved"] = letter["approved"], False
    clock[0] = at(2027, 1, 1)
    assert not app.has_unread_mail(U) and real(clock[0]) is None       # nobody sees a text the owner didn't approve
    letter["approved"] = True
    saved, app.DEV_MAIL = app.DEV_MAIL, ""
    try:
        clock[0] = at(2026, 12, 31, 23, 59, 59)
        assert not app.has_unread_mail(U) and "New Year" not in _fits(app.build_mail_components(U))
        clock[0] = at(2027, 1, 1)
        assert app.has_unread_mail(U) and app.has_new_mail_notice(U)
        for app.DEV_MAIL in ("", "News " * 900):                       # with the longest news Discord takes
            d["letter_read"] = None
            txt = _fits(app.build_mail_components(U))
            assert "Happy New Year!" in txt and "**1** new" in txt or app.DEV_MAIL and "**2** new" in txt
            assert "See you out there" in txt
        app.DEV_MAIL = ""
        assert not app.has_unread_mail(U) and "Happy New Year!" in _fits(app.build_mail_components(U))      # read, and still there
        # the gift: after 20 hunts, once, also with a double click
        d["stats"]["lifetime_hunts"], cid = 19, f"mail:letter:newyear2027:{U}"
        assert "Hunt 1 more time to open your gift" in _fits(app.build_mail_components(U))
        assert "You only just started" in _fits(app.build_mail_components(U)) and "{" not in app.letter_text(U, real(clock[0]))
        d["crate_inv"], d["items"], d["money"] = {}, {}, 0
        with tr.Harness() as h:
            run(tr._click(U, cid))
            assert not d["crate_inv"] and not d["items"] and not d["money"]
            d["stats"]["lifetime_hunts"] = 20
            assert "Open your gift" in _fits(app.build_mail_components(U))
            run(tr._click(V, cid))                                      # not your gift
            assert not d["crate_inv"]
            run(tr._double_click(U, cid))
        assert d["crate_inv"] == {"Epic Crate": 1} and d["items"] == {"Dragon Egg": 1, "Golden Apple": 1} and d["money"] == 2027
        txt = _fits(app.build_mail_components(U))
        d.pop("recap", None)
        txt = _fits(app.build_mail_components(U))
        assert "20 hunts" in txt and "keep it up in 2027" in txt and "You opened your gift" in txt and "1 Dragon Egg" in txt and "◈ 2,027" in txt and "Open your gift" not in txt
        # best moments: what really happened, and nothing else
        assert "Mythical" not in app.letter_moments(U) and "days in a row" not in app.letter_moments(U)
        d["myth_record"] = {"Mothman": {"kills": 2, "first_kill_ts": 1_796_000_000}, "Bigfoot": {"kills": 1, "first_kill_ts": 1_795_000_000},
                            "Yeti": {"kills": 0, "first_kill_ts": 1}}
        d["best_daily_streak"], d["prestige"], d["stats"]["animal_fights_won"], d["stats"]["active_days"] = 41, 2, 1300, 60
        d["record"] = {"Rabbit": {"best": 5, "count": 9}, "Red Fox": {"best": 9_000, "count": 1}}
        d["best_ever"], app.DEV_MAIL = {}, "News " * 900
        txt = _fits(app.build_mail_components(U))
        for part in ("**Red Fox**, worth ◈ 9", "first Mythical was **Bigfoot** on <t:1795000000:D>", "beat 2 of 34", "1,300 fights", "41 days in a row",
                     "Prestige 2", "60 days of hunting", "See you out there"):
            assert part in txt, part
        app.DEV_MAIL = ""
        clock[0] = at(2027, 1, 15)
        assert "empty" in _fits(app.build_mail_components(U))
    finally:
        app.ED.letter_now, app.DEV_MAIL, letter["approved"] = real, saved, was


def test_the_letter_has_the_players_year_as_a_picture_and_keeps_its_numbers():
    import io
    from PIL import Image
    d = _fresh(level=50, money=0)
    d["stats"].update(lifetime_hunts=1234, lifetime_caught=5678, animal_fights_won=12, active_days=30)
    d["record"], d["special_badges"] = {"Red Fox": {"best": 9_000, "count": 7}}, ["year_2026"]
    d["myth_record"] = {"Bigfoot": {"kills": 1, "first_kill_ts": 1_795_000_000}}
    d.pop("recap", None)
    year, end, gone = app.RECAP
    # the first thing in the new year: the numbers of the old one are kept, whatever comes after
    app.recap_keep(U, end - 1)
    assert "recap" not in d
    app.track_play_time(U, end + 60)
    d["stats"]["lifetime_hunts"] += 500
    app.track_play_time(U, end + 120)
    assert d["recap"]["hunts"] == 1234 and "1,234 hunts" in app.letter_moments(U)
    app._faces[U] = ""
    app._pics.clear()
    png = run(app._recap_png(U))
    assert Image.open(io.BytesIO(png)).size == (800, app.looks.RECAP_H) and len(png) < 200_000
    # /mail and its buttons send it on top while the letter is there; without a letter, with pictures off or too early there is none
    letter, real, sent = app.ED.LETTERS[0], app.ED.letter_now, []

    async def upload(interaction, comps, png, fname, **kw):
        sent.append((comps, kw))
    old, app._send_png_panel = app._send_png_panel, upload
    app.ED.letter_now = lambda ts: letter
    try:
        with tr.Harness() as h:
            run(tr._click(U, f"nav:mail:{U}"))
            run(tr._click(U, f"mail:letter:{letter['key']}:{U}"))
            assert len(sent) == 2 and all(c[0]["components"][0]["type"] == 12 for c, _ in sent) and "You opened your gift" in _fits(sent[1][0])
            app.ED.letter_now = lambda ts: None
            run(tr._click(U, f"nav:mail:{U}"))
            app.ED.letter_now = lambda ts: letter
            d["recap"]["hunts"] = 3
            run(tr._click(U, f"nav:mail:{U}"))
            assert len(sent) == 2

            async def broken(*a, **k):
                raise RuntimeError("no")
            d["recap"]["hunts"], app._send_png_panel = 1234, broken
            n = len(h.panels)
            run(tr._click(U, f"nav:mail:{U}"))
            assert len(h.panels) == n + 1 and "attachment://" not in json.dumps(h.panels[-1])      # the text still comes
    finally:
        app.ED.letter_now, app._send_png_panel = real, old
        d.pop("recap", None)


def test_mail_is_one_inbox_and_decline_really_declines():
    d = _fresh(level=50, money=0)
    td = tt._mk_tribe("Wolves", V)
    assert "empty" in _fits(app.build_mail_components(U))
    d["tribe_inv"] = "Wolves"
    td["invites"] = [U]
    d["gift_mails"] = [{"sender_name": "Ann", "amt_str": "◈ 5", "message": "hi", "ts": 1, "read": False}]
    saved, app.DEV_MAIL = app.DEV_MAIL, "News " * 900                  # longer than Discord takes
    try:
        txt = _fits(app.build_mail_components(U))
        assert "Wolves" in txt and "Ann" in txt and "From the developers" in txt
        assert d["gift_mails"][0]["read"] and not app.has_unread_mail(U) or d["tribe_inv"]
    finally:
        app.DEV_MAIL = saved
    with tr.Harness() as h:
        run(tr._click(V, f"mail:tribe:decline:{U}"))
        assert d["tribe_inv"] == "Wolves"
        run(tr._click(U, f"mail:tribe:decline:{U}"))
        assert not d["tribe_inv"] and td["invites"] == [] and "declined" in h.ephemerals[-1] and not d.get("tribe")
        run(tr._click(U, f"mail:tribe:accept:{U}"))
        assert not d.get("tribe") and "gone" in h.ephemerals[-1]
        d["tribe_inv"], td["invites"] = "Wolves", [U]
        run(tr._click(U, f"mail:tribe:accept:{U}"))
        assert d["tribe"] == "Wolves" and app.tribe_role_of(U, "Wolves")
        for old in ("mail:tab_dd", "mail:tab:gifts", "mail:dev:read", "mail:gifts_page:0"):         # old buttons still answer
            n = len(h.panels)
            run(tr._click(U, f"{old}:{U}", ["gifts"]))
            assert len(h.panels) > n, old
        run(tr._click(U, f"mail:gifts:clear:{U}"))
        assert not d["gift_mails"]


def test_prestige_needs_the_second_screen_and_happens_once():
    d = _fresh(level=app.PRESTIGE_MIN_LEVEL, money=3 * app.prestige_cost(0))
    first = app.build_prestige_components(U)
    assert f"prestige:ask:{U}" in _fits(first) and f"prestige:confirm:{U}" not in _js(first)
    with tr.Harness() as h:
        run(tr._click(V, f"prestige:ask:{U}"))
        assert not h.panels
        run(tr._click(U, f"prestige:ask:{U}"))
        assert d.get("prestige", 0) == 0 and "can't be undone" in _fits(h.panels[-1])
        run(tr._double_click(U, f"prestige:confirm:{U}"))
        assert app.data[U]["prestige"] == 1
        run(tr._click(U, f"prestige:ask:{U}"))                        # an old message after the reset: no confirm to press
        assert f"prestige:confirm:{U}" not in _js(h.panels[-1])


def test_every_title_and_badge_can_be_picked_from_a_long_list():
    d = _fresh(level=50)
    d["earned_titles"] = [f"Title {i}" for i in range(60)]
    seen = set()
    with tr.Harness() as h:
        for _ in range(3):
            sel = next(c for c in _walk(app.build_title_components(U)) if c.get("custom_id") == f"title:equip:{U}")
            _fits(app.build_title_components(U))
            seen |= {o["value"] for o in sel["options"]}
            run(tr._click(U, f"title:equip:{U}", ["__more__"]))
        assert set(d["earned_titles"]) <= seen
        run(tr._click(U, f"title:equip:{U}", ["Title 59"]))
        assert d["equipped_title"] == "Title 59"
        run(tr._click(U, f"title:off:{U}"))
        assert not d["equipped_title"]
        for cid, vals in ((f"nav:progression:{U}", []), (f"ach:list:{U}", [])):
            run(tr._click(U, cid, vals))
            _fits(h.panels[-1])


def test_updates_open_on_the_newest_and_reach_the_oldest():
    _fresh()
    saved = list(app.UPDATE)
    try:
        app.UPDATE[:] = []
        assert "Nothing here yet" in _fits(app.build_update_components(U))
        app.UPDATE[:] = [{"title": f"<:gem:1234> **Update {i}**", "message": f"text {i}", "date": 1_700_000_000 + i, "version": f"1.{i}"}
                         for i in range(60)]
        assert "text 59" in _fits(app.build_update_components(U))
        with tr.Harness() as h:
            run(tr._click(U, f"nav:update:{U}"))
            run(tr._click(U, f"update:next:{U}"))
            assert "text 58" in _js(h.panels[-1])
            run(tr._click(U, f"update:prev:{U}"))
            run(tr._click(U, f"update:prev:{U}"))
            assert "text 59" in _js(h.panels[-1])
            run(tr._click(U, f"update:jump:{U}", ["59"]))
            assert "text 0" in _fits(h.panels[-1])
            run(tr._click(U, f"update:view:7:{U}"))                    # a list entry on an old message
            assert "text 7" in _js(h.panels[-1])
            run(tr._click(U, f"update:back_to_list:{U}"))
            assert "text 7" in _js(h.panels[-1])
    finally:
        app.UPDATE[:] = saved


def test_screens_fit_for_a_brand_new_player():
    _fresh(level=1, money=0)
    for comps in (app.build_menu_components(U, "H"), app.build_quests_components(U), app.build_daily_components(U), app.build_vote_components(U),
                  app.build_mail_components(U), app.build_lottery_components(U), app.build_progression_hub(U), app.build_badges_components(U),
                  app.build_title_components(U), app.build_prestige_components(U), app.build_events_components(U),
                  app.build_season_tasks(U), app.build_season_info(U), app.build_season_top(U)):
        _fits(comps)
        assert any(i.startswith("nav:") or i.startswith("season:") or i.startswith("menu:") for i in _ids(comps))   # never a dead end


def _all_tests():
    return sorted(n for n in globals() if n.startswith("test_"))


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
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
        run(backend.close_databases())
    except Exception:
        pass
    if failed:
        print(f"{failed} FAILED")
        sys.exit(1)
    print(f"all {len(_all_tests())} tests passed")
    sys.exit(0)
