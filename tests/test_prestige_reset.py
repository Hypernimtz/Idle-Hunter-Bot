"""
Prestige / account reset: run-scoped state (quests, healing stock, live fights, HP, Field Guide,
one-shot item flags) is wiped so nothing from the old run carries over, prestige is blocked mid-fight,
the daily-reward prestige bonus is capped, the final biome unlocks before Prestige, and the panel
states the incremental reward.

Runs without pytest:  python tests/test_prestige_reset.py
"""
import asyncio
import contextlib
import json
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
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_prestige_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr            # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tt.run
U = "7601"


def _veteran(**over):
    tt._reset()
    d = tt._mk_user(U, level=1000, money=2_000_000_000, gems=5000)
    d["quests"] = [{"id": "q1", "template": "catch_any", "stat": "animals_caught", "target": 1, "progress": 1,
                    "completed": True, "claimed": False, "xp_reward": 81_000, "money_reward": 17_000_000,
                    "created_date": app.today_utc(), "requires": {}}]
    d["weekly_quests"] = [dict(d["quests"][0], id="w1")]
    d["quests_last_roll"] = app.today_utc()
    d["healing_inv"] = {"Bandage": 9}
    d["fight"] = {"kind": "animal", "animal": "Wolf", "ts": time.time()}
    d["tracking"] = {"creature": "x", "expires_ts": time.time() + 999}
    d["health"] = {"hp": 3, "max_hp": 100, "last_regen_ts": time.time(), "injuries": ["broken_arm"],
                   "rookie_revive_used": True}
    d["guide_seen"] = ["village", "forest"]
    d["_camp_rations"] = 30
    d["_lucky_hammer_active"] = d["_danger_whistle_active"] = True
    d.update(over)
    return d


def test_reset_clears_quests_so_old_rewards_cant_cross_into_the_new_run():
    d = _veteran()
    xp_before = d["xp"]
    app.apply_account_reset(U, prestige=True)
    assert d["quests"] == [] and d["weekly_quests"] == [] and d["quests_last_roll"] == ""
    assert not app.quest_claim(U, "q1")["ok"] and not app.quest_claim(U, "w1", list_key="weekly_quests")["ok"]
    assert d["level"] == 1 and d["xp"] == 0 <= xp_before
    app.quest_daily_roll_if_needed(U)                       # a fresh, level-1 batch rolls
    assert len(d["quests"]) == gd.QUESTS_PER_DAY and all(q["xp_reward"] < 2_000 for q in d["quests"])


def test_reset_clears_healing_fight_tracking_hp_guide_and_item_flags():
    d = _veteran()
    app.apply_account_reset(U, prestige=True)
    assert d["healing_inv"] == {} and d["fight"] is None and d["tracking"] is None
    assert d["health"]["hp"] == d["health"]["max_hp"] and d["health"]["injuries"] == []
    assert d["guide_seen"] == [] and d["_camp_rations"] == 0
    assert "_lucky_hammer_active" not in d and "_danger_whistle_active" not in d
    assert d["prestige"] == 1 and d["gems"] == 5000                 # a player prestige keeps every gem


def test_admin_reset_still_caps_gems_and_the_prestige_panel_says_you_keep_them():
    d = _veteran(prestige=1)
    d["gems"] = 5000
    app.apply_account_reset(U, prestige=False)
    assert d["gems"] == app.RESET_GEM_CAP
    d["gems"] = 5000
    blob = json.dumps(app.build_prestige_components(U), ensure_ascii=False)
    assert "all your gems" in blob and "Gems (max" not in blob


def test_admin_reset_keeps_the_prestige_count_but_still_clears_run_state():
    d = _veteran(prestige=3)
    app.apply_account_reset(U, prestige=False)
    assert d["prestige"] == 3 and d["quests"] == [] and d["fight"] is None


def test_prestige_is_blocked_during_a_fight():
    d = _veteran()
    it = tr.FakeInteraction(U, f"prestige:confirm:{U}")
    with tr.Harness() as h:
        run(app._dispatch_component_inner(it))
    assert "Finish your fight" in " ".join(h.ephemerals) and d["prestige"] == 0 and d["level"] == 1000
    d["fight"] = None
    it = tr.FakeInteraction(U, f"prestige:confirm:{U}")
    with tr.Harness() as h:
        run(app._dispatch_component_inner(it))
    assert d["prestige"] == 1 and d["level"] == 1


