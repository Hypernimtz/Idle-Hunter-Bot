"""
Regression tests for the double-click / stale-panel race class and the related
economy, tribe and data-safety fixes.

Runs without pytest:  python tests/test_races.py
"""
import asyncio
import itertools
import json
import os
import random
import sys
import tempfile
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_races_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import discord                  # noqa: E402
import discord.ext.commands as _c  # noqa: E402
_c.Bot.run = lambda *a, **k: None

import _isolate  # noqa: E402,F401  (own folder and DB, no network; must come before app)
import app          # noqa: E402
import backend      # noqa: E402
import game_data    # noqa: E402

_ids = itertools.count(9_000_000_000_000)


async def _ensure_db():
    # Ask the backend, not a flag of this module: several test modules share one process, and a second
    # init_databases() drops the first connection unclosed, whose thread then keeps Python from exiting.
    if backend._pool is None:
        await backend.init_databases()
        app.register_state_refs(app.data, app.tribe_data)


def run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _reset():
    app.data.clear()
    app.tribe_data.clear()
    app._dirty_users.clear()
    app._active_event = None
    app._bj_state.clear()
    backend.SAVES_DISABLED = False


def _mk_user(uid, **over):
    app.data.pop(uid, None)
    app.init_user(uid)
    d = app.data[uid]
    d["onboarding"] = {"version": 2, "completed": True, "step": "done", "starter_pack": None}
    d["hunters_path"] = {"completed": True}
    d["verify"] = {"needed": False, "time": 10 ** 9, "code": "ABCD"}
    d.update(over)
    return d


def _mk_tribe(name, leader, officers=(), members=(), recruits=()):
    td = {"roles": {"leader": leader, "officer": list(officers), "members": list(members),
                    "recruits": list(recruits)},
          "invites": [], "banned": [], "luck_boost": 0, "sell_price_boost": 0, "xp_boost": 0,
          "max_members": 10, "level": 1, "xp": 0, "description": ""}
    app._ensure_tribe_fields(td)
    app.tribe_data[name] = td
    for u in [leader, *officers, *members, *recruits]:
        if u not in app.data:
            _mk_user(u)
        app.data[u]["tribe"] = name
    return td


# ── fake Discord plumbing ─────────────────────────────────────
class _Resp:
    def __init__(self):
        self.done = False

    def is_done(self):
        return self.done

    async def defer(self, **k):
        self.done = True
        await asyncio.sleep(0)

    async def send_modal(self, m):
        self.done = True


class _User:
    def __init__(self, uid):
        self.id = int(uid)
        self.display_name = f"user{uid}"


class FakeInteraction:
    def __init__(self, uid, cid, values=None):
        self.type = discord.InteractionType.component
        self.id = next(_ids)
        self.data = {"custom_id": cid, "values": values or []}
        self.user = _User(uid)
        self.response = _Resp()
        self.guild = None
        self.guild_id = None
        self.channel = None
        self.channel_id = None
        self.application_id = 1
        self.token = "t"


class Harness:
    """Patches the Discord-facing helpers so handlers run offline and records
    every ephemeral / panel reply."""
    NAMES = ("_common_init", "smart_update_v2", "send_ephemeral_v2", "send_v2_followup",
             "_hunters_path_notify", "check_everything", "check_achievements_and_badges",
             "_modal_gate")

    def __enter__(self):
        self.saved = {n: getattr(app, n) for n in self.NAMES}
        self.ephemerals, self.panels = [], []

        async def common_init(interaction, **k):
            return str(interaction.user.id)

        async def smart(interaction, comps):
            self.panels.append(comps)

        async def eph(interaction, msg, color=0):
            self.ephemerals.append(msg)

        async def noop(*a, **k):
            return None

        async def gate(interaction, uid=None):
            return True

        app._common_init = common_init
        app.smart_update_v2 = smart
        app.send_ephemeral_v2 = eph
        app.send_v2_followup = noop
        app._hunters_path_notify = noop
        app.check_everything = noop
        app.check_achievements_and_badges = noop
        app._modal_gate = gate
        return self

    def __exit__(self, *a):
        for n, f in self.saved.items():
            setattr(app, n, f)


async def _click(uid, cid, values=None):
    await app._dispatch_component(FakeInteraction(uid, cid, values))


async def _double_click(uid, cid, values=None):
    """Two identical clicks that both arrive while the player's lock is busy —
    the exact condition that used to let both pass the pre-lock check."""
    lock = backend.get_user_lock(uid)
    await lock.acquire()
    t1 = asyncio.ensure_future(_click(uid, cid, values))
    t2 = asyncio.ensure_future(_click(uid, cid, values))
    await asyncio.sleep(0.05)
    lock.release()
    await asyncio.gather(t1, t2)


# ── daily / prestige / camp / shop races ──────────────────────
def test_double_click_daily_pays_once():
    _reset()
    uid = "1001"
    d = _mk_user(uid, money=0, gems=0, last_daily_date="", daily_streak=0)
    with Harness():
        run(_double_click(uid, f"daily:claim:{uid}"))
    assert d["daily_streak"] == 1, d["daily_streak"]
    assert d["money"] == d["daily_last"]["money"] > 0 and d["crate_inv"] == {"Rare Crate": 1}, "exactly one claim, not two"


def test_double_click_prestige_once():
    _reset()
    uid = "1002"
    d = _mk_user(uid, level=app.PRESTIGE_MIN_LEVEL, money=app.PRESTIGE_MIN_MONEY * 3, prestige=0)
    with Harness():
        run(_double_click(uid, f"prestige:confirm:{uid}"))
    assert d["prestige"] == 1, d["prestige"]


def test_each_prestige_costs_a_tenth_of_a_billion_more():
    _reset()
    assert [app.prestige_cost(p) for p in (0, 1, 2, 9, 19, 49)] == [10 ** 8 * n for n in (10, 11, 12, 19, 29, 59)]
    uid = "1035"
    d = _mk_user(uid, level=app.PRESTIGE_MIN_LEVEL, money=app.prestige_cost(5) - 1, prestige=5)
    shown = str(app.build_prestige_components(uid)) + str(app.build_howto_components(uid, "prestige")) + str(app.build_prestige_confirm_components(uid))
    assert "1,500,000,000" in shown and "1,600,000,000" in shown and "prestige:confirm" not in shown
    with Harness():
        run(app._dispatch_component_inner(FakeInteraction(uid, f"prestige:confirm:{uid}")))
        assert d["prestige"] == 5
        d["money"] += 1
        assert "prestige:confirm" in str(app.build_prestige_confirm_components(uid))
        run(app._dispatch_component_inner(FakeInteraction(uid, f"prestige:confirm:{uid}")))
    assert d["prestige"] == 6 and app.get_prestige_boost(uid) == 120       # the bonus per prestige is unchanged


