"""
Profile bio + Profile Editor (off by default) + choose-what-shows multi-select.

Runs without pytest:  python tests/test_profile.py
"""
import asyncio
import json
import os
import sys
import tempfile
from types import SimpleNamespace

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_profile_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr   # noqa: E402
import app                # noqa: E402
import backend            # noqa: E402

run = tr.run


def _fresh(uid="1", **over):
    tr._reset()
    app.maintenance_mode = False
    app._data_loaded_ok = True
    d = tr._mk_user(uid, **over)
    d["money"] = 123456
    return d


def _view(uid="1", viewer=None):
    return json.dumps(app.build_profile_components(uid, "Hunter", "main", viewer_id=viewer), ensure_ascii=False)


def _modal(uid):
    async def make():                       # discord.ui views need a running loop
        return app.ProfileBioModal(uid)
    return run(make())


def _walk(comps):
    for c in comps:
        yield c
        yield from _walk(c.get("components", []) or [])


def _select(comps):
    return next((c for c in _walk(comps) if c.get("custom_id", "").startswith("profile:sections:")), None)


# ── defaults ────────────────────────────────────────────────────────────────

def test_editor_is_off_by_default_even_for_admins_and_nothing_changes():
    d = _fresh("1")
    d["total_caught"] = 5                                   # the hint is for players who hunted already
    assert app.profile_editor_on("1") is False and "profile_editor" not in d
    comps = app.build_profile_components("1", "Hunter", "main")
    assert _select(comps) is None
    blob = json.dumps(comps, ensure_ascii=False)
    assert "123,456" in blob and "Bare Hands" in blob and "Profile Editor" in blob       # all sections + the settings hint
    app.BOT_ADMIN_ID.append("1")
    try:
        assert app.profile_editor_on("1") is False                                        # admins get no special case
        assert _select(app.build_profile_components("1", "Hunter", "main")) is None
    finally:
        app.BOT_ADMIN_ID.remove("1")


def test_settings_page_has_the_toggle_and_it_flips():
    _fresh("2")
    assert "profile_editor" in json.dumps(app.build_settings_components("2", 1))
    seen = []

    async def upd(interaction, comps):
        seen.append(comps)
    with tr.Harness():
        app.smart_update_v2 = upd
        run(app._dispatch_component(tr.FakeInteraction("2", "settings:toggle:profile_editor:2")))
    assert app.profile_editor_on("2") is True and seen
    assert _select(app.build_profile_components("2", "Hunter", "main")) is not None


# ── editor controls ─────────────────────────────────────────────────────────

def test_editor_shows_multiselect_and_edit_bio_only_on_your_own_profile():
    _fresh("3", profile_editor=True)
    comps = app.build_profile_components("3", "Hunter", "main")
    sel = _select(comps)
    assert sel and sel["min_values"] == 0 and sel["max_values"] == len(app.PROFILE_SECTIONS)
    assert all(o["default"] for o in sel["options"]) and len(sel["options"]) == len(app.PROFILE_SECTIONS) <= 25
    assert all(len(o["description"]) <= 100 and len(o["label"]) <= 100 for o in sel["options"])
    assert any(c.get("custom_id") == "profile:bio:3" for c in _walk(comps))
    assert "Turn on **Profile Editor**" not in json.dumps(comps)                          # no hint once it's on
    tr._mk_user("4")
    other = app.build_profile_components("3", "Hunter", "main", viewer_id="4")           # someone else looking
    assert _select(other) is None and not any(c.get("custom_id") == "profile:bio:3" for c in _walk(other))


# ── choosing what shows ─────────────────────────────────────────────────────

