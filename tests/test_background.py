"""A background of your own on the profile card: the form, the file, the team's yes or no, and what stays afterwards.

Runs without pytest:  python tests/test_background.py [test name]
"""
import asyncio
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_pictures as tp         # noqa: E402  (first: own folder and database, no network, no bot)
import test_races as tr            # noqa: E402
import app                         # noqa: E402
import looks                       # noqa: E402
from PIL import Image              # noqa: E402

run, U, V, ADMIN = tp.run, tp.U, tp.V, "900"
CDN = "https://cdn.discordapp.com/ephemeral-attachments/1/2/me.png?ex=1"


def picture(size=(1200, 500), color=(200, 30, 40), fmt="PNG", **k):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt, **k)
    return buf.getvalue()


def fresh(**over):
    run(tr._ensure_db())
    app._handled_ixs.clear() if hasattr(app, "_handled_ixs") else None
    d = tp.fresh(**{"level": 12, **over})
    app._status_last.clear()
    return d


def send(raw, uid=U, owner=None, url=CDN, size=None, kind="bg"):
    """The form comes back with this file; the answers Discord got."""
    it = tp.click(uid=uid)
    it.response.done = False
    it.type = app.discord.InteractionType.modal_submit
    it.data = {"custom_id": f"{kind}file:{owner or uid}", "components": [{"type": 18, "component": {"type": 19, "custom_id": "file", "values": ["5"]}}],
               "resolved": {"attachments": {"5": {"url": url, "size": len(raw) if size is None else size}}}}
    real, said, posts = app._bg_download, app.send_ephemeral_v2, []
    it.said = []

    async def load(u):
        return raw

    async def say(_it, text, color=0):
        it.said.append(text)

    async def post(title, body, color, **k):
        posts.append((title, body))
        return True
    old_post, it.posts = app.status_post, posts
    if url == CDN:
        app._bg_download = load
    try:
        async def go():
            await app._dispatch_component(it)
            await asyncio.sleep(0)
            await asyncio.sleep(0)
        with tr.Harness():
            app.send_ephemeral_v2, app.status_post = say, post
            run(go())
    finally:
        app._bg_download, app.send_ephemeral_v2, app.status_post = real, said, old_post
    return it


def row(uid=U, kind="bg"):
    v = (app.data[uid].get(kind) or {}).get("v", 0)
    return run(app.backend.background_get(uid, v, kind)) if v else None


def staff(cid, uid=ADMIN):
    it = tp.click(cid, uid)
    it.response.done = False
    old = app.BOT_ADMIN_ID
    app.BOT_ADMIN_ID = [ADMIN]
    if ADMIN not in app.data:
        tr._mk_user(ADMIN)
    try:
        with tr.Harness():
            run(app._dispatch_component(it))
    finally:
        app.BOT_ADMIN_ID = old
    return it


# ── the file ──────────────────────────────────────────────────

def test_only_real_pictures_get_through_and_nothing_else_of_the_file_stays():
    exif = Image.Exif()
    exif[0x010E] = "SECRET PLACE"
    for raw in (picture(), picture(fmt="JPEG", exif=exif), picture(fmt="WEBP"), picture((300, 2000))):
        jpeg = looks.fit_background(raw)
        im = Image.open(io.BytesIO(jpeg))
        assert im.format == "JPEG" and im.size == (looks.CARD_W, looks.CARD_H) and b"SECRET" not in jpeg and not im.getexif()
    clear = io.BytesIO()
    Image.new("RGBA", (400, 400), (255, 0, 0, 0)).save(clear, "PNG")
    assert max(Image.open(io.BytesIO(looks.fit_background(clear.getvalue()))).getpixel((9, 9))) < 60      # see-through becomes dark
    gif = io.BytesIO()
    Image.new("P", (400, 400)).save(gif, "GIF")
    for bad in (b"", b"<svg/>", b"not a picture", gif.getvalue(), picture()[:300], picture((50, 50)), picture((9000, 9000))):
        assert looks.fit_background(bad) is None


def test_the_file_only_comes_from_discord():
    for url in ("http://cdn.discordapp.com/a.png", "https://evil.example/a.png", "https://cdn.discordapp.com.evil.example/a.png",
                "https://cdn.discordapp.com@evil.example/a.png", "file:///etc/passwd", ""):
        assert run(app._bg_download(url)) is None, url


# ── the player ────────────────────────────────────────────────

