"""
/team: Team Hunt. Rules, fields, joining, the clock, pay, restarts, edits.

Runs without pytest:  python tests/test_team_hunt.py          (add "sim" to print the measured scores and pay)
"""
import asyncio
import json
import os
import random
import statistics
import sys
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_races as tr            # noqa: E402
import test_tribe_treasury as tt   # noqa: E402
import app                         # noqa: E402
import game_data as gd             # noqa: E402

run = tt.run
A, B, C, D, E = "7101", "7102", "7103", "7104", "7105"
TOOL = {"quiet": "Slingshot", "runner": "Bare Hands", "trapper": "Crossbow", "strong": "Shotgun"}
DIRS = app._EX_DIRS


# ── helpers ──────────────────────────────────────────────────

def _user(uid, level=60, tool="Slingshot", **kw):
    tt._mk_user(uid, level=level)
    d = app.data[uid]
    d.update(tool=tool, owned_tools=["Bare Hands", tool], **kw)
    d["verify"] = {"needed": False, "time": 10 ** 9, "code": "ABCD"}
    return d


def _hunt(uids, field=0, region="village", seed=1, roles=None):
    """A hunt with these people on the field, without Discord."""
    for i, u in enumerate(uids):
        if u not in app.data:
            _user(u, tool=TOOL[(roles or ["quiet"])[i % len(roles or [1])]])
    p = app._tm_new(region)
    p["seeds"], p["field"] = [], field
    for i, u in enumerate(uids):
        p["hunters"][u] = {"name": f"P{i + 1}", "n": i + 1, "played": [0, 0, 0], "moved": [0, 0, 0], "shots": 0, "miss": 0, "miss_all": 0,
                           "drove": None, "big": False, "joined": 0, "act": None, "away": False, "down": 0, "role": "quiet", "x": 0, "y": 0}
    app._tm_new_field(p, random.Random(seed))
    return p


def _open_field(p, hunters, animals, dog=None):
    """Put everybody where the test wants them, on a field without trees."""
    p["st"]["seed"] = -1
    p["st"]["animals"] = [{"id": i + 1, "name": "Red Fox", "x": x, "y": y, "need": need, "pts": need, "big": big, "held": 0, "mood": "calm", "by": None}
                          for i, (x, y, need, big) in enumerate(animals)]
    for u, (x, y, role) in zip(p["hunters"], hunters):
        p["hunters"][u].update(x=x, y=y, role=role)
    p["dog"] = {"x": dog[0], "y": dog[1]} if dog else None


ALL_FREE = frozenset((x, y) for x in range(7) for y in range(7))
_real_free = app._tm_free


def _free(seed, biome):
    return ALL_FREE - WALLS if seed == -1 else _real_free(seed, biome)


WALLS = frozenset()
app._tm_free = _free


class Still(random.Random):
    """Animals that are not scared stay where they are."""
    def random(self):
        return .99


def _play(p, acts, rng=None):
    for u, a in acts.items():
        p["hunters"][u]["act"] = a
    return app._tm_close_round(p, rng or Still(1))


# ── rules ────────────────────────────────────────────────────

def test_a_shot_reaches_three_tiles_and_stops_at_trees():
    global WALLS
    tr._reset()
    p = _hunt([A])
    _open_field(p, [(3, 6, "quiet")], [(3, 3, 1, False), (3, 2, 1, False)])
    a, b = p["st"]["animals"]
    h = p["hunters"][A]
    assert app._tm_sees(p, h, a) and not app._tm_sees(p, h, b)
    WALLS = frozenset({(3, 4)})
    try:
        assert not app._tm_sees(p, h, a), "a tree in the way stops the shot"
        h["x"] = 1
        assert app._tm_sees(p, h, a), "two steps aside the line is open"
    finally:
        WALLS = frozenset()


def test_full_rings_are_a_sure_catch_and_too_few_are_not():
    tr._reset()
    p = _hunt([A, B])
    _open_field(p, [(3, 6, "quiet"), (6, 6, "quiet")], [(4, 3, 2, False)])
    a = p["st"]["animals"][0]
    assert app._tm_ringers(p, a) == [A, B]
    _play(p, {A: ["fire", 1], B: ["stay"]})
    assert p["got"] == 0 and p["st"]["animals"]
    _play(p, {A: ["fire", 1], B: ["fire", 1]})
    assert p["got"] == 2 and not p["st"]["animals"] and app._tm_field_over(p)
    assert p["caught"] == [["Red Fox", [A, B], [A, B]]]


