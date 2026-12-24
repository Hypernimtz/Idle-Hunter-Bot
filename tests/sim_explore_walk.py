"""How much of Explore is empty walking, and what does a minute pay? (a tool, not a test) Run from the repo root:
    python tests/sim_explore_walk.py      (env: TOOLS=a,b  SECONDS, RUNS, LEVELS, T_ACT, WEATHER=ambient|clear, STEP=1: only single steps)
A sensible player who knows only what the screen shows: goes to an animal in view, else follows a clue, else the "tracks go"
line, else keeps going one way. Every press costs T_ACT seconds; a shot also waits for the reload. A press is EMPTY when no
animal was on screen before it. Fights are skipped in both modes (a fight is rare and pays on top)."""
import os, random, statistics, sys, asyncio
sys.path.insert(0, "tests"); sys.path.insert(0, ".")
import test_explore as te
app, gd = te.app, te.gd
asyncio.set_event_loop(asyncio.new_event_loop())
app.tick_verify = lambda uid: None
app.analytics = lambda *a, **k: None
te.run(te.td.tt._ensure_db())
T_ACT = float(os.environ.get("T_ACT", "2.0"))
SECONDS, RUNS = int(os.environ.get("SECONDS", "1800")), int(os.environ.get("RUNS", "8"))
WEATHER = os.environ.get("WEATHER", "ambient")
SETUPS = {10: ("forest", "Spear"), 50: ("small_desert", "Longbow"), 320: ("swamp", "Shotgun"), 940: ("celestial_peaks", "Cosmic RPG")}
LEVELS = [int(x) for x in os.environ.get("LEVELS", "10,50,320,940").split(",")]
if os.environ.get("TOOLS"):                      # compare tools instead: every one of them in the first region
    SETUPS = {200 + i: ("village", t) for i, t in enumerate(os.environ["TOOLS"].split(","))}
    LEVELS = list(SETUPS)
walk = app.explore_move if os.environ.get("STEP") or not hasattr(app, "explore_walk") else app.explore_walk
BACK = {"n": "s", "s": "n", "e": "w", "w": "e"}


def ground_ok(st, x, y):
    p = app._ex_prop(st, x, y)
    return app._ex_animal_safe(st, x, y) and not (p and p["eff"] in ("damage", "push_back"))


def setup(level):
    biome, tool = SETUPS[level]
    if not gd.can_hunt_biome(tool, biome):
        tool = min((t for t in gd.TOOLS if gd.can_hunt_biome(t, biome)), key=gd.get_tool_tier)
    d = te._fresh(tool=tool, owned_tools=[tool], level=level)
    d["biome"], d["vehicle"], d["hunt_cd"] = biome, "None", 0
    if gd.tool_needs_ammo(tool):
        a = gd.get_ammo_for_tool(tool)[0]
        d["ammo_inv"], d["equipped_ammo"] = {a: 10 ** 6}, a
    return d, biome, tool


def calm(d):
    for k in ("fight", "_boss", "tracking"):
        d[k] = None
    d["health"]["hp"], d["level"], d["xp"] = 10 ** 5, d["_lv"], 0
    d["inv"].clear()


def path_key(st, goals):
    start, prev, q = (st["x"], st["y"]), {}, [(st["x"], st["y"])]
    prev[start] = None
    for cur in q:
        for k, (dx, dy) in app._EX_DIRS.items():
            n = (cur[0] + dx, cur[1] + dy)
            if n in prev or not app._ex_walkable(st, *n) or app._ex_animal_at(st, *n) or not ground_ok(st, *n):
                continue
            prev[n] = prev[cur] or k
            if n in goals:
                return prev[n]
            q.append(n)
    return None


