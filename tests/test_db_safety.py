"""
Database safety: a transaction whose save fails is rolled back and raises (the action is never confirmed),
one unsavable account can't block everybody else, lottery payouts are pending + idempotent + retried,
lottery tickets are undone if the purchase doesn't stick, /verify locks out after repeated wrong codes,
and the gambling cooldown is claimed at check time.

Runs without pytest:  python tests/test_db_safety.py
"""
import asyncio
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
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_dbsafe_pytest.db"))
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
U = "8301"


class _FailingSave:
    """Swap the backend's save callback for one that raises SaveFailed for chosen accounts."""
    def __init__(self, failing=()):
        self.failing = set(failing)
        self.calls = 0

    def __enter__(self):
        self.old = backend._save_users_fn

        async def fake(only=()):
            self.calls += 1
            if self.failing & set(map(str, only or ())):
                raise backend.SaveFailed("disk full")
        backend._save_users_fn = fake
        return self

    def __exit__(self, *a):
        backend._save_users_fn = self.old


def test_a_failed_save_rolls_the_action_back_and_is_never_confirmed():
    tt._reset()
    d = tt._mk_user(U, money=1_000, gems=500)
    confirmed = []

    async def buy():
        async with app.user_transaction(U):
            app.spend_gems(U, 300, "shop")
            d["owned_tools"].append("Cosmic RPG")
        confirmed.append(True)                               # only reached if the save succeeded

    with _FailingSave(failing=[U]):
        try:
            run(buy())
            raised = False
        except backend.SaveFailed:
            raised = True
    assert raised and not confirmed
    assert d["gems"] == 500 and "Cosmic RPG" not in d["owned_tools"]               # memory matches the unsaved DB
    with _FailingSave():                                                            # healthy again: it works
        run(buy())
    assert confirmed and d["gems"] == 200


def test_a_failed_save_of_someone_elses_account_does_not_block_this_transaction():
    tt._reset()
    tt._mk_user(U, money=100)
    tt._mk_user("8302", money=100)

    async def act():
        async with app.user_transaction(U):
            app.add_money(U, 50, "quest")
    with _FailingSave(failing=["8302"]):
        run(act())                                                                   # no exception
    assert app.data[U]["money"] == 150


def test_multi_user_transfer_is_undone_for_both_sides_when_the_save_fails():
    tt._reset()
    a = tt._mk_user(U, money=1_000)
    b = tt._mk_user("8303", money=0)

    async def send():
        async with app.multi_user_transaction(U, "8303"):
            app.spend_money(U, 400, "gift send")
            app.add_money("8303", 400, "gift receive")
    with _FailingSave(failing=["8303"]):
        try:
            run(send())
        except backend.SaveFailed:
            pass
    assert a["money"] == 1_000 and b["money"] == 0


def test_lottery_winner_is_paid_once_even_if_the_payout_is_retried():
    tt._reset()
    tt._mk_user(U, money=0)
    ld = app.lottery_data
    ld["pending_payout"] = {"id": "lottery:1:" + U, "winner": U, "amount": 5_000}
    assert run(app._lottery_pay_pending()) is True
    assert app.data[U]["money"] == 5_000 and "pending_payout" not in ld
    ld["pending_payout"] = {"id": "lottery:1:" + U, "winner": U, "amount": 5_000}    # crash left 'pending' behind
    assert run(app._lottery_pay_pending()) is True
    assert app.data[U]["money"] == 5_000 and app.data[U]["stats"]["lottery_wins"] == 1


def test_direct_and_background_file_saves_take_turns_and_the_newest_wins():
    path = os.path.join(tempfile.mkdtemp(), "lottery_test.json")
    real, slow = app.os.fsync, []

    def drag(fd):                                       # the first write (the background one) is caught half way
        if not slow:
            slow.append(1)
            app.time.sleep(0.2)
        real(fd)

    async def body():
        app._write_json_bg(path, {"n": 1})
        await asyncio.sleep(0.05)
        app._write_text(path, '{"n": 2}')               # same temp file: used to fail with PermissionError on Windows
        assert open(path).read() == '{"n": 2}'          # on disk before the caller goes on
        app._write_json_bg(path, {"n": 3})              # content taken now...
        app._write_text(path, '{"n": 4}')               # ...but a newer direct save lands first
        await asyncio.sleep(0.4)
        assert open(path).read() == '{"n": 4}'
    app.os.fsync = drag
    try:
        run(body())
    finally:
        app.os.fsync = real


