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


# ── the look shop ─────────────────────────────────────────────

def test_the_table_is_complete_and_the_prices_climb():
    kinds = {k: [v for v in looks.LOOKS.values() if v["kind"] == k] for k in looks.KINDS}
    assert len(kinds["banner"]) >= 12 and len(kinds["style"]) >= 6 and len(kinds["frame"]) >= 6
    for key, it in looks.LOOKS.items():
        assert sum(bool(it.get(k)) for k in ("price", "gems", "earn")) <= 1 and len(it["name"]) <= 24 and ":" not in key, key
        assert it.get("gems", 0) <= 100 and (not it.get("earn") or it["earn"] in app._LOOK_EARN), key           # gems are real money
        assert not it.get("scene") or it["scene"] in looks.SCENES, key
        assert not it.get("art") or it["art"] in looks._PATTERNS, key
    for k, items in kinds.items():
        prices = [v["price"] for v in items if v.get("price")]
        assert prices == sorted(prices) and looks.is_free(looks.DEFAULT[k]) and len(items) <= 25


def test_two_quick_presses_pay_once():
    d = fresh(money=1_000_000)

    async def go():
        return await asyncio.gather(*(app.look_buy(U, "forest_path") for _ in range(4)))
    notes = run(go())
    assert d["money"] == 960_000 and d["looks"] == {"own": ["forest_path"], "on": {"banner": "forest_path"}}
    assert sum("is yours, and you use it now" in n for n in notes) == 1 and app.look_on(U, "banner") == "forest_path"


def test_too_little_money_earned_ones_and_wrong_keys_change_nothing():
    d = fresh(money=39_999, gems=49)
    for key in ("forest_path", "paw_prints", "royal", "claws", "nonsense", "meadow"):
        run(app.look_buy(U, key))
        run(app.look_wear(U, key))
        assert d["money"] == 39_999 and d["gems"] == 49 and not (d.get("looks") or {}).get("own"), key
    assert app.look_on(U, "banner") == "meadow" and app.look_on(U, "frame") == "none"
    d["gems"] = 50
    run(app.look_buy(U, "paw_prints"))
    assert d["gems"] == 0 and d["money"] == 39_999 and app.look_on(U, "banner") == "paw_prints"
    d["looks"]["on"] = {"banner": "royal", "style": "wood", "frame": "gone"}               # edited or removed: back to the default
    assert [app.look_on(U, k) for k in looks.KINDS] == ["meadow", "night", "none"]


def test_goals_open_the_earned_looks():
    d = fresh()
    assert not any(app.look_owned(U, k) for k in ("old_map", "red_eyes", "royal", "claws"))
    looks.LOOKS["old"] = dict(kind="frame", name="Old", earn="off")                     # taken out of the shop: only its buyers see it
    try:
        shown = lambda: "old" in [o["value"] for c in walk(app.build_looks_components(U, "frame")) for o in c.get("options", [])]
        assert not shown()
        d["looks"] = {"own": ["old"], "on": {"frame": "old"}}
        assert shown() and app.look_on(U, "frame") == "old"
    finally:
        del looks.LOOKS["old"]
    d["region_decor"], d["crowns"] = ["village"], {"n": 1}
    d["myth_record"] = {m: {"kills": 1} for m in list(gd.MYTHIC_CREATURES)[:4]}
    assert [app.look_owned(U, k) for k in ("old_map", "red_eyes", "royal", "claws")] == [True, True, True, False]
    run(app.look_wear(U, "royal"))
    assert app.look_on(U, "banner") == "royal"


def test_looks_stay_through_a_prestige_and_old_players_need_nothing():
    d = fresh(money=10 ** 9, level=1000)
    assert "looks" not in d and app.look_on(U, "style") == "night"                       # an old player: no field, all defaults
    run(app.look_buy(U, "pine"))
    app.apply_account_reset(U, prestige=True)
    assert d["looks"]["own"] == ["pine"] and app.look_on(U, "style") == "pine"
    app.apply_account_reset(U)
    assert app.look_on(U, "style") == "pine"


def test_the_shop_screen():
    d = fresh(money=50_000, gems=0)
    for kind in looks.KINDS:
        for key, it in looks.LOOKS.items():
            if it["kind"] != kind:
                continue
            comps = app.build_looks_components(U, kind, key, "note", True)
            words = "".join(c.get("content", "") for c in walk(comps))
            assert len(ids(comps)) == len(set(ids(comps))) and len(list(walk(comps))) <= 40 and len(words) < 900, key
            assert all(len(o["description"]) <= 100 for c in walk(comps) for o in c.get("options", []))
            buy = [c for c in walk(comps) if str(c.get("custom_id", "")).startswith("looks:buy")]
            assert not buy or bool(buy[0].get("disabled")) == ((it.get("price") or 10 ** 99) > d["money"]), key
    # through the real dispatcher: from the shop menu, try on, buy, take off; a stranger gets nothing
    app._common_init, keep = (lambda it, **k: _uid(it)), app._common_init

    async def _uid(it):
        return str(it.user.id)
    try:
        def press(cid, *values, uid=U):
            it = click(cid, uid)
            it.data["values"] = list(values)
            run(app._dispatch_component(it))
            return it.client.http.sent
        assert press(f"shop:tab_dd:{U}", "looks")[-1].png
        sent = press(f"looks:pick:banner:{U}", "forest_path")
        assert sent[-1].png and f"looks:buy:forest_path:{U}" in ids(sent[-1].body["components"]) and d["money"] == 50_000
        press(f"looks:buy:forest_path:{U}", uid=V)
        assert d["money"] == 50_000
        press(f"looks:buy:forest_path:{U}")
        assert d["money"] == 10_000 and app.look_on(U, "banner") == "forest_path"
        press(f"looks:wear:meadow:{U}")
        assert app.look_on(U, "banner") == "meadow" and app.look_owned(U, "forest_path")
        looks.OK = False                                                       # no Pillow: the shop still sells, as text
        assert press(f"looks:open:frame:{U}")[-1].png is None
    finally:
        app._common_init, looks.OK = keep, True


