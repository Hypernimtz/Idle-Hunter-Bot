"""How the screens look: every command, on a brand-new, a normal and a maxed account, plus the buttons one press deep.

Nothing goes over Discord's limits, no button id is used twice, and no text shows broken leftovers ("None", empty
brackets, icon codes in a label, a heading in the middle of a line, two divider lines in a row).

    python tests/test_display.py
"""
import asyncio
import collections
import copy
import json
import os
import random
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import _isolate                                                    # noqa: F401,E402
import test_races as tr                                            # noqa: E402  (first: it stubs bot.run before importing app)
import app                                                         # noqa: E402
import backend                                                     # noqa: E402
import event_data as ED                                            # noqa: E402
import game_data as gd                                             # noqa: E402

run = tr.run
NEW, MID, MAX = "300000000000000001", "300000000000000002", "300000000000000003"
CLICKS = 900                                                       # button presses per account (keeps this under a minute)
ICON = re.compile(r"<a?:\w+:\d+>")
SKIP = re.compile(r"admin|^gw:|^gwa:|^insp:|maint|cleardm|reset|bug|suggest")


# ── what counts as broken ─────────────────────────────────────
def _walk(n):
    if isinstance(n, list):
        for c in n:
            yield from _walk(c)
    elif isinstance(n, dict):
        if isinstance(n.get("type"), int):
            yield n
        for k in ("components", "accessory", "component"):
            if n.get(k):
                yield from _walk(n[k])


def _text_problems(t):
    out = []
    plain = re.sub(r"<t:\d+(:\w)?>|<[@#][!&]?\d+>|</[^:>]+:\d+>|https?://\S+", "@", ICON.sub("\u25a3", t))
    if not t.strip():
        return ["empty text"]
    body = re.sub(r"```.*?```|`[^`\n]*`", " ", plain, flags=re.S)
    for name, rx in (("python leftovers", r"\bNoneType\b|\bnan\b|\bundefined\b|\b(?:True|False)\b(?! [a-z])"),
                     ("empty brackets", r"\[\]|\{\}|\{[a-z_]+\}|\(\)"),
                     ("raw icon code", r"(?<!\w):[a-z][a-z0-9_]{2,}:"),
                     ("bold with nothing in it", r"(?<!\*)\*{4}(?!\*)"),
                     ("heading in the middle of a line", r"(?m)^(?!-# |#{1,3} ).*\S.*(?:-# |(?<![#\w])#{2,3} )"),
                     ("heading without a space", r"(?m)^(-#[^ \n#]|#{2,3}[^ #\n])"),
                     ("three empty lines", r"\n\n\n\n")):
        m = re.search(rx, body)
        if m:
            out.append(f"{name}: {body[max(0, m.start() - 30):m.end() + 30]!r}")
    for box in re.findall(r"`([^`\n]+)`", re.sub(r"```.*?```", " ", t, flags=re.S)):
        if ICON.search(box) or re.fullmatch(r"\s*(?:[\U0001F000-\U0001FAFF\u2600-\u27BF]\uFE0F?\s*)+", box):
            out.append(f"icon inside a code box: {box[:60]!r}")
    return out


