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

_loop = asyncio.new_event_loop()
asyncio.set_event_loop(_loop)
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


def test_three_rounds_of_stay_end_a_field_and_the_second_one_says_so():
    tr._reset()
    p = _hunt([A, B])
    _open_field(p, [(0, 6, "quiet"), (6, 6, "quiet")], [(3, 0, 2, False)])
    stay = {A: ["stay"], B: ["stay"]}
    assert not any("Stay" in n for n in _play(p, stay)) and not app._tm_field_over(p)
    assert any("If you all **Stay** once more, you go to the next field." in n for n in _play(p, stay)) and not app._tm_field_over(p)
    _play(p, {A: ["stay"], B: ["move", "n"]})                          # somebody walks: count again
    assert p["still"] == 0 and not app._tm_field_over(p)
    _play(p, {A: ["stay"]})                                            # B did not press: that is not a yes
    assert p["still"] == 0
    for _ in range(3):
        assert not app._tm_field_over(p)
        _play(p, stay)
    assert app._tm_field_over(p) and p["rounds"] == 7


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
    assert p["caught"] == [["Red Fox", [A, B], [A, B], False]]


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


def test_an_animal_that_moved_back_did_not_run_away():
    """Four test players read "came too close, it ran away" right above "All rings are full" on the same animal."""
    tr._reset()
    p = _hunt([A]); _open_field(p, [(3, 6, "runner")], [(3, 3, 1, False)])
    news = _play(p, {A: ["move", "n"]})
    fox = p["st"]["animals"][0]
    assert fox["y"] == 2 and "All rings are full" in app._tm_hint(p), "one step back is still in reach"
    assert any("saw P1 and moved back. P1 can still hit it." in n for n in news) and not any("ran away" in n for n in news), news
    # out of reach: nobody can hit it, and the card does not say so
    global WALLS
    WALLS = frozenset({(2, 3), (4, 3), (3, 3)})
    try:
        p = _hunt([A]); _open_field(p, [(3, 5, "strong")], [(3, 2, 1, False)])
        news = _play(p, {A: ["move", "n"]})
        assert any("moved back." in n and "still" not in n for n in news) and "All rings" not in app._tm_hint(p), news
    finally:
        WALLS = frozenset()
    # the Runner's promise: the second step scares nobody, the first is the player's own choice
    assert "second step" in app.TEAM_ROLES["runner"][2]
    # nobody moved: an animal that eats never walks into a hunter's arms and is then "scared"
    for seed in range(150):
        rng = random.Random(seed)
        p = _hunt([A]); _open_field(p, [(3, 6, "strong")], [(3, 3, 1, False), (5, 3, 1, False)])
        for _ in range(6):
            p["still"] = 0            # this is about the animals, not about "Stay three times"
            assert not _play(p, {A: ["stay"]}, rng) and all(a["mood"] == "calm" for a in p["st"]["animals"]), seed


def test_no_two_animals_of_one_name_on_a_field():
    tr._reset()
    for biome, _ in app.BIOME_LEVELS:
        for seed in range(12):
            names = [a["name"] for a in _hunt([A, B, C, D], field=seed % 3, region=biome, seed=seed)["st"]["animals"]]
            assert len(set(names)) == len(names), (biome, names)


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


def test_fire_now_names_everybody_who_can_and_nobody_who_pressed():
    tr._reset()
    p = _hunt([A, B, C])
    # a two-ring animal that all three can hit, and a one-ring animal only C can hit
    _open_field(p, [(2, 6, "quiet"), (1, 6, "quiet"), (5, 6, "quiet")], [(3, 3, 2, False), (6, 3, 1, False), (0, 0, 1, False)])
    H = p["hunters"]
    p["st"]["animals"][1]["name"] = "Skunk"
    hint = app._tm_hint(p)
    assert "Red Fox** and the **Skunk" in hint and "P1, P2 and P3: press" in hint, hint
    H[A]["act"] = ["fire", 1]
    assert "P2 and P3: press" in app._tm_hint(p) and "P1" not in app._tm_hint(p), "who pressed is not asked again"
    H[B]["act"] = ["fire", 1]
    assert app._tm_hint(p).endswith("Skunk**. P3: press **Fire** now!"), "the fox has its two hunters"
    H[C]["act"] = ["fire", 2]
    assert app._tm_hint(p) == ""
    H[A]["act"], H[B]["act"], H[C]["act"] = None, ["move", "w"], ["stay"]
    assert app._tm_hint(p) == "", "the others chose something else: one hunter is not enough"
    p["hunters"][B]["act"] = None
    assert "P1 and P2: press" in app._tm_hint(p)
    lines = [app._tm_plan_line(p, u) for u in (A, C)]
    assert lines[0].startswith(app.emoji('cooldown')) and lines[1].startswith(app.emoji('check_mark')) and "ready" in lines[1]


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
        if m == "near":                                       # nearly perfect: one press in ten is not the team's plan
            m = "team" if x > .10 else "self" if x > .04 else "stay"
        if m == "ok" and x < .40:
            act = _self_act(p, u, rng) if x < .25 else _random_act(p, u, rng) if x < .35 else None
        else:
            act = {"self": lambda: _self_act(p, u, rng), "random": lambda: _random_act(p, u, rng), "stay": lambda: ["stay"], "idle": lambda: None}.get(m, lambda: base.get(u))()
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
        app._tm_bank_field(p)
        got, mx, rounds, caught = got + p["got"], mx + p["max"], rounds + p["rounds"], caught + len(p["caught"])
        big = f == 2 and not any(a["big"] for a in p["st"]["animals"])
    return got / mx, rounds, caught, big, p


def _pay_ratio(modes, n=150, boost=None, round_s=None):
    """Average Explore minutes earned per real minute, by player. Boost: 10% for everybody who played with you, as on a normal day."""
    tot, secs = [0.0] * len(modes), 0.0
    for i in range(n):
        p = _trip(modes, i)[4]
        busy = sum(m != "idle" for m in modes)
        for f in p["fields"]:
            f["secs"] = f["rounds"] * (round_s or (9 if busy > 1 else 4))
            secs += f["secs"]
        secs += 12
        for j, u in enumerate(p["hunters"]):
            b = boost if boost is not None else 10 * min(3, len(app._tm_mates_in(p, u)))
            tot[j] += app._tm_minutes(p, u, b)
    return [t / (secs / 60) for t in tot]


def _score(modes, n=80, **k):
    rows = [_trip(modes, i, **k) for i in range(n)]
    return [statistics.mean(r[j] for r in rows) for j in range(4)]


def test_working_together_beats_everybody_for_themselves():
    tr._reset()
    good, ok, alone, rnd, idle = (_score([m] * 3)[0] for m in ("team", "ok", "self", "random", "idle"))
    assert good > ok + .1 and ok > alone + .05 and alone > rnd and idle == 0, (good, ok, alone, rnd, idle)
    assert .45 <= ok <= .85, ok


def test_no_role_is_a_burden():
    tr._reset()
    base = _score(["ok"] * 3, roles=["quiet", "strong", "trapper", "runner"])[0]
    for r in TOOL:
        s = _score(["ok"] * 3, roles=[r] * 4)[0]
        assert base - .2 < s < base + .2, (r, s, base)


