"""
Every event / daily theme panel tells a player what to do, how it finishes and what it pays.

Runs without pytest:  python tests/test_event_howto.py
"""
import asyncio
import json
import os
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_event_howto_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import test_events_v3 as t3        # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import event_data as ED            # noqa: E402

run = tt.run
U = t3.U


def _text_len(comps) -> int:
    n = 0

    def walk(x):
        nonlocal n
        if isinstance(x, dict):
            if x.get("type") == 10:
                n += len(x.get("content", ""))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(comps)
    return n


def test_every_quest_event_panel_explains_how_to_play_and_what_it_pays():
    for key, sp in ED.EVENT_SPECS.items():
        t3._reset()
        t3._start(key)
        comps = app.build_events_components(U)
        txt = json.dumps(comps, ensure_ascii=False)
        assert "How to play" in txt or "Goal:" in txt, key
        assert f"{sp['token_cap']}" in txt and sp["token"][0] in txt, key
        assert all(a.split("**")[0][:25] in txt for a in sp["actions"])
        assert _text_len(comps) <= 4000, (key, _text_len(comps))
        # second visit (no first-time intro) too
        assert _text_len(app.build_events_components(U)) <= 4000, key


def test_howto_lists_every_milestone_reward():
    for key, sp in ED.EVENT_SPECS.items():
        h = app._ev3_howto(sp)
        for n, r in sp["rewards"]:
            assert f"**{n}**" in h, (key, n)
            if r.get("title"):
                assert r["title"] in h, (key, r)


def test_mini_game_panels_have_how_to_play():
    for key in ("thieving_fox", "shipwreck", "duck"):
        t3._reset()
        app.stop_active_event()
        ev = app.start_event(key, "admin")
        assert ev, key
        app._player_event(U)
        comps = app.build_events_components(U)
        assert "How to play" in json.dumps(comps, ensure_ascii=False), key
        assert _text_len(comps) <= 4000


def _each_theme(level=300, **user):
    """Yield (index, theme) with no event running and that weekday's theme pinned."""
    real = app.current_theme
    try:
        for i in range(7):
            t3._reset()
            app.stop_active_event()
            app.data[U].update({"level": level, **user})
            app.current_theme = lambda i=i: ED.DAILY_THEMES[i]
            yield i, ED.DAILY_THEMES[i]
    finally:
        app.current_theme = real


def _buttons(x):
    if isinstance(x, dict):
        if x.get("type") == 2:
            yield x
        for v in x.values():
            yield from _buttons(v)
    elif isinstance(x, list):
        for v in x:
            yield from _buttons(v)


def test_every_daily_theme_panel_says_how_to_take_part_and_has_its_button():
    for i, t in _each_theme():
        comps = app.build_theme_panel(U)
        txt = json.dumps(comps, ensure_ascii=False)
        assert t["key"] in app._THEME_HOWTO and t["name"] in txt
        assert "How to take part" in txt or "It's automatic" in txt, i
        assert "below" not in txt.split("This week")[0], i          # nothing points at a counter that isn't there
        assert [b for b in _buttons(comps) if ":chron:" not in b.get("custom_id", ":chron:")
                and "ev3:open" not in b["custom_id"]], i            # an action, not only navigation
        assert _text_len(comps) <= 4000, i


def test_events_opens_on_todays_theme_whatever_else_is_running():
    for i, t in _each_theme():
        for key in [None, *app.EVENTS]:
            app.stop_active_event()
            if key:
                assert app.start_event(key, "admin"), key
                app._player_event(U)
            for visit in (1, 2):                                    # with and without the one-time story intro
                comps = app.build_events_components(U)
                first = comps[0]["components"][0]
                txt = json.dumps(first, ensure_ascii=False)
                assert "Today's Daily Theme" in txt and t["name"] in txt, (i, key)
                assert first["accessory"]["custom_id"].endswith(U)
                assert _text_len(comps) <= 4000, (i, key, _text_len(comps))
                assert "Chronicle" not in txt and "Hollow Star" not in txt
        app.stop_active_event()


def test_the_idle_events_screen_is_short():
    for i, t in _each_theme():
        comps = app.build_events_components(U)
        assert _text_len(comps) <= 600, (i, _text_len(comps))
        assert "No big event right now" in json.dumps(comps, ensure_ascii=False)


def test_the_theme_brief_fits_the_player():
    seen = {}
    for i, t in _each_theme(level=1, tribe=None):
        text, btn = app._theme_brief(U)
        seen[t["key"]] = (text, btn["custom_id"])
    assert "level 10" in seen["explorer"][0] and seen["explorer"][1].startswith("hunt:again")   # nowhere to travel yet
    assert "need a tribe" in seen["tribe"][0] and seen["tribe"][1].startswith("nav:tribe")
    for i, t in _each_theme(level=50):
        if t["key"] == "explorer":
            assert app._theme_brief(U)[1]["custom_id"].startswith("nav:world")
        if t["key"] == "wanted":
            app._theme_day(U)["fri"] = {"n": 1, "done": True}
            assert "made your guess" in app._theme_brief(U)[0]
        if t["key"] == "recovery":
            app._theme_day(U)["sun_heal"] = True
            assert "Free heal used" in app._theme_brief(U)[0]
        assert len(app.daily_theme_line()) < 160 and "None" not in app.daily_theme_line()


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