def test_choosing_sections_hides_the_rest_for_everyone():
    d = _fresh("5", profile_editor=True)
    d["bio"] = "I hunt dragons"
    seen = []

    async def upd(interaction, comps):
        seen.append(json.dumps(comps, ensure_ascii=False))
    with tr.Harness():
        app.smart_update_v2 = upd
        run(app._dispatch_component(tr.FakeInteraction("5", "profile:sections:5", values=["bio", "tribe", "bogus"])))
    assert d["profile_show"] == ["bio", "tribe"]                                         # unknown keys dropped, canonical order
    page = seen[0]
    assert "I hunt dragons" in page and "123,456" not in page and "Bare Hands" not in page and "Luck +" not in page
    assert "Level **" in page                                                                 # name / level always show
    # a stranger sees the same trimmed profile
    tr._mk_user("6")
    other = _view("5", viewer="6")
    assert "I hunt dragons" in other and "123,456" not in other and "Bare Hands" not in other
    # the picker reflects the choice
    sel = _select(app.build_profile_components("5", "Hunter", "main"))
    assert {o["value"] for o in sel["options"] if o["default"]} == {"bio", "tribe"}


def test_unselecting_everything_still_renders_and_unselecting_bio_hides_it():
    d = _fresh("7", profile_editor=True)
    d["bio"] = "secret plan"
    d["profile_show"] = []
    page = _view("7")
    assert "secret plan" not in page and "Level **" in page and "123,456" not in page
    d["profile_show"] = ["wealth", "gear"]
    page = _view("7")
    assert "123,456" in page and "Bare Hands" in page and "secret plan" not in page


def test_only_the_owner_with_the_editor_on_can_use_the_controls():
    d = _fresh("8")                                                                      # editor OFF
    tr._mk_user("9", profile_editor=True)
    errs = []

    async def eph(interaction, text, color=0):
        errs.append(text)
    for clicker, cid in (("8", "profile:sections:8"), ("8", "profile:bio:8"), ("9", "profile:sections:8:9")):
        with tr.Harness():
            app.send_ephemeral_v2 = eph
            run(app._dispatch_component(tr.FakeInteraction(clicker, cid, values=["bio"])))
    assert "profile_show" not in d and d.get("bio") is None
    assert len(errs) == 3


def test_bio_button_opens_the_modal_unacknowledged_and_prefills():
    _fresh("10", profile_editor=True)["bio"] = "hello"
    assert app._cid_opens_modal(["profile", "bio", "10"], []) is True
    assert app._cid_opens_modal(["profile", "main", "10"], []) is False
    opened = []
    it = tr.FakeInteraction("10", "profile:bio:10")

    async def send_modal(m):
        opened.append(m)
        it.response.done = True
    it.response.send_modal = send_modal
    with tr.Harness():
        run(app._dispatch_component(it))
    assert opened and isinstance(opened[0], app.ProfileBioModal)
    assert opened[0].bio_input.default == "hello"
    _fresh("11", profile_editor=True)
    assert _modal("11").bio_input.default is None                           # one player's bio never leaks into another's form


def test_modal_submit_saves_a_cleaned_bio_and_blank_clears_it():
    d = _fresh("12", profile_editor=True)
    shown = []

    async def upd(interaction, comps):
        shown.append(json.dumps(comps, ensure_ascii=False))

    async def gate(interaction, uid=None):
        return True
    saved = (app.smart_update_v2, app._modal_gate)
    app.smart_update_v2, app._modal_gate = upd, gate
    try:
        m = _modal("12")
        m.bio_input._value = "hi @everyone https://evil.example join discord.gg/abc"
        it = tr.FakeInteraction("12", "x")
        it.user.display_name = "Hunter"
        run(m.on_submit(it))
        assert "everyone" in d["bio"] and "@everyone" not in d["bio"] and "evil.example" not in d["bio"]
        assert "discord.gg" not in d["bio"] and d["bio"].count("[link removed]") == 2
        assert shown and "hi @" in shown[-1]
        m2 = _modal("12")
        m2.bio_input._value = "   "
        run(m2.on_submit(it))
        assert d["bio"] == ""
    finally:
        app.smart_update_v2, app._modal_gate = saved