# ── the picture ──────────────────────────────────────────────

def test_everything_on_the_picture_stops_a_shot_and_the_blocker_is_marked():
    """A test player saw a full ring with a "rock" in the line: it was a bush, drawn as a rock. Bushes stop nothing."""
    tr._reset()
    for biome, seeds in gd.TEAM_FIELD_SEEDS.items():
        for seed in seeds:
            p = _hunt([A, B], region=biome)
            p["st"].update(seed=seed)
            s, free = app._tm_snapshot(p), _real_free(seed, biome)
            assert {(x, y) for x in range(7) for y in range(7) if s["cells"][y][x] != "grass"} == ALL_FREE - free, (biome, seed)
            assert not any(v["kind"] == "bush" for v in s["props"].values())
    global WALLS
    WALLS = frozenset({(3, 4)})
    try:
        for x in range(7):
            for y in range(7):
                for a in ALL_FREE - WALLS:
                    if (x, y) not in WALLS and app._ex_dist(x, y, *a) <= 3:
                        stop = app._tm_blocker(ALL_FREE - WALLS, (x, y), a)
                        assert (stop is None) == app._tm_clear(ALL_FREE - WALLS, (x, y), a) and stop in (None, (3, 4))
        p = _hunt([A, B]); _open_field(p, [(3, 6, "strong"), (6, 6, "strong")], [(3, 3, 1, False)])
        p["hunters"][B].update(x=0, y=0, role="strong")
        p["st"]["animals"][0].update(x=3, y=3, need=2)
        s = app._tm_snapshot(p)
        assert s["stops"] == [(3, 4)], s["stops"]
        assert set(s["zone"]) == {(x, y) for x in range(1, 6) for y in range(1, 6)}
        for u in (A, B):
            p["hunters"][u]["role"] = "quiet"
        assert set(app._tm_snapshot(p)["zone"]) == {(x, y) for x in range(2, 5) for y in range(2, 5)}, "only Quiet hunters: one step nearer"
        assert app._tm_snapshot(p)["pup"] == (0, 6) and app._tm_snapshot(_hunt([A]))["pup"] is None
    finally:
        WALLS = frozenset()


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


# ── a pretend Discord ────────────────────────────────────────

class Disc:
    """Records every request. fail(route, kwargs) may return an exception to raise."""
    def __init__(self, fail=None, budget=False, saves=True):
        self.log, self.fail, self.next_id, self.budget = [], fail, 5000, budget

    async def request(self, route, **k):
        await asyncio.sleep(0)
        body = json.loads(k["form"][0]["value"]) if k.get("form") else (k.get("json") or {})
        kind = "eph" if body.get("flags", 0) & 64 or (body.get("data") or {}).get("flags", 0) & 64 else route.method.lower()
        rec = NS(kind=kind, url=route.url, comps=body.get("components") or (body.get("data") or {}).get("components") or [], png=bool(k.get("form")), t=time.time(), body=body)
        self.log.append(rec)
        e = self.fail(rec) if self.fail else None
        if e:
            raise e
        self.next_id += 1
        return {"id": str(self.next_id)}

    def __enter__(self):
        self.keep = {n: getattr(app, n) for n in ("_save_runtime_now", "_tm_budget", "_data_loaded_ok", "_tm_draw", "track_activity")}
        self.http, self.saves, self.active = app.bot.http, 0, []

        async def save():
            self.saves += 1

        async def nobudget(chan):
            return None

        async def draw(snap):
            return b"\x89PNG"

        async def act(uid, source, **k):
            self.active.append((uid, source, k.get("catches"), k.get("biome")))
        app._save_runtime_now, app._data_loaded_ok, app._tm_draw, app.track_activity = save, True, draw, act
        if not self.budget:
            app._tm_budget = nobudget
        app.bot.http = NS(request=self.request)
        for s in (app._teams, app._team_of, app._tm_live, app._tm_locks, app._tm_started, app._tm_edits):
            s.clear()
        return self

    def __exit__(self, *a):
        for pid in list(app._teams):
            app._tm_cancel(pid, "timer", "plan")
        app.bot.http = self.http
        for n, v in self.keep.items():
            setattr(app, n, v)

    def eph(self):
        return [_text(r.comps) for r in self.log if r.kind == "eph"]


def NS(**k):
    import types
    return types.SimpleNamespace(**k)


def _text(comps):
    out = []

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            if n.get("type") == 10:
                out.append(n["content"])
            for v in n.values():
                walk(v)
    walk(comps)
    return "\n".join(out)


def _ix(dc, uid, msg=0, chan=77, guild=55, name=None):
    it = tr.FakeInteraction(uid, "x")
    it.client = NS(http=NS(request=dc.request))
    it.channel_id, it.guild_id, it.application_id, it.token = chan, guild, 1, f"tok{it.id}"
    it.message = NS(id=msg) if msg else None
    it.user.display_name = it.user.name = name or f"Name{uid[-1]}"
    it.response.done = True
    return it


async def _go(dc, uid, **k):
    await app.team_go(_ix(dc, uid, **k), uid)
    p = app._teams.get(app._team_of.get(uid, ""))
    return p


async def _press(dc, p, uid, sub, **k):
    await app._team_component(_ix(dc, uid, msg=p["msg"], **k), ["team", sub, p["id"]])


async def _finish_trip(dc, p, crew):
    """Play until the trip is over (everybody uses the team brain)."""
    for _ in range(80):
        if p["phase"] not in ("plan", "busy"):
            break
        acts = _team_acts(p)
        for u in [u for u in crew if u in app._tm_active(p)]:
            if p["phase"] != "plan" or p["hunters"][u]["act"]:
                continue
            a = acts.get(u) or ["stay"]
            p["hunters"][u]["act"] = a
        if app._tm_ready(p):
            app._tm_step(p)
            await app._tm_push(p)
        else:
            await app._tm_clock(p["id"], p["seq"])


async def _ready(*uids, level=60, tool="Slingshot"):
    await tt._ensure_db()
    for i, u in enumerate(uids):
        _user(u, level=level if isinstance(level, int) else level[i], tool=tool)


# ── one hunter, the end card, pay ────────────────────────────

def test_alone_you_play_a_whole_trip_and_are_paid_once():
    async def go():
        tr._reset()
        await _ready(A)
        with Disc() as dc:
            p = await _go(dc, A)
            assert p["phase"] == "plan" and p["msg"] and p["dog"] and not app._tm_live[p["id"]]["timer"], "no clock alone"
            assert dc.log[0].kind == "post" and dc.log[0].png
            p["field_t0"] -= 40
            before, gems = app.data[A]["money"], app.data[A].get("gems")
            await _press(dc, p, A, "stay")
            assert p["rounds"] == 1 and p["phase"] == "plan"
            _slow(p)
            saves = dc.saves
            await _finish_trip(dc, p, [A])
            assert p["phase"] == "over", p["phase"]
            await asyncio.sleep(0)
            assert dc.saves >= saves + 3, "written down after every field, so a restart can pay it"
            r = p["pay"][A]
            assert r["money"] > 0 and r["xp"] > 0 and r["boost"] == 0
            assert app.data[A]["money"] >= before + r["money"] and app.data[A].get("gems") == gems, "no gems"
            assert app.data[A]["tm_settled"] == [p["id"] + ".1"]
            money = app.data[A]["money"]
            p["phase"] = "pay"
            await app._tm_finish(p)
            assert app.data[A]["money"] == money, "paid once"
            assert app._team_of == {} and dc.active and "Again" in json.dumps(dc.log[-1].comps)
    run(go())