def problems(comps):
    """Everything wrong with one message's components, as short texts."""
    flat = list(_walk(comps))
    texts = [c["content"] for c in flat if c["type"] == 10]
    out = [p for t in texts for p in _text_problems(t)]
    if sum(map(len, texts)) > 4000:
        out.append(f"{sum(map(len, texts))} characters")
    if len(flat) > 40:
        out.append(f"{len(flat)} components")
    ids = collections.Counter(c["custom_id"] for c in flat if c.get("custom_id"))
    out += [f"button id twice: {i}" for i, n in ids.items() if n > 1] + [f"id too long: {i}" for i in ids if len(i) > 100]
    for c in flat:
        kids = c.get("components") or []
        if c["type"] == 17:
            line = [k["type"] == 14 and k.get("divider", True) for k in kids]
            if any(a and b for a, b in zip(line, line[1:])) or (line and (line[0] or line[-1])):
                out.append("divider first, last or doubled")
        elif c["type"] == 1 and not 1 <= len(kids) <= (5 if kids and kids[0]["type"] == 2 else 1):
            out.append(f"row of {len(kids)}")
        elif c["type"] == 9 and not 1 <= len(kids) <= 3:
            out.append("section without text")
        elif c["type"] == 2:
            label = c.get("label") or ""
            if len(label) > 80 or not (label or c.get("emoji")):
                out.append(f"button label {label[:40]!r}")
            if ICON.search(label) or "**" in label or "`" in label:
                out.append(f"code in a button: {label!r}")
        elif c["type"] == 3:
            o = c.get("options") or []
            if not 1 <= len(o) <= 25 or len({x["value"] for x in o}) < len(o):
                out.append(f"menu with {len(o)} options")
            for x in o:
                for f in ("label", "value", "description"):
                    v = x.get(f)
                    if v is not None and (not str(v).strip() or len(str(v)) > 100):
                        out.append(f"menu option {f}: {str(v)[:40]!r}")
                if ICON.search(x["label"] + (x.get("description") or "")) or "**" in x["label"]:
                    out.append(f"code in a menu: {x['label']!r}")
    return out


# ── accounts ──────────────────────────────────────────────────
def _setup():
    tr._reset()
    random.seed(5)
    now = time.time()
    for u, name in ((NEW, "newbie"), (MID, "MidHunter"), (MAX, "W" * 32)):
        tr._mk_user(u)
        d = app.data[u]
        d["username"] = d["_display_name"] = name
        d["onboarding"] = {"version": 2, "completed": True, "step": "done", "starter_pack": None}
        d["hunters_path"] = {"completed": True}
        d["verify"] = {"needed": False, "time": 10 ** 9, "code": "ABCD"}
    tools, ammo = list(gd.TOOLS), list(gd.AMMO)
    app.data[MID].update(level=120, xp=900, money=2_500_000, gems=340, prestige=1, biome=app.BIOME_LEVELS[5][0], owned_tools=tools[:12],
                         tool=tools[11], ammo_inv={a: 300 for a in ammo[:6]}, crate_inv={"Common Crate": 4, "Rare Crate": 1},
                         shards={"common": 12, "rare": 6}, items={k: 2 for k in list(gd.ITEMS)[:5]})
    animals = [a for b in gd.BIOME_ANIMALS.values() for a in b]
    d, big = app.data[MAX], 987_654_321_987_654
    d.update(level=2400, xp=123_456, money=big, gems=1_234_567, prestige=37, total_caught=98_765_432, total_money_earned=big * 9,
             daily_streak=142, best_daily_streak=142, biome=app.BIOME_LEVELS[-1][0], bio="W" * 150, owned_tools=tools,
             tool=max(tools, key=len), ammo_inv={a: 9999 for a in ammo}, owned_vehicles=[v for v in gd.VEHICLES if v != "None"],
             crate_inv={c: 9999 for c in gd.CRATE_TIERS}, items={k: 99 for k in gd.ITEMS}, healing_inv={k: 99 for k in gd.HEALING_ITEMS},
             myth_items={k: 25 for k in gd.MYTH_DROPS}, special_badges=list(gd.SPECIAL_BADGES), inv=[a for a in animals for _ in range(20)],
             badges={k: {"tier": 5, "earned_ts": now} for k in gd.BADGES}, boosts={"luck": 500, "sell": 500, "xp": 500, "crate_luck": 100},
             trophy_active={k: now + 80000 for k in list(gd.TROPHY_EFFECTS)[:3]},
             myth_record={k: {"kills": 25, "first_kill_ts": now - 9e5, "best_hp_left": 90} for k in gd.MYTHIC_CREATURES},
             **{k: {r: 99_999 for r in gd.RARITY_KEYS} for k in ("shards", "crystals", "gemstones")})
    for a in animals:
        d["record"][a] = {"count": 123_456, "best": 987_654_321, "total_earned": big, "tools": {t: 9999 for t in tools[:6]}}
    others = [str(310000000000000000 + i) for i in range(28)]
    for i, u in enumerate(others):
        tr._mk_user(u)
        app.data[u].update(username=f"{i}_" + "W" * 28, level=2000 - i, money=big - i, total_caught=9_000_000 - i)
    app.init_tribe("W" * 32, MAX)
    td = app.tribe_data["W" * 32]
    td.update(level=30, xp=5000, max_members=30, description="W" * 200)
    td["roles"] = {"leader": MAX, "officer": others[:5], "members": others[5:22], "recruits": others[22:]}
    for u in others:
        app.data[u]["tribe"] = "W" * 32
    d["tribe"] = "W" * 32
    app._ensure_tribe_fields(td)


