"""
Health upgrades, the player's own picture and tribe on the profile card, and the "this was updated" tips.

Runs without pytest:  python tests/test_body_and_tips.py
"""
import asyncio
import io
import json
import os
import random
import sys
import tempfile
import types

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_body_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr            # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402
import looks                       # noqa: E402

run, NS, U = tt.run, types.SimpleNamespace, "8101"


def fresh(level=300, **over):
    tr._reset()
    d = tr._mk_user(U, level=level, **over)
    d["stats"]["lifetime_hunts"] = 500
    return d


# ── upgrades ──────────────────────────────────────────────────

def test_every_step_is_paid_once_and_does_what_it_says():
    d = fresh(money=10 ** 15)
    d["health"].update(hp=100, max_hp=100)
    for key, (_i, _n, _w, per, costs) in app.BODY.items():
        before = 0
        for n in range(len(costs)):
            price, money = app.body_price(U, key), d["money"]
            assert price > before or n == 0
            before = price
            assert "You paid" in app.body_buy(U, key, n, price) and d["money"] == money - price
            assert "nothing" in app.body_buy(U, key, n, price) and d["money"] == money - price        # the second half of a double click
        assert app.body_price(U, key) == 0 and app.body_bonus(U, key) == per * len(costs)
    assert app.effective_max_hp(U) == 140 and d["health"]["hp"] == 140
    assert app.heal_amount(U, "Bandage") == round(app.HEALING_ITEMS["Bandage"]["heal"] * 1.3)
    assert len(app.BODY["skin"][4]) * app.BODY["skin"][3] <= 10                                       # fights stay hard


def test_too_poor_too_young_wrong_price_or_switched_off_pays_nothing():
    d = fresh(money=5)
    assert "You need" in app.body_buy(U, "heart", 0, app.body_price(U, "heart")) and d["money"] == 5
    d["money"] = 10 ** 12
    assert "nothing" in app.body_buy(U, "heart", 0, 1) and "nothing" in app.body_buy(U, "heart", 3, 10 ** 9)
    assert "closed" in app.body_buy(U, "wings", 0, 1)
    app.FEATURE_BODY = False
    try:
        assert "closed" in app.body_buy(U, "heart", 0, app.body_price(U, "heart"))
    finally:
        app.FEATURE_BODY = True
    d["level"] = 3
    assert "closed" in app.body_buy(U, "heart", 0, app.body_price(U, "heart"))
    assert d["money"] == 10 ** 12 and not d.get("body")


def test_healing_over_time_and_damage():
    d = fresh()
    d["health"].update(hp=1, max_hp=100)

    def heal(steps):
        d["body"] = {"rest": steps}
        d["health"].update(hp=1, last_regen_ts=app.time.time() - 600)
        app.refresh_health(U)
        return d["health"]["hp"] - 1
    real, app.theme_regen_mult = app.theme_regen_mult, lambda: 1.0
    try:
        slow, fast = heal(0), heal(5)
    finally:
        app.theme_regen_mult = real
    assert fast == int(slow * 1.5), (slow, fast)

    def hurt(steps):
        random.seed(5)
        total, d["body"] = 0, {"skin": steps}
        for _ in range(80):
            d["health"].update(hp=100, max_hp=100, last_regen_ts=app.time.time())
            st = gd.animal_combat_stats("British Grey Wolf", "forest")
            d["fight"] = {"kind": "animal", "animal": "British Grey Wolf", "biome": "forest", "eid": "e1", "mhp": 9999, "mhp_max": st["hp"],
                          "turn": 1, "guard": False, "log": [], "bonus": "normal", "ts": app.time.time()}
            app._animal_fight_ensure(U)
            d["fight"]["tell"] = {**(d["fight"].get("tell") or {}), "m": "heavy"}
            app.animal_fight_turn(U, "attack")
            total += 100 - d["health"]["hp"]
        return total
    a, b = hurt(0), hurt(5)
    assert 0.8 * a < b < 0.97 * a, (a, b)


def test_the_shop_page_and_its_button():
    d = fresh(money=10 ** 13)
    comps = app.build_shop_components(U, "body")
    text = json.dumps(comps, ensure_ascii=False)
    assert "Strong Heart" in text and "Thick Skin" in text and "after a Prestige" in text and app._panel_text_len(comps) < 4000
    buy = next(c["accessory"]["custom_id"] for c in comps[0]["components"] if c.get("accessory"))
    with tr.Harness() as h:
        run(tr._double_click(U, buy))
        assert d["body"] == {"heart": 1} and "You paid" in json.dumps(h.panels, ensure_ascii=False)
    d["level"] = 4
    assert "open at level 10" in json.dumps(app.build_shop_components(U, "body"))


def test_a_prestige_keeps_them():
    d = fresh(money=10 ** 18)
    d["level"], d["body"] = app.PRESTIGE_MIN_LEVEL, {"heart": 3}
    app.apply_account_reset(U, prestige=True)
    assert d["level"] == 1 and d["body"] == {"heart": 3} and app.effective_max_hp(U) == 115