def _slow(p):
    """Every field of this hunt took a normal time (the tests play in no time)."""
    keep = app._tm_bank_field

    def bank(q):
        q["field_t0"] = time.time() - 60
        keep(q)
    if not getattr(app._tm_bank_field, "slow", False):
        bank.slow, bank.keep = True, keep
        app._tm_bank_field = bank


def _fields(played, got=3, mx=3, secs=60, rounds=6, team=True, moved=None):
    """Three equal finished fields. played: {uid: rounds played}."""
    return [{"got": got, "max": mx, "rounds": rounds, "secs": secs, "team": team, "played": dict(played),
             "moved": list(moved if moved is not None else [u for u, n in played.items() if n]),
             "caught": [["Red Fox", list(played), list(played), False]]} for _ in range(3)]


def _paid(uids, fields, region="village", **kw):
    p = _hunt(uids, region=region)
    p.update(fields=fields, phase="pay", **kw)
    app._teams[p["id"]] = p
    return p


def test_pay_table():
    tr._reset()
    p = _paid([A, B], _fields({A: 6, B: 6}))
    full, usual = app.TEAM_PAY[True]
    floor, full = full * app.TEAM_PAY_FLOOR, min(full, app.TEAM_PAY_CEILING[True] * 3)
    assert abs(app._tm_minutes(p, A) - full) < .01
    assert app._tm_boost(p, A) == 20, "one mate, for the first time"
    app.data[A]["tm_mates"] = {B: 3}
    assert app._tm_boost(p, A) == 10
    app.data[A]["tm_day"] = {"d": app.today_utc(), "n": 50}
    assert app._tm_boost(p, A) == 20
    p = _paid([A, B, C, D], _fields({A: 6, B: 6, C: 6, D: 6}))
    assert app._tm_boost(p, A) == 40, "never more than 40"
    assert app._tm_minutes(p, A, 40) <= app.TEAM_PAY_CEILING[True] * 3 + .001
    # idle: no pay, no boost for the others
    p = _paid([A, B], _fields({A: 6}))
    assert app._tm_minutes(p, B) == 0 and app._tm_boost(p, A) == 0
    p = _paid([A, B], _fields({A: 6, B: 6}, moved=[A]))
    assert app._tm_minutes(p, B, 0) == 0 and app._tm_boost(p, A) == 0, "only pressing Stay is not hunting"
    # late: a third
    f = _fields({A: 6, B: 6})
    for x in f[:2]:
        x["played"].pop(B), x["moved"].remove(B)
    p = _paid([A, B], f)
    assert abs(app._tm_minutes(p, B) - full / 3) < .01
    # speed: half the time, half the pay
    p = _paid([A, B], _fields({A: 6, B: 6}, secs=usual / 4))
    assert abs(app._tm_minutes(p, A) - full / 4) < .2
    # catching nothing pays the hunting part, and only to somebody who moved
    p = _paid([A, B], _fields({A: 6, B: 6}, got=0, moved=[A]))
    assert abs(app._tm_minutes(p, A) - floor) < .01 and app._tm_minutes(p, B) == 0


def test_a_trip_gives_at_most_five_levels_and_a_beginner_is_paid_for_what_they_use():
    async def go():
        tr._reset()
        await _ready(A, B, level=[10, 60])
        for u in (A, B):
            app.data[u].update(tool="Bare Hands", owned_tools=["Bare Hands", "Shotgun"], biome="village")
        assert app._tm_hunts_with(A) == ("village", "Bare Hands") and app._tm_hunts_with(B)[1] == "Shotgun"
        rate = app._tm_rates(A)[0]
        app.data[A]["owned_tools"] = ["Bare Hands"]
        assert app._tm_rates(A)[0] == rate, "an owned tool that is not in the hand changes nothing"
        with Disc():
            keep, app._tm_xp_per_min = app._tm_xp_per_min, lambda u: 1e9
            try:
                p = _paid([A, B], _fields({A: 6, B: 6}))
                assert await app._tm_settle(p)
            finally:
                app._tm_xp_per_min = keep
            assert p["pay"][A]["ups"] == 5 and app.data[A]["level"] == 15 and p["pay"][B]["ups"] == 5
    run(go())


def test_pay_is_at_your_own_level_and_follows_explore():
    async def go():
        tr._reset()
        await _ready(A, B, level=[5, 900])
        app.data[B]["owned_tools"] = list(app.TOOLS)            # the Slingshot stays in the hand: pay looks at the best one owned
        with Disc():
            p = _paid([A, B], _fields({A: 6, B: 6}))
            assert await app._tm_settle(p)
            a, b = p["pay"][A], p["pay"][B]
            assert b["money"] > a["money"] * 3 and a["money"] > 0
            rate = app._tm_rates(A)[1]
            keep = app.EXPLORE_REWARD_MULT
            try:
                app.EXPLORE_REWARD_MULT = keep / 2
                app.data[A]["level"], app.data[A]["xp"] = 5, 0
                app.data[A]["tm_mates"], app.data[A]["tm_day"] = {}, {}
                q = _paid([A, B], _fields({A: 6, B: 6}))
                q["trip"] = 2
                assert await app._tm_settle(q)
                if not hasattr(app, "EXPLORE_MONEY_MULT"):
                    assert abs(q["pay"][A]["money"] * 2 - a["money"]) < a["money"] * .02
                assert abs(app._tm_rates(A)[1] * 2 - rate) < rate * .02 + 2
            finally:
                app.EXPLORE_REWARD_MULT = keep
    run(go())


def test_every_catch_counts_for_the_server_goal_and_its_card_is_posted():
    async def go():
        tr._reset()
        await _ready(A, B)
        keep = app._guild_goal_contribute, app.bot.get_guild, app._gw_post, app.asyncio.sleep
        count, posts = {A: 0, B: 0}, []

        async def goal(where, u, n, result=None):
            assert n == 1 and where.guild.id == 55 and where.channel_id == 77 and where.no_press
            count[u] += n

        async def post(chan, comps, *a, **k):
            posts.append(chan)

        async def quick(_s):
            return None
        try:
            app._guild_goal_contribute, app._gw_post = goal, post
            app.bot.get_guild = lambda gid: NS(id=gid)
            p = _paid([A, B], _fields({A: 6, B: 6}))
            p["guild"], p["chan"] = 55, 77
            with Disc():
                assert await app._tm_settle(p)
                await app._tm_activity(p)
            want = {u: sum(u in x[2] for f in p["fields"] if u in f["moved"] for x in f["caught"]) for u in (A, B)}
            assert count == want and sum(want.values()) > 1, (count, want)
            app.asyncio.sleep = quick
            await app._post_later(NS(guild=NS(id=55), channel_id=77, no_press=True), [])
            assert posts == [77]
        finally:
            app._guild_goal_contribute, app.bot.get_guild, app._gw_post, app.asyncio.sleep = keep
    run(go())


