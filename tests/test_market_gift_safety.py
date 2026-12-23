"""
Marketplace & gifting safety: a listing can't be bought (and its DB row deleted) before its own save
lands, tiny sales still burn 1 coin, a reset deletes persisted listings before the wipe, money gifts
need a mature account and respect sender- AND receiver-side daily caps (so a prestiged level-1 alt can't
take a fortune back), and unconfirmed gifts expire.

Runs without pytest:  python tests/test_market_gift_safety.py
"""
import asyncio
import os
import sys
import tempfile
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_mkt_safety_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr            # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import backend                     # noqa: E402
import game_data as gd             # noqa: E402

run = tt.run
S, B = "7701", "7702"


def _setup():
    tr._market_reset()
    s = tr._seller(S, money=0, crate_inv={"Rare Crate": 3})
    b = tr._mk_user(B, money=10_000, level=300, joined_date="2020-01-01")
    return s, b


def test_a_listing_cant_be_bought_before_its_save_lands():
    s, b = _setup()
    real_save = backend.market_save
    seen = {}

    async def slow_save(listing):
        # while the INSERT is "in flight" the listing exists in memory but must not be buyable
        lid = listing["id"]
        seen["live"] = [l["id"] for l in app._market_live()]
        seen["buy"] = await app.market_buy(B, lid, 1)
        seen["cancel"] = await app.market_return(lid, requester=S)
        await real_save(listing)

    async def body():
        await tr._ensure_db()
        backend.market_save = slow_save
        try:
            ok, lid = await app.market_create_listing(S, "rare", 2, 100)
        finally:
            backend.market_save = real_save
        assert ok
        assert seen["live"] == [] and seen["buy"][0] is False and seen["cancel"][0] is False
        assert "pending" not in app._market[lid]
        assert lid in await backend.market_load()                   # persisted exactly once, still there
        assert (await app.market_buy(B, lid, 1))[0] is True         # buyable afterwards
        assert "pending" not in (await backend.market_load())[lid]
    run(body())


def test_tiny_sales_still_burn_one_coin():
    s, b = _setup()
    b["money"] = 100

    async def body():
        await tr._ensure_db()
        ok, lid = await app.market_create_listing(S, "rare", 1, 5)
        assert ok and (await app.market_buy(B, lid, 1))[0]
        assert s["money"] == 4                                      # 5 - 1 burned (was 5 untaxed)
    run(body())


def test_reset_purges_persisted_listings_before_the_wipe():
    s, b = _setup()

    async def body():
        await tr._ensure_db()
        ok, lid = await app.market_create_listing(S, "rare", 2, 100)
        assert ok and lid in await backend.market_load()
        await app.market_purge_for_reset(S)
        assert lid not in app._market and lid not in await backend.market_load()
    run(body())


def test_a_real_sale_moves_the_crate_level_with_the_crate():
    s, b = _setup()                                             # seller is low level, buyer is level 300
    s["level"] = 10

    async def body():
        await tr._ensure_db()
        ok, lid = await app.market_create_listing(S, "rare", 2, 100)
        assert ok and (await app.market_buy(B, lid, 1))[0]
        assert app.take_crate_levels(B, "Rare Crate", 1) == [10]
        app.stamp_crates(S)                                     # one in the bag; the listing keeps its own
        assert s["crate_lv"]["Rare Crate"] == {"10": 1} and app._market[lid]["lv"] == {"10": 1}
        assert (await backend.market_load())[lid]["lv"] == {"10": 1}
    run(body())


def test_a_crate_listing_shows_and_keeps_the_levels_it_was_made_with():
    s, b = _setup()
    s["crate_inv"], s["crate_lv"], s["level"] = {"Rare Crate": 3}, {"Rare Crate": {"10": 1, "40": 1}}, 90

    async def body():
        await tr._ensure_db()
        ok, lid = await app.market_create_listing(S, "rare", 2, 100)
        assert ok and app._market[lid]["lv"] == {"10": 1, "40": 1} and s["crate_lv"] == {"Rare Crate": {"90": 1}}
        s["crate_inv"]["Rare Crate"] += 5                       # what the seller earns or opens later changes nothing
        assert app.take_crate_levels(S, "Rare Crate", 1) == [90]
        s["crate_inv"]["Rare Crate"] -= 1
        for panel in (app.build_market_components(B), app.build_market_buy_components(B, lid), app.build_market_mine_components(S)):
            assert "arned at level 10–40" in str(panel), panel
        assert (await app.market_buy(B, lid, 1))[0] and b["crate_lv"]["Rare Crate"] == {"10": 1}
        assert "Earned at level 40" in str(app.build_market_buy_components(B, lid))
        ok, _ = await app.market_return(lid, requester=S)
        assert ok and s["crate_lv"]["Rare Crate"]["40"] == 1 and s["crate_inv"]["Rare Crate"] == 6
    run(body())