def explore(level):
    d, biome, tool = setup(level)
    d["_lv"], d["health"]["max_hp"] = level, 10 ** 5
    gems0, money0 = d.get("gems", 0), d["money"]
    reach, table = gd.shape_reach(tool), app.EXPLORE_AMBIENT_WEATHER[biome]
    t = last = -99.0
    t, money, xp, press, empty, catches, head, trips = 0.0, 0, 0, 0, 0, 0, "s", 0
    while t < SECONDS:
        calm(d)
        st = app._ex_state(te.U)
        if app._ex_over(st):
            app.explore_new(te.U)
            trips += 1
            app._ex_weather_force = "clear" if WEATHER == "clear" else random.choices([k for k, _ in table], [w for _, w in table])[0]
            t += T_ACT; press += 1; empty += 1; head = "s"
            continue
        press += 1
        vis = app._ex_visible(st)
        empty += not vis
        if app._ex_target(st, tool) is not None:
            t += max(0.0, last + 3 - t)
            d["hunt_cd"] = 0
            res = app.explore_fire(te.U).get("result") or {}
            last = t
            t += T_ACT
            for c in res.get("catches", []):
                money += c["sell_value"]; xp += c["xp_earned"]; catches += 1
            continue
        t += T_ACT
        cand = vis or [a for a in st["animals"] if a["clue"] > 0]
        key = None
        if cand:
            ground = app._ex_reach(st)
            near = min(cand, key=lambda a: app._ex_dist(a["x"], a["y"], st["x"], st["y"]))
            key = path_key(st, {p for p in ground if (near["x"] - p[0], near["y"] - p[1]) in reach})
        elif hasattr(app, "_ex_tracks_dir"):
            key = app._ex_tracks_dir(st)
        if key is None:
            ok = [k for k, (dx, dy) in app._EX_DIRS.items() if app._ex_walkable(st, st["x"] + dx, st["y"] + dy)
                  and ground_ok(st, st["x"] + dx, st["y"] + dy) and not app._ex_animal_at(st, st["x"] + dx, st["y"] + dy)]
            key = head if head in ok else random.choice([k for k in ok if k != BACK[head]] or ok or ["wait"])
        head = key if key != "wait" else head
        walk(te.U, key)
    mat = [n / t * 3600 for n in (sum(d.get("crate_inv", {}).values()), sum(v for v in d.get("shards", {}).values()), d["gems"] - gems0, d["money"] - money0)]
    return money / t * 60, xp / t * 60, empty / press, catches / t * 60, press / max(1, trips), *mat


def quick(level):
    d, biome, tool = setup(level)
    d["_lv"], d["health"]["max_hp"] = level, 10 ** 5
    t = money = xp = 0
    while t < SECONDS:
        calm(d)
        d["hunt_cd"] = 0
        res = app.run_hunt(te.U)
        t += 3.5
        for c in res.get("catches", []):
            money += c["sell_value"]; xp += c["xp_earned"]
    return money / t * 60, xp / t * 60


def mean(f, level):
    rows = []
    for i in range(RUNS):
        random.seed(100 + i)
        rows.append(f(level))
    return [statistics.mean(c) for c in zip(*rows)]


print(f"MONEY x{app.EXPLORE_MONEY_MULT}  XP x{app.EXPLORE_REWARD_MULT}  weather {WEATHER}")
tot = []
for lv in LEVELS:
    q, x = mean(quick, lv), mean(explore, lv)
    tot.append((x[0] / q[0], x[1] / q[1], x[2], x[3], x[5], x[6]))
    print(f"level {lv:>3} {SETUPS[lv][1 if os.environ.get("TOOLS") else 0]:16} empty {x[2]:.0%}  catches/min {x[3]:.2f}  presses/trip {x[4]:.0f}  money {x[0]:,.0f}/min = x{x[0] / q[0]:.2f} quick  XP x{x[1] / q[1]:.2f}"
          f"  | an hour: {x[5]:.0f} crates, {x[6]:.0f} shards, {x[7]:.0f} gems, {x[8] / 60 / x[0]:.1%} found money", flush=True)
m = [statistics.mean(c) for c in zip(*tot)]
print(f"all: money x{m[0]:.2f}  XP x{m[1]:.2f}  empty {m[2]:.0%}  catches/min {m[3]:.2f}  crates/h {m[4]:.0f}  shards/h {m[5]:.0f}", flush=True)
os._exit(0)
