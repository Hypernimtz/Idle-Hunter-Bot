"""
/daily pays new players 40 to 50 of their own hunts and strong players 5 to 10, on a curve in between.

Runs without pytest:  python tests/test_daily_scale.py
"""
import asyncio
import json
import os
import random
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_daily_scale_pytest.db"))

import test_races as tr            # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

U = "8201"


def test_both_ends_and_the_curve_between():
    assert gd.daily_hunts(1) == gd.daily_hunts(390) == gd.daily_hunts(1_000) == (40, 50)
    assert gd.daily_hunts(1_000_000) == gd.daily_hunts(10 ** 12) == (5, 10)
    mid = [sum(gd.daily_hunts(m)) / 2 for m in range(1_000, 1_000_001, 9_990)]
    falls = [a - b for a, b in zip(mid, mid[1:])]
    assert all(f > 0 for f in falls) and all(a > b for a, b in zip(falls, falls[1:]))         # always down, always slower: no straight line


def test_getting_stronger_never_pays_less():
    m, last = 100.0, (0, 0)
    while m < 10 ** 8:
        now = tuple(n * m for n in gd.daily_hunts(m))
        assert now[0] > last[0] and now[1] > last[1], m
        m, last = m * 1.02, now


def test_votes_use_the_same_curve():
    for site, new, strong in (("dbl", 20, 4), ("topgg", 20, 4), ("both", 10, 2)):
        assert gd.vote_hunts(site, 390) == new and gd.vote_hunts(site, 5_000_000) == strong
        m, last = 100.0, 0
        while m < 10 ** 8:
            now = gd.vote_hunts(site, m)
            assert strong <= now <= new and now * m > last and now < gd.daily_hunts(m)[0], (site, m)      # one vote is never more than the daily
            m, last = m * 1.05, now * m


def test_the_claim_pays_what_the_screen_said():
    for level, tool, away in ((1, "Bare Hands", 0), (300, "Longbow", 0), (300, "Longbow", 3), (1279, "Cosmic RPG", 0)):
        for seed in range(12):
            tr._reset()
            d = tr._mk_user(U, level=level, tool=tool, owned_tools=["Bare Hands", tool], money=0)
            d["daily_streak"] = 5
            d["last_daily_date"] = (app.datetime.now(app.timezone.utc) - app.timedelta(days=1 + away)).strftime("%Y-%m-%d")
            text = json.dumps(app.build_daily_components(U), ensure_ascii=False)
            lo, hi = (int(x.replace(",", "")) for x in text.split("**◈ ")[1].split("**")[0].split(" to "))
            random.seed(seed)
            assert app.claim_daily(U) and lo <= d["money"] <= hi, (level, lo, d["money"], hi)
            assert ("You were away" in text) == bool(away)


if __name__ == "__main__":
    import traceback
    asyncio.set_event_loop(asyncio.new_event_loop())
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
    sys.exit(1 if bad else 0)
