"""
Explore walking (one press = up to 3 tiles, "Tracks go ..."), the pay after it, won Explore fights, plain fight words.

Runs without pytest:  python tests/test_walkfix.py
"""
import asyncio
import json
import random
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_explore as te          # noqa: E402
import test_races as tr            # noqa: E402

asyncio.set_event_loop(asyncio.new_event_loop())
app, gd, U, run = te.app, te.gd, te.U, te.run
CALM, WOLF = te.COMMON, "British Grey Wolf"


def _field(**over):
    """An open 19x19 field without animals, the hunter in the middle."""
    d = te._fresh(**over)
    st = app._ex_state(U)
    st["animals"], st["steps"], st["x"], st["y"], st["msg"] = [], 20, 6, 6, ""
    return d, st


class _world:
    """Pinned ground, nothing moves and nothing new turns up."""
    def __init__(self, tiles=None):
        self.t = te.terrain(tiles)

    def __enter__(self):
        self.t.__enter__()
        self.spawn, self.adv = app._ex_spawn, random.random
        app._ex_spawn = lambda *a, **k: False
        random.random = lambda: 0.99

    def __exit__(self, *a):
        app._ex_spawn, random.random = self.spawn, self.adv
        self.t.__exit__(*a)


def test_a_press_walks_three_tiles_and_each_one_is_a_step():
    with _world():
        d, st = _field()
        out = app.explore_walk(U, "e")
        assert out["kind"] == "moved" and (st["x"], st["y"]) == (9, 6) and st["steps"] == 23
        app.explore_walk(U, "wait")
        assert (st["x"], st["steps"]) == (9, 24)                                  # waiting is one turn
        st["steps"] = app.EXPLORE_MAX_STEPS - 1
        app.explore_walk(U, "e")
        assert st["x"] == 10 and app._ex_over(st) and "over" in st["msg"]         # the last step is the last step


def test_near_an_animal_a_press_is_one_step():
    with _world():
        d, st = _field()
        te._calm(st, dx=3, dy=3)
        app.explore_walk(U, "e")
        assert (st["x"], st["steps"]) == (7, 21)


def test_the_walk_stops_when_an_animal_comes_into_view():
    with _world():
        d, st = _field()
        te._calm(st, dx=5)
        app.explore_walk(U, "e")
        assert st["x"] == 8 and app._ex_visible(st)                               # 3 tiles away now, on the edge of the picture


def test_the_walk_stops_for_danger_finds_rocks_and_bad_ground():
    with _world({(8, 6): "stone"}):
        d, st = _field()
        app.explore_walk(U, "e")
        assert st["x"] == 7 and "block" not in st["msg"]                          # in front of the rock, and no bump message
        assert app.explore_walk(U, "e")["kind"] == "bump" and st["steps"] == 21
    with _world({(8, 6): "lava"}):
        d, st = _field()
        hp = d["health"]["hp"]
        app.explore_walk(U, "e")
        assert st["x"] == 7 and d["health"]["hp"] == hp                           # never carried into lava ...
        app.explore_walk(U, "e")
        assert st["x"] == 8 and d["health"]["hp"] < hp                            # ... only by the player's own press
    with _world({(10, 7): "chest"}):
        d, st = _field()
        app.explore_walk(U, "e")
        assert st["x"] == 7                                                       # a chest came onto the picture
    with _world():
        d, st = _field()
        te._calm(st, name=WOLF, dx=-6)                                            # its growl is a line that stops the walk
        app.explore_walk(U, "n")
        assert st["y"] == 5 and st["animals"][0]["clue"] > 0
        d, st = _field()
        te._calm(st, dx=-6)                                                       # calm tracks do not, and are still told
        app.explore_walk(U, "n")
        assert st["y"] == 3 and "footprints" in st["msg"]


def test_the_edge_of_the_land_stops_the_walk():
    with _world():
        d, st = _field()
        st["x"] = app._ex_bounds(st)[2] - 1
        app.explore_walk(U, "e")
        assert st["x"] >= app._ex_bounds(st)[2] - 1 and "edge" not in st["msg"]


def test_the_switch_brings_single_steps_back():
    app.FEATURE_EXPLORE_WALK = False
    try:
        with _world():
            d, st = _field()
            app.explore_walk(U, "e")
            assert st["x"] == 7
    finally:
        app.FEATURE_EXPLORE_WALK = True