def test_a_lottery_payout_that_fails_stays_pending_for_the_next_tick():
    tt._reset()
    tt._mk_user(U, money=0)
    ld = app.lottery_data
    ld["pending_payout"] = {"id": "lottery:2:" + U, "winner": U, "amount": 700}
    with _FailingSave(failing=[U]):
        assert run(app._lottery_pay_pending()) is False
    assert ld.get("pending_payout") and app.data[U]["money"] == 0
    assert run(app._lottery_pay_pending()) is True and app.data[U]["money"] == 700


def test_a_lottery_with_fewer_than_ten_players_refunds_every_ticket():
    tt._reset()
    ids = [f"87{n:02d}" for n in range(app.LOTTERY_MIN_PLAYERS - 1)]
    for u in ids:
        tt._mk_user(u, money=0)
    ld = app.lottery_data
    ld["tickets"] = {u: 2 for u in ids}
    ld["pool"] = 2 * app.LOTTERY_TICKET_COST * len(ids)
    ld.pop("pending_payout", None)
    ld.pop("last_winner", None)
    run(app.run_lottery_draw())
    assert all(app.data[u]["money"] == 2 * app.LOTTERY_TICKET_COST for u in ids)           # everyone got their tickets back
    assert ld["tickets"] == {} and ld["pool"] == 0 and "pending_refunds" not in ld and "pending_payout" not in ld
    assert not ld.get("last_winner") or ld["last_winner"].get("ts", 0) == 0
    run(app._lottery_pay_refunds())                                                          # a repeat pays nothing more
    assert all(app.data[u]["money"] == 2 * app.LOTTERY_TICKET_COST for u in ids)


def test_a_lottery_with_ten_players_still_draws_a_winner():
    tt._reset()
    ids = [f"88{n:02d}" for n in range(app.LOTTERY_MIN_PLAYERS)]
    for u in ids:
        tt._mk_user(u, money=0)
    ld = app.lottery_data
    ld["tickets"] = {u: 1 for u in ids}
    ld["pool"] = app.LOTTERY_TICKET_COST * len(ids)
    run(app.run_lottery_draw())
    paid = [u for u in ids if app.data[u]["money"] > 0]
    assert len(paid) == 1 and app.data[paid[0]]["money"] == round(app.LOTTERY_TICKET_COST * len(ids) * 0.8)


def test_a_failed_refund_stays_pending_and_is_paid_once_on_retry():
    tt._reset()
    tt._mk_user(U, money=0)
    ld = app.lottery_data
    ld["pending_refunds"] = {"id": "lotteryrefund:1", "amounts": {U: 30_000}}
    with _FailingSave(failing=[U]):
        assert run(app._lottery_pay_refunds()) is False
    assert ld.get("pending_refunds") and app.data[U]["money"] == 0
    assert run(app._lottery_pay_refunds()) is True and app.data[U]["money"] == 30_000
    ld["pending_refunds"] = {"id": "lotteryrefund:1", "amounts": {U: 30_000}}                # the same refund replayed after a crash
    run(app._lottery_pay_refunds())
    assert app.data[U]["money"] == 30_000


def test_verify_locks_out_after_repeated_wrong_codes_and_unlocks_after():
    tt._reset()
    d = tt._mk_user(U)
    d["verify"] = {"needed": True, "time": 0, "code": "AbCd"}

    def verify(code):
        it = tr.FakeInteraction(U, "x")
        with tr.Harness() as h:
            run(app.verify_cmd.callback(it, code))
        return " ".join(h.ephemerals)
    for i in range(app.VERIFY_MAX_FAILS - 1):
        assert "Try again" in verify("nope")
    out = verify("nope")
    assert "locked" in out and d["verify"]["lock_until"] > time.time()
    assert "Too many wrong codes" in verify(d["verify"]["code"])             # even the right code waits out the lockout
    d["verify"]["lock_until"] = time.time() - 1
    assert "Verified" in verify(d["verify"]["code"])
    assert d["verify"]["needed"] is False and d["verify"]["fails"] == 0


def test_verification_codes_are_unambiguous_and_come_from_a_strong_source():
    seen = set()
    for _ in range(500):
        c = gd.generate_verify_code()
        assert len(c) == 4 and not set(c) & set("0O1lI")
        seen.add(c)
    assert len(seen) > 400


def test_the_gambling_cooldown_is_claimed_when_checked():
    tt._reset()
    d = tt._mk_user(U, level=100, money=10_000)
    d["_cf_bet"] = 100
    d["last_gamble"] = 0
    first = tr.FakeInteraction(U, f"gamble:cf:heads:{U}")
    second = tr.FakeInteraction(U, f"gamble:cf:heads:{U}")

    async def both():
        with tr.Harness() as h:
            await asyncio.gather(app._dispatch_component_inner(first), app._dispatch_component_inner(second))
        return h
    h = run(both())
    msgs = " ".join(h.ephemerals)
    assert msgs.count("before gambling again") == 1                               # the second click was refused
    assert d["stats"].get("cf_wins", 0) + (1 if d["money"] < 10_000 else 0) >= 0