def test_shots_come_before_steps_and_steps_before_animals():
    tr._reset()
    p = _hunt([A, B])
    # A shoots the animal where the picture showed it, although B steps next to it in the same round
    _open_field(p, [(0, 6, "quiet"), (3, 6, "runner")], [(0, 3, 1, False), (3, 3, 1, False)])
    _play(p, {A: ["fire", 1], B: ["move", "n"]})
    assert p["got"] == 1
    fox = p["st"]["animals"][0]
    assert (p["hunters"][B]["x"], p["hunters"][B]["y"]) == (3, 5) and fox["mood"] == "flee" and fox["y"] < 3


def test_hunters_swap_places_and_never_share_a_tile():
    tr._reset()
    p = _hunt([A, B, C])
    _open_field(p, [(2, 6, "quiet"), (3, 6, "quiet"), (4, 6, "quiet")], [(0, 0, 1, False)])
    _play(p, {A: ["move", "e"], B: ["move", "w"], C: ["stay"]})
    H = p["hunters"]
    assert (H[A]["x"], H[B]["x"]) == (3, 2)
    _play(p, {A: ["move", "e"], B: ["move", "e"], C: ["stay"]})
    assert (H[A]["x"], H[B]["x"], H[C]["x"]) == (3, 2, 4), "a hunter who stays is in the way"
    _play(p, {A: ["move", "e"], B: ["move", "e"], C: ["move", "e"]})
    assert (H[B]["x"], H[A]["x"], H[C]["x"]) == (3, 4, 5), "a row walks together"


def test_the_dog_is_never_in_the_way_and_never_catches_alone():
    tr._reset()
    p = _hunt([A])
    _open_field(p, [(3, 6, "quiet")], [(0, 0, 1, False)], dog=(3, 5))
    _play(p, {A: ["move", "n"]})
    assert (p["hunters"][A]["x"], p["hunters"][A]["y"]) == (3, 5)
    rng = random.Random(4)
    for seed in range(20):
        p = _hunt([A], field=2, seed=seed)
        for _ in range(app.TEAM_ROUNDS[2]):
            _play(p, {A: ["stay"]}, rng)
        assert p["got"] == 0, "the dog only helps"
    p = _hunt([A], field=2)
    _open_field(p, [(3, 6, "quiet")], [(3, 3, 2, True)], dog=(2, 6))
    assert app._tm_ringers(p, p["st"]["animals"][0]) == [A, "dog"]
    _play(p, {A: ["fire", 1]})
    assert p["got"] == 2, "together they get the big one"


def test_each_role_does_what_it_says():
    tr._reset()
    fox = lambda p: p["st"]["animals"][0]
    # Quiet: animals notice you one step later, your shot scares nobody
    p = _hunt([A]); _open_field(p, [(3, 6, "quiet")], [(3, 3, 1, False)])
    _play(p, {A: ["move", "n"]})
    assert fox(p)["mood"] == "calm"
    p = _hunt([A]); _open_field(p, [(3, 6, "strong")], [(3, 3, 1, False)])
    _play(p, {A: ["move", "n"]})
    assert fox(p)["mood"] == "flee"
    for role, mood in (("quiet", "calm"), ("strong", "flee")):
        p = _hunt([A]); _open_field(p, [(3, 6, role)], [(2, 3, 1, False), (4, 3, 1, False)])
        _play(p, {A: ["fire", 1]})
        assert fox(p)["mood"] == mood, role
    # Runner: two steps, but never the one that wakes an animal
    p = _hunt([A]); _open_field(p, [(0, 6, "runner")], [(6, 0, 1, False)])
    _play(p, {A: ["move", "e"]})
    assert p["hunters"][A]["x"] == 2
    p = _hunt([A]); _open_field(p, [(3, 6, "runner")], [(3, 2, 1, False)])
    _play(p, {A: ["move", "n"]})
    assert p["hunters"][A]["y"] == 5 and fox(p)["mood"] == "calm"
    # Trapper: too few hunters, but it stays for one round
    p = _hunt([A, B]); _open_field(p, [(3, 6, "trapper"), (0, 6, "quiet")], [(3, 3, 2, False)])
    _play(p, {A: ["fire", 1]})
    assert (fox(p)["x"], fox(p)["y"], fox(p)["mood"]) == (3, 3, "held")
    # Strong: two hunters on the big animal, one on every other
    p = _hunt([A, B, C]); _open_field(p, [(3, 6, "strong"), (4, 6, "quiet"), (0, 6, "quiet")], [(3, 3, 3, True)])
    assert app._tm_ringers(p, fox(p)) == [A, A, B]
    _play(p, {A: ["fire", 1], B: ["fire", 1]})
    assert p["got"] == 3