class Phone:
    """Collects every panel the bot sends."""
    def __enter__(self):
        self.keep = {n: getattr(app, n) for n in ("_common_init", "check_everything", "season_fetch_icons", "_ex_fetch_art", "_ex_fetch_sprites", "smart_update_v2",
                                                  "send_v2_followup", "send_ephemeral_v2")}
        self.h = tr.Harness()
        self.h.__enter__()
        self.panels, self.errors, self.crashes = [], [], 0

        async def panel(it, comps, **k):
            it.response.done = True
            self.panels.append(app._clean_components(copy.deepcopy(comps)))

        async def eph(it, text, color=0):
            it.response.done = True
            self.panels.append(app._clean_components([{"type": 17, "accent_color": color, "components": [{"type": 10, "content": text}]}]))

        async def nothing(*a, **k):
            return None

        async def common(it, **k):
            return str(it.user.id)

        async def request(route, **k):
            p = k.get("json") or {}
            for f in k.get("form") or []:
                if f["name"] == "payload_json":
                    p = json.loads(f["value"])
            p = p.get("data") or p
            if p.get("components"):
                self.panels.append(copy.deepcopy(p["components"]))
            return {"id": "1"}
        self.http = app.bot.http
        app.bot.http = type("Http", (), {"request": staticmethod(request)})()
        app.smart_update_v2 = app.send_v2_followup = panel
        app.send_ephemeral_v2, app.check_everything, app._common_init, app.season_fetch_icons = eph, nothing, common, nothing
        app._ex_fetch_art = app._ex_fetch_sprites = nothing
        return self

    def __exit__(self, *a):
        app.bot.http = self.http
        self.h.__exit__(*a)
        for n, f in self.keep.items():
            setattr(app, n, f)

    def it(self, u, cid=None, values=None):
        it = tr.FakeInteraction(u, cid or "x", values)
        it.guild_id = it.channel_id = 1
        it.user.name = it.user.global_name = app.data[u]["username"]

        async def modal(m):
            it.response.done = True
        it.response.send_modal = modal
        it.client = type("Client", (), {"http": app.bot.http})()
        return it

    def take(self, where, bad):
        for p in self.panels:
            for x in problems(p):
                bad.setdefault(re.sub(r"\d{5,}", "#", x), where)
        out, self.panels = self.panels, []
        return out


def _snapshot():
    return copy.deepcopy((dict(app.data), dict(app.tribe_data)))


def _restore(snap):
    for real, new in ((app.data, snap[0]), (app.tribe_data, snap[1])):
        real.clear()
        real.update(copy.deepcopy(new))