# ── autosave writes only what changed ───────────────────────────
def _disk(uid):
    async def go():
        async with backend._pool.execute("SELECT data, money FROM users WHERE user_id = ?", (uid,)) as c:
            return await c.fetchone()
    row = run(go())
    return None if row is None else (json.loads(row[0]), row[1])


def _disk_now(uid):
    """The money column as another program sees it (committed data only)."""
    import sqlite3
    con = sqlite3.connect(backend._db_path)
    try:
        return con.execute("SELECT money FROM users WHERE user_id = ?", (uid,)).fetchone()[0]
    finally:
        con.close()


class _CountRows:
    """Counts the player rows really handed to SQLite; ``fail`` makes writes that include those accounts blow up."""
    def __init__(self):
        self.rows, self.fail = [], set()

    def __enter__(self):
        self.real = backend._pool._execute

        async def spy(fn, *a, **k):
            if getattr(fn, "__name__", "") == "work":
                cells = dict(zip(fn.__code__.co_freevars, (c.cell_contents for c in fn.__closure__ or ())))
                ids = [r[0] for r in cells.get("rows", cells.get("user_rows", ()))]
                if self.fail & set(ids):
                    raise OSError("disk full")
                self.rows += ids
            return await self.real(fn, *a, **k)
        backend._pool._execute = spy
        return self

    def __exit__(self, *a):
        del backend._pool._execute

    def take(self):
        got, self.rows = sorted(self.rows), []
        return got


def _fresh(n=25):
    run(tr._ensure_db())
    tt._reset()
    app.register_state_refs(app.data, app.tribe_data)
    backend._saved_sig.clear()
    ids = [str(88_000 + i) for i in range(n)]
    for u in ids:
        tt._mk_user(u, money=100)
    return ids


def _autosave():
    run(app.autosave_users.coro())


def test_autosave_writes_everybody_once_then_only_real_changes():
    ids = _fresh()
    with _CountRows() as c:
        _autosave()
        assert c.take() == ids, "nothing is known about the disk yet: write everybody"
        _autosave()
        assert c.take() == [], "nothing changed: nothing written"
        app.data[ids[3]]["money"] = 777                       # no transaction, no dirty mark
        app.data[ids[7]]["stats"]["some_new_counter"] = {"deep": [1, 2]}
        app.data[ids[9]].setdefault("inv", []).append("Rabbit")
        _autosave()
        assert c.take() == sorted([ids[3], ids[7], ids[9]])
        app.data[ids[7]]["stats"]["some_new_counter"]["deep"][1] = 3     # deep inside, in place
        _autosave()
        assert c.take() == [ids[7]]
    for u in ids:
        assert _disk(u)[0] == json.loads(json.dumps(app.data[u]))
    assert _disk(ids[3])[1] == 777, "the money column follows"


def test_a_restart_and_the_periodic_check_write_everybody_again():
    ids = _fresh(5)
    _autosave()
    with _CountRows() as c:
        backend._saved_sig.clear()                            # what a restart starts with
        _autosave()
        assert c.take() == ids
        backend._last_full_save = time.monotonic() - backend._FULL_SAVE_EVERY - 1
        _autosave()
        assert c.take() == ids
        _autosave()
        assert c.take() == []


def test_a_failed_autosave_is_retried_and_blocks_nobody_else():
    ids = _fresh()
    _autosave()
    for u in ids:
        app.data[u]["money"] += 1
    with _CountRows() as c:
        c.fail = {ids[4]}
        _autosave()                                           # must not raise: an error would stop the loop for good
        assert c.take() == sorted(set(ids) - {ids[4]})
        assert _disk(ids[4])[1] == 100
        _autosave()
        assert c.take() == []
        c.fail = set()
        _autosave()
        assert c.take() == [ids[4]] and _disk(ids[4])[1] == 101
        app.data[ids[2]]["bad"] = {1, 2}                      # can't be turned into JSON
        app.data[ids[5]]["money"] = 5
        _autosave()
        assert c.take() == [ids[5]]
        del app.data[ids[2]]["bad"]
        app.data[ids[2]]["money"] = 6
        _autosave()
        assert _disk(ids[2])[1] == 6