def test_double_click_hire_hunter_once():
    _reset()
    uid = "1003"
    cost = app.idle_cost_for_stack(0)
    d = _mk_user(uid, money=cost)          # exactly enough for ONE hunter
    d["idle"]["stacks"] = 0
    with Harness() as h:
        run(_double_click(uid, f"idle:hire:{uid}"))
    assert d["idle"]["stacks"] == 1, d["idle"]["stacks"]
    assert d["money"] == 0, d["money"]
    assert any("need" in m.lower() for m in h.ephemerals)


def test_double_click_storage_upgrade_once():
    _reset()
    uid = "1004"
    cost = app.idle_capacity_upgrade_cost(0)
    d = _mk_user(uid, money=cost)
    d["idle"]["capacity_upgrades"] = 0
    with Harness():
        run(_double_click(uid, f"idle:upgrade:{uid}"))
    assert d["idle"]["capacity_upgrades"] == 1
    assert d["money"] == 0


def test_camp_lodge_is_a_pure_money_sink_that_survives_a_prestige():
    _reset()
    uid = "1034"
    d = _mk_user(uid, level=1000, money=game_data.lodge_price(0) + game_data.lodge_price(1) + game_data.lodge_price(2))
    before = app.get_total_boosts(uid)
    with Harness():
        run(app._dispatch_component_inner(FakeInteraction(uid, f"idle:lodge:{uid}")))
        assert d.get("lodge", 0) == 0                                  # opening the screen buys nothing
        run(_double_click(uid, f"idle:lodge_buy:0:{uid}"))
    assert d["lodge"] == 1 and d["money"] == game_data.lodge_price(1) + game_data.lodge_price(2)
    assert app.get_total_boosts(uid) == before
    assert "Lodge Lv" in str(app.build_idle_components(uid)) and "Lodge Lv" in str(app.build_profile_components(uid, "Vet"))
    d["money"] = 0
    with Harness():
        run(app._dispatch_component_inner(FakeInteraction(uid, f"idle:lodge_buy:1:{uid}")))
    assert d["lodge"] == 1
    app.apply_account_reset(uid, prestige=True)
    assert d["lodge"] == 1
    prices = [game_data.lodge_price(n) for n in range(60)]
    assert prices == sorted(prices) and prices[0] == 50_000_000
    d["level"], d["prestige"], d["lodge"] = 5, 0, 0
    assert "idle:lodge" not in str(app.build_idle_components(uid))      # not shown to new players


def test_double_click_buy_tool_once():
    _reset()
    uid = "1005"
    price = game_data.TOOLS["Slingshot"]["price"]
    d = _mk_user(uid, money=price * 2)
    with Harness():
        run(_double_click(uid, f"shop:tool_buy_acc:Slingshot:{uid}"))
    assert d["owned_tools"].count("Slingshot") == 1, d["owned_tools"]
    assert d["money"] == price, d["money"]       # charged once


def test_shop_boost_count_ignores_crate_boosts():
    _reset()
    uid = "1006"
    d = _mk_user(uid, gems=500)
    d["boosts"]["luck"] = 40          # won from crates, never bought
    d["shop_bought"] = {}
    assert app.shop_bought_count(d, "Lucky Charm") == 0
    with Harness():
        run(_click(uid, f"shop:buy:Lucky Charm:{uid}"))
    assert d["shop_bought"]["Lucky Charm"] == 1
    assert d["gems"] == 500 - game_data.shop_boost_price("Lucky Charm", 0)


def test_shop_bought_legacy_account_migrates_once():
    _reset()
    uid = "1009"
    d = _mk_user(uid, gems=500)
    d.pop("shop_bought", None)                   # pre-tracker account
    d["boosts"].update({"luck": 25, "sell": 10})
    assert app.shop_bought_count(d, "Lucky Charm") == 5
    assert app.shop_bought_count(d, "Sellmaster Scroll") == 2
    with Harness():
        run(_click(uid, f"shop:buy:Lucky Charm:{uid}"))
    assert d["shop_bought"]["Lucky Charm"] == 6
    assert d["shop_bought"]["Sellmaster Scroll"] == 2, "other items must keep their seeded count"


def test_double_click_open_crate_once():
    _reset()
    uid = "1007"
    d = _mk_user(uid, money=0, gems=0)
    d["crate_inv"] = {"Common Crate": 1}
    opened = []
    real = app._resolve_crate_reward

    def counting(u, c, *level):
        opened.append(c)
        return real(u, c, *level)

    app._resolve_crate_reward = counting
    try:
        with Harness() as h:
            async def two():
                lock = backend.get_user_lock(uid)
                await lock.acquire()
                a = asyncio.ensure_future(app._open_crate_and_show(FakeInteraction(uid, "x"), uid, "Common Crate"))
                b = asyncio.ensure_future(app._open_crate_and_show(FakeInteraction(uid, "x"), uid, "Common Crate"))
                await asyncio.sleep(0.05)
                lock.release()
                await asyncio.gather(a, b)
            run(two())
    finally:
        app._resolve_crate_reward = real
    assert len(opened) == 1, opened
    assert "Common Crate" not in d["crate_inv"]


def test_blackjack_second_bet_rejected():
    _reset()
    uid = "1008"
    d = _mk_user(uid, money=5000)
    with Harness() as h:
        async def two():
            lock = backend.get_user_lock(uid)
            await lock.acquire()
            a = asyncio.ensure_future(app._bj_deal(FakeInteraction(uid, "x"), uid, 1000))
            b = asyncio.ensure_future(app._bj_deal(FakeInteraction(uid, "x"), uid, 1000))
            await asyncio.sleep(0.05)
            lock.release()
            await asyncio.gather(a, b)
        run(two())
    st = app._bj_state.get(uid)
    assert st is not None
    # Only ONE bet may have been taken (a natural blackjack could refund/pay it).
    if not st.get("done"):
        assert d["money"] == 4000, d["money"]
    assert any("Finish your current hand" in m for m in h.ephemerals) or st.get("done")


