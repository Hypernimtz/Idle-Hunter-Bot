"""Offline checks for the support commands: /verify, /suggest, /report, /refer, /rules, /tutorial.

    python tests/test_support.py
"""
import asyncio
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import _isolate                                                    # noqa: F401,E402
import test_races as tr                                            # noqa: E402  (first: it stubs bot.run before importing app)
import app                                                         # noqa: E402
import backend                                                     # noqa: E402

run = tr.run
U, V = "700000000000000001", "700000000000000002"


class Fake:
    """Records what a player sees: panels and modals (`.shown`, `.modals`) and what is posted to channels (`.posts`)."""
    NAMES = ("smart_update_v2", "send_ephemeral_v2", "send_v2_followup", "check_everything", "is_admin")

    def __init__(self, admin=False, broken=False):
        self.admin, self.broken = admin, broken

    def __enter__(self):
        self.saved = {n: getattr(app, n) for n in self.NAMES}
        self.shown, self.modals, self.posts = [], [], []

        async def panel(it, comps, **k):
            it.response.done = True
            self.shown.append(json.dumps(app._clean_components(comps), ensure_ascii=False))

        async def eph(it, text, color=0):
            it.response.done = True
            self.shown.append(text)

        async def noop(*a, **k):
            return None
        fake = self

        class Http:
            async def request(self, route, **k):
                if fake.broken:
                    raise RuntimeError("discord down")
                fake.posts.append((route.path, k.get("json") or {}))
                await asyncio.sleep(0)
                return {"id": "42"}
        app.smart_update_v2 = app.send_v2_followup = panel
        app.send_ephemeral_v2, app.check_everything = eph, noop
        app.is_admin = lambda it: self.admin
        self.http, app.bot.http = app.bot.http, Http()
        return self

    def __exit__(self, *a):
        for n, f in self.saved.items():
            setattr(app, n, f)
        app.bot.http = self.http

    def it(self, uid, cid="", values=None, resolved=None):
        it = tr.FakeInteraction(uid, cid, values)
        it.user.name = f"name{uid[-1]}"
        it.user.display_avatar = None
        if resolved:
            it.data["resolved"] = resolved

        async def modal(m):
            it.response.done = True
            self.modals.append(m)
        it.response.send_modal = modal
        return it

    def click(self, uid, cid, values=None, resolved=None):
        run(app._dispatch_component(self.it(uid, cid, values, resolved)))

    def slash(self, cmd, uid, *a):
        run(cmd.callback(self.it(uid), *a))


def _fill(modal, **vals):
    for k, v in vals.items():
        getattr(modal, k)._value = v
    return modal


def _form(cls):
    async def go():                                          # a form can only be built inside the loop
        return cls(U)
    return run(go())


def _new(**over):
    tr._reset()
    tr._mk_user(V)
    return tr._mk_user(U, level=50, **over)


def _submit(fake, modal, n=1):
    async def go():
        await asyncio.gather(*[modal.on_submit(fake.it(U)) for _ in range(n)])
    run(go())


# ── /verify ───────────────────────────────────────────────────
def test_verify_card_button_opens_the_form_and_the_code_unlocks():
    d = _new(verify={"needed": True, "time": 0, "code": "AbCd"})
    with Fake() as f:
        f.slash(app.verify_cmd, U)
        assert "AbCd" in f.shown[-1] and f"verify:enter:{U}" in f.shown[-1]
        f.click(U, f"nav:shop:{U}")                          # locked: any other button shows the same card
        assert f"verify:enter:{U}" in f.shown[-1] and not f.modals
        f.click(U, f"verify:enter:{U}")
        m = f.modals[-1]
        m.code_in._value = "nope"
        _submit(f, m)
        assert "Wrong Code" in f.shown[-1] and d["verify"]["needed"] and d["verify"]["fails"] == 1
        m.code_in._value = " abcd "
        _submit(f, m, 2)                                     # a double press
        assert not d["verify"]["needed"] and d["verify"]["fails"] == 0
        assert f"hunt:again:{U}" in f.shown[-1]
        f.click(U, f"verify:refresh:{U}")                    # the old card's button still works
        assert "Verified" in f.shown[-1]


def test_verify_lockout_counts_for_the_button_too():
    d = _new(verify={"needed": True, "time": 0, "code": "AbCd"})
    with Fake() as f:
        m = _form(app.VerifyModal)
        m.code_in._value = "nope"
        for _ in range(app.VERIFY_MAX_FAILS):
            _submit(f, m)
        assert "locked" in f.shown[-1] and d["verify"]["lock_until"] > time.time()
        m.code_in._value = d["verify"]["code"]
        _submit(f, m)
        assert "Too many wrong codes" in f.shown[-1] and d["verify"]["needed"]
        n = len(f.modals)
        f.click(U, f"verify:enter:{U}")                      # no form while locked, the card says when
        assert len(f.modals) == n and "Too many wrong codes" in f.shown[-1]