def test_clean_bio_rules():
    c = app.clean_bio
    assert c("") == "" and c(None) == ""
    assert "@everyone" not in c("@everyone @here") and "<@123>" not in c("<@123> hi")
    assert c("a\n\n\nb\nc\nd\ne") == "a\nb\nc"                                           # 3 lines max, blanks dropped
    assert len(c("x" * 500)) <= app.PROFILE_BIO_MAX
    assert "```" not in c("```code```") and "](" not in c("[click](javascript:alert)")
    assert c("www.spam.com and http://x.y/z") == "[link removed] and [link removed]"
    assert "‮" not in c("evil‮text") and "\x00" not in c("a\x00b")
    assert c("héllo 🐺 wörld") == "héllo 🐺 wörld"                                       # normal text is untouched


def test_bio_is_a_blockquote_so_it_cannot_fake_panel_headings():
    d = _fresh("13")
    d["bio"] = "# BIG\nline two"
    page = _view("13")
    assert "> # BIG" in page and "> line two" in page


# ── staff ───────────────────────────────────────────────────────────────────

def test_inspect_bio_reads_and_clears():
    d = _fresh("14")
    d["bio"] = "rude words"
    admin, out = app.BOT_ADMIN_ID[0], []

    async def show(interaction, comps):
        out.append(json.dumps(comps, ensure_ascii=False))
    with tr.Harness() as h:
        app.smart_update_v2 = show
        run(tr._click("99", "insp:biodel:14:99"))                       # not staff
        assert not out and "Admins only" in h.ephemerals[-1] and d["bio"]
        run(tr._click(admin, f"insp:bio:14:{admin}"))
        assert "rude words" in out[-1] and d["bio"] == "rude words"
        run(tr._click(admin, f"insp:biodel:14:{admin}"))
        assert d["bio"] == "" and "Removed" in out[-1] and "rude words" in out[-1]


def test_play_time_counts_active_gaps_and_skips_breaks():
    _fresh("77")
    st = app.data["77"]["stats"]
    st.pop("play_seconds", None)
    st.pop("last_active_ts", None)
    t0 = 1_000_000.0
    app.track_play_time("77", t0)                                   # first action: nothing to measure yet
    assert app.play_time_str("77") == "under a minute"
    app.track_play_time("77", t0 + 200)
    app.track_play_time("77", t0 + 400)
    app.track_play_time("77", t0 + 400 + app.PLAY_SESSION_GAP_SEC + 1)   # a break: not counted
    assert st["play_seconds"] == 400 and app.play_time_str("77") == "6m"
    st["play_seconds"] = 3 * 3600 + 120
    blob = json.dumps(app.build_statistics_components("77", "Hunter"), ensure_ascii=False)
    assert "Time played: **3h 2m**" in blob
    kept = backend.Stats.from_dict(st).to_dict()                     # survives a save and reload
    assert kept["play_seconds"] == st["play_seconds"] and "last_active_ts" in kept


def test_inventory_command_exists():
    assert app.bot.tree.get_command("inventory") is not None


def test_written_commands_become_clickable_mentions():
    saved = dict(app.COMMAND_ID)
    app.COMMAND_ID.update({"inventory": "111", "giveaway": "222"})
    try:
        out = app.linkify_commands("Use `/inventory`, **`/giveaway list`**, `/giveaway`, `/nothing`, `/inventory now`.")
        assert "</inventory:111>" in out and "**</giveaway list:222>**" in out
        assert "`/giveaway`" in out and "`/nothing`" in out and "`/inventory now`" in out
        assert app.linkify_commands("```/inventory```") == "```/inventory```"
        comps = [{"type": 17, "components": [{"type": 10, "content": "`/inventory`"},
                                              {"type": 1, "components": [{"type": 2, "label": "`/inventory`"}]}]}]
        app._clean_components(comps)
        assert comps[0]["components"][0]["content"] == "</inventory:111>"
        assert comps[0]["components"][1]["components"][0]["label"] == "`/inventory`"      # buttons can't show mentions
        long = [{"type": 10, "content": "x" * 3985 + " `/inventory`"}]
        app._clean_components(long)
        assert long[0]["content"].endswith("`/inventory`")                              # never over Discord's cap
    finally:
        app.COMMAND_ID.clear()
        app.COMMAND_ID.update(saved)