def test_the_button_opens_a_form_with_a_file_picker():
    fresh()
    comps = app.build_profile_components(U, "Ava", "main", editor=True)
    assert f"profile:bgup:{U}" in tp.ids(comps) and f"profile:bgoff:{U}" not in tp.ids(comps)
    tr._mk_user(V)
    assert f"profile:bgup:{U}" not in tp.ids(app.build_profile_components(U, "Ava", "main", viewer_id=V, editor=True))
    assert app._cid_opens_modal(["profile", "bgup", U], [])
    sent, real = [], app._raw

    async def raw(_it, payload):
        sent.append(payload)
    app._raw = raw
    try:
        it = tp.click(f"profile:bgup:{U}")
        it.response.done = False
        with tr.Harness():
            run(app._dispatch_component(it))
    finally:
        app._raw = real
    form = sent[0]["data"]
    pick = form["components"][0]
    assert sent[0]["type"] == 9 and form["custom_id"] == f"bgfile:{U}" and pick["type"] == 18 and pick["component"]["type"] == 19
    assert len(form["title"]) <= 45 and len(pick["label"]) <= 45 and len(pick["description"]) <= 100


def test_a_picture_waits_and_only_shows_after_the_yes():
    d = fresh()
    it = send(picture())
    v = d["bg"]["v"]
    assert not it.said and d["bg"]["ok"] is False and row() and len(it.posts) == 1
    assert U not in it.posts[0][1] and "Ava" not in it.posts[0][1]                       # the notice names nobody
    mine = [s for s in it.client.http.sent if (s.body.get("flags", 0) & 64)]
    assert len(mine) == 1 and mine[0].png and "Only you see this" in json.dumps(mine[0].body)          # the preview is private
    assert "bg" not in app._card_facts(U, "Ava")[0]                                      # nobody sees it yet
    before = run(app._card_png(U, "Ava"))
    see = staff(f"admin:nav:pictures:{ADMIN}")
    text = json.dumps(see.client.http.sent[-1].body, ensure_ascii=False)
    assert "attachment://background.jpg" in text and f"admin:bg:yes-{U}-{v}-bg:{ADMIN}" in text and see.client.http.sent[-1].png == row()
    staff(f"admin:bg:yes-{U}-{v}:{ADMIN}")
    assert d["bg"]["ok"] and app._card_facts(U, "Ava")[0]["bg"] == [U, v] and "background" in d["inbox"][-1]["t"]
    after = run(app._card_png(U, "Ava"))
    px = Image.open(io.BytesIO(after)).convert("RGB").getpixel((500, 50))
    assert after != before and px[0] > 180 and px[1] < 60, px
    assert "bg" not in app._card_facts(U, "Ava", banner="forest_path")[0]                 # trying on a banner in the shop
    # a new picture waits again, and the old button can't say yes to it
    send(picture(color=(10, 200, 10)))
    assert d["bg"]["v"] > v and not d["bg"]["ok"]
    staff(f"admin:bg:yes-{U}-{v}:{ADMIN}")
    assert not d["bg"]["ok"]
    staff(f"admin:bg:no-{U}-{v}:{ADMIN}")
    assert d["bg"]["v"]


def test_no_never_and_allow():
    d = fresh()
    send(picture())
    staff(f"admin:bg:no-{U}-{d['bg']['v']}:{ADMIN}")
    assert not d["bg"].get("v") and d["bg"]["n"] == 1 and "took your background away" in d["inbox"][-1]["t"]
    assert run(app.backend.background_get(U, 1)) is None and not app.backgrounds_waiting()
    send(picture())
    staff(f"admin:bg:never-{U}-{d['bg']['v']}:{ADMIN}")
    assert d["bg"]["no"] is True and not d["bg"].get("v")
    it = send(picture())
    assert it.said and not d["bg"].get("v")
    assert "bn" not in d and "turned your own pictures off" in it.said[0]
    assert "turned this off" in json.dumps(app.build_profile_components(U, "Ava", "main", editor=True))
    staff(f"admin:bg:allow-{U}-0:{ADMIN}")
    assert d["bg"]["no"] is False
    send(picture())
    assert d["bg"]["v"]


def test_nobody_else_decides_or_sends_for_somebody():
    d = fresh()
    tr._mk_user(V)
    send(picture())
    v = d["bg"]["v"]
    for cid in (f"admin:bg:yes-{U}-{v}:{V}", f"admin:bg:yes-{U}-{v}:{ADMIN}", f"admin:nav:pictures:{V}"):
        it = staff(cid, V)
        assert not d["bg"]["ok"] and not any(s.png for s in it.client.http.sent)
    send(picture(color=(1, 2, 3)), uid=V, owner=U)                                       # somebody else's form
    assert d["bg"]["v"] == v and "bg" not in app.data[V]


