"""The D100: every number does something, it loses on average, and one roll is one roll.   python tests/test_d100.py"""
import asyncio
import io
import json
import os
import sys
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]

import test_races as tr            # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402
import looks                       # noqa: E402

U = "7100"
run = tr.run
B = 10 ** 9


def _hunter(**over):
    d = tt._mk_user(U, **{"level": 1000, "money": 5 * B, **over})
    d["prestige"] = over.get("prestige", 0)
    d["temp_boosts"], d["items"] = [], {"D100": 1}
    d.pop("d100_ts", None)
    app._d100_busy.clear()
    app._economy_log.clear() if hasattr(app, "_economy_log") else None
    return d


def _press(cid, number=None, sent=None):
    """One press in the real dispatcher. `number` is what comes up. Returns the last card."""
    sent = [] if sent is None else sent

    async def png(interaction, comps, data, fname, *, new, ephemeral=False):
        sent.append((fname, comps, len(data)))
    real = app._send_png_panel, app.secrets.randbelow, app.D100_SPIN_S
    app._send_png_panel, app.D100_SPIN_S = png, 0
    if number:
        app.secrets.randbelow = lambda n: gd.D100_BAG.index(number)
    try:
        with tr.Harness():
            run(app._dispatch_component(tr.FakeInteraction(U, cid)))
    finally:
        app._send_png_panel, app.secrets.randbelow, app.D100_SPIN_S = real
    return json.dumps(sent[-1][1], ensure_ascii=False) if sent else ""


def test_every_number_has_one_meaning():
    seen = {}
    for n in range(1, 101):
        seen.setdefault(gd.d100_result(n)[0], []).append(n)
    assert seen["prestige"] == [100] and seen["worst"] == [1]
    assert tuple(seen["break"]) == gd.D100_BREAK and len(set(gd.D100_BREAK)) == 10 and not {1, 100} & set(gd.D100_BREAK)
    named = [n for group in (gd.D100_GOOD, gd.D100_BAD) for _, numbers in group for n in numbers]
    assert sorted([1, 100, *gd.D100_BREAK, *named]) == list(range(1, 101))
    kinds = [what for group in (gd.D100_GOOD, gd.D100_BAD) for what, _ in group]
    assert len(set(kinds)) == len(kinds)
    assert all((w[1] > 0 if w[0] == "money" else w[1][1] > 0 if w[0] == "boost" else w[0] in ("crate", "item", "again")) for w, _ in gd.D100_GOOD)
    assert all((w[1] < 0 if w[0] == "money" else w[1][1] < 0 if w[0] == "boost" else w[0] in ("hurt", "late")) for w, _ in gd.D100_BAD)
    for group in (gd.D100_GOOD, gd.D100_BAD):                                     # spread out: never two of a kind next to each other
        assert all(b - a > 1 for _, numbers in group for a, b in zip(numbers, numbers[1:]))
    for kind, val in (what for what, _ in gd.D100_GOOD if what[0] in ("crate", "item")):
        assert val in gd.ITEMS if kind == "item" else val[0] in gd.CRATE_TIERS


def test_it_is_loaded_and_says_so():
    assert len(gd.D100_BAG) == 1000 and set(gd.D100_BAG) == set(range(1, 101))
    assert gd.D100_BAG.count(100) == min(gd.D100_BAG.count(n) for n in range(1, 101)) == 5
    assert abs(gd.d100_chance(gd.D100_BREAK) - .05) < 1e-9
    _hunter()
    assert "loaded" in json.dumps(app.build_d100_components(U)) and app._d100_top(U)[0].endswith("0.5%")
    panel = app.build_d100_numbers(U)
    texts = [c["content"] for c in panel[0]["components"] if c["type"] == 10]
    assert sum(map(len, texts)) < 4000
    shown = [float(row.rsplit(" ", 1)[1].rstrip("%")) for t in texts for row in t.split("\n") if row.endswith("%")]
    assert abs(sum(shown) - 100) < 1e-6, shown                                    # the real chances, and all of them
    with tr.Harness() as h:
        run(app._dispatch_component(tr.FakeInteraction(U, f"d100:list:{U}")))
    assert "All numbers" in json.dumps(h.panels[-1])