def test_a_failed_save_pays_nothing_and_then_once():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc():
            p = _paid([A, B], _fields({A: 6, B: 6}))
            before = {u: app.data[u]["money"] for u in (A, B)}
            keep = app.backend._flush_atomic

            async def broken(*a, **k):
                raise app.backend.SaveFailed("disk full")
            app.backend._flush_atomic = broken
            try:
                await app._tm_finish(p)
            finally:
                app.backend._flush_atomic = keep
            assert p["phase"] == "pay" and not p["pay"] and {u: app.data[u]["money"] for u in (A, B)} == before
            assert not app.data[A].get("tm_settled")
            p["retry"] = 0
            await app.team_task.coro()
            assert p["phase"] == "over" and app.data[A]["money"] > before[A] and app.data[B]["money"] > before[B]
            await asyncio.gather(app._tm_finish(p), app._tm_finish(p))
            assert len(app.data[A]["tm_settled"]) == 1
    run(go())


def test_one_broken_record_does_not_cost_the_others_their_pay():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc():
            p = _paid([A, B], _fields({A: 6, B: 6}))
            app.data[B]["record"] = "broken"
            await app._tm_finish(p)
            assert p["phase"] == "over" and p["pay"][A]["money"] > 0 and B not in p["pay"]
    run(go())


def test_banned_gone_and_reset_players():
    async def go():
        tr._reset()
        await _ready(A, B, C)
        with Disc():
            p = _paid([A, B, C], _fields({A: 6, B: 6, C: 6}))
            app.data[B]["ban"] = {"active": True, "expires_ts": 0, "reason": "x"}
            app.data.pop(C)
            money = app.data[B]["money"]
            await app._tm_finish(p)
            assert set(p["pay"]) == {A} and app.data[B]["money"] == money and C not in app.data
            # a reset during the hunt: paid at the new level, and the marker survives the reset
            await _ready(A, level=900)
            p = _paid([A], _fields({A: 6}, team=False))
            app.data[A]["level"] = 1
            await app._tm_finish(p)
            low = p["pay"][A]["money"]
            app.apply_account_reset(A)
            assert app.data[A]["tm_settled"] and low < app.TEAM_EXPLORE_X * 60 * 1000
            p["phase"] = "pay"
            money = app.data[A]["money"]
            await app._tm_finish(p)
            assert app.data[A]["money"] == money
    run(go())


def test_field_guide_only_for_regions_you_opened():
    async def go():
        tr._reset()
        await _ready(A, B, level=[1, 900])
        app.data[B].update(tool="Void Bow" if "Void Bow" in app.TOOLS else app.data[B]["tool"])
        app.data[B]["owned_tools"] = list(app.TOOLS)
        with Disc() as dc:
            f = _fields({A: 6, B: 6})
            animal = gd.BIOME_ANIMALS["tundra"][0]
            for x in f:
                x["caught"] = [[animal, [A, B], [A, B], False]]
            p = _paid([A, B], f, region="tundra")
            await app._tm_finish(p)
            assert animal not in app.data[A].get("record", {}) and animal in app.data[B]["record"]
            assert p["pay"][A]["money"] > 0
            assert {x[3] for x in dc.active if x[0] == B} == {"tundra"} and "tundra" not in {x[3] for x in dc.active if x[0] == A}
            app.data[B]["profile_show"] = [k for k in app.PROFILE_SECTION_KEYS if k != "wealth"]
            card = _text(app.build_team_end_components(p))
            assert f"{p['pay'][B]['money']:,}" not in card and f"{p['pay'][A]['money']:,}" in card
    run(go())


# ── joining ──────────────────────────────────────────────────

def test_two_who_press_together_end_up_in_one_hunt():
    async def go():
        tr._reset()
        await _ready(A, B, C, D, E)
        with Disc() as dc:
            await asyncio.gather(_go(dc, A), _go(dc, B))
            assert len(app._teams) == 1
            p = next(iter(app._teams.values()))
            assert app._tm_active(p) == [A, B] and p["phase"] == "plan" and p["dog"] is None
            assert p["max"] == sum(app.TEAM_ANIMALS[2][0]) and p["round"] == 1, "nothing was played yet, so the field is made for two"
            assert app._tm_live[p["id"]]["timer"], "with two people the clock runs"
            await asyncio.gather(_go(dc, C), _go(dc, D), _go(dc, C))
            assert [u for u, _ in p["joining"]] == [C, D]
            await _go(dc, E)
            assert len(app._teams) == 2, "the fifth starts another one"
            await _press(dc, p, A, "stay")
            await _press(dc, p, B, "stay")
            assert app._tm_active(p) == [A, B, C, D] and len({(h["x"], h["y"]) for h in p["hunters"].values()}) == 4
            assert app._team_of == {A: p["id"], B: p["id"], C: p["id"], D: p["id"], E: app._team_of[E]}
    run(go())


def test_join_answers():
    async def go():
        tr._reset()
        await _ready(A, B, C)
        with Disc() as dc:
            p = await _go(dc, A)
            await _press(dc, p, A, "join")
            assert "already" in dc.eph()[-1]
            await _press(dc, p, B, "n")
            assert "Press **Join**" in dc.eph()[-1] and B not in p["hunters"]
            p["rounds"] = 1
            await _press(dc, p, B, "join")
            assert "You are in!" in dc.eph()[-1] and "Slingshot" in dc.eph()[-1] and app._tm_active(p) == [A, B]
            p["field"], p["round"] = 2, app.TEAM_ROUNDS[2] - 1
            await _press(dc, p, C, "join")
            assert "next one" in dc.eph()[-1] and C not in p["hunters"] and C not in app._team_of and p["next"][0][0] == C
            await app._team_component(_ix(dc, C, msg=9), ["team", "fire", "tnope"])
            assert "over" in dc.eph()[-1]
    run(go())


def test_the_help_comes_once_and_nothing_else_pops_up_during_a_trip():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _go(dc, A)
            assert dc.eph()[-1].startswith(f"### {app.emoji('bow')} Team Hunt") and app.data[A]["tm_help"]
            await _press(dc, p, B, "join")
            helps = [t for t in dc.eph() if f"### {app.emoji('bow')} Team Hunt" in t]
            assert len(helps) == 2 and "You are in!" in helps[1] and helps[1].count("so you are") == 1
            await _press(dc, p, B, "stop")
            app._tm_started.clear()
            await _go(dc, B, chan=78)
            assert len([t for t in dc.eph() if f"### {app.emoji('bow')} Team Hunt" in t]) == 2, "once per player"
            seen, keep = [], {n: getattr(app, n) for n in ("maybe_notify_inbox", "maybe_notify_daily_theme", "maybe_notify_event_start")}

            async def note(interaction, uid):
                seen.append(uid)
            for n in keep:
                setattr(app, n, note)
            try:
                it = _ix(dc, A, msg=p["msg"])
                it.data["custom_id"] = f"team:stay:{p['id']}"
                await app._common_init(it, auto_defer=False)
                it.data["custom_id"] = f"nav:shop:{A}"
                await app._common_init(it, auto_defer=False)
                assert seen == [], "in a hunt, whatever is pressed"
                await _press(dc, p, A, "stop")
                await app._common_init(it, auto_defer=False)
                assert seen == [A] * 3, "after the hunt they come"
            finally:
                for n, f in keep.items():
                    setattr(app, n, f)
    run(go())