# ── the card and the profile ──────────────────────────────────

def test_the_card_shows_the_players_own_picture_and_tribe():
    from PIL import Image
    d = fresh()
    tr._mk_tribe("Wolves", U)
    app.tribe_data["Wolves"]["emblem"] = "wolf"
    spec, _ = app._card_facts(U, "Ava")
    assert spec["tribe"] == "Wolves" and spec["emblem"] == app.OWNER_ART["tribe_wolf"]
    url = "https://cdn.discordapp.com/avatars/1/x.png"
    red, blue = Image.new("RGBA", (128, 128), (255, 0, 0, 255)), Image.new("RGBA", (47, 47), (0, 0, 255, 255))
    app._pic_art[url], app._pic_art[spec["emblem"]] = red, blue
    app._faces[U] = url
    app._pics.clear()

    async def nothing(refs):
        return None
    real, app._pic_fetch = app._pic_fetch, nothing
    try:
        im = Image.open(io.BytesIO(run(app._card_png(U, "Ava")))).convert("RGB")
        r, g, b = im.getpixel((32 + 88, looks.BANNER_H - 84 + 60))
        assert r > 200 and g < 60 and b < 60                                              # the face is in the window
        assert any(im.getpixel((x, 54))[2] > 200 and im.getpixel((x, 54))[0] < 60 for x in range(400, 768))      # the emblem on the banner
        d["profile_show"] = [k for k in app.PROFILE_SECTION_KEYS if k != "tribe"]
        assert "tribe" not in app._card_facts(U, "Ava")[0]                                 # hidden means hidden on the picture too
        app._faces[U] = ""                                                                # no picture: the animal, as before
        assert run(app._card_png(U, "Ava"))[:4] == b"\x89PNG"
    finally:
        app._pic_fetch = real
    d.pop("profile_show", None)
    text = json.dumps(app.build_profile_components(U, "Ava"), ensure_ascii=False)
    assert "Tribe **Wolves** · Leader · level" in text and app.OWNER_ART["tribe_wolf"] in text


def test_a_players_picture_is_noted_and_an_odd_one_is_no_problem():
    asset = NS(with_size=lambda n: NS(with_format=lambda f: NS(url=f"https://cdn.discordapp.com/a.{f}?size={n}")))
    app._note_face(NS(id=77, display_avatar=asset))
    assert app._faces["77"] == "https://cdn.discordapp.com/a.png?size=128"
    app._note_face(NS(id=78))
    assert "78" not in app._faces


def test_region_decorations_use_real_pictures():
    d = fresh()
    d["region_decor"] = ["village", "tundra"]
    line = app.explore_keepsake_line(U).split("\n")[0]
    assert app.BIOME_EMOJIS["village"] in line and "🏡" not in line and "❄️" not in line


# ── tips ──────────────────────────────────────────────────────

def _slash(name):
    it = tr.FakeInteraction(U, "x")
    it.type, it.data, it.command = app.discord.InteractionType.application_command, {}, NS(qualified_name=name)
    it.response.done = True
    it.response.is_done = lambda: True
    return it


def test_the_file_has_tips_for_real_commands():
    real, app.today_utc, file = app.today_utc, lambda: "2026-12-28", app.PENDING_UPDATES_FILE
    app.PENDING_UPDATES_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pending_updates.json")
    try:
        tips = app.load_command_tips()
        names = {c.name for c in app.bot.tree.get_commands()}
        assert tips and set(tips) <= names | {"explore"} and all(t["key"] and len(t["text"]) < 900 for l in tips.values() for t in l)
        assert any("Long walks" in t["text"] for t in tips["explore"])
        app.today_utc = lambda: "2030-01-01"
        assert app.load_command_tips() == {}                                              # old news is no news
    finally:
        app.today_utc, app.PENDING_UPDATES_FILE = real, file


def test_every_new_update_tells_the_players_where_it_changed():
    """Many hunters never read the update log. So every entry needs "tips" for the commands it changes, or says why not."""
    file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pending_updates.json")
    with open(file, encoding="utf-8") as f:
        entries = json.load(f)
    keys = [e["key"] for e in entries]
    assert len(set(keys)) == len(keys)
    names = {c.name for c in app.bot.tree.get_commands()} | {"explore"}
    for e in entries[keys.index("2026-12-tips-everywhere"):]:
        assert e.get("no_tips") or (e.get("tips") and e.get("tips_until")), f"{e['key']}: add tips + tips_until, or no_tips with the reason"
        assert set(e.get("tips") or ()) <= names, e["key"]