def test_blackjack_standard_bet_is_stored_and_reused():
    _reset()
    uid = "1009"
    d = _mk_user(uid, money=5000)
    app._bj_state.pop(uid, None)
    with Harness():
        async def go():
            m = app.SetBetModal(uid, "bj")
            m.bet_input._value = "500"
            await m.on_submit(FakeInteraction(uid, "x"))
        run(go())
    assert d["_bj_bet"] == 500
    assert d["money"] == 5000                    # setting the bet must NOT take money or deal
    assert uid not in app._bj_state
    def ids(panel):
        return str(panel)
    panel = ids(app.build_blackjack_panel(uid))
    assert f"gamble:bj:deal:{uid}" in panel and f"gamble:bj:setbet:{uid}" in panel and "500" in panel
    with Harness():
        run(app._bj_deal(FakeInteraction(uid, "x"), uid, d["_bj_bet"]))   # what Deal / Play Again do
    st = app._bj_state[uid]
    assert st["bet"] == 500


# ── tribes ────────────────────────────────────────────────────
def test_tribe_dropdown_leave_matches_button_leave():
    _reset()
    _mk_tribe("Pack", "10", members=["11"], recruits=["12"])
    with Harness():
        run(_click("12", "tribe:action_select:12", ["leave"]))          # the old menu asks first now
        assert app.data["12"]["tribe"] == "Pack"
        run(_click("12", "tribe:leavego:-:12"))
    td = app.tribe_data["Pack"]
    assert "12" not in td["roles"]["recruits"], "recruit must actually leave the roster"
    assert app.data["12"]["tribe"] is None
    assert app.data["12"].get("tribe_left_ts", 0) > 0, "rejoin cooldown must be stamped"


def test_tribe_leader_leave_counts_recruits():
    _reset()
    _mk_tribe("Pack", "10", recruits=["12"])        # leader + ONLY a recruit
    with Harness() as h:
        run(_click("10", "tribe:action_select:10", ["leave"]))
        run(_click("10", "tribe:leavego:-:10"))
    assert "Pack" in app.tribe_data, "tribe must not be deleted out from under the recruit"
    assert app.data["12"]["tribe"] == "Pack"


def test_tribe_ban_blocks_invite_and_dm_accept():
    _reset()
    td = _mk_tribe("Pack", "10")
    _mk_user("20")
    td["banned"].append("20")
    ok, msg = run(app._tribe_do_invite("10", "Pack", "20", "x"))
    assert not ok and "banned" in msg.lower()
    # A stale DM invite button must not let a banned user in either.
    td["invites"].append("20")
    app.data["20"]["tribe_inv"] = "Pack"
    with Harness():
        run(_click("20", f"tribe_invite_accept:20:Pack"))
    assert app.data["20"]["tribe"] is None
    assert "20" not in td["roles"]["recruits"]


def test_tribe_dm_accept_requires_real_invite():
    _reset()
    _mk_tribe("Pack", "10")
    _mk_user("21")
    with Harness():                                   # never invited
        run(_click("21", "tribe_invite_accept:21:Pack"))
    assert app.data["21"]["tribe"] is None


def test_tribe_transfer_requires_current_officer():
    _reset()
    td = _mk_tribe("Pack", "10", members=["11"])
    with Harness():
        run(_click("10", "tribe:transfer_confirm:10", ["11"]))    # 11 is a plain member
    assert td["roles"]["leader"] == "10"
    assert "11" not in td["roles"]["officer"]


def test_tribe_officer_cannot_ban_officer():
    _reset()
    td = _mk_tribe("Pack", "10", officers=["11", "12"])
    with Harness():
        run(_click("11", "tribe:ban_action:11", ["ban:12"]))
    assert "12" in td["roles"]["officer"] and "12" not in td["banned"]


def test_tribe_shop_ignores_client_price():
    _reset()
    td = _mk_tribe("Pack", "10")
    app.data["10"]["gems"] = 100
    with Harness():
        run(_click("10", "tribe:shop:luck_boost:0:500:10"))   # forged cost 0 / amount 500
    assert app.data["10"]["gems"] == 50, app.data["10"]["gems"]
    assert td["luck_boost"] == 5, td["luck_boost"]


def test_tribe_shop_requires_officer():
    _reset()
    td = _mk_tribe("Pack", "10", members=["11"])
    app.data["11"]["gems"] = 100
    with Harness():
        run(_click("11", "tribe:shop:luck_boost:50:5:11"))
    assert app.data["11"]["gems"] == 100 and td["luck_boost"] == 0


# ── events / mail / parsing ───────────────────────────────────
def test_fox_over_cap_run_is_inert():
    _reset()
    uid = "1101"
    _mk_user(uid)
    app.start_event("thieving_fox")
    st = app._player_event(uid)
    st.update({"lead": 5, "perfect": True, "parcels": 0, "recovered": 0})
    app.data[uid]["event_day"] = {"tag": app.today_utc(), "n": game_data.FOX_ATTEMPTS_DAY}
    for _ in range(50):
        app.fox_route(uid, "wait")            # 100%-safe route, spammed past the cap
    assert st["lead"] == 5 and st["parcels"] == 0
    assert "Outfoxed" not in app.data[uid].get("earned_titles", [])


def test_event_shop_title_not_rebought():
    _reset()
    uid = "1102"
    _mk_user(uid)
    app.start_event("shipwreck")
    st = app._player_event(uid)
    st["banked"] = 1000
    idx = next(i for i, it in enumerate(game_data.SHIP_SHOP) if it.get("title"))
    title = game_data.SHIP_SHOP[idx]["title"]
    app.data[uid]["earned_titles"] = [title]
    msg = app.event_shop_buy(uid, "shipwreck", idx)
    assert "already own" in msg and st["banked"] == 1000


def test_mail_mark_unread_sticks():
    _reset()
    uid = "1103"
    d = _mk_user(uid)
    d["gift_mails"] = [{"sender_name": "a", "amt_str": "x", "message": "m", "ts": 1, "read": True}]
    with Harness():
        run(_click(uid, f"mail:gift_toggle:0:{uid}"))
    assert d["gift_mails"][0]["read"] is False


