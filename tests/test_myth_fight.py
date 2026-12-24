"""
Mythic boss fights: the creature shows its next move and the best answer changes with it.
Pressing one button over and over must mostly lose, reading the panel must mostly win, and a
double click, an old message or a restart in the middle of a fight must never cost anything.

Runs without pytest:  python tests/test_myth_fight.py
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
os.environ.setdefault("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "ih_mythfight_pytest.db"))
try:
    os.remove(os.environ["SQLITE_PATH"])
except OSError:
    pass

import discord.ext.commands as _c  # noqa: E402
_c.Bot.run = lambda *a, **k: None

import _isolate  # noqa: E402,F401  (own folder and DB, no network; must come before app)
import app          # noqa: E402
import backend      # noqa: E402


async def _ensure_db():
    # Ask the backend, not a flag of this module: several test modules share one process, and a second
    # init_databases() drops the first connection unclosed, whose thread then keeps Python from exiting.
    if backend._pool is None:
        await backend.init_databases()
        app.register_state_refs(app.data, app.tribe_data)


def run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _mk(uid, biome="village", tool="Bare Hands", hp=100, tell="open", creature="Bigfoot", **over):
    app.data.pop(uid, None)
    app.init_user(uid)
    d = app.data[uid]
    d["onboarding"] = {"version": 2, "completed": True, "step": "done", "starter_pack": None}
    d["verify"] = {"needed": False, "time": 10 ** 9, "code": "ABCD"}
    d["level"] = 300
    d["tool"] = tool
    d["health"]["hp"] = hp
    d["health"]["last_regen_ts"] = 2 * 10 ** 10      # no passive regen mid-test
    d.update(over)
    mhp = app._myth_monster_hp(biome)
    d["_boss"] = {"creature": creature, "biome": biome, "eid": "e", "mhp": mhp, "mhp_max": mhp,
                  "turn": 1, "tell": {"m": tell}, "log": []}
    return d


class _Dice:
    """Scripted random.randint: queued answers for the (1,100) percentile rolls, a
    fixed answer for everything else (damage ranges -> their low end)."""
    def __init__(self, percentiles):
        self.q = list(percentiles)
        self.real = random.randint

    def __call__(self, a, b):
        if (a, b) == (1, 100):
            return self.q.pop(0) if self.q else 100
        return a

    def __enter__(self):
        random.randint = self
        return self

    def __exit__(self, *e):
        random.randint = self.real


def _turn(uid, action):
    async def go():
        async with app.user_transaction(uid):
            return app.myth_fight_turn(uid, action)
    return run(go())


def _hit(uid, action, tell, land=True, **kw):
    """One round against a known move. Returns (HP you lost, HP it lost, d)."""
    d = _mk(uid, tell=tell, **kw)
    d["_boss"]["mhp"] = d["_boss"]["mhp_max"] = 5000
    hp0 = d["health"]["hp"]
    with _Dice([1 if land else 100]):
        _turn(uid, action)
    return hp0 - d["health"]["hp"], 5000 - d["_boss"]["mhp"], d


def test_every_move_has_its_own_best_answer():
    g = app.FIGHT_TELLS
    for tell in g:
        assert g[tell]["best"] in ("attack", "power", "defend", "dodge") and g[tell]["hint"]
    assert len({t["best"] for t in g.values()}) == 4                 # all four buttons are the right one sometimes
    # quick strike: defending costs less than anything else, and hurts it too
    lost = {a: _hit("m1", a, "quick")[0] for a in ("attack", "power", "defend", "dodge")}
    assert min(lost, key=lost.get) == "defend" and _hit("m1", "defend", "quick")[1] > 0
    # crushing blow: a dodge takes nothing and leaves it open; a normal hit trade costs a lot
    took, _, d = _hit("m2", "dodge", "heavy")
    assert took == 0 and d["_boss"]["tell"] == {"m": "open"}
    assert _hit("m2", "attack", "heavy")[0] > 1.5 * _hit("m2", "attack", "quick")[0]
    # guard: attacks bounce off, a power attack breaks it open
    weak, strong = _hit("m3", "attack", "guard")[1], _hit("m3", "power", "guard")[1]
    assert strong > 3 * weak
    assert _hit("m3", "power", "guard")[2]["_boss"]["tell"] == {"m": "open"}
    # open: a normal attack can't miss
    assert _hit("m4", "attack", "open", land=False)[1] > _hit("m4", "attack", "quick")[1]


def test_gathered_power_can_be_interrupted_or_braced_for():
    d = _hit("c1", "power", "charge")[2]
    assert d["_boss"]["tell"] == {"m": "open"} and "You stopped it" in " ".join(d["_boss"]["log"])
    d = _hit("c1", "power", "charge", land=False)[2]                  # missed: the big one is coming
    assert d["_boss"]["tell"] == {"m": "unleash"} and d["health"]["hp"] == 100
    braced, open_hit = _hit("c2", "defend", "unleash")[0], _hit("c2", "attack", "unleash", hp=100)[0]
    assert open_hit > 3 * braced
    assert _hit("c2", "defend", "unleash")[2]["_boss"]["tell"] == {"m": "open"}


def test_defend_only_heals_a_few_times_per_fight():
    d = _mk("d1", hp=10)
    d["_boss"]["mhp"] = d["_boss"]["mhp_max"] = 5000
    gains = []
    for _ in range(app.FIGHT_REST_HEAL_CAP + 3):
        d["_boss"]["tell"] = {"m": "open"}                            # nothing to block
        before = d["health"]["hp"]
        _turn("d1", "defend")
        gains.append(d["health"]["hp"] - before)
    assert all(g > 0 for g in gains[:app.FIGHT_REST_HEAL_CAP]), gains
    assert all(g == 0 for g in gains[app.FIGHT_REST_HEAL_CAP:]), gains


def test_a_cornered_creature_hits_harder_and_says_so():
    calm = _hit("k1", "attack", "quick")[0]
    d = _mk("k1", tell="quick")
    d["_boss"].update(mhp=2000, mhp_max=5000)
    with _Dice([100]):
        _turn("k1", "attack")
    assert d["_boss"]["cornered"] and "angry" in " ".join(d["_boss"]["log"])
    d["health"]["hp"], d["_boss"]["tell"] = 100, {"m": "quick"}
    with _Dice([100]):
        _turn("k1", "attack")
    assert 100 - d["health"]["hp"] > calm
    assert "ANGRY" in json.dumps(app.build_myth_fight_components("k1"), ensure_ascii=False)


def test_it_never_does_the_same_thing_three_times_running():
    random.seed(2)
    for style in app.FIGHT_STYLES:
        prev = []
        for _ in range(400):
            m = app.fight_next_tell(style, prev, [])["m"]
            assert not (len(prev) >= 2 and prev[-1] == prev[-2] == m), style
            prev.append(m)
    # and it starts avoiding the move your favourite button answers
    n = lambda acts: sum(app.fight_next_tell("swift", [], acts)["m"] == "quick" for _ in range(3000))
    assert n(["defend", "defend"]) < 0.7 * n(["attack", "defend"])


GEARED = [("forest", "Shortbow", "Black Dog"), ("swamp", "Musket", "Bunyip"),
          ("cursed_ruins", "Plasma Caster", "Minotaur"), ("celestial_peaks", "Dragon Cannon", "Dragon")]


def _winrate(policy, biome, tool, creature, n=70):
    atype = app.get_tool_ammo_type(tool)
    ammo = next(a for a, v in app.AMMO.items() if v["ammo_type"] == atype and v["currency"] == "money")
    wins = turns = 0
    for _ in range(n):
        d = _mk("wr", biome=biome, tool=tool, creature=creature, equipped_ammo=ammo, ammo_inv={ammo: 10_000})
        d["_boss"]["tell"] = app.fight_next_tell(app._myth_style(creature), [], [])
        for _ in range(200):
            turns += 1
            out = app.myth_fight_turn("wr", policy(d["_boss"]))
            if out["kind"] != "ongoing":
                break
        wins += out["kind"] == "kill"
    return wins / n, turns / n


def _read(b):
    """What a player who reads the panel presses — three times out of four."""
    if random.random() > 0.75:
        return random.choice(["attack", "power", "defend", "dodge"])
    return "defend" if "alt" in b["tell"] else app.FIGHT_TELLS[b["tell"]["m"]]["best"]


def test_one_button_spam_does_clearly_worse_than_reading_the_panel():
    random.seed(11)
    for spec in GEARED:
        read, turns = _winrate(_read, *spec)
        assert read >= 0.60 and 4 <= turns <= 11, (spec, read, turns)
        for action in ("attack", "power", "defend", "dodge"):
            spam, _ = _winrate(lambda b, a=action: a, *spec, n=40)
            assert spam <= read - 0.25, (spec, action, spam, read)
        assert _winrate(lambda b: "attack", *spec, n=60)[0] <= 0.35, spec


def test_still_hard_when_you_arrive_hurt_or_without_ammo():
    assert _hit("h1", "attack", "quick")[0] > _hit("h1", "attack", "quick", biome="village", tool="Shortbow",
                equipped_ammo="Wooden Arrow", ammo_inv={"Wooden Arrow": 500})[0]      # up close it hurts more
    assert app._myth_monster_hp("celestial_peaks") > 2 * app._myth_monster_hp("village")


def test_a_defeat_shows_the_blow_that_did_it():
    d = _mk("ko1", hp=5, tell="heavy")
    with _Dice([100]):
        out = _turn("ko1", "attack")
    assert out["kind"] == "death" and d["_boss"] is None
    assert "Very hard hit" in json.dumps(app.build_myth_outcome_components("ko1", out), ensure_ascii=False)


def _click(uid, cid):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import test_races as tr
    with tr.Harness() as h:
        run(app._dispatch_component_inner(tr.FakeInteraction(uid, cid)))
    return h


def _fight_buttons(uid):
    return [c["custom_id"] for c in _find(app.build_myth_fight_components(uid), lambda c: c.get("type") == 2)]


def test_a_double_click_or_an_old_message_never_spends_a_second_turn():
    d = _mk("7701", tell="heavy")
    d["_boss"]["mhp"] = d["_boss"]["mhp_max"] = 5000
    cid = next(c for c in _fight_buttons("7701") if ":dodge:" in c)
    h = _click("7701", cid)
    assert d["_boss"]["turn"] == 2 and h.panels
    state = json.dumps(d["_boss"], sort_keys=True)
    h = _click("7701", cid)                                           # the same button again
    assert json.dumps(d["_boss"], sort_keys=True) == state and d["health"]["hp"] == 100
    assert ":e.2:" in json.dumps(h.panels[-1])                        # it just shows the current round
    _click("7701", "hunt:fight:shoot:e:7701")                         # a button from before the rework
    assert json.dumps(d["_boss"], sort_keys=True) == state


def test_a_fight_started_before_the_rework_carries_on_fairly():
    d = _mk("old1", biome="jungle")
    old_max = 200 + 5 * app.BIOME_TOOL_TIER["jungle"]
    d["health"]["hp"] = 63
    d["_boss"] = {"creature": "Manticore", "biome": "jungle", "eid": "z9", "ts": app.time.time(), "mhp": old_max // 2,
                  "mhp_max": old_max, "turn": 6, "fallen": True, "guard": False, "enrage": True, "mdebuff": False,
                  "heals": 2, "log": ["old line"]}
    assert app.player_in_combat("old1")
    b = app._myth_fight_ensure("old1")
    assert b["mhp_max"] == app._myth_monster_hp("jungle") and abs(b["mhp"] / b["mhp_max"] - 0.5) < 0.02
    assert b["tell"] == {"m": "open"} and d["health"]["hp"] == 63 and "fallen" not in b      # the taunt became an opening
    assert ":z9.6:" in json.dumps(app.build_myth_fight_components("old1"))
    before = b["mhp"]
    app._myth_fight_ensure("old1")
    assert b["mhp"] == before                                         # converted once only
    assert _turn("old1", "attack")["kind"] in ("ongoing", "kill")


def test_the_panel_names_the_move_and_the_hint_goes_away_once_learned():
    d = _mk("p1", tell="heavy")
    flat = lambda: json.dumps(app.build_myth_fight_components("p1"), ensure_ascii=False)
    assert "Very hard hit" in flat() and "**Dodge**" in flat() and "STRONG" in flat()
    for _ in range(app.FIGHT_HINTS_UNTIL):
        d["_boss"]["tell"] = {"m": "heavy"}
        _turn("p1", "dodge")
    d["_boss"]["tell"] = {"m": "heavy"}
    assert "Very hard hit" in flat() and "**Dodge**" not in flat()
    # a move that can't be read names both, in a fixed order, so the text doesn't give it away
    texts = []
    for m, alt in (("quick", "heavy"), ("heavy", "quick")):
        d["_boss"]["tell"] = {"m": m, "alt": alt}
        texts.append(app._fight_tell_text("p1", d["_boss"]))
    assert texts[0] == texts[1] and "Quick hit or very hard hit" in texts[0]


def test_panel_stays_inside_discords_limits():
    d = _mk("lim1", owned_tools=list(app.TOOLS), healing_inv={"Bandage": 3})
    for name in app.MYTHIC_CREATURES:
        d["_boss"].update(creature=name, tell={"m": "quick", "alt": "heavy"}, cornered=True, log=["x" * 160] * 6)
        comps = app.build_myth_fight_components("lim1")
        assert len(list(_find(comps, lambda c: "type" in c and c["type"] != 0))) <= 40
        assert sum(len(c["content"]) for c in _find(comps, lambda c: c.get("type") == 10)) < 4000
        assert name in app.CREATURE_FIGHT_STYLE


def _find(o, pred):
    if isinstance(o, dict):
        if pred(o):
            yield o
        for v in o.values():
            yield from _find(v, pred)
    elif isinstance(o, list):
        for v in o:
            yield from _find(v, pred)


def test_fight_and_outcome_panels_show_the_creature_art_top_right():
    d = _mk("art1")
    thumbs = list(_find(app.build_myth_fight_components("art1"), lambda c: c.get("type") == 11))
    assert len(thumbs) == 1 and thumbs[0]["media"]["url"].startswith("https://cdn.discordapp.com/emojis/")
    assert thumbs[0]["media"]["url"].endswith("size=256")
    secs = list(_find(app.build_myth_fight_components("art1"), lambda c: c.get("type") == 9))
    assert secs and secs[0]["accessory"]["type"] == 11
    head = secs[0]["components"][0]["content"]
    assert "BIGFOOT" in head and "ITS HP" in head and "<:" not in head.splitlines()[0]   # art replaces the inline emoji
    for kind in ("kill", "death", "escape"):
        out = {"kind": kind, "creature": "Bigfoot", "bounty": 1, "gems": 1, "xp": 1, "balance": 1, "loss": 1,
               "php": 50, "level_ups": 0, "level": 5, "clean": True, "drop": "", "hp": 40}
        comps = app.build_myth_outcome_components("art1", out)
        assert list(_find(comps, lambda c: c.get("type") == 11)), kind


def test_creature_without_custom_art_keeps_the_plain_layout():
    _mk("art2")
    real = app.creature_emoji
    app.creature_emoji = lambda name: "🔮"
    try:
        comps = app.build_myth_fight_components("art2")
    finally:
        app.creature_emoji = real
    assert not list(_find(comps, lambda c: c.get("type") in (9, 11)))
    assert "🔮 BIGFOOT" in comps[0]["components"][0]["content"]


def test_a_volley_costs_ten_rounds_and_a_fight_is_cheap_next_to_its_payout():
    assert app.FIGHT_SHOOT_AMMO == 10
    d = _mk("am1", biome="forest", tool="Shortbow", equipped_ammo="Wooden Arrow", ammo_inv={"Wooden Arrow": 100})
    d["_boss"]["mhp"] = d["_boss"]["mhp_max"] = 5000
    with _Dice([100, 100, 100]):
        _turn("am1", "attack")
    assert d["ammo_inv"]["Wooden Arrow"] == 90
    _turn("am1", "defend")
    assert d["ammo_inv"]["Wooden Arrow"] == 90                        # only attacks use ammo
    # a whole ~8-volley fight with the priciest money ammo of the weapon a player in that biome would use
    # is a sliver of the bounty at every depth (it used to cost MORE than the bounty)
    tool_for_tier = {t["tier"]: t["ammo_type"] for t in app.TOOLS.values() if t.get("ammo_type") and t["tier"] < 100}
    priciest = {}
    for n, am in app.AMMO.items():
        if am["currency"] == "money":
            priciest[am["ammo_type"]] = max(priciest.get(am["ammo_type"], 0), am["price"])
    for name, c in app.MYTHIC_CREATURES.items():
        tier = max([t for t in tool_for_tier if t <= max(app.BIOME_TOOL_TIER[c["biome"]], 5)] or [5])
        cost = 8 * app.FIGHT_SHOOT_AMMO * priciest[tool_for_tier[tier]]
        assert cost < 0.3 * c["value"] * app.MYTH_REPEAT_VALUE_RANGE[0], (name, cost)


def test_a_kill_pays_better_and_patches_you_up():
    assert app.MYTH_REPEAT_VALUE_RANGE[0] >= 1.5 and app.MYTH_XP_MULT >= 3
    d = _mk("win1", hp=20)
    d["stats"]["myths_killed"] = 3                       # not the first-ever kill
    d["_boss"]["mhp"] = 1                                # one hit finishes it
    with _Dice([1]):                                     # the punch lands
        out = _turn("win1", "punch")
    assert out["kind"] == "kill"
    mx = app.effective_max_hp("win1")
    assert out["healed"] == int(mx * app.MYTH_WIN_HEAL_PCT) and d["health"]["hp"] == 20 + out["healed"]
    assert out["php"] == 20                              # the panel still reports what the fight left you with
    lo, hi = app.myth_repeat_bounty_range("Bigfoot")
    assert lo >= 1.5 * app.MYTHIC_CREATURES["Bigfoot"]["value"] and lo <= out["bounty"] <= hi
    assert out["xp"] == int(app.MYTHIC_CREATURES["Bigfoot"]["xp"] * app.MYTH_XP_MULT)
    assert "You rest after the fight" in json.dumps(app.build_myth_outcome_components("win1", out), ensure_ascii=False)
    # never heals past full
    d2 = _mk("win2", hp=99)
    d2["stats"]["myths_killed"] = 3
    d2["_boss"]["mhp"] = 1
    with _Dice([1]):
        out2 = _turn("win2", "punch")
    assert d2["health"]["hp"] == app.effective_max_hp("win2") and out2["healed"] == 1


def _all_tests():
    return sorted(n for n in globals() if n.startswith("test_"))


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
