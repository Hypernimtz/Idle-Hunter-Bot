"""
/market as one command: Browse, Sell and My listings as tabs, selling by picking what you own.

Runs without pytest:  python tests/test_market_command.py
"""
import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_races as tr            # noqa: E402
import test_tribe_command as tc    # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run, ids, text, walk, check_caps, press = tr.run, tc.ids, tc.text, tc.walk, tc.check_caps, tc.press
S, B = "300000000000000501", "300000000000000502"
TRO = max(gd.TROPHY_EFFECTS, key=len)


def _setup(**k):
    tr._reset()
    app._market.clear()
    app._market_view.clear()
    app._dm_user = tc._no_dm
    tr._mk_user(S, **{"level": 50, "joined_date": "2026-01-01", "crate_inv": {"Rare Crate": 12}, "myth_items": {TRO: 3}, **k})
    tr._mk_user(B, level=50, money=10 ** 12, joined_date="2026-01-01")


def find(p, start):
    return next(i for i in ids(p) if i.startswith(start))


def modal(uid, cid, **fields):
    """Click a button that opens a form, fill it in and send it."""
    got = []

    class R(tr._Resp):
        async def send_modal(self, m):
            self.done = True
            got.append(m)

    async def go():
        it = tr.FakeInteraction(uid, cid)
        it.response = R()
        await app._dispatch_component(it)
        assert got, "no form opened"
        for f, v in fields.items():
            getattr(got[0], f)._value = v
        await got[0].on_submit(tr.FakeInteraction(uid, "x"))
    with tr.Harness() as h:
        run(go())
    for p in h.panels:
        check_caps(p)
    return got[0], h.panels[-1]


def test_there_is_one_command():
    c = {c.name: c for c in app.bot.tree.get_commands()}["market"]
    assert not hasattr(c, "commands") and not c.parameters and len(c.description) < 60


def test_every_tab_is_reachable_from_every_tab_and_the_filters_still_work():
    _setup()
    for tab in ("browse", "sell", "mine"):
        p, _ = press(S, f"market:tab:{tab}:{S}")
        assert {f"market:tab:{t}:{S}" for t in ("browse", "sell", "mine")} <= set(ids(p))
    p = app.build_market_components(S)
    assert [o["value"] for o in next(c for c in walk(p) if c["type"] == 3)["options"]] == ["all", "crate", "trophy", "item"]
    assert "Sell" in text(p)                                      # an empty market says what to do


def test_selling_one_takes_three_taps_and_a_double_tap_lists_once():
    _setup()
    p, _ = press(S, f"market:tab:sell:{S}")
    sel = next(c for c in walk(p) if c.get("custom_id") == f"market:pick:{S}")
    assert {o["value"] for o in sel["options"]} == {"Rare Crate", TRO}
    p, _ = press(S, f"market:pick:{S}", ["Rare Crate"])
    draft = app._market_draft(S, "Rare Crate", "crate")
    cap = app.market_price_cap(draft)
    assert f"{cap:,}" in text(p) and f"{app._market_suggest(draft):,}" in text(p)
    one = find(p, f"market:list:{app._market_ref('Rare Crate')}:1:")
    with tr.Harness():
        run(tr._double_click(S, one))
    assert len(app._market) == 1 and app.data[S]["crate_inv"]["Rare Crate"] == 11
    l = next(iter(app._market.values()))
    assert (l["qty"], l["price"]) == (1, app._market_suggest(draft)) and l["lv"] == {"50": 1}
    p, _ = press(S, f"market:tab:mine:{S}")
    assert f"market:cancel:{l['id']}:{S}" in ids(p)
    press(S, f"market:cancel:{l['id']}:{S}")
    assert not app._market and app.data[S]["crate_inv"]["Rare Crate"] == 12


def test_the_form_takes_any_amount_and_price_up_to_the_cap():
    _setup()
    ref = app._market_ref("Rare Crate")
    cap = app.market_price_cap(app._market_draft(S, "Rare Crate", "crate"))
    m, p = modal(S, f"market:form:{ref}:{S}", qty_input="5", price_input="1K")
    l = next(iter(app._market.values()))
    assert (l["qty"], l["price"]) == (5, 1000) and "Listed" in text(p)
    assert len(m.title) <= 45 and f"{cap:,}" in str(m.to_components())
    for q, pr, why in (("5", str(cap + 1), "highest price"), ("99", "5", "only have"), ("x", "5", "two numbers"), ("0", "5", "two numbers")):
        _, p = modal(S, f"market:form:{ref}:{S}", qty_input=q, price_input=pr)
        assert why in text(p) and f"market:form:{ref}:{S}" in ids(p), why      # the reason and the way to try again
    assert len(app._market) == 1 and app.data[S]["crate_inv"]["Rare Crate"] == 7