# ── /suggest ──────────────────────────────────────────────────
def test_suggest_form_posts_once_and_keeps_the_cooldown():
    d = _new()
    with Fake() as f:
        f.slash(app.suggest_cmd, U)
        m = _fill(f.modals[-1], title_in="More boats", text_in="Please add boats to the sunken coast.")
        _submit(f, m, 2)
        assert len(f.posts) == 1 and "More boats" in json.dumps(f.posts[0][1])
        assert str(app.SUGGESTION_CHANNEL_ID) in str(f.posts[0][0]) or "messages" in f.posts[0][0]
        assert d["last_suggest"] > time.time() - 5 and any("again in" in s for s in f.shown)
        n = len(f.modals)
        f.slash(app.suggest_cmd, U)
        assert len(f.modals) == n and "again in" in f.shown[-1]      # told before typing anything
    entry = [e for e in app._suggestion_store.values() if e["title"] == "More boats"][-1]
    labels = [b["label"] for b in app._suggestion_msg_components(entry, U, "x")[0]["components"][2]["components"]]
    assert all("<" not in l and "`" not in l for l in labels), labels


def test_suggest_needs_level_5_and_20_characters():
    d = _new()
    d["level"] = 4
    with Fake() as f:
        f.slash(app.suggest_cmd, U)
        assert not f.modals and "Level 5" in f.shown[-1]
        d["level"] = 5
        _submit(f, _fill(_form(app.SuggestModal), title_in="Hey", text_in="short"))
        assert not f.posts and "20 characters" in f.shown[-1] and not d.get("last_suggest")


def test_a_failed_post_says_so_and_gives_the_cooldown_back():
    d = _new()
    with Fake(broken=True) as f:
        _submit(f, _fill(_form(app.SuggestModal), title_in="Boats", text_in="Please add boats to the game."))
        assert "try again" in f.shown[-1] and not d["last_suggest"]


def test_forms_respect_the_ban_and_verify_gates():
    _new(verify={"needed": True, "time": 0, "code": "AbCd"})
    with Fake() as f:
        _submit(f, _fill(_form(app.SuggestModal), title_in="Boats", text_in="Please add boats to the game."))
        _submit(f, _fill(_form(app.ReportModal), title_in="Broken", text_in="The shop button does nothing at all."))
        assert not f.posts and "Verification" in f.shown[-1]


# ── /report ───────────────────────────────────────────────────
def test_report_a_bug_and_a_player():
    d = _new()
    who = {"users": {V: {"username": "vic", "global_name": "Vic"}}}
    with Fake() as f:
        f.slash(app.report_cmd, U)
        assert f"report:bug:{U}" in f.shown[-1] and f"report:player:{U}" in f.shown[-1]
        f.click(U, f"report:bug:{U}")
        _submit(f, _fill(f.modals[-1], title_in="Shop", text_in="The shop button does nothing at all."), 2)
        assert len(f.posts) == 1 and "Bug report: Shop" in json.dumps(f.posts[0][1])
        n = len(f.modals)
        f.click(U, f"report:player:{U}", [V], who)
        assert len(f.modals) == n and "another report in" in f.shown[-1]
        d["last_report"] = 0
        f.click(U, f"report:player:{U}", [U], who)
        assert len(f.modals) == n and "yourself" in f.shown[-1]
        f.click(U, f"report:player:{U}", [V], who)
        _submit(f, _fill(f.modals[-1], title_in="Rude", text_in="Said some very rude things to me."))
        body = json.dumps(f.posts[-1][1])
        assert "Player report: Rude" in body and "Vic" in body and V in body
        n = len(f.modals)
        f.click(V, f"report:bug:{U}")                        # somebody else's panel
        assert len(f.modals) == n


# ── /refer, /rules, /tutorial ─────────────────────────────────
def test_refer_enter_code_button_only_while_it_can_work():
    d = _new()
    d["level"] = 3
    code = run(app._referral_get_code(V))
    with Fake() as f:
        f.slash(app.refer_cmd, U)
        assert f"refer:code:{U}" in f.shown[-1]
        f.click(U, f"refer:code:{U}")
        _submit(f, _fill(f.modals[-1], code_in=code))
        assert "Referral set" in f.shown[-1], f.shown[-1]
        f.slash(app.refer_cmd, U)
        assert f"refer:code:{U}" not in f.shown[-1]
        d["level"] = app.REFERRAL_CODE_MAX_LEVEL + 1
        f.slash(app.refer_cmd, U, code)                      # the typed form still answers
        assert "before Level" in f.shown[-1]