def test_the_picture_and_the_card_show_the_tiles_a_press_walked():
    with _world():
        d, st = _field()
        app.explore_walk(U, "e")
        assert st["path"] == [[6, 6], [7, 6], [8, 6]] and st["walked"][0] == 3
        snap = app._ex_snapshot(U)
        assert snap["path"] == [(x - snap["cx"], 6 - snap["cy"]) for x in (6, 7, 8)]
        assert app._ex_render(snap) != app._ex_render({**snap, "path": []})       # the footprints are on the picture
        card = json.dumps(app.build_explore_components(U), ensure_ascii=False)
        assert "You walked 3 tiles" in card and "Long walks" in card
        app.explore_walk(U, "w")                                                  # back the same way
        assert st["x"] == 6 and st["path"] == [[9, 6], [8, 6], [7, 6]]
        d["walk_told"] = app.EXPLORE_WALK_TELL
        app.explore_walk(U, "e")
        card = json.dumps(app.build_explore_components(U), ensure_ascii=False)
        assert "You walked 3 tiles" in card and "Long walks" not in card          # the hint ends after a few times
        te._calm(st, dx=3, dy=3)
        app.explore_walk(U, "e")
        assert "path" not in st and "walked" not in st                            # one step needs no footprints


def test_the_setting_long_walks_off_is_one_tile_per_press():
    with _world():
        d, st = _field()
        assert app.setting_on(U, "long_walks")                                    # on until somebody turns it off
        app.set_setting(U, "long_walks", False)
        for x in (7, 8, 9):
            app.explore_walk(U, "e")
            assert st["x"] == x and "path" not in st
        assert "Long walks" not in json.dumps(app.build_explore_info_components(U, image=False))


def test_the_arrow_button_walks():
    with _world():
        d, st = _field()
        shown, keep = [], app.explore_show

        async def show(i, uid, **k):
            shown.append(uid)
        app.explore_show = show
        try:
            with tr.Harness():
                run(app._dispatch_component(tr.FakeInteraction(U, f"explore:s:{U}")))
        finally:
            app.explore_show = keep
        assert shown == [U]
        assert app.data[U]["explore"]["y"] == 9


def test_tracks_go_the_way_round_and_never_into_lava():
    with _world():
        d, st = _field()
        assert app._ex_tracks_dir(st) == "" and "Nothing nearby" in json.dumps(app.build_explore_components(U))
        te._calm(st, dx=6)
        assert app._ex_tracks_dir(st) == "e"
        blob = json.dumps(app.build_explore_components(U), ensure_ascii=False)
        assert "Tracks go right" in blob and "Press ▶" in blob
    with _world({(7, y): "stone" for y in range(4, 12)}):                         # a track behind a wall: the way round it is on the line
        d, st = _field()
        te._calm(st, dx=5, clue=3)
        assert "tiles away · press ▲" in json.dumps(app.build_explore_components(U), ensure_ascii=False)
    with _world({(7, y): "lava" for y in range(4, 12)}):
        d, st = _field()
        te._calm(st, dx=6)
        assert app._ex_tracks_dir(st) == "n"
    with _world({(7, y): "lava" for y in range(-10, 20)}):                        # no other way: still an answer
        d, st = _field()
        te._calm(st, dx=6)
        assert app._ex_tracks_dir(st) == "e"


def test_new_animals_turn_up_at_the_edge_of_the_picture():
    lo, hi = app.EXPLORE_NEW_DIST
    with te.terrain():
        for i in range(60):
            random.seed(i)
            d, st = _field()
            assert app._ex_spawn(st, group=False)
            a = st["animals"][-1]
            assert lo <= app._ex_dist(a["x"], a["y"], st["x"], st["y"]) <= hi
        d, st = _field()
        for i in range(3):                                                        # all three far behind: a new one comes at once
            te._calm(st, dx=-12, dy=-6 + 5 * i)
        st["x"], st["y"] = 12, 12
        for a in st["animals"]:
            a["x"], a["y"] = -6, a["y"]
        app._ex_advance(U, st)
        assert len(st["animals"]) <= app.EXPLORE_MAX_ANIMALS + 1
        assert any(app._ex_dist(a["x"], a["y"], 12, 12) <= hi + 1 for a in st["animals"])


def _hunter(tool):
    d = te._fresh(level=1000, tool=tool, owned_tools=[tool])
    if gd.tool_needs_ammo(tool):                                                  # (ammo can add to the pay, so both get it)
        a = gd.get_ammo_for_tool(tool)[0]
        d["ammo_inv"], d["equipped_ammo"] = {a: 99}, a
    return d


def _catch_pay(animal, tool):
    """(money, XP) of a plain Explore catch, never a Perfect Catch."""
    _hunter(tool)
    keep, rnd = app.animal_encounter_chance, random.random
    app.animal_encounter_chance, random.random = (lambda a: 0), (lambda: 0.999)
    tok = app._hunt_mode.set("explore")
    try:
        c = app.run_hunt(U, forced_animal=[animal])["catches"][0]
    finally:
        app.animal_encounter_chance, random.random = keep, rnd
        app._hunt_mode.reset(tok)
    assert not c["is_rare"]
    return c["sell_value"], c["xp_earned"]