def test_the_big_animal_knocks_one_over_for_one_round():
    tr._reset()
    p = _hunt([A, B])
    _open_field(p, [(3, 6, "quiet"), (0, 6, "quiet")], [(3, 3, 2, True)])
    _play(p, {A: ["fire", 1], B: ["stay"]})
    H = p["hunters"]
    assert H[A]["down"] == 1
    _play(p, {A: ["move", "w"], B: ["stay"]})
    assert H[A]["x"] == 3 and H[A]["down"] == 0 and H[A]["played"][0] == 2, "one round lost, not two, and it is paid"
    _play(p, {A: ["move", "w"], B: ["stay"]})
    assert H[A]["x"] == 2


def test_fire_takes_what_friends_aim_at_and_a_second_press_the_next():
    tr._reset()
    p = _hunt([A, B])
    _open_field(p, [(3, 6, "quiet"), (3, 5, "quiet")], [(2, 3, 2, False), (4, 3, 2, False)])
    p["hunters"][B]["act"] = ["fire", 2]
    a = app._tm_aim(p, A)
    assert a["id"] == 2
    p["hunters"][A]["act"] = ["fire", 2]
    assert app._tm_aim(p, A)["id"] == 1


def test_two_missed_rounds_and_you_sit_down_and_the_dog_comes_back():
    tr._reset()
    p = _hunt([A, B])
    _open_field(p, [(3, 6, "quiet"), (0, 6, "quiet")], [(6, 0, 2, True)])
    _play(p, {A: ["stay"]})
    assert not p["hunters"][B]["away"] and p["dog"] is None
    _play(p, {A: ["stay"]})
    assert p["hunters"][B]["away"] and p["dog"] and app._tm_active(p) == [A]
    app._tm_enter(p, B)
    assert not p["hunters"][B]["away"] and p["dog"] is None and p["hunters"][B]["y"] >= 5 and p["hunters"][B]["played"][0] == 0


# ── fields ───────────────────────────────────────────────────

def test_every_field_of_every_region_is_good_and_starts_calm():
    tr._reset()
    assert set(gd.TEAM_FIELD_SEEDS) == {b for b, _ in app.BIOME_LEVELS}
    for biome, seeds in gd.TEAM_FIELD_SEEDS.items():
        assert len(set(seeds)) == 24
        for seed in seeds:
            assert app._tm_field_ok(seed, biome), (biome, seed)
            free = _real_free(seed, biome)
            for n in (1, 2, 3, 4):
                for f in range(3):
                    p = app._tm_new(biome)
                    for i in range(n):
                        app._tm_enter_new(p, f"{i}", f"P{i}")
                    p["field"] = f
                    keep, gd.TEAM_FIELD_SEEDS[biome] = gd.TEAM_FIELD_SEEDS[biome], [seed]
                    try:
                        app._tm_new_field(p, random.Random(seed + n))
                    finally:
                        gd.TEAM_FIELD_SEEDS[biome] = keep
                    people = [(h["x"], h["y"]) for h in p["hunters"].values()] + ([(p["dog"]["x"], p["dog"]["y"])] if p["dog"] else [])
                    spots = [(a["x"], a["y"]) for a in p["st"]["animals"]]
                    assert len(set(people + spots)) == len(people + spots) and set(people + spots) <= free, (biome, seed, n, f)
                    assert all(app._ex_dist(*a, *h) > app.TEAM_NOTICE for a in spots for h in people), "an animal starts scared"
                    assert [a["need"] for a in p["st"]["animals"]] == list(app.TEAM_ANIMALS[n][f])
                    assert sum(a["big"] for a in p["st"]["animals"]) == (f == 2)