def test_limits_and_bad_files():
    d = fresh()
    for raw, over in ((b"no picture", {}), (picture(), {"size": app.BG_MAX_BYTES + 1}), (picture(), {"url": "https://evil.example/a.png"})):
        it = send(raw, **over)
        assert "can't be used" in it.said[0] and not d.get("bg")
    for i in range(app.BG_PER_DAY):
        assert not send(picture()).said
    v = d["bg"]["v"]
    assert "a day" in send(picture()).said[0] and d["bg"]["v"] == v
    d["bg"]["day"] = "2020-01-01"
    assert not send(picture()).said and d["bg"]["n"] == 1


def test_take_it_off_yourself_and_a_reset_keeps_it():
    d = fresh()
    send(picture())
    run(app.background_yes(U, d["bg"]["v"]))
    with tr.Harness():
        app.apply_account_reset(U, prestige=True)
    assert d["bg"]["ok"] and row()
    it = tp.click(f"profile:bgoff:{U}")
    with tr.Harness():
        run(app._dispatch_component(it))
    assert not d["bg"].get("v") and "bg" not in app._card_facts(U, "Ava")[0]


def test_a_lost_picture_falls_back_to_the_banner_and_deleting_a_player_takes_it():
    d = fresh()
    plain = run(app._card_png(U, "Ava"))
    d["bg"] = {"v": 5, "ok": True}                                                       # the row is missing
    app._pics.clear()
    assert run(app._card_png(U, "Ava")) == plain
    d["bg"] = {}
    send(picture())
    v = d["bg"]["v"]
    assert run(app.backend.background_get(U, v))
    run(app.backend.forget_user(U))
    assert run(app.backend.background_get(U, v)) is None


def shop(cid, *values):
    it = tp.click(cid)
    it.data["values"] = list(values)
    if app._cid_opens_modal(cid.split(":"), []):
        it.response.done = False
    with tr.Harness():
        run(app._dispatch_component(it))
    return it.client.http.sent


def test_a_banner_of_your_own_costs_money_once():
    price = looks.LOOKS[app.OWN_BANNER]["price"]
    d = fresh(money=price - 1)
    it = send(picture((1600, 380)), kind="bn")                                           # not bought: nothing is taken
    assert "Buy this banner first" in it.said[0] and "bn" not in d
    assert "don't have" in run(app.look_buy(U, app.OWN_BANNER)) and d["money"] == price - 1
    d["money"] = price + 7

    async def twice():
        return await asyncio.gather(*(app.look_buy(U, app.OWN_BANNER) for _ in range(3)))
    said = run(twice())
    assert d["money"] == 7 and sum("Send a picture" in s for s in said) == 1
    assert app.look_on(U, "banner") == "meadow"                                          # nothing changes before there is a picture
    forms, real = [], app._raw

    async def raw(_it, payload):
        forms.append(payload)
    app._raw = raw
    try:
        shop(f"looks:up:{app.OWN_BANNER}:{U}")
    finally:
        app._raw = real
    assert forms[0]["data"]["custom_id"] == f"bnfile:{U}" and len(forms[0]["data"]["components"][0]["description"]) <= 100
    # it waits, only the player and the team see it
    plain = run(app._card_png(U, "Ava"))
    it = send(picture((1600, 380)), kind="bn")
    v = d["bn"]["v"]
    assert not it.said and Image.open(io.BytesIO(row(kind="bn"))).size == (looks.CARD_W, looks.BANNER_H) and "banner" in it.posts[0][1]
    assert len([s for s in it.client.http.sent if s.body.get("flags", 0) & 64 and s.png]) == 1
    assert run(app._card_png(U, "Ava")) == plain and app.backgrounds_waiting() == [(U, "bn")]
    see = staff(f"admin:nav:pictures:{ADMIN}").client.http.sent[-1]
    assert f"admin:bg:yes-{U}-{v}-bn:{ADMIN}" in json.dumps(see.body) and see.png == row(kind="bn")
    staff(f"admin:bg:yes-{U}-{v}:{ADMIN}")                                               # the button of a background: not this one
    assert not d["bn"]["ok"]
    staff(f"admin:bg:yes-{U}-{v}-bn:{ADMIN}")
    assert d["bn"]["ok"] and app.look_on(U, "banner") == app.OWN_BANNER and "banner" in d["inbox"][-1]["t"]
    px = lambda png, at: Image.open(io.BytesIO(png)).convert("RGB").getpixel(at)
    card = run(app._card_png(U, "Ava"))
    assert px(card, (500, 50))[0] > 180 and px(card, (500, 50))[1] < 60
    # together with a background: the banner on top, the background below
    send(picture(color=(10, 200, 10)))
    run(app.background_yes(U, d["bg"]["v"]))
    both = run(app._card_png(U, "Ava"))
    assert px(both, (500, 50))[0] > 180 and px(both, (4, 455)) != px(card, (4, 455)) and px(both, (4, 455))[1] > px(both, (4, 455))[0]
    # another banner, and back, for free; a prestige keeps it; a new picture is free but has to be looked at
    run(app.look_wear(U, "meadow"))
    assert "bn" not in app._card_facts(U, "Ava")[0]
    run(app.look_wear(U, app.OWN_BANNER))
    with tr.Harness():
        app.apply_account_reset(U, prestige=True)
    assert app._card_facts(U, "Ava")[0]["bn"] == [U, v] and app.look_owned(U, app.OWN_BANNER)
    send(picture(color=(1, 2, 200)), kind="bn")
    assert not d["bn"]["ok"] and app.look_on(U, "banner") == "meadow" and d["money"] == 0
    shop(f"looks:drop:{app.OWN_BANNER}:{U}")
    assert not d["bn"].get("v") and row(kind="bn") is None and d["bg"]["ok"] and app.look_owned(U, app.OWN_BANNER)


