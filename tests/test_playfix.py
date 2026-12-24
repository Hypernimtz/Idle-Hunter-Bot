"""
What the second round of test players stumbled over (everything but Team Hunt).

Runs without pytest:  python tests/test_playfix.py
"""
import asyncio
import json
import os
import re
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
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_playfix_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_races as tr            # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tr.run
U, V = "8801", "8802"


def _user(level=1, tool="Bare Hands", uid=U, **over):
    if uid == U:
        tr._reset()
        app._use_busy.clear()
    return tr._mk_user(uid, level=level, tool=tool, owned_tools=["Bare Hands", tool], **over)


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _btns(comps):
    """{custom_id: label} of every button that can be pressed."""
    return {c["custom_id"]: c.get("label", "") for c in _walk(comps) if c.get("type") == 2 and "custom_id" in c and not c.get("disabled")}


def _text(comps):
    return "\n".join(c["content"] for c in _walk(comps) if c.get("type") == 10)


def _press(cid, n=1, uid=U, values=None):
    """Press `cid` `n` times at once. Returns every panel, new message and private note that came back, in order."""
    out = []

    async def followup(interaction, comps, *, ephemeral=False, ping=None):
        out.append(("private" if ephemeral else "public", comps))
    with tr.Harness() as h:
        app.send_v2_followup = followup
        run(asyncio.wait_for(_all(tr._click(uid, cid, values) for _ in range(n)), 30))
        return [*(("panel", p) for p in h.panels), *out, *(("note", [{"type": 10, "content": m}]) for m in h.ephemerals)]


async def _all(coros):
    await asyncio.gather(*coros)


# ── 1. Fresh Tracks ──────────────────────────────────────────
def test_fresh_tracks_as_a_gift_are_on_at_once():
    d = _user(1, last_daily_date=app.today_utc())
    d["daily_last"] = {"tag": app.today_utc(), "hunts": 50, "money": 5, "gems": 0, "crates": ["Common Crate"], "late": "", "animals": 50,
                       "best": "House Sparrow", "gifts": [["Fresh Tracks", "items", 1], ["Bandage", "heal", 3]], "got": ""}
    _press(f"daily:gift:{app.today_utc()}:0:{U}", 2)
    assert d["_fresh_tracks"] and not d.get("items", {}).get("Fresh Tracks")
    panel = app.build_daily_components(U)
    assert "It is on." in _text(panel) and next(iter(_btns(panel))) == f"hunt:again:{U}"


def test_a_second_fresh_tracks_waits_in_the_bag():
    d = _user(1, items={})
    d["_fresh_tracks"] = True
    d["daily_last"] = {"tag": "x", "gifts": [["Fresh Tracks", "items", 1]], "got": ""}
    assert app.give_daily_gift(U, "x", 0, picked=True) == "Fresh Tracks" and d["items"] == {"Fresh Tracks": 1}


def test_use_fresh_tracks_is_one_press_and_offers_a_hunt():
    for old in (False, True):
        d = _user(1, items={"Fresh Tracks": 2})
        cid = f"use:card:Fresh Tracks:{U}" if old else app._use_btn(U, "Fresh Tracks", "Use Fresh Tracks")["custom_id"]
        _press(cid, 2)
        assert d["_fresh_tracks"] and d["items"] == {"Fresh Tracks": 1}
    card = app.build_use_card_components(U, "Fresh Tracks", "You found fresh tracks!")
    assert _btns(card)[f"hunt:again:{U}"] == "Hunt"


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    failed = 0
    for name in sorted(k for k in dict(globals()) if k.startswith("test_")):
        try:
            globals()[name]()
            print("  ok  ", name)
        except Exception:
            import traceback
            failed += 1
            print("  FAIL", name)
            traceback.print_exc()
    print(f"\n{failed} FAILED" if failed else "\nall passed")
    sys.stdout.flush()
    os._exit(1 if failed else 0)