def test_it_loses_on_average_for_everybody():
    assert .1 < gd.d100_return() < .4
    # The worst case for the game: a player who hides the money from the thief, sits out the bad luck and hunts through every
    # second of the good boosts in Explore, which pays twice a Quick Hunt.
    for level, tool, prestige in ((30, "Longbow", 0), (600, "Soul Snare", 0), (1000, "Cosmic RPG", 0), (1000, "Celestial Lance", 5), (1000, "Dragon Cannon", 20)):
        d = _hunter(level=level, prestige=prestige, tool=tool, owned_tools=[tool])
        price, hunts_a_minute = app.d100_price(U), 60 / app._income_cycle_s(U)
        region = app._own_best_region(U)
        now = app._hunt_money(U, region, tool)
        got = 0.0
        for n in range(1, 101):
            (kind, val), p = gd.d100_result(n), gd.d100_chance([n])
            if kind == "prestige":
                got += p * app.prestige_cost(prestige)
            elif kind == "money":
                got += p * max(0, val) * price
            elif kind == "boost" and val[1] > 0 and val[0] != "xp":
                d["boosts"][val[0]] += val[1]
                got += p * 2 * (app._hunt_money(U, region, tool) - now) * hunts_a_minute * val[2]
                d["boosts"][val[0]] -= val[1]
        back = got / gd.d100_chance(gd.D100_BREAK) / price
        print(f"    level {level} prestige {prestige}: at the very best {back:.0%} of the price comes back")
        assert back < .7, (level, tool, prestige, back)


def test_the_price_follows_the_prestige_and_buying_works_once():
    d = _hunter()
    assert app.d100_price(U) == 500_000_000
    d["items"] = {}
    card = json.dumps(app.build_d100_components(U), ensure_ascii=False)
    assert "500,000,000" in card and "d100:buy:500000000" in card and "loaded" in card
    assert all(str(n) in card for n in gd.D100_BREAK)
    _press(f"d100:buy:1:{U}")                                                    # an old card with another price
    assert not app.item_count(U, "D100") and d["money"] == 5 * B
    _press(f"d100:buy:500000000:{U}")
    _press(f"d100:buy:500000000:{U}")
    assert app.item_count(U, "D100") == 1 and d["money"] == 5 * B - 500_000_000
    d["items"], d["money"] = {}, 1000
    _press(f"d100:buy:500000000:{U}")
    assert not app.item_count(U, "D100") and d["money"] == 1000 and "d100:buy" not in json.dumps(app.build_d100_components(U))


def test_a_hundred_is_a_prestige_and_nothing_is_lost():
    d = _hunter()
    sent = []
    card = _press(f"d100:roll:{U}", 100, sent)
    assert [f for f, *_ in sent] == ["d100.gif", "d100.png"]                     # first it spins, then the number
    assert d["prestige"] == 1 and d["level"] == 1000 and d["money"] == 5 * B and app.item_count(U, "D100") == 1
    assert app.get_prestige_boost(U) == app.PRESTIGE_BOOST_PER and "Prestige 1" in card
    _press(f"d100:roll:{U}", 100)                                                  # 12 hours have to pass
    assert d["prestige"] == 1
    assert 11.9 * 3600 < d["d100_ts"] - time.time() <= 12 * 3600
    d["d100_ts"] = time.time() - 1
    _press(f"d100:roll:{U}", 100)
    assert d["prestige"] == 2


def test_a_bad_number_breaks_it_and_a_new_one_has_to_wait_too():
    for n in gd.D100_BREAK:
        d = _hunter()
        card = _press(f"d100:roll:{U}", n)
        assert not app.item_count(U, "D100") and "broken" in card and d["money"] == 5 * B
    d["items"] = {"D100": 1}
    _press(f"d100:roll:{U}", 100)
    assert d["prestige"] == 0