def test_buttons_count_as_their_command():
    d = fresh()
    d["explore_mode"] = False

    def used(cid):
        it = _slash("")
        it.type, it.data = app.discord.InteractionType.component, {"custom_id": cid}
        return app._used_command(it, U)
    names = {c.name for c in app.bot.tree.get_commands()}
    assert set(app._TIP_COMMAND.values()) <= names
    assert used(f"hunt:again:{U}") == "hunt" and used(f"nav:shop_tools:{U}") == "shop" and used(f"nav:idle:{U}") == "camp"
    assert used(f"crate:open:{U}") == "use" and used(f"lb:scope:{U}") == "leaderboard" and used(f"ev3:open:{U}") == "events"
    assert used(f"explore:up:{U}") == "explore"
    assert used("shop:open:999999999999999999") == ""                                     # somebody else's card
    d["explore_mode"] = True
    assert used(f"hunt:again:{U}") == "explore" and app._used_command(_slash("hunt"), U) == "explore"


def test_admins_get_the_private_cards_too():
    fresh()
    seen = []

    async def notices(it, uid):
        seen.append(uid)
    real, app._notices = app._notices, notices
    loaded, app._data_loaded_ok = app._data_loaded_ok, True
    app.BOT_ADMIN_ID.append(U)
    try:
        it = tr.FakeInteraction(U, f"shop:home:{U}")
        it.user = NS(id=int(U), name="Tester", display_name="Tester", display_avatar=None, avatar=None)
        assert run(app._common_init(it, auto_defer=False)) == U and seen == [U]
    finally:
        app.BOT_ADMIN_ID.remove(U)
        app._notices, app._data_loaded_ok = real, loaded


def test_explore_tells_about_long_walks_on_the_map():
    d = fresh()
    d["explore_mode"], d["tips_seen"] = True, {}
    sent = []

    async def followup(it, comps, *, ephemeral=False, **k):
        sent.append((json.dumps(comps, ensure_ascii=False), ephemeral))
    real, keep = app.send_v2_followup, dict(app._command_tips)
    app.send_v2_followup = followup
    app._command_tips.clear()
    app._command_tips["explore"] = [{"key": k, "title": "T", "text": f"text {k}"} for k in ("a", "b", "c", "d")]
    it = _slash("")
    it.type, it.data = app.discord.InteractionType.component, {"custom_id": f"explore:up:{U}"}
    try:
        d["explore_record"] = {}
        run(app.maybe_notify_command_tip(it, U))
        assert not sent and d["tips_seen"] == {"explore": "d"}                              # the first time on the map: nothing changed for them
        d["explore_record"], d["tips_seen"] = {"Rabbit": 3}, {"explore": "a"}
        run(app.maybe_notify_command_tip(it, U))
        run(app.maybe_notify_command_tip(it, U))
        assert len(sent) == 1 and sent[0][1] is True and "Explore Mode was updated" in sent[0][0]
        assert "text a" not in sent[0][0] and all(f"text {k}" in sent[0][0] for k in "bcd")   # everything since the last one they saw
        d["tips_seen"] = {"explore": "an old one"}
        run(app.maybe_notify_command_tip(it, U))
        assert "text a" not in sent[1][0] and "text d" in sent[1][0]                        # never more than the 3 newest
    finally:
        app.send_v2_followup = real
        app._command_tips.clear()
        app._command_tips.update(keep)


def test_a_tip_comes_once_and_only_for_its_command():
    d = fresh()
    sent = []

    async def followup(it, comps, *, ephemeral=False, **k):
        sent.append((json.dumps(comps, ensure_ascii=False), ephemeral))
    real, keep = app.send_v2_followup, dict(app._command_tips)
    app.send_v2_followup = followup
    app._command_tips.clear()
    app._command_tips["profile"] = [{"key": "k1", "title": "T", "text": "New things here."}]
    try:
        run(app.maybe_notify_command_tip(_slash("balance"), U))
        assert not sent
        run(app.maybe_notify_command_tip(_slash("profile"), U))
        run(app.maybe_notify_command_tip(_slash("profile"), U))
        assert len(sent) == 1 and sent[0][1] is True and "`/profile` was updated" in sent[0][0] and "New things here." in sent[0][0]
        app._command_tips["profile"] = [{"key": "k2", "title": "T", "text": "Even newer."}]
        it = _slash("")
        it.type, it.data = app.discord.InteractionType.component, {"custom_id": f"nav:profile:{U}"}
        run(app.maybe_notify_command_tip(it, U))                                          # the menu button opens the same screen
        assert len(sent) == 2 and d["tips_seen"] == {"profile": "k2"}
        app._command_tips["shop"] = [{"key": "k3", "title": "T", "text": "x"}]
        d["level"], d["stats"]["lifetime_hunts"], d["prestige"] = 2, 3, 0
        run(app.maybe_notify_command_tip(_slash("shop"), U))
        assert len(sent) == 2 and d["tips_seen"]["shop"] == "k3"                            # everything is new for a new player
    finally:
        app.send_v2_followup = real
        app._command_tips.clear()
        app._command_tips.update(keep)


if __name__ == "__main__":
    import traceback
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tt._ensure_db())
    bad = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception:
                bad += 1
                print("FAIL", name)
                traceback.print_exc()
    try:
        run(tt.backend.close_databases())
    except Exception:
        pass
    sys.exit(1 if bad else 0)