def test_the_cards_say_what_they_mean():
    tr._reset()
    p = _hunt([A, B], roles=["strong", "quiet"])
    card = _text(app.build_team_components(p))
    assert "Shotgun" in card and "than one hunter alone in Explore" in card and "Rocks and trees stop shots" in card
    p.update(fields=_fields({A: 6, B: 6}), phase="over")
    p["fields"][0]["left"] = 2
    p["pay"] = {u: {"money": 5, "xp": 5, "ups": 0, "level": 60, "boost": 0, "new": [], "with": [], "first": [], "caught": 3, "drops": []} for u in (A, B)}
    p["hunters"][A]["shots"], p["hunters"][B]["drove"] = 5, ["Striped Skunk", "P1"]
    end = _text(app.build_team_end_components(p))
    assert "You got **3** animals. **2** got away." in end and "rings" not in end and "hit 3 animals" in end
    assert "helped P1 to get the Striped Skunk" in end, end


def test_travelers_and_fighters_can_not_join():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _go(dc, A)
            app.data[B]["travel"] = {"to": "forest", "arrive_ts": time.time() + 600, "from": "village"}
            await _press(dc, p, B, "join")
            await _go(dc, B)
            assert B not in p["hunters"] and B not in app._team_of and len(app._teams) == 1
            app.data[B]["travel"] = None
            await _press(dc, p, B, "join")
            assert B in p["hunters"]
            app.data[B]["travel"] = {"to": "forest", "arrive_ts": time.time() + 600, "from": "village"}
            await app._tm_clock(p["id"], p["seq"])
            assert p["hunters"][B]["away"], "who travels sits down"
    run(go())


def test_one_person_is_never_in_two_hunts():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _go(dc, A)
            await _go(dc, A)
            assert len(app._teams) == 1 and "already here" in dc.eph()[-1], "a double click"
            await _go(dc, A, chan=78)
            assert len(app._teams) == 1 and "Wait" in dc.eph()[-1]
            app._tm_started.clear()
            p["t0"] = 0
            p["rounds"] = 3
            q = await _go(dc, A, chan=78)
            assert q is not p and p["phase"] == "over" and app._team_of[A] == q["id"], "alone: the old hunt ends and is paid"
            await _press(dc, q, B, "join")
            app._tm_started.clear()
            await _go(dc, A, chan=79)
            assert "waiting for you" in dc.eph()[-1] and app._team_of[A] == q["id"] and len(app._tm_running()) == 1
    run(go())


def test_channel_and_bot_limits():
    async def go():
        tr._reset()
        people = [str(7300 + i) for i in range(14)]
        await _ready(*people)
        with Disc() as dc:
            for u in people[:8]:
                await _go(dc, u)
            assert len(app._teams) == 2 and all(len(x["hunters"]) + len(x["joining"]) == 4 for x in app._teams.values())
            await _go(dc, people[8])
            assert len(app._teams) == 2 and "full" in dc.eph()[-1]
            for i in range(6):
                app._teams[f"tx{i}"] = {**app._tm_new("village", 900 + i), "id": f"tx{i}"}
            await _go(dc, people[8], chan=5)
            assert "Too many" in dc.eph()[-1] and people[8] not in app._team_of
    run(go())


def test_discord_refuses_the_first_message():
    async def go():
        tr._reset()
        await _ready(A)
        with Disc(fail=lambda r: _http(403, 50013) if r.kind == "post" else None) as dc:
            assert await _go(dc, A) is None
            assert not app._teams and not app._team_of and "Try another channel" in dc.eph()[-1]
        # only the picture is refused: the hunt goes on as text
        with Disc(fail=lambda r: _http(413, 40005) if r.png else None) as dc:
            p = await _go(dc, A)
            assert p["phase"] == "plan" and "🟩" in _text([r for r in dc.log if r.kind != "eph"][-1].comps)
            await _press(dc, p, A, "stay")
            assert p["rounds"] == 1 and "🟩" in _text(dc.log[-1].comps)
    run(go())


def _http(status, code):
    import discord
    return discord.HTTPException(NS(status=status, reason="x", headers={}), {"code": code, "message": "x"})


# ── the clock, presses at a bad moment ───────────────────────

def test_the_clock_and_presses_out_of_order():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _go(dc, A)
            await _press(dc, p, B, "join")
            seq = p["seq"]
            await asyncio.gather(_press(dc, p, A, "stay"), _press(dc, p, B, "stay"), app._tm_clock(p["id"], seq))
            assert p["rounds"] == 1, "two last presses and the clock close one round"
            await app._tm_clock(p["id"], seq)
            assert p["rounds"] == 1, "a late clock does nothing"
            # while the picture is on its way an arrow is kept, Fire is not
            p["phase"] = "busy"
            await _press(dc, p, A, "fire")
            assert p["hunters"][A]["act"] is None and "early" not in p["hunters"][A]
            way = next(w for w in "nwes" if app._tm_walkable(p, p["hunters"][A], w))
            await _press(dc, p, A, way)
            assert p["hunters"][A]["early"] == way and p["rounds"] == 1
            app._tm_open_round(p)
            assert p["hunters"][A]["act"] == ["move", way] and p["phase"] == "plan"
    run(go())


def test_ready_is_shown_at_once_and_never_lost():
    async def go():
        tr._reset()
        await _ready(A, B, C)
        with Disc() as dc:
            p = await _go(dc, A)
            await _press(dc, p, B, "join")
            n = len(dc.log)
            await _press(dc, p, A, "stay")
            await asyncio.sleep(app.TEAM_PLAN_QUICK + .15)
            cards = [r for r in dc.log[n:] if r.kind == "patch"]
            assert len(cards) == 1 and "ready" in _text(cards[0].comps) and p["rounds"] == 0
            # no edit is free: it is tried again, not forgotten
            keep, app._tm_used = app._tm_used, lambda chan: app.TEAM_EDITS - 1
            try:
                app._tm_l(p["id"])["plan_ts"] = 0
                app._tm_plan_soon(p)
                await asyncio.sleep(app.TEAM_PLAN_QUICK + .1)
                assert len([r for r in dc.log[n:] if r.kind == "patch"]) == 1 and app._tm_l(p["id"])["plan"]
            finally:
                app._tm_used = keep
            await asyncio.sleep(.6)
            assert len([r for r in dc.log[n:] if r.kind == "patch"]) == 2
    run(go())