def test_parse_amount_rejects_non_finite():
    for bad in ("1e999", "inf", "nan", "-inf", "1e999k", "abc", ""):
        assert game_data.parse_amount(bad) is None, bad
    assert game_data.parse_amount("2.5M") == 2_500_000


# ── gifting / lookups ─────────────────────────────────────────
def test_gem_gift_limits():
    _reset()
    uid = "1201"
    d = _mk_user(uid, level=1, gems=1000)
    assert app._gem_gift_block(uid, 10)                       # level gate
    d["level"] = 50
    d["joined_date"] = app.today_utc()
    assert app._gem_gift_block(uid, 10)                       # account-age gate
    d["joined_date"] = "2020-01-01"
    assert app._gem_gift_block(uid, 10) is None
    d["gem_gift_day"] = {"tag": app.today_utc(), "sent": app.GIFT_GEMS_DAILY_CAP - 5}
    assert app._gem_gift_block(uid, 10)                       # daily cap
    d["gem_gift_day"] = {"tag": "1999-01-01", "sent": 10 ** 6}
    assert app._gem_gift_block(uid, 10) is None               # stale day resets


def test_tribe_invite_does_not_create_accounts():
    _reset()
    _mk_tribe("Pack", "10")
    ok, msg = run(app._tribe_do_invite("10", "Pack", "777777", "x"))
    assert not ok and "777777" not in app.data


# ── economy ledger ────────────────────────────────────────────
def _capture_ledger():
    calls = []
    real = app.log_economy_event

    def cap(uid, source, delta, bal, currency="money"):
        calls.append((uid, source, delta, bal, currency))

    app.log_economy_event = cap
    return calls, real


def test_reset_logs_wipe():
    _reset()
    uid = "1301"
    _mk_user(uid, money=2_000_000_000, gems=6000)
    calls, real = _capture_ledger()
    try:
        app.apply_account_reset(uid)
    finally:
        app.log_economy_event = real
    assert (uid, "reset wipe", -2_000_000_000, 0, "money") in calls
    assert (uid, "reset wipe", -5900, 100, "gems") in calls


def test_new_user_logs_starting_balance():
    _reset()
    calls, real = _capture_ledger()
    try:
        app.data.pop("1302", None)
        app.init_user("1302")
    finally:
        app.log_economy_event = real
    assert ("1302", "starting balance", 100, 100, "gems") in calls
    assert any(c[1] == "starting balance" and c[4] == "money" for c in calls)


def _crate_ev(name, scale):
    """(avg money, avg gems) per opened crate at a given value scale."""
    pool = game_data.CRATE_REWARDS[name]
    t = sum(w for w, *_ in pool)
    money = sum(w * (d["min_x"] + d["max_x"]) / 2 * scale for w, k, d in pool if k == "money") / t
    gems = sum(w * (d["min"] + d["max"]) / 2 for w, k, d in pool if k == "gems") / t
    return money, gems


def test_crate_money_ladder_monotonic():
    top = game_data.crate_value_scale(10**9)
    names = ["Rare Crate", "Epic Crate", "Legendary Crate", "Mythic Crate"]
    vals = [_crate_ev(n, top)[0] for n in names]
    assert vals == sorted(vals), dict(zip(names, vals))
    assert vals[-1] < 100_000_000, "Mythic average money must stay bounded"


def test_crate_money_scales_with_level_and_stays_a_bonus():
    """A crate drop must be worth about a catch or two per catch — never the
    100×+ it was when crate money was a flat ◈ amount."""
    lo, hi = game_data.crate_value_scale(1), game_data.crate_value_scale(10**9)
    assert lo < hi and lo < 1_000, (lo, hi)
    for biome, req in game_data.BIOME_LEVELS:
        scale = game_data.crate_value_scale(req)
        w = game_data.CRATE_TIER_WEIGHTS[game_data._crate_tier_for_biome(biome)]
        wt = sum(w.values())
        per_crate = sum(wr / wt * _crate_ev(game_data.RARITY_CRATE[r], scale)[0] for r, wr in w.items())
        per_catch = per_crate * game_data.CRATE_DROP_CHANCE
        assert per_catch <= 3 * scale, (biome, per_catch, scale)
        gems_per_1k = 1000 * game_data.CRATE_DROP_CHANCE * sum(
            wr / wt * _crate_ev(game_data.RARITY_CRATE[r], 1)[1] for r, wr in w.items())
        assert gems_per_1k <= 120, (biome, gems_per_1k)
    # the roll itself honours the scale
    random.seed(1)
    amounts = [game_data.open_crate("Common Crate", 100) for _ in range(400)]
    money = [a["amount"] for a in amounts if a["type"] == "money"]
    assert money and 600 <= min(money) and max(money) <= 5_000, (min(money), max(money))


def test_myth_bounty_scales_with_creature_value():
    cheap = min(game_data.MYTHIC_CREATURES, key=lambda n: game_data.MYTHIC_CREATURES[n]["value"])
    rich = max(game_data.MYTHIC_CREATURES, key=lambda n: game_data.MYTHIC_CREATURES[n]["value"])
    lo_c, hi_c = app.myth_repeat_bounty_range(cheap)
    lo_r, hi_r = app.myth_repeat_bounty_range(rich)
    assert hi_c < 200_000 and lo_r > 1_000_000, (lo_c, hi_c, lo_r, hi_r)
    assert app.myth_first_kill_bounty(cheap) < 1_000_000
    assert app.MYTH_FIRST_KILL_GEMS <= 100 and app.MYTH_REPEAT_GEMS_RANGE[1] <= 10