def _tour(u):
    """Every command that needs nothing typed, then its buttons and menus. -> (screens seen, what is wrong, crashes)"""
    _setup()
    snap, bad, crashes, screens = _snapshot(), {}, [], 0
    queue, seen, tried = collections.deque(), collections.Counter(), set()

    def collect(panels):
        for n in _walk(panels):
            cid = n.get("custom_id")
            if cid and u in cid and not n.get("disabled") and not SKIP.search(cid):
                kind = re.sub(r"[0-9a-f]{6,}|\d+", "#", cid)
                for v in ([None] if n["type"] == 2 else [o["value"] for o in (n.get("options") or [])[:8]] if n["type"] == 3 else []):
                    if (cid, v) not in tried and seen[kind] < (3 if v is None else 10):
                        tried.add((cid, v))
                        seen[kind] += 1
                        queue.append((cid, v))
    with Phone() as ph:
        for cmd in app.bot.tree.walk_commands():
            if not isinstance(cmd, app.app_commands.Command) or cmd.checks or any(p.required for p in cmd.parameters):
                continue
            _restore(snap)
            try:
                run(asyncio.wait_for(cmd.callback(ph.it(u)), 12))
            except Exception as e:
                crashes.append(f"/{cmd.qualified_name}: {e!r}")
            got = ph.take(f"/{cmd.qualified_name}", bad)
            screens += len(got)
            collect(got)
        left = CLICKS
        while queue and left:
            cid, v = queue.popleft()
            left -= 1
            _restore(snap)
            backend.RateLimiter._hunt_cooldowns.clear()
            try:
                run(asyncio.wait_for(app._dispatch_component(ph.it(u, cid, [v] if v is not None else None)), 12))
            except Exception as e:
                crashes.append(f"{cid} {v}: {e!r}")
            got = ph.take(f"{cid} {v or ''}", bad)
            screens += len(got)
            collect(got)
    return screens, bad, crashes


def _check(u, least):
    keep, app.current_theme = app.current_theme, lambda: ED.DAILY_THEMES[4]       # the same result on every weekday
    try:
        screens, bad, crashes = _tour(u)
    finally:
        app.current_theme = keep
    print(f"       {screens} screens", flush=True)
    assert not crashes, crashes[:5]
    assert not bad, "\n" + "\n".join(f"  {w}: {x}" for x, w in list(bad.items())[:15])
    assert screens >= least, screens


# ── tests ─────────────────────────────────────────────────────
def test_the_checker_finds_broken_panels():
    def one(text, *more):
        return problems([{"type": 17, "components": [{"type": 10, "content": text}, *more]}])
    assert not one("### Shop\n-# Small line · **bold** `/hunt`")
    for t in ("hello -# small", "x `<:gem:123>` y", "` 🏦 ` Bank", "a {name} b", "is True", "##Title", "win **** now", " "):
        assert one(t), t
    btn = {"type": 2, "style": 1, "label": "Go", "custom_id": "a"}
    assert "button id twice: a" in one("x", {"type": 1, "components": [btn, btn]})
    assert one("x", {"type": 14}, {"type": 14}, {"type": 10, "content": "y"}) and one("x", {"type": 14})
    assert one("x", {"type": 1, "components": []}) and one("x" * 4001)


def test_every_command_as_a_new_player():
    _check(NEW, 60)


def test_every_command_as_a_normal_player():
    _check(MID, 60)


def test_every_command_as_a_maxed_player():
    _check(MAX, 60)