def test_a_friend_who_stops_pressing_does_not_hold_the_others_up():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _go(dc, A)
            await _press(dc, p, B, "join")
            clock = lambda: int(_text(app.build_team_components(p)).split("<t:")[1].split(":")[0])
            assert clock() >= p["deadline"] + 2, "the picture is there before the clock on the card is at zero"
            await _press(dc, p, A, "stay")
            assert p["deadline"] - time.time() > app.TEAM_WAIT_S + 2, "one slow round: the friend gets the whole clock"
            await app._tm_clock(p["id"], p["seq"])
            assert p["hunters"][B]["miss"] == 1 and p["rounds"] == 1
            timer = app._tm_live[p["id"]]["timer"]
            await _press(dc, p, A, "stay")
            assert p["deadline"] - time.time() <= app.TEAM_WAIT_S and app._tm_live[p["id"]]["timer"] is not timer and p["rounds"] == 1
            p["deadline"] = time.time() - 9
            assert "<t:" not in _text(app.build_team_components(p)) and "starts now" in _text(app.build_team_components(p)), "never below zero"
            await _press(dc, p, A, "stay")
            assert p["rounds"] == 2 and app._tm_active(p) == [A], "a press after the end of the clock plays the round"
            assert any("sits down" in n for n in p["news"]) and "sits down" in _text(dc.log[-1].comps)
            await _press(dc, p, B, "stay")
            assert "sits down" not in " ".join(p["news"]) and "**Name2** is back." in " ".join(p["news"])
            # said even when a lot happened, and when the field ends in the same round
            p["hunters"][B]["miss"], p["round"] = 1, app.TEAM_ROUNDS[0]
            n = len(p["st"]["animals"])
            p["hunters"][A]["act"], p["hunters"][B]["act"] = ["stay"], None
            app._tm_step(p)
            assert p["field"] == 1 and any("Name2** did not press" in x for x in p["news"]) and any(f"{n} animal" in x and "got away" in x for x in p["news"]), p["news"]
    run(go())


def test_everybody_away_ends_and_pays_after_five_minutes():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _go(dc, A)
            await _press(dc, p, B, "join")
            await _press(dc, p, A, "e" if app._tm_walkable(p, p["hunters"][A], "e") else "n")
            for _ in range(4):
                await app._tm_clock(p["id"], p["seq"])
            assert app._tm_active(p) == [] and not app._tm_live[p["id"]]["timer"] and p["phase"] == "plan"
            await _press(dc, p, A, "stay")
            assert app._tm_active(p) == [A] and p["dog"], "any button brings you back"
            p["touched"] -= 301
            await app.team_task.coro()
            assert p["phase"] == "over" and not app._team_of and "5 minutes" in _text(dc.log[-1].comps)
            p["over_ts"] -= 2000
            await app.team_task.coro()
            assert not app._teams and not app._tm_live
    run(go())


def test_the_message_was_deleted():
    async def go():
        tr._reset()
        await _ready(A)
        with Disc() as dc:
            p = await _go(dc, A)
            p["rounds"], p["got"], p["hunters"][A]["played"], p["hunters"][A]["moved"] = 3, 1, [3, 0, 0], [1, 0, 0]
            p["field_t0"] -= 60
            before = app.data[A]["money"]
            dc.fail = lambda r: _http(404, 10008) if r.kind == "patch" else None
            await _press(dc, p, A, "stay")
            assert p["phase"] == "over" and app.data[A]["money"] > before and not app._team_of
    run(go())


def test_an_old_token_falls_back_to_the_next_address():
    async def go():
        tr._reset()
        await _ready(A)
        with Disc() as dc:
            p = await _go(dc, A)
            dc.fail = lambda r: _http(404, 10015) if "/webhooks/" in r.url and r.kind == "patch" else None
            await _press(dc, p, A, "stay")
            assert p["phase"] == "plan" and p["rounds"] == 1 and f"/channels/77/messages/{p['msg']}" in dc.log[-1].url
            dc.fail = None
            await _press(dc, p, A, "stay")
            assert "@original" in dc.log[-1].url
    run(go())


# ── stop and take pay ────────────────────────────────────────

async def _running_pair(dc, rounds=4):
    """A and B in field 2, field 1 is done, `rounds` rounds of field 2 are played."""
    p = await _go(dc, A)
    await _press(dc, p, B, "join")
    p.update(field=1, fields=_fields({A: 6, B: 6})[:1])
    app._tm_new_field(p, random.Random(1))
    p.update(rounds=rounds, round=rounds + 1, got=1, caught=[["Red Fox", [A], [A, B], False]])
    p["field_t0"] = time.time() - 35
    for u in (A, B):
        p["hunters"][u].update(played=[6, rounds, 0], moved=[1, 1, 0])
    return p


def test_stop_and_take_pay_pays_once_and_the_others_go_on():
    async def go():
        tr._reset()
        await _ready(A, B, C)
        with Disc() as dc:
            p = await _running_pair(dc)
            want = app._tm_money_now(p, A)
            card = _text(app.build_team_components(p))
            assert want > 0 and f"◈ {app._short_num(want)} if you stop now" in card and "Stop and take pay" in json.dumps(app.build_team_components(p))
            before = {u: app.data[u]["money"] for u in (A, B)}
            await asyncio.gather(*[_press(dc, p, A, "stop") for _ in range(3)])
            got = p["pay"][A]
            assert abs(got["money"] - want) <= want * .02 and app.data[A]["money"] >= before[A] + got["money"]
            assert app.data[A]["tm_settled"] == [app._tm_key(p)] and app.data[B]["money"] == before[B]
            assert any("You stopped" in t for t in dc.eph()) and any("already" in t for t in dc.eph())
            assert app._tm_active(p) == [B] and p["dog"] and p["phase"] == "plan" and A not in app._team_of
            assert "took the pay and left" in _text(dc.log[-1].comps)
            # no way back into this trip: only into the next one
            money = app.data[A]["money"]
            await _press(dc, p, A, "fire")
            assert "Join" in dc.eph()[-1] and app._tm_active(p) == [B]
            await _press(dc, p, A, "join")
            assert app._tm_active(p) == [B] and p["next"] == [[A, "Name1"]]
            await _finish_trip(dc, p, [B])
            assert p["phase"] == "over" and app.data[A]["money"] == money and p["pay"][B]["money"] > 0, "the end pays only B"
            assert len(app.data[A]["tm_settled"]) == 1
            # a restart from the state before the end pays A nothing again
            await _press(dc, p, B, "again")
            assert p["seats"] == {A: "Name1"} and p["trip"] == 2
            await _press(dc, p, A, "stay")
            assert A in app._tm_active(p) and not p["hunters"][A].get("out")
    run(go())


def test_the_last_one_who_stops_ends_the_trip():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _running_pair(dc)
            app._tm_sit(p, B)
            await _press(dc, p, A, "stop")
            assert p["phase"] == "over" and set(p["pay"]) == {A, B} and "Again" in json.dumps(dc.log[-1].comps), "who sat down is paid too"
            q = [app.data[u]["money"] for u in (A, B)]
            await app._tm_finish(p)
            assert q == [app.data[u]["money"] for u in (A, B)]
            # somebody was about to walk in: the hunt goes on with them
            app._teams.clear(), app._team_of.clear(), app._tm_started.clear()
            p = await _go(dc, A)
            p["rounds"] = 1
            p["joining"].append([B, "Bo"])
            app._team_of[B] = p["id"]
            await _press(dc, p, A, "stop")
            assert app._tm_active(p) == [B] and p["phase"] == "plan" and "no pay" in dc.eph()[-1]
    run(go())


def test_stop_when_the_save_fails_is_paid_at_the_end():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _running_pair(dc)
            before, keep = app.data[A]["money"], app.backend._flush_atomic

            async def broken(*a, **k):
                raise app.backend.SaveFailed("disk full")
            app.backend._flush_atomic = broken
            try:
                await _press(dc, p, A, "stop")
            finally:
                app.backend._flush_atomic = keep
            assert app.data[A]["money"] == before and "when the hunt ends" in dc.eph()[-1] and app._tm_active(p) == [B]
            await _press(dc, p, B, "stop")
            assert p["phase"] == "over" and app.data[A]["money"] > before and app.data[A]["tm_settled"] == [app._tm_key(p)]
    run(go())