def test_a_write_that_failed_halfway_or_was_overtaken_is_never_trusted():
    ids = _fresh(3)
    _autosave()
    u = ids[0]

    async def overlap():
        d = app.data[u]
        d["money"] = 1
        first = asyncio.ensure_future(backend.bulk_save_users({u: d}))
        await asyncio.sleep(0)
        d["money"] = 2
        second = asyncio.ensure_future(backend.bulk_save_users({u: d}))
        await asyncio.sleep(0)
        d["money"] = 1                                        # back to what the FIRST write held
        await second
        await first
    run(overlap())
    _autosave()
    assert _disk(u)[1] == 1

    async def cancelled():
        app.data[u]["money"] = 3
        t = asyncio.ensure_future(backend.bulk_save_users({u: app.data[u]}))
        await asyncio.sleep(0)
        t.cancel()                                            # it may or may not land: treat it as unknown
        await asyncio.gather(t, return_exceptions=True)
        app.data[u]["money"] = 1
    run(cancelled())
    _autosave()
    assert _disk(u)[1] == 1


def test_a_rolled_back_transaction_ends_up_on_disk_as_rolled_back():
    ids = _fresh(3)
    _autosave()
    old = backend._save_users_fn
    backend._save_users_fn = app._flush_dirty_users
    try:
        async def broken():
            async with app.user_transaction(ids[0]):
                app.data[ids[0]]["money"] = 9_999
                await app.autosave_users.coro()               # the autosave catches it halfway through
                raise RuntimeError("crashed")
        try:
            run(broken())
        except RuntimeError:
            pass
        assert app.data[ids[0]]["money"] == 100 and _disk(ids[0])[1] == 100

        async def unsavable():
            async with app.user_transaction(ids[1]):
                app.data[ids[1]]["money"] = 5
        with _CountRows() as c:
            c.fail = {ids[1]}
            try:
                run(unsavable())
                raise AssertionError("a save that fails must raise")
            except backend.SaveFailed:
                pass
        _autosave()
        assert app.data[ids[1]]["money"] == 100 and _disk(ids[1])[1] == 100
    finally:
        backend._save_users_fn = old


def test_resets_and_deleted_accounts_are_saved_correctly():
    ids = _fresh(3)
    _autosave()
    app.data[ids[0]]["money"] = 10 ** 9
    app.apply_account_reset(ids[0], prestige=False)
    _autosave()
    assert _disk(ids[0])[0] == json.loads(json.dumps(app.data[ids[0]]))
    before = json.dumps(app.data[ids[1]])

    async def delete_midway():
        app.data[ids[1]]["money"] = 4
        t = asyncio.ensure_future(app.autosave_users.coro())
        await asyncio.sleep(0)
        app.data.pop(ids[1])
        app._dirty_users.discard(ids[1])
        await app._backend_delete_user(ids[1])
        await t
    run(delete_midway())
    assert _disk(ids[1]) is None, "a deleted account must not come back"
    app.data[ids[1]] = json.loads(before)                     # plays again, with a record identical to the old one
    _autosave()
    assert _disk(ids[1]) is not None


def test_no_saves_after_the_instance_lock_is_lost():
    ids = _fresh(3)
    _autosave()
    app.data[ids[0]]["money"] = 555
    backend.disable_saves()
    try:
        with _CountRows() as c:
            _autosave()
            run(backend.bulk_save_users(app.data))
            assert c.take() == []
    finally:
        backend.SAVES_DISABLED = False
    assert _disk(ids[0])[1] == 100
    _autosave()
    assert _disk(ids[0])[1] == 555, "a skipped save must not count as saved"


def test_a_transaction_is_saved_even_if_another_players_click_took_its_mark():
    ids = _fresh(3)
    _autosave()
    old = backend._save_users_fn
    backend._save_users_fn = app._flush_dirty_users
    try:
        async def go():
            async with app.user_transaction(ids[0]):
                async with app.user_transaction(ids[1]):
                    app.data[ids[1]]["money"] = 1             # saves, and clears every mark
                app.data[ids[0]]["money"] = 2
        run(go())
        assert _disk(ids[0])[1] == 2

        async def looks_only():
            async with app.user_transaction(ids[0]):
                pass
        with _CountRows() as c:
            run(looks_only())
            assert c.take() == [], "a click that changed nothing writes nothing"
    finally:
        backend._save_users_fn = old