# ── performance / responsiveness ──────────────────────────────
def test_leaderboard_payload_matches_old_algorithm_and_yields():
    import heapq, random
    import leaderboard_push as lp
    rnd = random.Random(7)
    users = {}
    for i in range(650):
        users[str(i)] = {"username": f"u{i}", "level": rnd.randint(1, 30),   # many ties on purpose
                         "money": rnd.randint(0, 50), "prestige": rnd.randint(0, 3),
                         "total_caught": rnd.randint(0, 40),
                         "stats": {"myths_killed": rnd.randint(0, 5), "tracks_completed": rnd.randint(0, 5)},
                         "guide_seen": list(range(rnd.randint(0, 4))),
                         "is_tester": i % 97 == 0}
    excluded = {"5", "6"}
    tribes = {f"t{i}": {"level": rnd.randint(1, 9)} for i in range(20)}

    def old(users, tribes, excluded):
        out = {}
        for key, field in lp._FIELDS:
            cands = ((u, r) for u, r in users.items() if str(u) not in excluded and not r.get("is_tester"))
            top = heapq.nlargest(100, cands, key=lambda pair: lp.score(lp._stat(pair[1], field)))
            out[key] = [(d["username"], str(lp.score(lp._stat(d, field)))) for _, d in top]
        return out

    yields = []
    real_sleep = asyncio.sleep
    async def counting_sleep(t, *a, **k):
        yields.append(t)
        await real_sleep(0)
    lp.asyncio.sleep = counting_sleep
    try:
        new = run(lp.build_payload(users, tribes, excluded))["rankings"]
    finally:
        lp.asyncio.sleep = real_sleep
    exp = old(users, tribes, excluded)
    for key in exp:
        assert [(e["name"], e["score"]) for e in new[key]] == exp[key], key
    assert len(yields) >= 3, "must yield to the loop while scanning"


def test_bulk_save_users_is_chunked_and_complete():
    _reset()
    run(_ensure_db())
    users = {f"c{i}": {"username": f"n{i}", "level": i, "money": i} for i in range(130)}
    steps = []
    real_sleep = asyncio.sleep
    async def counting_sleep(t, *a, **k):
        steps.append(1)
        await real_sleep(0)
    backend.asyncio.sleep = counting_sleep
    try:
        run(backend.bulk_save_users(users))
    finally:
        backend.asyncio.sleep = real_sleep
    async def count():
        async with backend._pool.execute("SELECT COUNT(*) FROM users WHERE user_id LIKE 'c%'") as c:
            return (await c.fetchone())[0]
    assert run(count()) == 130
    assert len(steps) >= 3, "130 users / 40 per chunk must yield between chunks"


def test_tribe_flush_writes_only_dirty_tribes_and_deletes_disbanded():
    _reset()
    run(_ensure_db())
    for n in ("Alpha", "Beta", "Gamma"):
        _mk_tribe(n, f"L{n}")
    run(backend.bulk_save_tribes(app.tribe_data))
    backend.take_dirty_tribes()                       # clear
    backend.mark_tribes_dirty("Beta")
    names, all_dirty = backend.take_dirty_tribes()
    assert names == {"Beta"} and not all_dirty
    assert backend.take_dirty_tribes() == (set(), False)
    backend.mark_tribes_dirty()                       # unknown scope -> everything
    assert backend.take_dirty_tribes()[1] is True
    # a disbanded tribe's row must go, not resurrect on restart
    run(backend.delete_tribe("Gamma"))
    async def names_in_db():
        async with backend._pool.execute("SELECT name FROM tribes") as c:
            return {r[0] for r in await c.fetchall()}
    got = run(names_in_db())
    assert "Gamma" not in got and {"Alpha", "Beta"} <= got


def test_user_tribe_transaction_marks_its_tribe_dirty():
    _reset()
    run(_ensure_db())
    _mk_tribe("Delta", "D1")
    backend.take_dirty_tribes()
    async def go():
        async with backend.user_tribe_transaction("D1", "Delta"):
            pass
    run(go())
    # the tribe row was written in the same SQLite transaction as the user's, so nothing is left dirty
    async def delta_row():
        async with backend._pool.execute("SELECT name FROM tribes WHERE name = 'Delta'") as c:
            return await c.fetchall()
    assert run(delta_row()) and backend.take_dirty_tribes() == (set(), False)


def test_leaderboard_ranking_cached_and_disbanded_tribes_dropped():
    _reset()
    for i in range(12):
        _mk_user(f"lb{i}", level=i + 1)
    app._LB_CACHE.clear()
    calls = []
    real = app._lb_period_value
    def counting(uid, stat, period):
        calls.append(uid)
        return real(uid, stat, period)
    app._lb_period_value = counting
    try:
        app.build_leaderboard_v2_components("lb0", None, "hunter", "global", "Level", 0, "all")
        first = len(calls)
        app.build_leaderboard_v2_components("lb0", None, "hunter", "global", "Level", 1, "all")   # page turn
        second = len(calls) - first
    finally:
        app._lb_period_value = real
    assert first > 12 and second < first, (first, second)     # full sort once, then O(page)
    _mk_tribe("Eps", "E1")
    app.build_leaderboard_v2_components("E1", None, "tribe", "global")
    app.tribe_data.pop("Eps")
    app.build_leaderboard_v2_components("E1", None, "tribe", "global")   # cached ranking, tribe gone: must not KeyError


def test_daily_leaderboard_baseline_is_period_start_not_first_view():
    _reset()
    _mk_user("old1", level=5)
    _mk_user("new1", level=3)
    app.data["old1"]["joined_date"] = "2000-01-01"
    app.data["new1"]["joined_date"] = app.today_utc()
    tag = app._lb_period_tag("daily")
    app.data["old1"]["lb_snap"] = {"daily": {"tag": "1999-01-01", "Level": 1}}   # yesterday's
    app._lb_rebase_daily(tag)                                  # midnight rollover
    app.data["old1"]["level"] = 9                              # gains BEFORE anyone opens the board
    assert app._lb_period_value("old1", "Level", "daily") == 4
    # a mid-period joiner's whole account counts as gains, not zero
    assert app._lb_period_value("new1", "Level", "daily") == 2
    assert app._lb_period_value("new1", "Money", "daily") == max(0, app.data["new1"].get("money", 0) - 150)


def test_modal_watchdog_defers_slow_submit():
    _reset()
    uid = "1601"
    _mk_user(uid)
    class SlowModal(app._V2Modal, title="Slow"):
        async def on_submit(self, interaction):
            await asyncio.sleep(0.3)                    # slow save before any reply
            assert interaction.response.is_done()       # watchdog must have acked already
    old = app.MODAL_ACK_DEADLINE
    app.MODAL_ACK_DEADLINE = 0.05
    try:
        class FastModal(app._V2Modal, title="Fast"):
            async def on_submit(self, interaction):
                interaction.response.done = True
        async def go():                                  # Modals need a running loop
            i = FakeInteraction(uid, "x")
            await SlowModal().on_submit(i)
            assert i.response.done
            fast = FakeInteraction(uid, "x")
            await FastModal().on_submit(fast)
        run(go())
    finally:
        app.MODAL_ACK_DEADLINE = old