# ── again, restart ───────────────────────────────────────────

def test_again_keeps_the_places_and_the_animal_that_got_away():
    async def go():
        tr._reset()
        await _ready(A, B, C, D, E)
        with Disc() as dc:
            p = await _go(dc, A)
            await _press(dc, p, B, "join")
            old = p["msg"]
            p.update(field=2, fields=_fields({A: 6, B: 6}))
            app._tm_new_field(p)
            big = p["st"]["animals"][-1]["name"]
            app._tm_over(p)
            await app._tm_finish(p)
            assert p["rival"] == big and "got away" in _text(dc.log[-1].comps) and "Again" in json.dumps(dc.log[-1].comps)
            assert p["pay"][A]["first"] == [B] and "first one" in _text(dc.log[-1].comps)
            await asyncio.gather(_press(dc, p, A, "again"), _press(dc, p, B, "again"))
            assert p["trip"] == 2 and p["msg"] != old and set(app._tm_active(p)) == {A, B} and p["phase"] == "plan"
            assert any(r.kind == "patch" and "Again" not in json.dumps(r.comps) and "got away" in _text(r.comps) for r in dc.log), "the old card has no button"
            assert len(app._teams) == 1
            # places: two more may come, not three
            app._tm_sit(p, B)
            p["seats"] = {}
            assert app._tm_places(p, C) == 3
            p["seats"] = {B: "Name2"}
            assert app._tm_places(p, C) == 2 and app._tm_places(p, B) == 3
            app._tm_enter(p, B, "Name2")
            p["field"] = 2
            app._tm_new_field(p)
            assert p["st"]["animals"][-1]["name"] == big and p["st"]["animals"][-1]["big"]
            p.update(fields=_fields({A: 6, B: 6}))
            money = app.data[A]["money"]
            app._tm_over(p)
            await app._tm_finish(p)
            assert app.data[A]["money"] > money and app.data[A]["tm_mates"] == {B: 2} and len(app.data[A]["tm_settled"]) == 2
            assert "**2** hunts together" in _text(app.build_team_end_components(p))
    run(go())


def test_alone_again_stays_in_the_same_message():
    async def go():
        tr._reset()
        await _ready(A)
        with Disc() as dc:
            p = await _go(dc, A)
            p.update(field=2, fields=_fields({A: 6}, team=False))
            app._tm_over(p)
            await app._tm_finish(p)
            msg, posts = p["msg"], sum(r.kind == "post" for r in dc.log)
            await _press(dc, p, A, "again")
            assert p["msg"] == msg and sum(r.kind == "post" for r in dc.log) == posts and p["trip"] == 2 and p["phase"] == "plan" and p["field"] == 0
    run(go())


def test_a_restart_pays_finished_fields_once():
    async def go():
        tr._reset()
        await _ready(A, B)
        with Disc() as dc:
            p = await _go(dc, A)
            await _press(dc, p, B, "join")
            p.update(field=1, fields=_fields({A: 6, B: 6})[:1])
            app._tm_new_field(p)
            raw = json.loads(json.dumps(app._encode_runtime_state()["teams"]))
            for s in (app._teams, app._team_of, app._tm_live, app._tm_locks):
                s.clear()
            app._tm_load(json.loads(json.dumps(raw)))
            app._tm_load({"bad": 1, "worse": {"phase": "plan"}})
            before = app.data[A]["money"]
            await app.teams_recover()
            q = app._teams[p["id"]]
            assert q["phase"] == "over" and app.data[A]["money"] > before and "bot restarted" in _text(dc.log[-1].comps)
            assert "/channels/77/messages/" in dc.log[-1].url
            # the bot died after paying but before writing the file: the old file pays nobody twice
            money = app.data[A]["money"]
            app._teams.clear()
            app._tm_load(raw)
            await app.teams_recover()
            assert app.data[A]["money"] == money
            assert "teams" in app._encode_runtime_state() and app._encode_runtime_state()["teams"] == {}
            await _press(dc, app._teams[p["id"]], A, "again")
            assert app._team_of[A] == p["id"]
    run(go())


# ── the ways in ──────────────────────────────────────────────

def test_buttons_command_and_switch():
    async def go():
        tr._reset()
        await _ready(A, B)
        has = lambda comps: json.dumps(comps).count('"team:go"')
        cards = lambda: [app.build_menu_components(A, "Ann"), app.build_menu_topic_components(A, "friends"),
                         app.build_explore_components(A, image=False)]
        assert [has(c) for c in cards()] == [1, 1, 1]
        res = app.run_hunt(A)
        if res.get("ok") and res.get("catches"):
            assert has(app.build_hunt_components(A, res)) == 1
        assert app._team_btns([1] * 5) == []
        assert any(c.name == "team" for c in app.bot.tree.get_commands())
        assert any("team" in names for _t, _i, names in app.HELP_CATEGORIES)
        with Disc() as dc:
            it = _ix(dc, A)
            it.data["custom_id"] = "team:go"
            await app._dispatch_component_inner(it)
            assert len(app._teams) == 1, "the button works through the real dispatcher"
            p = next(iter(app._teams.values()))
            it = _ix(dc, B, msg=p["msg"])
            it.data["custom_id"] = f"team:join:{p['id']}"
            await app._dispatch_component_inner(it)
            assert app._tm_active(p) == [A, B]
            app.FEATURE_TEAM_HUNT = False
            try:
                assert [has(c) for c in cards()] == [0, 0, 0]
                await app._team_component(_ix(dc, C), ["team", "go"])
                assert "closed" in dc.eph()[-1] and len(app._teams) == 1
            finally:
                app.FEATURE_TEAM_HUNT = True
    run(go())


def test_a_brand_new_player_can_join_and_still_gets_the_tutorial():
    async def go():
        tr._reset()
        await _ready(A)
        with Disc() as dc:
            p = await _go(dc, A)
            app.data.pop("7199", None)
            it = _ix(dc, "7199", msg=p["msg"])
            it.data["custom_id"] = f"team:join:{p['id']}"
            await app._dispatch_component_inner(it)
            assert "7199" in app._tm_active(p) or "verif" in " ".join(dc.eph()).lower()
            assert app.onboarding_active("7199") or not (app.data["7199"].get("onboarding") or {}).get("completed")
    run(go())


# ── Discord's limits ─────────────────────────────────────────

def _check_card(comps):
    n, chars = 0, 0

    def walk(x):
        nonlocal n, chars
        if isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            if "type" in x and x.get("type") != "x":
                n += isinstance(x["type"], int)
                chars += len(x.get("content", "")) if x["type"] == 10 else 0
                if x["type"] == 1:
                    assert 1 <= len(x["components"]) <= 5
            for v in x.values():
                walk(v)
    walk(comps)
    assert n <= 40 and chars <= 4000, (n, chars)
    assert "—" not in _text(comps) and "(s)" not in _text(comps)