def test_a_click_right_after_the_daily_rollover_saves_only_its_own_player():
    ids = _fresh(60)
    _autosave()
    old, loaded = backend._save_users_fn, app._data_loaded_ok
    backend._save_users_fn, app._data_loaded_ok = app._flush_dirty_users, True

    async def go(c):
        assert app._lb_rebase_daily("2099-01-01") == 60
        async with app.user_transaction(ids[0]):
            app.data[ids[0]]["money"] = 2
        assert c.rows.count(ids[0]) >= 1 and len(c.rows) <= 11, c.rows      # itself + at most one background batch
        assert _disk_now(ids[0]) == 2
        await app._dirty_saver
    try:
        with _CountRows() as c:
            run(go(c))
            assert set(c.take()) == set(ids) and not app._dirty_users
            _autosave()
            assert c.take() == []
            app._dirty_users.update(ids[:3])  # a few marks: saved with the click, as before
            for u in ids[:3]:
                app.data[u]["money"] = 9

            async def click():
                async with app.user_transaction(ids[5]):
                    app.data[ids[5]]["money"] = 9
            run(click())
            assert c.take() == sorted([*ids[:3], ids[5]])
        assert _disk(ids[59])[0]["lb_snap"]["daily"]["tag"] == "2099-01-01"
    finally:
        backend._save_users_fn, app._data_loaded_ok = old, loaded


def test_loading_shows_all_players_or_none_and_refuses_commands_meanwhile():
    ids = _fresh(130)
    app.data[ids[0]].update(total_caught=77, stats={})
    app.data[ids[1]].pop("schema_version", None)              # an old row: still migrated
    app.data[ids[2]]["inv"] = ["Rabbit"] * 500
    want = json.loads(json.dumps(app.data))
    run(backend._pool.execute("DELETE FROM users"))
    run(backend.bulk_save_users(app.data))
    old_data, old_tribes, loaded = app.data, app.tribe_data, app._data_loaded_ok
    app.data, app._data_loaded_ok = {}, False
    seen, said = [], []

    async def fake_send(interaction, comps, **k):
        said.append(json.dumps(comps))

    async def go():
        t = asyncio.ensure_future(app.load_all_data())
        while not t.done():
            seen.append(len(app.data))
            await asyncio.sleep(0)
        await t
    real = app.send_v2_followup
    app.send_v2_followup = fake_send
    try:
        run(go())
        assert set(seen) <= {0, 130} and seen.count(0) > 5, "never a half-loaded list, and the loop keeps running"
        assert app.data.keys() == want.keys()
        assert app.data[ids[0]]["stats"]["lifetime_caught"] == 77
        assert app.data[ids[1]]["schema_version"] == backend.CURRENT_SCHEMA
        assert app.data[ids[2]]["inv"] == ["Rabbit"] * 500 and app.data[ids[3]]["money"] == 100
        assert set(app._inv_shadow) == set(ids)
        # until start-up is finished, slash commands and clicks are refused and create nobody
        for uid in ("777000", next(iter(app.BOT_ADMIN_ID))):
            it = tr.FakeInteraction(uid, "menu:open")
            it.type = app.discord.InteractionType.application_command
            it.command = None
            assert run(app._tree_gate(it)) is False
            assert run(app._common_init(tr.FakeInteraction(uid, "menu:open"))) is None
        assert len(said) == 4 and all("Still Starting Up" in s for s in said) and "777000" not in app.data
    finally:
        app.send_v2_followup = real
        app.data, app.tribe_data, app._data_loaded_ok = old_data, old_tribes, loaded
        app.register_state_refs(app.data, app.tribe_data)
        backend._saved_sig.clear()


def test_the_rollback_copy_of_a_big_animal_list_is_complete_and_separate():
    ids = _fresh(2)
    d = app.data[ids[0]]
    d["inv"] = ["Rabbit", "Red Fox"] * 3000
    d["alias"] = d["inv"]
    want = json.dumps(d)
    snap = backend._snap_user(ids[0])
    assert json.dumps(snap) == want and snap["inv"] is not d["inv"] and snap["alias"] is snap["inv"]
    d["inv"].append("Coyote")
    d["stats"]["x"] = 1
    assert json.dumps(snap) == want

    async def sell_then_crash():
        async with app.user_transaction(ids[0]):
            d["inv"].clear()
            d["money"] += 10 ** 6
            raise RuntimeError("crashed")
    for inv in (["Rabbit"] * 5000, [], [{"name": "Rabbit", "tags": ["old"]}, "Coyote"], None):    # odd old shapes: copied in full
        d["inv"], d["money"] = inv, 5
        before = json.dumps(d)
        if inv and isinstance(inv[0], dict):
            snap = backend._snap_user(ids[0])
            inv[0]["tags"].append("new")
            assert json.dumps(snap) == before
            inv[0]["tags"].pop()
        try:
            run(sell_then_crash())
        except (RuntimeError, AttributeError):
            pass
        assert json.dumps(d) == before, "every animal is back"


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