def test_every_region_has_animals_for_one_two_and_big():
    for biome, _ in app.BIOME_LEVELS:
        for group in ("one", "two", "big"):
            names = {app._tm_pick_animal(biome, group, random.Random(i)) for i in range(60)}
            assert names <= set(gd.BIOME_ANIMALS[biome]) and len(names) >= 2, (biome, group, names)


# ── test players (from the design's prototype) ───────────────

def _team_acts(p):
    """A team that talks: share a shot when they can, wait for each other, walk to where they can hit."""
    H, crew = p["hunters"], app._tm_active(p)
    acts, free, left = {}, [u for u in crew if not H[u]["down"]], list(p["st"]["animals"])
    wait, rounds_left = set(), app.TEAM_ROUNDS[p["field"]] - p["round"]
    for a in sorted(p["st"]["animals"], key=lambda a: -a["need"]):
        w, use = 1 if p["dog"] and a["need"] > 1 and app._tm_sees(p, p["dog"], a) else 0, []
        for u in sorted((u for u in free if app._tm_sees(p, H[u], a)), key=lambda u: -app._tm_weight(H[u], a)):
            if w >= a["need"]:
                break
            use.append(u)
            w += app._tm_weight(H[u], a)
        if use and w >= a["need"]:
            for u in use:
                acts[u] = ["fire", a["id"]]
                free.remove(u)
            left.remove(a)
        elif a["need"] >= 2 and use and rounds_left > 0:
            for u in use:
                if len(free) - len(wait) > 1 or len(crew) <= 2:
                    acts[u] = ["stay"]
                    wait.add(u)
    for u in free:
        if u in acts:
            continue
        if not left:
            acts[u] = ["stay"]
            continue
        a = max(left, key=lambda a: a["need"] * 1.5 - app._ex_dist(a["x"], a["y"], H[u]["x"], H[u]["y"]) * .8
                + (1.5 if a["need"] > 1 and any(app._tm_sees(p, H[o], a) for o in crew if o != u) else 0))
        acts[u] = app._tm_walk_to(p, H[u], a)
    return acts


def _self_act(p, u, rng):
    """Ignores the others: shoots whatever is in reach, walks to the nearest animal."""
    h = p["hunters"][u]
    ok = sorted((a for a in p["st"]["animals"] if app._tm_sees(p, h, a)), key=lambda a: (a["need"] > 1, app._ex_dist(a["x"], a["y"], h["x"], h["y"])))
    if ok:
        return ["fire", ok[0]["id"]] if ok[0]["need"] == 1 or rng.random() < .5 else ["stay"]
    a = min(p["st"]["animals"], key=lambda a: app._ex_dist(a["x"], a["y"], h["x"], h["y"]))
    return app._tm_walk_to(p, h, a)


def _random_act(p, u, rng):
    ok = [a for a in p["st"]["animals"] if app._tm_sees(p, p["hunters"][u], a)]
    return ["fire", rng.choice(ok)["id"]] if ok and rng.random() < .4 else ["move", rng.choice(list(DIRS))]


def _choose(p, modes, rng):
    base = _team_acts(p)
    for u in app._tm_active(p):
        m, x = modes[u], rng.random()
        if m == "ok" and x < .40:
            act = _self_act(p, u, rng) if x < .25 else _random_act(p, u, rng) if x < .35 else None
        else:
            act = {"self": lambda: _self_act(p, u, rng), "random": lambda: _random_act(p, u, rng), "idle": lambda: None}.get(m, lambda: base.get(u))()
        p["hunters"][u]["act"] = act