def test_cards_fit_with_four_long_names():
    async def go():
        tr._reset()
        await _ready(A, B, C, D)
        with Disc():
            p = _hunt([A, B, C, D], field=2)
            for u in p["hunters"]:
                p["hunters"][u]["name"] = app._tm_name("*_`<@123>[x](http://a.b) " + "W" * 60)
                assert len(p["hunters"][u]["name"]) < 50 and "<@" not in p["hunters"][u]["name"]
            p["news"] = ["x" * 300] * 4
            p["joining"] = [["1", "W" * 20]] * 3
            for image in (True, False):
                _check_card(app.build_team_components(p, image))
            f = _fields({A: 6, B: 6, C: 6, D: 6})
            for x in f:
                x["caught"] = [[a, [A], [A, B, C, D], False] for a in gd.BIOME_ANIMALS["village"][:5]]
            p.update(fields=f, phase="pay")
            app._teams[p["id"]] = p
            await app._tm_finish(p)
            for image in (True, False):
                _check_card(app.build_team_end_components(p, image))
            for u in (A, B, C, D):
                assert len(app._tm_help_text(u)) < 2500
    run(go())


class _VirtualLoop(asyncio.SelectorEventLoop):
    """An event loop whose clock jumps instead of waiting."""
    def __init__(self):
        super().__init__()
        self.now = 1000.0
        real = self._selector.select

        def select(timeout=None):
            if timeout:
                self.now += timeout
            return real(0)
        self._selector.select = select

    def time(self):
        return self.now


def _edit_rate(uids_per_hunt, press_gap, seconds=240):
    """People press as fast as press_gap allows. Returns (most edits in any 5 s in the channel, edits, rounds, slowest answer)."""
    loop, keep_time = _VirtualLoop(), time.time
    base = keep_time()
    app.time.time = lambda: base + loop.now
    keep_settle, keep_act = app._tm_settle, app._tm_activity
    rng = random.Random(3)

    async def no(p):
        return True
    app._tm_settle = app._tm_activity = no

    async def go():
        with Disc(budget=True) as dc:
            async def slow(snap):
                await asyncio.sleep(.35)                     # a Pi drawing
                return b"\x89PNG"
            app._tm_draw = slow
            fast = dc.request

            async def request(route, **k):
                r = await fast(route, **k)
                await asyncio.sleep(.25)                    # the way to Discord and back
                return r
            app.bot.http = NS(request=request)
            hunts = []
            for i, uids in enumerate(uids_per_hunt):
                p = app._tm_new("village", 77, 55)
                app._teams[p["id"]] = p
                app._tm_start_trip(p, uids[0], "A")
                for u in uids[1:]:
                    app._team_of[u] = p["id"]
                    app._tm_enter(p, u, "B")
                app._tm_new_field(p)
                assert await app._tm_first_send(_ix(dc, uids[0]), p)
                hunts.append(p)

            async def player(p, u):
                while loop.now < 1000 + seconds:
                    await asyncio.sleep(press_gap * rng.uniform(.6, 1.4))
                    if p["phase"] == "over":
                        await _press(dc, p, u, "again")
                    else:
                        await _press(dc, p, u, rng.choice(["n", "s", "w", "e", "fire", "stay"]))
            await asyncio.gather(*[player(p, u) for p, uids in zip(hunts, uids_per_hunt) for u in uids])
            ts = [r.t for r in dc.log if r.kind != "eph"]
            worst = max(sum(t <= x < t + 5 for x in ts) for t in ts)
            assert all(r.png for r in dc.log if r.kind == "patch" and "team:fire" in json.dumps(r.comps)), "picture and text always go together"
            return worst, len(ts), sum(p["seq"] for p in hunts)
    try:
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(go())
    finally:
        app.time.time, app._tm_settle, app._tm_activity = keep_time, keep_settle, keep_act
        asyncio.set_event_loop(_loop)
        loop.close()


def test_never_more_than_four_edits_in_five_seconds():
    tr._reset()
    for u in (A, B, C, D, E, "7106", "7107", "7108"):
        _user(u)
    for hunts, gap in (([[A, B, C, D]], .4), ([[A, B, C, D], [E, "7106", "7107", "7108"]], .4), ([[A]], .3), ([[A, B]], 4)):
        worst, n, seqs = _edit_rate(hunts, gap)
        print(f"       {[len(h) for h in hunts]} hunters, a press every {gap} s: at most {worst} edits in 5 s, {n} in 4 minutes")
        assert worst <= app.TEAM_EDITS and n > 20, (hunts, worst, n)


def test_normal_teams_earn_a_little_more_than_alone():
    tr._reset()
    for n in (2, 3, 4):
        x = _pay_ratio(["ok"] * n, 80)[0]
        assert 1.0 <= x <= 1.25, (n, x)
    assert .88 <= _pay_ratio(["ok"], 80)[0] <= 1.02
    for boost in (None, 40):
        assert 1.25 <= _pay_ratio(["team"] * 4, 60, boost=boost)[0] <= 1.5
        assert _pay_ratio(["team"] * 2, 60, boost=boost, round_s=4)[0] <= 1.5, "fast rounds do not pay more"
    x = _pay_ratio(["ok", "idle", "idle"], 60)
    assert x[1] == x[2] == 0 and x[0] < .95, x


def _print_sim():
    tr._reset()
    for name, modes in (("alone + dog, good", ["team"]), ("alone + dog, normal", ["ok"]), ("2 normal", ["ok"] * 2), ("3 normal", ["ok"] * 3), ("4 normal", ["ok"] * 4),
                        ("2 who talk", ["team"] * 2), ("3 who talk", ["team"] * 3), ("4 who talk", ["team"] * 4), ("3 ignore each other", ["self"] * 3), ("3 at random", ["random"] * 3),
                        ("1 plays, 1 idle", ["ok", "idle"]), ("1 plays, 3 idle", ["ok", "idle", "idle", "idle"])):
        s, r, c, b = _score(modes, 150)
        print(f"  {name:22} score {s:.0%}  rounds {r:.1f}  caught {c:.1f}  big one {b:.0%}", flush=True)
    print("  pay, in minutes of solo Explore per real minute (9 s a round with friends, 4 s alone, 12 s between trips):")
    for name, modes in (("alone + dog", ["ok"]), ("2 normal", ["ok"] * 2), ("3 normal", ["ok"] * 3), ("4 normal", ["ok"] * 4), ("3 who talk", ["team"] * 3),
                        ("2 nearly perfect", ["near"] * 2), ("3 nearly perfect", ["near"] * 3), ("4 nearly perfect", ["near"] * 4), ("4 who talk, +40%", ["team"] * 4), ("3 ignore each other", ["self"] * 3), ("3 at random", ["random"] * 3),
                        ("1 plays, 3 idle", ["ok", "idle", "idle", "idle"]), ("2 perfect accounts", ["team"] * 2)):
        x = _pay_ratio(modes, boost=40 if "40" in name else None)
        print(f"  {name:22} " + "  ".join(f"{v:.2f}x" for v in x[:2]) + ("  (first player, second player)" if len(x) > 1 else ""), flush=True)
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
                print("".join(traceback.format_tb(e.__traceback__)[-3:]), flush=True)
    print(f"\n{'ALL PASSED' if not failed else str(failed) + ' FAILED'}", flush=True)
    os._exit(1 if failed else 0)