def test_never_again_counts_for_both_and_a_lost_banner_shows_the_plain_one():
    d = fresh(looks={"own": [app.OWN_BANNER], "on": {"banner": app.OWN_BANNER}}, money=10 ** 9)
    send(picture())
    run(app.background_yes(U, d["bg"]["v"]))
    send(picture(), kind="bn")
    staff(f"admin:bg:never-{U}-{d['bn']['v']}-bn:{ADMIN}")
    assert d["bg"]["no"] and d["bg"]["ok"] and not d["bn"].get("v")
    for kind in ("bg", "bn"):
        assert "turned your own pictures off" in send(picture(), kind=kind).said[0]
    staff(f"admin:bg:allow-{U}-{d['bg']['v']}-bg:{ADMIN}")
    assert d["bg"]["no"] is False and d["bg"]["ok"] and row()                             # being allowed again takes nothing away
    d["bg"], d["looks"] = {"no": True}, {}
    assert "turned your own pictures off" in run(app.look_buy(U, app.OWN_BANNER)) and d["money"] == 10 ** 9
    d["bg"], d["looks"] = {}, {}
    app._pics.clear()
    plain = run(app._card_png(U, "Ava"))
    d["looks"], d["bn"] = {"own": [app.OWN_BANNER], "on": {"banner": app.OWN_BANNER}}, {"v": 5, "ok": True}      # the row is missing
    app._pics.clear()
    assert run(app._card_png(U, "Ava")) == plain
    d["bn"] = {}
    send(picture(), kind="bn")
    v = d["bn"]["v"]
    run(app.backend.forget_user(U))
    assert run(app.backend.background_get(U, v, "bn")) is None


def test_every_screen_fits():
    import test_admin_tools as ta
    d = fresh(badges={}, record={})
    for bg in ({}, {"v": 5, "ok": False}, {"v": 5, "ok": True}, {"no": True}):
        d["bg"] = bg
        ta._check(app.build_profile_components(U, "Ava", "main", picture=True, editor=True))
        for own in ([], [app.OWN_BANNER]):
            for bn in ({}, {"v": 5, "ok": False}, {"v": 5, "ok": True}):
                for on in ({}, {"banner": app.OWN_BANNER}):
                    d["looks"], d["bn"] = {"own": own, "on": on}, bn
                    ta._check(app.build_looks_components(U, "banner", app.OWN_BANNER, "note", True))
    ta_ok = [s[0] for s in app._ADMIN_SECTIONS]
    assert "pictures" in ta_ok and len(ta_ok) <= 25 and all(k in app._ADMIN_SECTION_LABEL for k in ta_ok)


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    todo = sys.argv[1:] or sorted(n for n in globals() if n.startswith("test_"))
    bad = 0
    for name in todo:
        try:
            globals()[name]()
            print("  ok  ", name, flush=True)
        except Exception:
            import traceback
            traceback.print_exc()
            print("  FAIL", name, flush=True)
            bad += 1
    run(app.backend.close_databases())
    print(f"{len(todo) - bad} of {len(todo)} passed")
    sys.exit(bool(bad))