def _trip(modes, seed, region="village", roles=None):
    """One whole trip. Returns (score, rounds, caught, big caught, hunt)."""
    rng = random.Random(seed)
    uids = [str(7201 + i) for i in range(len(modes))]
    mode_of = dict(zip(uids, modes))
    tools = [TOOL[r] for r in (roles or rng.sample(list(TOOL), 4))]
    for u, t in zip(uids, tools):
        if u not in app.data:
            _user(u)
        app.data[u]["tool"] = t
    p = app._tm_new(region)
    for i, u in enumerate(uids):
        app._tm_enter_new(p, u, f"P{i + 1}")
    got = mx = rounds = caught = big = 0
    for f in range(3):
        p["field"] = f
        app._tm_new_field(p, rng)
        while not app._tm_field_over(p):
            _choose(p, mode_of, rng)
            app._tm_close_round(p, rng)
        got, mx, rounds, caught = got + p["got"], mx + p["max"], rounds + p["rounds"], caught + len(p["caught"])
        big = f == 2 and not any(a["big"] for a in p["st"]["animals"])
    return got / mx, rounds, caught, big, p


def _score(modes, n=80, **k):
    rows = [_trip(modes, i, **k) for i in range(n)]
    return [statistics.mean(r[j] for r in rows) for j in range(4)]


def test_working_together_beats_everybody_for_themselves():
    tr._reset()
    good, ok, alone, rnd, idle = (_score([m] * 3)[0] for m in ("team", "ok", "self", "random", "idle"))
    assert good > ok + .1 and ok > alone + .05 and alone > rnd and idle == 0, (good, ok, alone, rnd, idle)
    assert .55 <= ok <= .85, ok


def test_no_role_is_a_burden():
    tr._reset()
    base = _score(["ok"] * 3, roles=["quiet", "strong", "trapper", "runner"])[0]
    for r in TOOL:
        s = _score(["ok"] * 3, roles=[r] * 4)[0]
        assert base - .2 < s < base + .2, (r, s, base)


# ── the picture ──────────────────────────────────────────────

def test_the_picture_draws_in_every_region_and_the_ground_is_drawn_once():
    tr._reset()
    calls = []
    keep, app._ex_render = app._ex_render, lambda snap: calls.append(1) or keep(snap)
    try:
        for biome, _ in app.BIOME_LEVELS:
            p = _hunt([A, B, C, D], field=2, region=biome)
            p["hunters"][A]["down"] = 1
            p["st"]["animals"][0]["mood"], p["st"]["animals"][1]["mood"] = "flee", "held"
            app._tm_ground.clear()
            calls.clear()
            for _ in range(3):
                png = app._tm_render(app._tm_snapshot(p))
            assert png[:4] == b"\x89PNG" and len(png) < 900_000 and len(calls) == 1, biome
        assert len(app._tm_text_field(p).split("\n")) == 7 + 4
    finally:
        app._ex_render = keep


def _print_sim():
    tr._reset()
    for name, modes in (("alone + dog, good", ["team"]), ("alone + dog, normal", ["ok"]), ("2 normal", ["ok"] * 2), ("3 normal", ["ok"] * 3), ("4 normal", ["ok"] * 4),
                        ("2 who talk", ["team"] * 2), ("3 who talk", ["team"] * 3), ("4 who talk", ["team"] * 4), ("3 ignore each other", ["self"] * 3), ("3 at random", ["random"] * 3),
                        ("1 plays, 1 idle", ["ok", "idle"]), ("1 plays, 3 idle", ["ok", "idle", "idle", "idle"])):
        s, r, c, b = _score(modes, 150)
        print(f"  {name:22} score {s:.0%}  rounds {r:.1f}  caught {c:.1f}  big one {b:.0%}", flush=True)
    for r in TOOL:
        print(f"  three {r:8} {_score(['ok'] * 3, 150, roles=[r] * 4)[0]:.0%}", flush=True)


if __name__ == "__main__":
    if "sim" in sys.argv:
        _print_sim()
        os._exit(0)
    failed = 0
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn) and (not only or any(o in name for o in only)):
            try:
                fn()
                print("  ok  ", name, flush=True)
            except Exception as e:
                import traceback
                failed += 1
                print("  FAIL", name, repr(e)[:600], flush=True)
                traceback.print_exc()
    print(f"\n{'ALL PASSED' if not failed else str(failed) + ' FAILED'}", flush=True)
    os._exit(1 if failed else 0)