def test_rules_short_first_and_every_rule_reachable():
    _new()
    seen = ""
    with Fake() as f:
        f.click(U, f"rules:short:{U}")
        assert f"rules:all:{U}" in f.shown[-1]
        f.click(U, f"rules:all:{U}")
        for _ in range(10):
            seen += f.shown[-1]
            f.click(U, f"rules:next:{U}")
    for num, title, desc in app.RULES:
        assert f"**{num}. {title}**\\n" in seen, title


def test_tutorial_topics_have_a_button_that_leads_there():
    _new()
    with Fake() as f:
        for i, (title, _) in enumerate(app.TUTORIAL_GUIDE):
            assert title in app._TUTORIAL_GO, title
            f.click(U, f"tutorial_guide:pick:{U}", [str(i)])
            assert f"{app._TUTORIAL_GO[title][2]}:{U}" in f.shown[-1]
            f.click(U, f"{app._TUTORIAL_GO[title][2]}:{U}")
            assert "Something went wrong" not in f.shown[-1]


# ── /bot: what used to be subcommands ─────────────────────────
def test_admin_panel_holds_the_old_bot_and_update_commands():
    _new()
    admin = app.BOT_ADMIN_ID[0]
    tr._mk_user(admin)
    keep = app.DEV_MAIL, list(app.UPDATE), app.SEASON_BANNER_URL
    casts = []
    real = app._broadcast_update, app.season_fetch_banner, app._write_json_bg

    async def cast(entry):
        casts.append(entry["title"])

    async def fetch():
        return None
    app._broadcast_update, app.season_fetch_banner, app._write_json_bg = cast, fetch, lambda *a: None
    try:
        with Fake(admin=True) as f:
            f.slash(app.admin_cmd, admin)
            for cid in ("insp:home", "updadm:refresh", "admin:modal:dev_mail", "admin:modal:season_picture"):
                assert f"{cid}:{admin}" in f.shown[-1], cid
            assert {o[0] for o in app._ADMIN_SECTION_ACTIONS["player"]} >= {"ban", "unban", "warn"}
            f.click(admin, f"admin:nav:info:{admin}")
            assert f"insp:eco:money:{admin}" in f.shown[-1] and f"admin:modal:funnel:{admin}" in f.shown[-1]

            def fill(cid, **vals):
                f.click(admin, cid)
                m = _fill(f.modals[-1], **vals)
                run(m.on_submit(f.it(admin)))
                run(asyncio.sleep(0))
            fill(f"admin:modal:dev_mail:{admin}", msg_in="Hello hunters")
            assert app.DEV_MAIL != "Hello hunters" and "Hello hunters" in f.shown[-1]         # shown first, sent with Confirm
            f.click(admin, f"admin:confirm:{next(iter(app._admin_pending))}:{admin}")
            assert app.DEV_MAIL == "Hello hunters" and app.data[U]["mail_dev_content_read"] == ""
            fill(f"admin:modal:season_picture:{admin}", url_in="")
            assert "cleared" in f.shown[-1]
            fill(f"admin:modal:funnel:{admin}", days_in="7")
            assert "last 7 days" in f.shown[-1]
            app.UPDATE[:] = [{"id": 1, "title": "Old", "message": "m", "moderator": admin, "date": 1}]
            fill(f"updadm:add:{admin}", title_in="New", body_in="text", where_in="")
            fill(f"updadm:add:{admin}", title_in="Very first", body_in="text", where_in="first")
            assert [u["title"] for u in app.UPDATE] == ["Very first", "Old", "New"] and casts == ["New", "Very first"]
            assert [u["id"] for u in app.UPDATE] == [1, 2, 3] and app.LATEST_UPDATE["title"] == "New"
        with Fake() as f:                                    # not an admin
            for cid in (f"admin:modal:dev_mail:{U}", f"updadm:add:{U}", f"insp:form:find:0:{U}", f"gwa:start:{U}"):
                f.click(U, cid)
                assert not f.modals and "Admins only" in f.shown[-1], cid
        assert app.admin_cmd.checks and app.inspect_cmd.checks
    finally:
        app.DEV_MAIL, app.UPDATE[:], app.SEASON_BANNER_URL = keep
        app._broadcast_update, app.season_fetch_banner, app._write_json_bg = real


def _all_tests():
    return [n for n in globals() if n.startswith("test_")]


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    app._data_loaded_ok = True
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
    try:
        run(backend.close_databases())
    except Exception:
        pass
    print(f"{failed} FAILED" if failed else f"all {len(_all_tests())} tests passed")
    sys.exit(1 if failed else 0)