def test_a_won_explore_fight_pays_a_quarter_more_than_the_catch():
    real, app.theme_key = app.theme_key, lambda *a: "explorer"                     # Tuesday's +10% XP only moves the rounding
    low, app.LOW_REGION_XP = app.LOW_REGION_XP, (1.0,)                              # so does a quarter of the XP in the Village
    try:
        _won_fight_pay()
    finally:
        app.LOW_REGION_XP = low
        app.theme_key = real


def _won_fight_pay():
    for tool in ("Bare Hands", "Spear", "Longbow", "Cosmic RPG"):
        animal = max(gd.BIOME_ANIMALS["village"], key=lambda a: gd.ANIMAL_DATA[a]["value"])
        money, xp = _catch_pay(animal, tool)
        for hp, low, high in ((1.0, 1.35, 1.40), (0.5, 1.24, 1.27)):              # healthy at the end: 10% on top
            d = _hunter(tool)
            app.refresh_health(U)
            d["health"]["hp"] = int(app.player_hp(U)[1] * hp)
            d["fight"] = {"kind": "animal", "animal": animal, "biome": "village", "eid": "e", "mhp": 1, "mhp_max": 1, "turn": 1,
                          "log": [], "explore": True, "explore_hits": 1}
            out = app._animal_fight_win(U, animal, "village")
            assert out["xp"] >= 1.24 * xp and out["sell_value"] >= 1.24 * money, (tool, hp, out["xp"] / xp, out["sell_value"] / money)
            assert low <= out["xp"] / xp <= high, (tool, hp, out["xp"] / xp)
        assert "Fight bonus" in json.dumps(app.build_animal_fight_outcome_components(U, out)) or tool == "Bare Hands"


def test_running_or_losing_pays_nothing():
    for end in ("flee", "ko"):
        d = te._fresh(level=100)
        d["fight"] = {"kind": "animal", "animal": WOLF, "biome": "village", "eid": "e", "mhp": 500, "mhp_max": 500, "turn": 1,
                      "log": [], "explore": True, "explore_hits": 1}
        before = (d["money"], d["xp"], d.get("_pending_sell") or 0, len(d.get("inv", [])))
        if end == "flee":
            app.animal_fight_turn(U, "flee")
        else:
            app._animal_fight_ko(U, WOLF, "village")
        assert (d["money"], d["xp"], d.get("_pending_sell") or 0, len(d.get("inv", []))) == before


def test_team_hunt_pay_follows_explore_from_the_new_numbers():
    assert app._TM_MONEY_MULT_THEN == app.EXPLORE_MONEY_MULT and app._TM_XP_MULT_THEN == app.EXPLORE_REWARD_MULT
    d = te._fresh(level=60)
    want = app._hunt_money(U, *app._tm_hunts_with(U)) * 60 / app._income_cycle_s(U) * 2.0
    assert abs(app._tm_rates(U)[0] - want) < 1e-6 * want


HARD = re.compile(r"feint|lunge|hunker|rears|cornered|overreach|unleash|swipe|brace|sears|ablaze|stagger|crushing|wind.?up|tighten|"
                  r"taunt|rattled|spooked|exchange|scratch|bleed|bounty, no|fumble|mid-fight|—", re.I)


def test_fight_words_are_plain():
    for m, t in gd.FIGHT_TELLS.items():
        for text in (t["name"], t["hint"], *t["tells"]):
            assert not HARD.search(text), (m, text)
        assert m == "open" or app.FIGHT_ACTIONS[t["best"]]["label"] in t["hint"], m        # the hint still names the best answer
    for s in gd.FIGHT_STYLES.values():
        assert not HARD.search(s["label"] + s["blurb"])
    for text in [*app._MYTH_TAUNTS, *app._TRACK_BONUS_BLURB.values(), *app._ANIMAL_BONUS_BLURB.values()]:
        assert not HARD.search(text), text
    te._fresh()
    page = json.dumps(app.build_gamble_warning_panel(U), ensure_ascii=False)
    assert "Play safe" in page and "—" not in page
    for keep in ("begambleaware.org", "1-800-GAMBLER", "0808 8020 133", "1-866-531-2600", "1800 858 858"):
        assert keep in page


if __name__ == "__main__":
    import traceback
    bad = 0
    for name, fn in sorted(globals().copy().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("  ok  ", name)
            except Exception:
                bad += 1
                print("  FAIL", name)
                traceback.print_exc()
    print(f"\n{'ALL PASSED' if not bad else str(bad) + ' FAILED'}")
    sys.stdout.flush()
    os._exit(1 if bad else 0)