def test_the_market_list_is_short_and_its_page_buttons_come_first():
    _setup()
    trophies = sorted(gd.TROPHY_EFFECTS, key=len)[-12:]
    kept = dict(app._market)
    app._market.clear()
    try:
        for i, t in enumerate(trophies):
            app._market[f"x{i}"] = {"id": f"x{i}", "seller": S, "kind": "trophy", "item": t, "qty": 99, "price": 100,
                                    "created_ts": time.time(), "expires_ts": time.time() + 9000 + i}
        pages = -(-len(trophies) // app._MARKET_PAGE)
        seen = []
        for page in range(pages):
            app._market_view[B] = {"filter": "all", "page": page}
            comps = app.build_market_components(B)[0]["components"]
            assert [c["type"] for c in comps[:4]] == [10, 1, 1, 1]                   # header, tabs, filter, page buttons, then the list
            prev, _, nxt = comps[3]["components"][:3]
            assert (prev["disabled"], nxt["disabled"]) == (page == 0, page == pages - 1)
            rows = [c["components"][0]["content"] for c in comps if c["type"] == 9]
            assert all(gd.TROPHY_EFFECTS[t]["desc"] not in r for t in trophies for r in rows)
            seen += [t for t in trophies if any(f"**{t}**" in r for r in rows)]
        assert sorted(seen) == sorted(trophies)
        assert gd.TROPHY_EFFECTS[trophies[0]]["desc"] in str(app.build_market_buy_components(B, "x0"))
    finally:
        app._market.clear()
        app._market.update(kept)
        app._market_view.pop(B, None)


def test_the_highest_price_is_ten_times_what_an_item_is_worth():
    s, b = _setup()
    trophy = "Matted Fur Tuft"
    s.update(level=10, crate_inv={"Common Crate": 2}, items={"Signal Flare": 2}, myth_items={trophy: 2})
    b["money"] = 10**12

    async def body():
        await tr._ensure_db()
        for name, worth in (("Common Crate", gd.crate_average_money("Common Crate", 10)),
                            (trophy, gd.MYTHIC_CREATURES["Bigfoot"]["value"]), ("Signal Flare", 3 * gd.crate_value_scale(10))):
            kind = app._market_canon(name)[1]
            ok, msg = await app.market_create_listing(S, name, 1, 49_000_000_000)          # the alt trick
            assert not ok and f"{10 * worth:,}" in msg and not app._market, msg
            assert app._market_inv(S, kind)[name] == 2                                     # nothing was taken
            ok, lid = await app.market_create_listing(S, name, 1, 10 * worth)
            assert ok and (await app.market_buy(B, lid, 1))[0], name
        # a listing from before the limit: hidden, not buyable, and it can still be taken back
        app._market["old"] = {"id": "old", "seller": S, "kind": "trophy", "item": trophy, "qty": 1, "price": 10**10,
                              "created_ts": time.time(), "expires_ts": time.time() + 999}
        ok, msg = await app.market_buy(B, "old", 1)
        assert not ok and "highest price" in msg and not app._market_live()
        assert "highest price" in str(app.build_market_mine_components(S))
        assert "can't be bought" in str(app.build_market_buy_components(B, "old"))
        have = s["myth_items"][trophy]
        assert (await app.market_return("old", requester=S))[0] and s["myth_items"][trophy] == have + 1
    run(body())


def test_a_refused_price_leaves_the_crate_levels_alone():
    s, b = _setup()
    s["crate_inv"], s["crate_lv"], s["level"] = {"Rare Crate": 2}, {"Rare Crate": {"10": 1, "90": 1}}, 90
    run(tr._ensure_db())
    ok, msg = run(app.market_create_listing(S, "rare", 2, 10**9))
    assert not ok and "earned at level 10–90" in msg and s["crate_lv"] == {"Rare Crate": {"10": 1, "90": 1}}


def test_a_listing_from_before_levels_were_kept_gets_them_from_the_seller():
    s, b = _setup()
    s["crate_inv"], s["crate_lv"], s["level"] = {"Rare Crate": 1}, {"Rare Crate": {"10": 2, "90": 1}}, 90
    app._market["old"] = {"id": "old", "seller": S, "kind": "crate", "item": "Rare Crate", "qty": 2, "price": 5,
                          "created_ts": time.time(), "expires_ts": time.time() + 999}
    assert app.listing_level_text(app._market["old"]) == "earned at level 10"
    app.stamp_crates(S)
    assert app._market["old"]["lv"] == {"10": 2} and s["crate_lv"] == {"Rare Crate": {"90": 1}}


def _gift(sender, receiver, fmt, amount):
    return app._gift_block(sender, receiver, fmt, amount)


def test_money_gifts_need_level_and_age_and_respect_the_sender_cap():
    tt._reset()
    tt._mk_user(S, level=300, joined_date="2020-01-01", money=10 ** 12)
    tt._mk_user(B, level=300, joined_date="2020-01-01")
    cap = app._gift_money_cap(S)
    assert cap == gd.crate_value_scale(300) * app.GIFT_MONEY_DAILY_X
    assert _gift(S, B, "money", cap) is None
    assert "per day" in _gift(S, B, "money", cap + 1)
    app.data[S]["money_gift_day"] = {"tag": app.today_utc(), "sent": cap - 5}
    assert _gift(S, B, "money", 6) and _gift(S, B, "money", 5) is None
    app.data[S]["money_gift_day"] = {"tag": "1999-01-01", "sent": 10 ** 12}
    assert _gift(S, B, "money", cap) is None                        # a new day resets it
    app.data[S]["level"] = 5
    assert "level" in _gift(S, B, "money", 10)
    app.data[S]["level"] = 300
    app.data[S]["joined_date"] = time.strftime("%Y-%m-%d", time.gmtime())
    assert "days old" in _gift(S, B, "money", 10)


def test_a_freshly_prestiged_receiver_cant_take_back_a_fortune():
    tt._reset()
    tt._mk_user(S, level=1000, joined_date="2020-01-01", money=10 ** 12)
    tt._mk_user(B, level=1, joined_date="2020-01-01")                # just prestiged
    assert "can only receive" in _gift(S, B, "money", app._gift_money_cap(B) + 1)   # a level-1 account's limit
    assert _gift(S, B, "money", 1_000) is None
    app.data[B]["gift_recv_day"] = {"tag": app.today_utc(), "money": app._gift_money_cap(B) - 10, "gems": 0}
    assert "can only receive" in _gift(S, B, "money", 11)


def test_gem_gifts_also_respect_a_receiver_daily_cap():
    tt._reset()
    tt._mk_user(S, level=300, joined_date="2020-01-01", gems=5000)
    tt._mk_user(B, level=300, joined_date="2020-01-01")
    app.data[B]["gift_recv_day"] = {"tag": app.today_utc(), "money": 0, "gems": app.GIFT_GEMS_DAILY_CAP - 10}
    assert "can only receive" in _gift(S, B, "gems", 11) and _gift(S, B, "gems", 10) is None


def test_unconfirmed_gifts_expire():
    tt._reset()
    tt._mk_user(S, level=300, joined_date="2020-01-01", money=10 ** 9)
    tt._mk_user(B, level=300, joined_date="2020-01-01")

    class _U:
        id = int(B)
        mention = "<@x>"
    app.gift_cache.clear()
    app.build_gift_confirm_components(S, _U(), "money", 100, "hi")
    (gid, g), = app.gift_cache.items()
    g["ts"] -= app.GIFT_CONFIRM_TTL_S + 5
    app.build_gift_confirm_components(S, _U(), "money", 100, "hi")      # next gift prunes the stale one
    assert gid not in app.gift_cache and len(app.gift_cache) == 1
    cid = f"gift:confirm:{next(iter(app.gift_cache))}"
    app.gift_cache[next(iter(app.gift_cache))]["ts"] -= app.GIFT_CONFIRM_TTL_S + 5
    before = (app.data[S]["money"], app.data[B]["money"])
    it = tr.FakeInteraction(S, cid)
    with tr.Harness() as h:
        run(app._dispatch_component_inner(it))
    assert "expired" in " ".join(h.ephemerals)
    assert (app.data[S]["money"], app.data[B]["money"]) == before            # nothing moved


def _all_tests():
    return sorted(n for n in globals() if n.startswith("test_"))


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tt._ensure_db())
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
        run(tt.backend.close_databases())
    except Exception:
        pass
    if failed:
        print(f"{failed} FAILED")
        sys.exit(1)
    print(f"all {len(_all_tests())} tests passed")
    sys.exit(0)