def test_the_other_numbers():
    price = 500_000_000
    d = _hunter()
    _press(f"d100:roll:{U}", 100)
    assert d["money"] == 5 * B and gd.D100_TITLE in d["earned_titles"]
    d = _hunter()
    _press(f"d100:roll:{U}", 1)
    assert d["money"] == 5 * B - int(.1 * price) and app.get_active_temp_boosts(U)["luck"] == -50 and app.item_count(U, "D100") == 1
    at = lambda *what: next(numbers[0] for g in (gd.D100_GOOD, gd.D100_BAD) for w, numbers in g if w == what)
    d = _hunter()
    _press(f"d100:roll:{U}", at("money", .2))
    assert d["money"] == 5 * B + int(.2 * price)
    d = _hunter()
    _press(f"d100:roll:{U}", at("money", -.03))
    assert d["money"] == 5 * B - int(.03 * price)
    d = _hunter(money=77)                                                        # the thief never takes more than there is
    _press(f"d100:roll:{U}", at("money", -.08))
    assert d["money"] == 0
    d = _hunter()
    luck = app.get_total_boosts(U)["luck"]
    _press(f"d100:roll:{U}", at("boost", ("luck", -50, 60)))
    assert app.get_total_boosts(U)["luck"] == luck - 50 and app.rare_catch_chance(luck - 50) >= .05
    d = _hunter()
    _press(f"d100:roll:{U}", at("boost", ("sell", 20, 15)))
    assert app.get_active_temp_boosts(U)["sell"] == 20
    d = _hunter()
    had = d.get("crate_inv", {}).get("Rare Crate", 0)
    _press(f"d100:roll:{U}", at("crate", ("Rare Crate", 3)))
    assert d["crate_inv"]["Rare Crate"] == had + 3
    d = _hunter()
    _press(f"d100:roll:{U}", at("item", "Lucky Hammer"))
    assert app.item_count(U, "Lucky Hammer") == 1 and app.item_count(U, "D100") == 1
    d = _hunter()
    _press(f"d100:roll:{U}", at("again", 0))
    _press(f"d100:roll:{U}", at("late", 24))                                     # right away, and now it is gone for a day
    assert d["stats"]["d100_rolls"] >= 2 and 23.9 * 3600 < d["d100_ts"] - time.time() <= 24 * 3600
    d = _hunter()
    app.refresh_health(U)
    d["health"]["hp"] = 10
    _press(f"d100:roll:{U}", at("hurt", 40))
    assert d["health"]["hp"] == 1
    for n in range(1, 101):                                                      # every one gives a card that Discord takes
        _hunter()
        panel = app.build_d100_components(U, app.d100_apply(U, n), image=True)
        assert json.dumps(panel).count('"type"') <= 40


def test_a_prestige_takes_it_away_like_every_item_but_the_wait_stays():
    d = _hunter()
    d["d100_ts"] = time.time() + 5000
    app.apply_account_reset(U, prestige=True)
    assert not app.item_count(U, "D100") and d["d100_ts"] > time.time() + 4000


def test_use_and_shop_lead_to_it_and_strangers_cannot_press():
    _hunter()
    assert "d100:roll" in _press(f"use:card:D100:{U}")
    app._item_shop_page[U] = 99
    assert f"d100:open:{U}" in json.dumps(app.build_shop_components(U, "items"))
    tt._mk_user("7101")
    d = app.data[U]
    with tr.Harness():
        run(app._dispatch_component(tr.FakeInteraction("7101", f"d100:roll:{U}")))
    assert "d100_ts" not in d
    app.FEATURE_D100 = False
    try:
        _press(f"d100:roll:{U}", 100)
        assert d["prestige"] == 0 and "d100:open" not in json.dumps(app.build_shop_components(U, "items"))
    finally:
        app.FEATURE_D100 = True


def test_the_pictures():
    from PIL import Image
    for n, tone in ((None, "good"), (7, "bad"), (42, "good"), (100, "gold"), (13, "break")):
        png = looks.d100_png(n, tone)
        assert len(png) < 200_000 and Image.open(io.BytesIO(png)).size == (448, 448)
    gif = Image.open(io.BytesIO(looks.d100_spin()))
    assert gif.n_frames >= 8 and len(looks.d100_spin()) < 400_000


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    failed = 0
    for name in sorted(k for k in dict(globals()) if k.startswith("test_")):
        try:
            globals()[name]()
            print("PASS", name)
        except Exception:
            import traceback
            traceback.print_exc()
            print("FAIL", name)
            failed += 1
    sys.stdout.flush()
    os._exit(1 if failed else 0)