def _fits(comps):
    """Discord refuses a message over 4,000 characters of text or 40 components."""
    everything = list(_walk(comps))
    chars = sum(len(c.get("content", "")) for c in everything)
    n = len(everything) + sum(1 for c in everything if c.get("accessory"))
    assert chars <= 4000 and n <= 40, (chars, n)
    for c in everything:
        assert len(c.get("options", [])) <= 25
    return json.dumps(comps, ensure_ascii=False)


def _full_record():
    return {a: {"count": 1000 + i, "total_earned": 10**9, "tools": {"Slingshot": 1}, "best": 10**6}
            for i, a in enumerate(app.ANIMAL_DATA)}


def test_all_trophies_fits_and_every_trophy_is_on_a_page():
    d = _fresh()
    every = list(app.TROPHY_EFFECTS)
    for have in ([], every[-3:], every):
        d["myth_items"] = {t: 1 for t in have}
        pages = [_fits(app.build_trophy_all_components("1", p)) for p in range(-(-len(every) // app._TROPHIES_PER_PAGE))]
        assert all(sum(f"**{t}**" in p for p in pages) == 1 for t in every)
        assert all(f"**{t}**" in pages[0] for t in have[:3])                       # what you own comes first
    with tr.Harness() as h:
        run(app._dispatch_component(tr.FakeInteraction("1", "collection:trophies_all:1:1")))
        run(app._dispatch_component(tr.FakeInteraction("1", "collection:trophies_all:1")))        # a button from before the update
        assert "2/5" in json.dumps(h.panels[0]) and "1/5" in json.dumps(h.panels[1])


def test_a_full_collector_can_use_every_trophy():
    d = _fresh()
    d["myth_items"] = {t: 2 for t in app.TROPHY_EFFECTS}
    comps = app.build_trophy_cabinet_components("1")
    _fits(comps)
    menus = [c for c in _walk(comps) if c.get("custom_id", "").startswith("collection:use_sel")]
    assert {o["value"] for m in menus for o in m["options"]} == set(app.TROPHY_EFFECTS)
    assert len({m["custom_id"] for m in menus}) == len(menus) == 2
    last = menus[1]["options"][-1]["value"]
    it = tr.FakeInteraction("1", menus[1]["custom_id"])
    it.data["values"] = [last]
    with tr.Harness():
        run(app._dispatch_component(it))
    assert last in d["trophy_active"] and d["myth_items"][last] == 1


def test_statistics_fits_with_every_species_caught():
    d = _fresh()
    d["record"] = _full_record()
    blob = _fits(app.build_statistics_components("1", "H" * 32))
    top = max(d["record"], key=lambda a: d["record"][a]["count"])
    assert top in blob and f"**{len(d['record']) - 5}** more species" in blob and "Records" in blob


def test_a_full_gift_mailbox_is_paged_and_only_shown_gifts_are_marked_read():
    d = _fresh()
    d["gift_mails"] = [{"sender_name": "S" * 32, "amt_str": "◈ 1,000,000,000,000", "message": f"gift{i} " + "m" * 190, "ts": i, "read": False}
                       for i in range(20)]
    blob = _fits(app.build_mail_components("1", "gifts"))
    assert "Delete all" in blob and "gift4 " in blob and "gift5 " not in blob
    assert [g["read"] for g in d["gift_mails"]] == [True] * 5 + [False] * 15
    with tr.Harness() as h:
        run(app._dispatch_component(tr.FakeInteraction("1", "mail:gifts_page:3:1")))
        assert "gift19 " in _fits(h.panels[-1]) and d["gift_mails"][19]["read"] and not d["gift_mails"][7]["read"]
        run(app._dispatch_component(tr.FakeInteraction("1", "mail:gift_toggle:19:1")))
        assert "gift19 " in _fits(h.panels[-1]) and not d["gift_mails"][19]["read"]            # stays on the same page


def test_a_camp_haul_with_every_species_fits_and_counts_them_all():
    _fresh()
    per = {a: {"count": 3, "value": 123_456_789, "rare": 1, "xp": 1} for a in app.ANIMAL_DATA}
    res = {"count": 3 * len(per), "per_animal": per, "level_ups": 2, "total_xp": 10**9, "total_val": 10**12}
    blob = _fits(app.build_idle_haul_result_components("1", res))
    assert f"**{len(per) - app._HAUL_SPECIES_SHOWN}** more species" in blob


def test_the_longest_update_message_fits():
    _fresh()
    saved = list(app.UPDATE)
    app.UPDATE[:] = [{"title": "T" * 240, "message": "word " * 780, "moderator": "1", "date": 1_700_000_000, "version": "26.12.22.1"},
                     {"title": "Short", "message": "Hello\n* one", "moderator": "1", "date": 1, "version": "1"}]
    try:
        assert "word…" in _fits(app.build_update_components("1", "view", 0))
        assert "Hello\\n* one" in _fits(app.build_update_components("1", "view", 1))         # a normal one is untouched
        _fits(app.build_update_components("1"))
    finally:
        app.UPDATE[:] = saved


def test_dropdown_text_is_plain_and_ends_on_a_word():
    d = _fresh(owned_tools=[t for t in app.TOOLS])
    d["gift_mails"] = [{"sender_name": "x", "amt_str": "1", "message": "", "ts": 1, "read": False}]
    d["gift_mail_notice_seen"] = ""
    labels = [c["label"] for c in _walk(app.build_menu_components("1", "H")) if c.get("label")]
    assert not any("<" in x for x in labels) and "new mail" in str(app.build_menu_components("1", "H"))
    roles = {app.tool_role_info(t)["blurb"] for t in app.TOOLS}
    for row in (app._gear_select_row("1", "track", "x"), app.build_equip_components("1")[0]):
        for o in (o for c in _walk([row]) for o in c.get("options", []) if o["value"] in app.TOOLS):
            text, full = o["description"], app.tool_shop_blurb(o["value"])
            assert len(text) <= 100
            if text != full:
                body = text.rstrip("…")
                assert text.endswith("…") and full.startswith(body) and not full[len(body)].isalnum(), text
    assert any(len(r) > 100 for r in roles)                                         # there is something to shorten


def test_a_screen_discord_refuses_still_gets_an_answer():
    _fresh()
    real = app._dispatch_component, app.report_error_to_owner

    async def refuse(interaction):
        e = app.discord.HTTPException(SimpleNamespace(status=400, reason="Bad Request"), {"code": 50035, "message": "Invalid Form Body"})
        raise e

    async def report(*a, **k):
        return None
    app._dispatch_component, app.report_error_to_owner = refuse, report
    try:
        with tr.Harness() as h:
            run(app.on_interaction(tr.FakeInteraction("1", "x:1")))
            assert len(h.ephemerals) == 1 and "reported" in h.ephemerals[0]
    finally:
        app._dispatch_component, app.report_error_to_owner = real


def test_showcmd_cards_for_a_command_and_a_group():
    paths = app.command_paths()
    assert "inventory" in paths and "giveaway list" in paths
    one = json.dumps(app.build_command_card("balance", paths["balance"], 0), ensure_ascii=False)
    assert "`/balance`" in one and "Options" in one and "(optional)" in one
    group = json.dumps(app.build_command_card("giveaway", paths["giveaway"], 0), ensure_ascii=False)
    assert "`/giveaway list`" in group
    assert app.bot.tree.get_command("showcmd") is not None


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