def test_fights_tracking_and_explore_all_the_way_through():
    """Random but repeatable play: hunt, track, animal fights, mythic fights and the Explore map until they end."""
    _setup()
    snap, bad, crashes, seen = _snapshot(), {}, [], collections.Counter()
    rnd = random.Random(11)
    keep, app.current_theme = app.current_theme, lambda: ED.DAILY_THEMES[4]
    try:
        with Phone() as ph:
            def press(u, cid, v=None, where=""):
                d = app.data[u]
                d["hunt_cd"], d["verify"] = 0, {"needed": False, "time": 10 ** 9, "code": "ABCD"}
                backend.RateLimiter._hunt_cooldowns.clear()
                try:
                    run(asyncio.wait_for(app._dispatch_component(ph.it(u, cid, [v] if v is not None else None)), 12))
                except Exception as e:
                    crashes.append(f"{where} {cid}: {e!r}")
                got = ph.take(where, bad)
                seen[where] += len(got)
                return got

            def play(u, first, prefix, where, turns):
                got = press(u, first, None, where + " start")
                for _ in range(turns):
                    todo = [(n["custom_id"], n) for p in got[-1:] for n in _walk(p)
                            if str(n.get("custom_id", "")).startswith(prefix) and not n.get("disabled")]
                    if not todo:
                        return
                    cid, n = rnd.choice(todo)
                    got = press(u, cid, rnd.choice(n["options"])["value"] if n["type"] == 3 else None, where) or got
            for u in (MID, MAX):
                for i, biome in enumerate(b for b in gd.BIOME_NAMES if b != "halloween_land"):
                    def fresh():
                        _restore(snap)
                        d = app.data[u]
                        d.update(biome=biome, level=2400, owned_tools=list(gd.TOOLS), ammo_inv={a: 9999 for a in gd.AMMO},
                                 tool=rnd.choice([t for t in gd.TOOLS if gd.TOOLS[t]["tier"] >= 5]))
                        d["health"]["hp"] = rnd.choice((100, 60, 25))
                        random.seed(i)
                        return d
                    fresh()
                    app.start_animal_encounter(u, rnd.choice(gd.BIOME_ANIMALS[biome]), biome)
                    play(u, f"hunt:again:{u}", "hunt:afight", "animal fight", 25)
                    if gd.BIOME_MYTHS.get(biome):
                        d = fresh()
                        app._tracking_start(u, rnd.choice(gd.BIOME_MYTHS[biome]), biome)
                        play(u, f"hunt:again:{u}", "hunt:track", "tracking", 14)
                        if d.get("_boss"):
                            play(u, f"hunt:again:{u}", "hunt:fight", "mythic fight", 40)
                    d = fresh()
                    d["explore_mode"] = True
                    press(u, f"hunt:again:{u}", None, "explore")
                    for act in "nneesswwf":
                        press(u, f"explore:{'fire' if act == 'f' else act}:{u}", None, "explore")
    finally:
        app.current_theme = keep
    print("       " + ", ".join(f"{v} {k}" for k, v in sorted(seen.items())), flush=True)
    assert not crashes, crashes[:5]
    assert not bad, "\n" + "\n".join(f"  {w}: {x}" for x, w in list(bad.items())[:15])
    assert min(seen[k] for k in ("animal fight", "tracking", "mythic fight", "explore")) >= 20, seen


def test_events_screen_on_every_day_of_the_week():
    _setup()
    keep, bad = app.current_theme, {}
    try:
        with Phone() as ph:
            for day, theme in ED.DAILY_THEMES.items():
                app.current_theme = lambda t=theme: t
                for u in (NEW, MID, MAX):
                    run(app.bot.tree.get_command("events").callback(ph.it(u)))
                    assert ph.take(f"/events on day {day}", bad), day
                    run(app._dispatch_component(ph.it(u, f"ev3:theme:{u}")))
                    ph.take(f"theme panel on day {day}", bad)
    finally:
        app.current_theme = keep
    assert not bad, bad


def test_channel_cards_have_clean_icons():
    _setup()

    class Channel:
        id = 5
    keep, app.bot.get_channel = app.bot.get_channel, lambda i: Channel()
    bad = {}
    try:
        with Phone() as ph:
            run(app._announce(app.announce_card("condition", "`🌦️`", "Two regions", progress_label="Clues", progress_current=0, progress_target=50)))
            text = json.dumps(ph.panels, ensure_ascii=False)
            assert "`🌦️`" not in text and " 0%" in text
            for key in app.EVENTS:
                app.stop_active_event()
                ev = app.start_event(key, "admin")
                if ev:
                    run(app._broadcast_event_start(ev))
            ph.take("announcement", bad)
    finally:
        app.bot.get_channel = keep
        app.stop_active_event()
    assert not bad, bad


def test_crates_opened_during_a_hunt_name_what_they_gave():
    text = "\n".join(app.material_lines({"rare": 1}, {"Rare Crate": 2}, ["📦 Epic Crate\n* ◈ 500\n* 💎 Rare Gemstone"]))
    assert "Epic Crate · ◈ 500 · 💎 Rare Gemstone" in text and "2× Rare Crate" in text


def _all_tests():
    return [n for n in globals() if n.startswith("test_")]


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tr._ensure_db())
    failed = 0
    for name in _all_tests():
        t0 = time.time()
        try:
            globals()[name]()
            print(f"  ok   {name} ({time.time() - t0:.1f}s)", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    try:
        run(backend.close_databases())
    except Exception:
        pass
    print("\n" + (f"{failed} FAILED" if failed else f"all {len(_all_tests())} tests passed"))
    sys.exit(1 if failed else 0)