# ── emoji ─────────────────────────────────────────────────────
def test_menu_uses_registry_icons_not_literals():
    _reset()
    uid = "1501"
    _mk_user(uid, level=24, money=166_902, gems=75, last_daily_date=app.today_utc())       # nothing to claim: the goal line shows
    import json
    blob = json.dumps(app.build_menu_components(uid, "Tester"), ensure_ascii=False)
    # 🏹 / 🎯 / 📬 have custom art in the registry; the menu must use it.
    for glyph in ("🏹", "🎯", "📬", "📦"):
        assert glyph not in blob or glyph in game_data.EMOJI.values(), glyph
    assert json.dumps(game_data.emoji_partial("bow")) in blob and game_data.EMOJI["target"] in blob


def test_text_default_glyphs_get_emoji_presentation():
    # ⚙ renders as an emoji, not a text glyph — or the key borrows custom art (gear -> settings)
    assert game_data.EMOJI["gear"].startswith("<:") or game_data.EMOJI["gear"].endswith("️")
    assert game_data.EMOJI["shield"].startswith("<:")       # uploaded art wins over the placeholder


def test_adopt_named_emojis_switches_placeholders():
    saved = dict(game_data.EMOJI)
    try:
        game_data.EMOJI["heart"] = game_data.EMOJI["hp"] = "❤️"   # back to the placeholder state
        got = game_data.adopt_named_emojis({"heart": "<:heart:123456789012345678>",
                                            "bow": "<:bow:1>",             # already custom: untouched
                                            "wolf": "garbage"})            # invalid: ignored
        assert "heart" in got and "hp" in got            # alias follows its source
        assert game_data.EMOJI["hp"] == "<:heart:123456789012345678>"
        assert game_data.EMOJI["bow"] == saved["bow"]
        assert game_data.EMOJI["wolf"] == saved["wolf"]
    finally:
        game_data.EMOJI.clear()
        game_data.EMOJI.update(saved)


def test_deleted_color_emoji_gone_and_world_map_is_biome_globe():
    assert not [k for k in game_data.EMOJI if k.startswith("color_")]
    assert not hasattr(game_data, "COLOR_EMOJIS")
    assert game_data.EMOJI["world_map"] == game_data.EMOJI["biome"]
    assert game_data.EMOJI["package"].startswith("<:package:")


# ── data safety ───────────────────────────────────────────────
def test_saves_disabled_after_lock_loss():
    _reset()
    run(_ensure_db())
    uid = "1401"
    _mk_user(uid)
    backend.disable_saves()
    try:
        run(backend.bulk_save_users({uid: app.data[uid]}))
        async def count():
            async with backend._pool.execute("SELECT COUNT(*) FROM users WHERE user_id=?", (uid,)) as c:
                return (await c.fetchone())[0]
        assert run(count()) == 0, "a stale instance must not write"
    finally:
        backend.SAVES_DISABLED = False
    run(backend.bulk_save_users({uid: app.data[uid]}))
    assert run(count()) == 1


def test_atomic_write_leaves_no_temp_file():
    path = os.path.join(tempfile.gettempdir(), "ih_atomic_test.json")
    app._write_text(path, '{"a": 1}')
    app._write_text(path, '{"a": 2}')
    assert open(path, encoding="utf-8").read() == '{"a": 2}'
    assert not os.path.exists(path + ".tmp")
    os.remove(path)


def test_db_backup_works_with_open_transaction_and_is_readable():
    """Regression: VACUUM INTO failed with 'cannot VACUUM from within a transaction'
    whenever any coroutine had an uncommitted write on the shared connection."""
    run(_ensure_db())
    async def leave_txn_open():
        await backend._pool.execute(
            "INSERT OR REPLACE INTO users (user_id, data, username, level, money, prestige) "
            "VALUES ('bk1', '{}', 'bk', 1, 5, 0)")          # implicit txn, deliberately not committed
        assert backend._pool.in_transaction
    run(leave_txn_open())
    d = tempfile.mkdtemp()
    p = run(backend.backup_database(d, keep=3))
    import sqlite3
    con = sqlite3.connect(p)
    try:
        assert con.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= 0
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        con.close()
    run(backend._pool.commit())


def test_db_backup_roundtrip():
    run(_ensure_db())
    d = tempfile.mkdtemp()
    p = run(backend.backup_database(d, keep=2))
    assert p and os.path.getsize(p) > 0
    for _ in range(3):
        time.sleep(1.1)
        run(backend.backup_database(d, keep=2))
    assert len([f for f in os.listdir(d) if f.endswith(".db")]) == 2


def test_many_restarts_in_a_day_never_push_out_the_older_days():
    from datetime import date
    today = date(2026, 12, 22)
    name = lambda day, hhmmss: f"idle_hunter-202612{day:02d}-{hhmmss}.db"
    days = {d: [name(d, "040000"), name(d, "200000")] for d in range(10, 22)}              # two a day, 10th to 21st
    busy = [name(22, f"1{i}0000") for i in range(10)]                                      # and ten updates today
    every = [n for v in days.values() for n in v] + busy
    gone = set(backend.backups_to_delete(every, today))
    left = sorted(set(every) - gone)
    assert left == [name(d, "200000") for d in range(16, 22)] + busy[-3:]                   # one per day, three of today's
    assert backend.backups_to_delete(left, today) == []                                    # nothing more to do the next time
    lonely = [name(17, "010000"), *busy]
    assert name(17, "010000") not in backend.backups_to_delete(lonely, today)              # the only copy of a day
    old = [name(d, "010000") for d in (1, 2, 3, 4)]
    assert backend.backups_to_delete(old, today) == [old[0]]                               # off for weeks: the newest three stay
    assert backend.backups_to_delete(["idle_hunter-manual.db", "idle_hunter-20261301-000000.db"], today) == []
    # and on disk: made-up files in a folder of their own, one real backup on top
    run(_ensure_db())
    d = tempfile.mkdtemp()
    stamp = lambda back, h: time.strftime(f"idle_hunter-%Y%m%d-{h:02d}0000.db", time.gmtime(time.time() - back * 86400))
    made = [stamp(b, h) for b in range(1, 10) for h in (1, 2)] + ["idle_hunter-manual.db", "notes.txt"]
    for n in made:
        open(os.path.join(d, n), "w").close()
    p = run(backend.backup_database(d))
    left = set(os.listdir(d))
    assert os.path.basename(p) in left and {"idle_hunter-manual.db", "notes.txt"} <= left
    assert {stamp(b, 2) for b in range(1, 7)} <= left and stamp(7, 2) not in left and stamp(3, 1) not in left


