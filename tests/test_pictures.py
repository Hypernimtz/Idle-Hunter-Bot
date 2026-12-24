"""The pictures: rarity circles, hunt picture, profile card, look shop.

Runs without pytest:  python tests/test_pictures.py [test name]
"""
import asyncio
import io
import json
import os
import sys
import time
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_races as tr            # noqa: E402  (first: own folder and database, no network, no bot)
import app                         # noqa: E402
import game_data as gd             # noqa: E402
import looks                       # noqa: E402

run = tr.run
U, V = "41", "42"
BY = {r: next(a for a in sorted(gd.ANIMAL_DATA) if gd.ANIMAL_DATA[a].get("rarity") == r) for r in ("common", "rare", "epic", "legendary")}


class Http:
    """Stands in for Discord: keeps every request, message ids count up."""
    def __init__(self):
        self.sent = []

    async def request(self, route, json=None, form=None, files=None, **k):
        import json as _j
        png = None
        if form:
            json = _j.loads(form[0]["value"])
            f = form[1]["value"]
            png = f if isinstance(f, bytes) else f.read()
        self.sent.append(NS(method=route.method, url=route.url, body=(json or {}).get("data") or json, png=png))
        return {"id": str(1000 + len(self.sent))}


def click(cid="x:1", uid=U, mid=77):
    it = tr.FakeInteraction(uid, cid)
    it.client = NS(http=Http())
    it.message = NS(id=mid, flags=NS(ephemeral=False))
    it.response.done = True
    return it


def fresh(uid=U, **over):
    tr._reset()
    app._pics.clear(), app._pic_last.clear(), app._pic_specs.clear(), app._pic_pressed.clear()
    app._data_loaded_ok = True
    d = tr._mk_user(uid, **over)
    d["username"], d["_display_name"] = "ava_plain", "Ava"
    return d


async def settle():
    while app._pic_tasks:
        await asyncio.gather(*list(app._pic_tasks))
        await asyncio.sleep(0)


def result(*animals, **c):
    return {"tool": "Bare Hands", "biome": "village", "biome_name": "Village", "xp": 1, "xp_needed": 100, "level": 1,
            "catches": [{"animal": a, "sell_value": 1234, "xp_earned": 5, "is_rare": False, **c} for a in animals]}


def size(png):
    from PIL import Image
    im = Image.open(io.BytesIO(png))
    im.load()
    return im.size


def walk(n):
    if isinstance(n, list):
        for x in n:
            yield from walk(x)
    elif isinstance(n, dict):
        yield n
        for k in ("components", "accessory"):
            yield from walk(n.get(k))


def ids(comps):
    return [c["custom_id"] for c in walk(comps) if c.get("custom_id")]


# ── the maps ──────────────────────────────────────────────────

def test_every_rarity_has_its_own_circle_and_one_more_dot():
    seen, dots = [], []
    for r in gd.RARITY_KEYS:
        ring, dot = app._rar_ring(r, 72)
        assert ring.size == dot.size == (72, 72) and ring.getbbox()
        assert ring.tobytes() not in seen, r
        seen.append(ring.tobytes())
        dots.append(sum(1 for p in dot.getdata() if p[3] > 200 and min(p[:3]) > 200))
    assert dots[0] == 0 and dots == sorted(dots) and len(set(dots)) == 6, dots


# ── the hunt picture ──────────────────────────────────────────

def test_which_catch_gets_a_picture():
    d = fresh()
    pick = lambda *a, **c: (app._pic_catch(U, result(*a, **c)["catches"], "village") or {}).get("animal")
    assert pick(BY["common"]) is None                                        # an ordinary hunt: never
    assert pick(BY["common"], BY["rare"], BY["epic"]) == BY["epic"]            # the rarest one
    assert pick(BY["epic"]) is None and pick(BY["legendary"]) is None         # not again right away
    app._pic_last[U] -= 301
    assert pick(BY["epic"]) is None and pick(BY["legendary"]) == BY["legendary"]
    assert pick(BY["common"], is_new_species=True) == BY["common"]            # a new animal: always
    app._pic_last.clear()
    d["pictures"] = False
    assert pick(BY["legendary"]) is None and pick(BY["common"], is_new_species=True) is None