def test_every_look_draws_small_and_an_own_picture_works():
    from PIL import Image
    import tempfile
    took = []
    for key, it in looks.LOOKS.items():
        t = time.process_time()
        png = looks.card_png({"banner": "meadow", "style": "night", "frame": "none", it["kind"]: key, "name": "W" * 32, "title": "T" * 60, "level": 99_999,
                              "animal": "Greater Bird-of-Paradise", "stats": [("123,456,789,012", "animals")] * 4})
        took.append(time.process_time() - t)
        assert size(png) == (800, 460) and len(png) < 150_000, (key, len(png))
    print(f"       profile card: {sorted(took)[len(took) // 2] * 1000:.0f} ms, the slowest look {max(took) * 1000:.0f} ms")
    assert max(took) < .5
    folder = tempfile.mkdtemp()
    old, looks.BANNER_DIR = looks.BANNER_DIR, folder
    try:
        Image.new("RGB", (1600, 300), (200, 30, 40)).save(os.path.join(folder, "mine.png"))
        looks.LOOKS["mine"] = dict(kind="banner", name="Mine", price=1, file="mine.png")
        looks.LOOKS["gone"] = dict(kind="banner", name="Gone", price=1, file="../../token.png")
        assert looks.banner("mine", 800, 190).getpixel((400, 90)) == (200, 30, 40)
        assert looks.banner("gone", 800, 190).size == (800, 190)                         # missing: the plain meadow
    finally:
        looks.BANNER_DIR = old
        looks.LOOKS.pop("mine", None), looks.LOOKS.pop("gone", None)
        looks.banner.cache_clear()


def test_uploaded_pictures_are_picked_up_by_name_and_only_from_the_owner():
    import types
    NS = types.SimpleNamespace
    emo = lambda name, i: type("E", (), {"name": name, "__str__": lambda self: f"<:{name}:{i}>"})()
    admin = int(next(iter(app.BOT_ADMIN_ID)))
    got = app._own_named_emojis([NS(id=5, owner_id=admin, emojis=[emo("tribe_wolf", 11), emo("souvenir_volcanic", 12)]),
                                 NS(id=6, owner_id=999, emojis=[emo("crown", 13)])])
    assert got == {"tribe_wolf": "<:tribe_wolf:11>", "souvenir_volcanic": "<:souvenir_volcanic:12>"}
    keep = (dict(app._uploaded_art), {k: v["emoji"] for k, v in app.TRIBE_EMBLEMS.items()}, dict(app._EX_SOUVENIRS))
    try:
        app._uploaded_art.update(got)
        app.resync_own_art()
        assert app._tribe_emblem({"emblem": "wolf"}) == "<:tribe_wolf:11>" and app._tribe_emblem({"emblem": "bear"}) == app.OWNER_ART["tribe_bear"]
        assert app._EX_SOUVENIRS["volcanic_highlands"] == ("<:souvenir_volcanic:12>", "Obsidian Chip")
        assert app.emoji_partial("<:tribe_wolf:11>")["id"] and app.emoji_partial("🐻")["name"] == "🐻"
    finally:
        app._uploaded_art.clear()
        app._uploaded_art.update(keep[0])
        app._EX_SOUVENIRS.update(keep[2])
        for k, v in keep[1].items():
            app.TRIBE_EMBLEMS[k]["emoji"] = v


def test_animals_without_their_own_picture_borrow_one():
    import game_data as gd
    for a in ("British Grey Wolf", "Boreal Lynx", "Carpathian Boar", "Anatolian Hyena"):
        assert gd.animal_emoji(a).startswith("<:"), a


def test_a_card_that_gets_a_crown_line_keeps_its_picture():
    old = (app._bot_server, app._crown_news_line)
    app.init_user("5150")
    app.data["5150"]["onboarding"] = {"done": True}
    panel = [{"type": 17, "components": [{"type": 10, "content": "x"}, {"type": 1, "components": []}]}]
    app._bot_server, app._crown_news_line = (lambda: "1"), (lambda u: ("a crown", None, lambda: None))
    was = app.onboarding_active
    app.onboarding_active = lambda u: False
    try:
        app.pic_tag("5150", panel, {"animal": "Red Fox"})
        new = app.ga_line("5150", panel)
        assert new is not panel and app._pic_tag_box.get()["box"] is new[-1]
    finally:
        app._bot_server, app._crown_news_line = old
        app.onboarding_active = was
        app._pic_tag_box.set(None)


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