# ─────────────────────────────────────────────────────────────
# ── trophies: consumable, timed ───────────────────────────────
def _a_trophy(i=0):
    return sorted(game_data.TROPHY_EFFECTS)[i]


def test_trophy_use_consumes_a_copy_and_expires():
    _reset()
    uid, t = "2101", _a_trophy()
    d = _mk_user(uid, myth_items={t: 2})
    key = game_data.TROPHY_EFFECTS[t]["effect_key"]
    res = app.use_trophy(uid, t)
    assert res["ok"] and d["myth_items"][t] == 1
    hours = game_data.trophy_duration_hours(t)
    assert 1 <= hours <= 24 and abs(res["expires"] - (time.time() + hours * 3600)) < 5
    assert app.trophy_effect_value(uid, key) > 0
    d["trophy_active"][t] = time.time() - 1          # ran out
    assert app.trophy_effect_value(uid, key) == 0
    d["myth_items"][t] = 0
    assert app.use_trophy(uid, t)["reason"] == "none_owned"
    assert t in d["myth_items"], "a used-up trophy still counts as collected"


def test_trophy_slot_cap_and_24h_cap():
    _reset()
    uid, t1, t2 = "2102", _a_trophy(0), _a_trophy(1)
    d = _mk_user(uid, myth_items={t1: 50, t2: 1})       # 2 types collected → 1 slot
    assert app.trophy_slots_unlocked(uid) == 1
    assert app.use_trophy(uid, t1)["ok"]
    assert app.use_trophy(uid, t2)["reason"] == "slots_full"
    for _ in range(40):                                 # extending stops at the 24h cap
        if not app.use_trophy(uid, t1)["ok"]:
            break
    assert d["trophy_active"][t1] <= time.time() + game_data.TROPHY_MAX_ACTIVE_HOURS * 3600 + 1
    left = d["myth_items"][t1]
    assert app.use_trophy(uid, t1)["reason"] == "maxed" and d["myth_items"][t1] == left


def test_legacy_equipped_trophies_become_a_free_activation():
    _reset()
    uid, t = "2103", _a_trophy()
    app.data[uid] = {}
    _mk_user(uid)
    d = app.data[uid]
    d.update({"myth_items": {t: 1}, "equipped_trophies": [t]})
    app.init_user(uid)
    assert d["equipped_trophies"] == [] and d["myth_items"][t] == 1
    assert t in app.active_trophies(uid)


# ── market ────────────────────────────────────────────────────
def _market_reset():
    _reset()
    app._market.clear()
    app._market_view.clear()
    app._dm_user = _noop_dm


async def _noop_dm(*a, **k):
    return True


def _seller(uid, **over):
    return _mk_user(uid, level=50, joined_date="2020-01-01", **over)


def test_market_sell_escrows_and_buy_pays_minus_tax():
    _market_reset()
    s, b = "2201", "2202"
    sd = _seller(s, money=0, crate_inv={"Rare Crate": 3})
    bd = _mk_user(b, money=5_000, crate_inv={})

    async def body():
        await _ensure_db()
        ok, lid = await app.market_create_listing(s, "rare", 2, 1_000)
        assert ok, lid
        assert sd["crate_inv"]["Rare Crate"] == 1
        stored = await backend.market_load()
        assert stored[lid]["qty"] == 2
        ok, msg = await app.market_buy(b, lid, None)
        assert ok, msg
        assert bd["crate_inv"]["Rare Crate"] == 2 and bd["money"] == 3_000
        assert sd["money"] == 1_900, sd["money"]          # 2,000 minus 5% burned
        assert lid not in app._market and lid not in await backend.market_load()
    run(body())


def test_market_last_unit_sells_once_under_contention():
    _market_reset()
    s, b1, b2 = "2211", "2212", "2213"
    sd = _seller(s, money=0, myth_items={_a_trophy(): 1})
    _mk_user(b1, money=10_000); _mk_user(b2, money=10_000)

    async def body():
        await _ensure_db()
        ok, lid = await app.market_create_listing(s, _a_trophy(), 1, 500)
        assert ok
        lock = backend.get_user_lock(s)
        await lock.acquire()
        t1 = asyncio.ensure_future(app.market_buy(b1, lid, 1))
        t2 = asyncio.ensure_future(app.market_buy(b2, lid, 1))
        await asyncio.sleep(0.05)
        lock.release()
        results = await asyncio.gather(t1, t2)
        assert sorted(r[0] for r in results) == [False, True], results
        got = [app.trophy_copies(u, _a_trophy()) for u in (b1, b2)]
        assert sorted(got) == [0, 1]
        assert sd["money"] == 475
    run(body())


def test_market_cancel_and_expiry_return_items():
    _market_reset()
    s = "2221"
    t = _a_trophy()
    sd = _seller(s, myth_items={t: 3}, crate_inv={"Epic Crate": 1})

    async def body():
        await _ensure_db()
        ok, l1 = await app.market_create_listing(s, t, 2, 10)
        ok2, l2 = await app.market_create_listing(s, "Epic Crate", 1, 10)
        assert ok and ok2 and sd["myth_items"][t] == 1 and "Epic Crate" not in sd["crate_inv"]
        assert t in sd["myth_items"], "listing every copy must keep the trophy 'collected'"
        ok, _ = await app.market_return(l1, requester="someone-else")
        assert not ok
        ok, _ = await app.market_return(l1, requester=s)
        assert ok and sd["myth_items"][t] == 3
        app._market[l2]["expires_ts"] = time.time() - 1
        await app.market_expiry_task.coro()
        assert sd["crate_inv"]["Epic Crate"] == 1 and not app._market
    run(body())