def test_the_card_goes_out_first_and_the_picture_follows_as_an_edit():
    fresh()
    it = click()

    async def go():
        panel = app.build_hunt_components(U, result(BY["rare"]))
        t = time.perf_counter()
        await app.send_v2_followup(it, panel)
        first = time.perf_counter() - t
        assert len(it.client.http.sent) == 1 and it.client.http.sent[0].png is None and first < .1
        await settle()
    run(go())
    card, edit = it.client.http.sent
    assert edit.method == "PATCH" and edit.url.endswith("/messages/1001")        # the message that was just sent
    assert size(edit.png) == (looks.HUNT_W, looks.HUNT_H) and len(edit.png) < 150_000
    box = edit.body["components"][0]["components"]
    assert box[0]["type"] == 12 and box[0]["items"][0]["media"]["url"] == "attachment://hunt.png"
    assert box[1] == card.body["components"][0]["components"][0]                  # the text is still the same
    save = next(i for i in ids(edit.body["components"]) if i.startswith("pic:save:"))
    assert not any(i.startswith("pic:") for i in ids(card.body["components"]))
    # Save: the player alone gets the PNG
    it2 = click(save)
    run(app.pic_save(it2, U, save.split(":")[2]))
    assert it2.client.http.sent[0].body["flags"] & 64 and size(it2.client.http.sent[0].png) == (720, 400)
    it3 = click(save, V)
    run(app.pic_save(it3, V, save.split(":")[2]))                                   # not somebody else
    assert it3.client.http.sent[0].png is None


def test_a_press_before_the_picture_is_ready_cancels_it():
    fresh()
    it, real = click(mid=88), looks.hunt_png
    looks.hunt_png = lambda *a: (time.sleep(.2), real(*a))[1]

    async def go():
        await app.smart_update_v2(it, app.build_hunt_components(U, result(BY["rare"])))
        await asyncio.sleep(0.01)
        app.pic_press(click(mid=88))                                             # Hunt Again: this message shows the next hunt now
        await settle()
    try:
        run(go())
    finally:
        looks.hunt_png = real
    assert len(it.client.http.sent) == 1


def test_a_failed_drawing_or_upload_leaves_the_text_card():
    fresh()
    real, it = looks.hunt_png, click()

    async def go(req=None):
        app._pic_last.clear(), app._pics.clear()
        if req:
            it.client.http.request = req
        await app.smart_update_v2(it, app.build_hunt_components(U, result(BY["rare"])))
        await settle()
    try:
        looks.hunt_png = lambda *a: 1 / 0
        run(go())
        assert len(it.client.http.sent) == 1
    finally:
        looks.hunt_png = real
    ok = it.client.http.request

    async def refuse(route, form=None, **k):
        if form:
            raise RuntimeError("gone")
        return await ok(route, form=form, **k)
    run(go(refuse))
    assert len(it.client.http.sent) == 2


def test_without_pillow_everything_is_text():
    fresh()
    it = click()
    looks.OK = False
    try:
        assert app._pic_catch(U, result(BY["legendary"], is_new_species=True)["catches"], "village") is None

        async def go():
            await app.smart_update_v2(it, app.build_hunt_components(U, result(BY["rare"])))
            await settle()
            sid = app.make_share(U, "rare_catch", animal=BY["legendary"], rarity="legendary", biome="village")
            await app.share_send(it, sid)
        run(go())
        assert len(it.client.http.sent) == 2 and all(s.png is None for s in it.client.http.sent)
    finally:
        looks.OK = True


def test_show_off_and_a_beaten_mythical_have_a_picture():
    fresh()
    it, myth = click(), sorted(gd.MYTHIC_CREATURES)[0]
    sid = app.make_share(U, "myth_kill", creature=myth, biome="village", drop="", php=20, first_kill=True)
    sp = app._pic_outcome(U, {"kind": "kill", "creature": myth, "bounty": 5_000, "share_id": sid, "is_new_discovery": True})
    assert sp["won"] and sp["rarity"] == "mythic" and sp["money"] == 5_000
    assert app._pic_outcome(U, {"kind": "death", "creature": myth}) is None
    run(app.share_send(it, sid))
    post = it.client.http.sent[0]
    assert post.png and not post.body["flags"] & 64 and post.body["allowed_mentions"] == {"parse": []}
    assert any(c.get("label") == "Add Idle Hunter" for c in walk(post.body["components"]))
    # a finished region and "Ask for help" are not about one caught animal
    assert app._pic_share_spec({"kind": "first", "first": "region:village", "animal": "", "owner": U}) is None
    assert app._pic_share_spec({"kind": "got_away", "creature": myth, "owner": U}) is None