def test_the_suggested_price_is_always_allowed_and_follows_the_market():
    _setup(crate_inv={c: 5 for c in gd.CRATE_TIERS}, myth_items={t: 2 for t in gd.TROPHY_EFFECTS},
           items={i: 2 for i, it in gd.ITEMS.items() if it.get("tradable")})
    n = 0
    for name, kind, _ in app._market_sellable(S):
        d = app._market_draft(S, name, kind)
        cap = app.market_price_cap(d)
        assert 1 <= app._market_suggest(d) <= cap, name
        for other in (1, cap // 3 or 1, cap):
            app._market["o"] = {"id": "o", "seller": B, "kind": kind, "item": name, "qty": 1, "price": other,
                                "created_ts": time.time(), "expires_ts": time.time() + 99, **({"lv": {"50": 1}} if kind == "crate" else {})}
            assert max(1, cap // app.MARKET_PRICE_CAP_X // 3) <= app._market_suggest(d) <= cap, (name, other)
        app._market.clear()
        n += 1
    assert n > 30
    seen = [o["value"] for pg in range(4) for c in walk(app.build_market_sell_components(S, page=pg)) if c["type"] == 3 for o in c["options"]]
    assert {x[0] for x in app._market_sellable(S)} == set(seen)    # more than 25 things: every one can be chosen
    for pg in range(3):
        check_caps(app.build_market_sell_components(S, page=pg))


def test_looking_at_a_price_takes_nothing_out_of_the_bag():
    _setup()
    app.data[S]["crate_lv"] = {"Rare Crate": {"10": 4, "50": 8}}
    app._market_draft(S, "Rare Crate", "crate", 6)
    app.build_market_price_components(S, "Rare Crate")
    assert app.data[S]["crate_lv"]["Rare Crate"] == {"10": 4, "50": 8} and app.data[S]["crate_inv"]["Rare Crate"] == 12
    assert app._market_draft(S, "Rare Crate", "crate", 6)["lv"] == {"10": 4, "50": 2}


def test_who_may_not_sell_is_told_why():
    _setup(level=3)
    p = app.build_market_sell_components(S)
    assert f"level {gd.MARKET_MIN_LEVEL}" in text(p) and f"hunt:again:{S}" in ids(p) and "market:pick" not in " ".join(ids(p))
    press(S, f"market:list:{app._market_ref('Rare Crate')}:1:5:12:{S}")
    assert not app._market
    _setup(crate_inv={}, myth_items={})
    assert "nothing to sell" in text(app.build_market_sell_components(S))
    _setup()
    for i in range(gd.MARKET_MAX_LISTINGS):
        app._market[str(i)] = {"id": str(i), "seller": S, "kind": "trophy", "item": TRO, "qty": 1, "price": 10 ** 15,
                               "created_ts": 1, "expires_ts": time.time() + 999 + i}
    assert "most you can have" in text(app.build_market_sell_components(S))
    seen = set()
    for pg in range(2):                                            # ten listings: two short pages, every one can be cancelled
        p = app.build_market_mine_components(S, page=pg)
        check_caps(p)
        seen |= {i for i in ids(p) if i.startswith("market:cancel")}
    assert len(seen) == gd.MARKET_MAX_LISTINGS and "Too expensive" in text(p)


def test_buying_one_some_or_all_and_a_double_tap_buys_once():
    _setup()
    ok, lid = run(app.market_create_listing(S, "Rare Crate", 10, 100))
    p, _ = press(B, f"market:view:{lid}:{B}")
    one, every = f"market:buy:{lid}:1:10:{B}", f"market:buy:{lid}:all:10:{B}"
    assert {one, every, f"market:some:{lid}:{B}"} <= set(ids(p))
    with tr.Harness():
        run(tr._double_click(B, one))
    assert app.data[B]["crate_inv"]["Rare Crate"] == 1 and app._market[lid]["qty"] == 9
    p, _ = press(B, every)                                         # drawn when there were ten: ask again
    assert "just changed" in text(p) and app._market[lid]["qty"] == 9
    _, p = modal(B, f"market:some:{lid}:{B}", qty_input="50")
    assert "only **9**" in text(p)
    _, p = modal(B, f"market:some:{lid}:{B}", qty_input="4")
    assert app.data[B]["crate_inv"]["Rare Crate"] == 5 and app._market[lid]["qty"] == 5
    press(B, f"market:buy:{lid}:all:{B}")                          # a button from an old message
    assert app.data[B]["crate_inv"]["Rare Crate"] == 10 and lid not in app._market
    p, _ = press(B, f"market:some:{lid}:{B}")
    assert "gone" in text(p)
    assert app.data[B]["crate_lv"]["Rare Crate"] == {"50": 10}


def test_someone_who_cant_afford_it_sees_how_much_is_missing():
    _setup()
    ok, lid = run(app.market_create_listing(S, "Rare Crate", 1, 100))
    app.data[B]["money"] = 40
    p = app.build_market_buy_components(B, lid)
    assert "◈ 60" in text(p) and next(c for c in walk(p) if c.get("custom_id", "").startswith("market:buy"))["disabled"]


def _all_tests():
    return sorted(n for n in globals() if n.startswith("test_"))


if __name__ == "__main__":
    tc.main(globals())