def test_market_rules():
    _market_reset()
    s, fresh, tester = "2231", "2232", "2233"
    _seller(s, money=10**9, crate_inv={"Common Crate": 20})
    _mk_user(fresh, level=50, crate_inv={"Common Crate": 1})          # joined today
    _mk_user(tester, level=50, joined_date="2020-01-01", is_tester=True,
             money=10**9, crate_inv={"Common Crate": 1})

    async def body():
        await _ensure_db()
        assert not (await app.market_create_listing(fresh, "Common Crate", 1, 10))[0]
        assert not (await app.market_create_listing(tester, "Common Crate", 1, 10))[0]
        assert not (await app.market_create_listing(s, "Common Crate", 1, 0))[0]
        assert not (await app.market_create_listing(s, "Common Crate", 99, 10))[0]
        assert not (await app.market_create_listing(s, "Bandage", 1, 10))[0]
        ids = []
        for _ in range(game_data.MARKET_MAX_LISTINGS):
            ok, lid = await app.market_create_listing(s, "Common Crate", 1, 10)
            assert ok
            ids.append(lid)
        assert not (await app.market_create_listing(s, "Common Crate", 1, 10))[0]
        assert not (await app.market_buy(s, ids[0], 1))[0], "can't buy your own listing"
        assert not (await app.market_buy(tester, ids[0], 1))[0], "testers can't buy"
    run(body())


def test_reset_wipes_listed_crates_and_hands_trophies_back():
    _market_reset()
    s, t = "2241", _a_trophy()
    _seller(s, crate_inv={"Mythic Crate": 1}, myth_items={t: 1})

    async def body():
        await _ensure_db()
        await app.market_create_listing(s, "Mythic Crate", 1, 10)
        await app.market_create_listing(s, t, 1, 10)
        async with app.user_transaction(s):
            app.apply_account_reset(s, prestige=True)
        await asyncio.sleep(0)
        assert not app._market, app._market              # a listing that outlived the reset could be sold afterwards
        assert app.data[s]["myth_items"][t] == 1 and not app.data[s]["crate_inv"]
    run(body())


def test_market_panel_buy_flow():
    _market_reset()
    s, b = "2251", "2252"
    _seller(s, crate_inv={"Uncommon Crate": 1})
    bd = _mk_user(b, money=1_000)

    async def body():
        await _ensure_db()
        ok, lid = await app.market_create_listing(s, "Uncommon Crate", 1, 250)
        with Harness() as h:
            await _click(b, f"market:view:{lid}:{b}")
            await _click(b, f"market:buy:{lid}:1:{b}")
            await _click(s, f"market:buy:{lid}:1:{b}")        # someone else's panel
        assert bd["crate_inv"].get("Uncommon Crate") == 1 and bd["money"] == 750
        assert len(h.panels) >= 2
    run(body())


def _all_tests():
    return sorted(n for n in globals() if n.startswith("test_"))

def test_user_and_tribe_are_written_in_one_transaction_so_a_failed_tribe_save_leaves_the_user_untouched():
    _reset()
    run(_ensure_db())
    _mk_tribe("Eps", "E1")
    app.data["E1"]["money"] = 100
    run(backend.bulk_save_users({"E1": app.data["E1"]}))
    run(backend.bulk_save_tribes({"Eps": app.tribe_data["Eps"]}))
    async def row_money():
        async with backend._pool.execute("SELECT money FROM users WHERE user_id = 'E1'") as c:
            return (await c.fetchone())[0]
    async def go():
        async with backend.user_tribe_transaction("E1", "Eps"):
            app.data["E1"]["money"] = 5000
            app.tribe_data["Eps"]["bad"] = {1, 2}              # json can't store a set: the tribe write fails
    try:
        run(go())
        assert False, "should have raised"
    except backend.SaveFailed:
        pass
    assert run(row_money()) == 100 and app.data["E1"]["money"] == 100 and "bad" not in app.tribe_data["Eps"]


def test_a_failing_extra_statement_rolls_back_every_player_in_the_same_commit():
    _reset()
    run(_ensure_db())
    for u in ("M1", "M2"):
        _mk_user(u, money=100)
    run(backend.bulk_save_users({u: app.data[u] for u in ("M1", "M2")}))
    async def rows():
        async with backend._pool.execute("SELECT user_id, money FROM users WHERE user_id IN ('M1','M2') ORDER BY 1") as c:
            return await c.fetchall()
    async def go(sql):
        async with app.multi_user_transaction("M1", "M2", extra=[(sql, ())]):
            app.data["M1"]["money"] -= 60
            app.data["M2"]["money"] += 60
    try:
        run(go("INSERT INTO table_that_does_not_exist VALUES (1)"))
        assert False, "should have raised"
    except backend.SaveFailed:
        pass
    assert run(rows()) == [("M1", 100), ("M2", 100)] and app.data["M1"]["money"] == 100 and app.data["M2"]["money"] == 100
    run(go("DELETE FROM market_listings WHERE listing_id = 'nothing'"))          # a good statement commits with the players
    assert run(rows()) == [("M1", 40), ("M2", 160)]


def test_a_market_purchase_that_fails_to_save_changes_nothing():
    _reset()
    run(_ensure_db())
    app._market.clear()
    _mk_user("S1", money=0); _mk_user("B1", money=10_000)
    app.data["S1"]["crate_inv"] = {}
    lst = {"id": "lst1", "seller": "S1", "kind": "crate", "item": "Common Crate", "qty": 3, "price": 100,
           "created_ts": time.time(), "expires_ts": time.time() + 3600}
    app._market["lst1"] = lst
    run(backend.market_save(lst))
    run(backend.bulk_save_users({u: app.data[u] for u in ("S1", "B1")}))
    real = backend._flush_atomic
    async def boom(*a, **k):
        raise backend.SaveFailed("disk full")
    backend._flush_atomic = boom
    try:
        try:
            run(app.market_buy("B1", "lst1", 2))
            assert False, "should have raised"
        except backend.SaveFailed:
            pass
    finally:
        backend._flush_atomic = real
    assert app._market["lst1"]["qty"] == 3 and app.data["B1"]["money"] == 10_000 and not app.data["B1"].get("crate_inv")
    ok, _ = run(app.market_buy("B1", "lst1", 2))
    assert ok and app._market["lst1"]["qty"] == 1 and app.data["B1"]["crate_inv"]["Common Crate"] == 2
    async def db_qty():
        async with backend._pool.execute("SELECT data FROM market_listings WHERE listing_id = 'lst1'") as c:
            return json.loads((await c.fetchone())[0])["qty"]
    assert run(db_qty()) == 1


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(_ensure_db())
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