def test_names_of_every_kind_and_length_can_be_drawn():
    assert looks.clean("𝓡𝓸𝓫𝓲𝓷 🔥", "x")[0] == "Robin"
    assert looks.clean("🔥🔥🔥", "ava_plain")[0] == "ava_plain"
    assert looks.clean("", "")[0] == ""
    long_animal = max(list(gd.ANIMAL_DATA) + list(gd.MYTHIC_CREATURES), key=len)
    for name in ("", "🔥", "A" * 32, "W W W W W W W W W W W W W W W W", "日本語の名前", "Жанна", "a\nb\u202ec\u0000", "Ünïcödé Ñame"):
        for animal in (long_animal, "Elk", ""):
            assert size(looks.hunt_png(dict(animal=animal, rarity="mythic", region="nowhere", region_name="Volcanic Highlands", color=0xFF0000,
                                            hunter=name, spare="", money=10 ** 18, perfect=True, new=True, won=True)))[0] == 720


def test_every_region_draws_small_and_fast():
    slow = []
    for r in gd.BIOME_NAMES:
        assert r in looks.SCENES, r
        for again in (False, True):
            t = time.process_time()
            png = looks.hunt_png(dict(animal="Greater Bird-of-Paradise", rarity="epic", region=r, region_name=r, hunter="Ava", money=5))
            slow.append((again, time.process_time() - t))
            assert len(png) < 150_000, (r, len(png))
    first, later = (sorted(t for a, t in slow if a == k)[len(slow) // 4] for k in (False, True))
    print(f"       hunt picture: {first * 1000:.0f} ms the first time in a region, then {later * 1000:.0f} ms")
    assert first < .4 and later < .2                                              # (the build computer; a Pi 3B is about 10 times slower)


# ── the profile card ──────────────────────────────────────────

def test_profile_has_a_picture_and_a_text_version():
    d = fresh(level=12, equipped_title="Rookie Hunter", record={BY["rare"]: {"count": 7, "best": 10}, BY["common"]: {"count": 2, "best": 5}})
    d["badges"] = {k: {"tier": 1} for k in list(gd.BADGES)[:12]}
    show = lambda it, **k: run(app.profile_show(it, U, "Ava", **k))
    it = click()
    show(it, new=True)
    msg = it.client.http.sent[0]
    text = json.dumps(msg.body["components"], ensure_ascii=False)
    assert size(msg.png) == (looks.CARD_W, looks.CARD_H) and len(msg.png) < 150_000 and "attachment://profile.png" in text
    assert "Rookie Hunter" not in text                                         # it is on the picture
    spec, icons = app._card_facts(U, "Ava")
    assert spec["animal"] == BY["rare"] and spec["title"] == "Rookie Hunter" and len(icons) <= 8 and len(spec["stats"]) <= 4
    # hidden sections are hidden on the picture too, and money is never on it
    d["profile_show"] = ["wealth"]
    spec, icons = app._card_facts(U, "Ava")
    assert spec["title"] == "" and not icons and "123456" not in json.dumps(spec)
    d["profile_show"] = None
    # text: pictures off (the reader decides), no Pillow, too slow, upload refused
    tr._mk_user(V, pictures=False)
    for how in ("off", "pillow", "slow", "refused"):
        it, real = click(), looks.card_png
        app._pics.clear()
        ok = it.client.http.request
        if how == "pillow":
            looks.OK = False
        if how == "slow":
            looks.card_png, app.PROFILE_PIC_WAIT_S = (lambda *a: (time.sleep(.3), real(*a))[1]), .05
        if how == "refused":
            async def no(route, form=None, **k):
                if form:
                    raise app.discord.HTTPException(NS(status=400, reason="no"), "no")
                return await ok(route, **k)
            it.client.http.request = no
        try:
            show(it, new=True, viewer_id=V if how == "off" else None)
            run(settle())
        finally:
            looks.OK, looks.card_png, app.PROFILE_PIC_WAIT_S = True, real, 2.5
        text = json.dumps([s.body for s in it.client.http.sent], ensure_ascii=False)
        assert len(it.client.http.sent) == 1 and "attachment://" not in text and "Rookie Hunter" in text, how


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    failed, only = 0, sys.argv[1:]
    tests = [n for n in list(globals()) if n.startswith("test_") and (not only or n in only)]
    for name in tests:
        try:
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    run(app.backend.close_databases())
    print(f"{failed} FAILED" if failed else f"all {len(tests)} tests passed")
    sys.exit(1 if failed else 0)