@contextlib.contextmanager
def _lottery(tickets):
    """A pinned lottery that never touches lottery.json."""
    ld, saved, real = app.lottery_data, dict(app.lottery_data), app._write_text
    ld.clear()
    ld.update({"tickets": dict(tickets), "pool": sum(tickets.values()) * app.LOTTERY_TICKET_COST, "next_ts": 0, "last_winner": None})
    app._write_text = lambda *a, **k: None
    try:
        yield ld
    finally:
        app._write_text = real
        ld.clear()
        ld.update(saved)


def _prestige(uid=U):
    with tr.Harness() as h:
        run(app._dispatch_component_inner(tr.FakeInteraction(uid, f"prestige:confirm:{uid}")))
    return h


def test_lottery_tickets_and_their_share_of_the_pool_go_with_the_reset():
    d = _veteran(fight=None)
    tt._mk_user("7602", level=50, money=0)
    with _lottery({U: 5_000_000, "7602": 3}) as ld:
        assert "lottery tickets" in json.dumps(app.build_prestige_components(U))         # the panel warns first
        _prestige()
        assert d["level"] == 1 and ld["tickets"] == {"7602": 3} and ld["pool"] == 3 * app.LOTTERY_TICKET_COST
        # a refund or a prize still on its way is old money too
        ld["pending_refunds"] = {"id": "r", "amounts": {U: 10**9, "7602": 50}}
        ld["pending_payout"] = {"id": "p", "winner": U, "amount": 10**9}
        app.apply_account_reset(U)
        run(app._lottery_pay_pending())
        assert d["money"] == 0 and app.data["7602"]["money"] == 50


def test_a_prize_that_waits_behind_the_reset_is_not_paid_into_the_new_run():
    d = _veteran(fight=None)
    with _lottery({}) as ld:
        ld["pending_payout"] = {"id": "p2", "winner": U, "amount": 10**9}

        async def race():
            async with app.user_transaction(U):
                t = asyncio.ensure_future(app._lottery_pay_pending())
                await asyncio.sleep(0.02)
                app.apply_account_reset(U, prestige=True)
            await t
        run(race())
    assert d["money"] == 0 and d["level"] == 1


def test_listings_are_cancelled_by_a_reset_and_trophies_come_back():
    run(tr._ensure_db())
    trophy = next(iter(app.TROPHY_EFFECTS))
    d = _veteran(fight=None, crate_inv={"Rare Crate": 5}, myth_items={trophy: 2}, joined_date="2020-01-01")
    app._market.clear()
    with _lottery({}):
        ok1, a = run(app.market_create_listing(U, "Rare Crate", 5, 10))
        ok2, b = run(app.market_create_listing(U, trophy, 2, 10))
        assert ok1 and ok2 and d["myth_items"][trophy] == 0
        _prestige()
    assert d["level"] == 1 and not app._market and not {a, b} & set(run(app.backend.market_load()))
    assert d["myth_items"][trophy] == 2 and d["crate_inv"] == {}


def test_a_listing_saved_while_the_reset_runs_does_not_come_back():
    run(tr._ensure_db())
    d = _veteran(fight=None, crate_inv={"Mythic Crate": 5}, joined_date="2020-01-01")
    app._market.clear()
    real = app.backend.market_save

    async def slow(listing):
        async with app.user_transaction(U):
            await app.market_purge_for_reset(U)
            app.apply_account_reset(U, prestige=True)
        await real(listing)
    app.backend.market_save = slow
    try:
        with _lottery({}):
            ok, msg = run(app.market_create_listing(U, "Mythic Crate", 5, 10))
    finally:
        app.backend.market_save = real
    assert not ok and "reset" in msg and not app._market
    assert not any(row["seller"] == U for row in run(app.backend.market_load()).values()) and d["crate_inv"] == {}


def test_prestige_and_admin_reset_wait_for_a_running_duel():
    d = _veteran(fight=None)
    tt._mk_user("7602", level=1000, money=10**9)
    app._duels.clear()
    duel = app._fd_new(U, "7602", 1000, 0)
    try:
        assert not app._fd_staked(U)                                       # an unanswered challenge can't block you
        duel["status"], duel["escrowed"] = "active", True
        with _lottery({}):
            h = _prestige()
            assert "Trail Standoff" in " ".join(h.ephemerals) and d["level"] == 1000
            for op in ("reset_account", "delete_account"):
                _sec, note = run(app._admin_apply(op, {"target": U}, "1"))
                assert "Trail Standoff" in note and app.data[U]["level"] == 1000
            duel["status"], duel["escrowed"] = "done", False
            _prestige()
        assert d["level"] == 1
    finally:
        app._duels.clear()


def test_scratch_pad_and_blackjack_hand_end_with_the_run():
    d = _veteran(fight=None)
    app.start_scratch_pad(U)
    app._bj_state[U] = {"hid": "h", "bet": 10**7, "deck": ["2♠"] * 9, "player": ["K♠", "Q♠"], "dealer": ["5♠", "6♠"], "done": False}
    with _lottery({}):
        _prestige()
        with tr.Harness():
            run(app._dispatch_component(tr.FakeInteraction(U, f"gamble:bj:stand:h:{U}")))
    assert d["level"] == 1 and d["scratch_pad"] is None and U not in app._bj_state and d["money"] == 0


def test_a_maximum_blackjack_bet_can_be_played_to_the_end():
    d = _veteran(fight=None)
    d["money"] = 1_000_000_000
    bet = d["_bj_bet"] = app.gamble_max_bet(U)
    d["money"] -= bet
    assert app.gamble_max_bet(U) < bet                                     # the stake itself lowers the 2%-of-wallet cap
    app._bj_state[U] = {"hid": "h", "bet": bet, "deck": ["2♠"] * 9, "player": ["K♠", "5♠"], "dealer": ["K♥", "8♠"], "done": False}
    d["last_gamble"] = 0
    with tr.Harness() as h:
        run(app._dispatch_component(tr.FakeInteraction(U, f"gamble:bj:stand:h:{U}")))
        assert app._bj_state[U]["done"] and not h.ephemerals, h.ephemerals
        d["last_gamble"] = 0
        run(app._dispatch_component(tr.FakeInteraction(U, f"gamble:bj:deal:{U}")))
        assert any("Lower your bet" in m for m in h.ephemerals)            # a new hand still answers to the cap
    app._bj_state.pop(U, None)


def test_panel_shows_incremental_reward_and_warns_about_unclaimed_quests():
    d = _veteran(prestige=1)
    d["fight"] = None
    txt = str(app.build_prestige_components(U))
    assert "**+20%**" in txt and "then **+40%** in all" in txt
    assert "haven't claimed" in txt and "haven't claimed" in str(app.build_prestige_confirm_components(U))
    assert f"prestige:ask:{U}" in txt and f"prestige:confirm:{U}" not in txt                # the first screen can't do it by accident
    assert f"prestige:confirm:{U}" in str(app.build_prestige_confirm_components(U))
    d["quests"], d["weekly_quests"] = [], []
    assert "haven't claimed" not in str(app.build_prestige_components(U))


def test_the_prestige_text_says_what_really_stays():
    animal = gd.BIOME_ANIMALS["village"][0]
    d = _veteran(fight=None, explore_record={animal: 4}, record={animal: {"count": 9, "total_earned": 9, "tools": {}, "best": 5}})
    kept, resets = str(app.build_prestige_confirm_components(U)).split("**You keep:**")[1].split("**You lose:**")
    before = app.guide_completion(U)["species_have"]
    with _lottery({}):
        _prestige()
    assert d["prestige"] == 1 and app.guide_completion(U)["species_have"] == before > 0 and d["gems"] == 5000 and not d["record"]
    assert "Field Guide" not in resets and "Field Guide" in kept and "animal records" in resets and "Gems" in kept
    assert "capped" not in dict(app.TUTORIAL_GUIDE)["Prestige"]


def test_daily_prestige_bonus_is_capped_but_the_stat_boost_is_not():
    assert app.PRESTIGE_DAILY_MAX == 10
    tt._reset()
    d = tt._mk_user(U, prestige=40)
    assert app.get_prestige_boost(U) == 40 * app.PRESTIGE_BOOST_PER       # unchanged


def test_celestial_peaks_unlocks_with_prestige_and_not_after_it():
    lvl = dict(gd.BIOME_LEVELS)["celestial_peaks"]
    assert lvl == 1000 <= app.PRESTIGE_MIN_LEVEL            # the world map picture says 1000 too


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
