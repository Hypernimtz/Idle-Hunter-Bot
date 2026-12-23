"""Finds good 7x7 fields for Team Hunt and writes them into game_data.py (TEAM_FIELD_SEEDS).

    python tools/make_team_fields.py          (from the repo root; about a minute)

Run it again only when tests/test_team_hunt.py says a field went bad, which happens when the terrain numbers of Explore
(trees, rocks, region props) change. What counts as good is _tm_field_ok in app.py."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import discord.ext.commands as _c                    # noqa: E402
_c.Bot.run = lambda *a, **k: None
import _isolate                                      # noqa: E402,F401  (own folder and database, no network)
import app                                           # noqa: E402

PER_REGION = 24
rows = []
for biome, _lvl in app.BIOME_LEVELS:
    good, seed = [], 1
    while len(good) < PER_REGION and seed < 400_000:
        if app._tm_field_ok(seed, biome):
            good.append(seed)
        seed += 1
    print(f"{biome:20} {len(good)} fields in {seed:,} tries", flush=True)
    rows.append(f'    "{biome}": {good},')
path = os.path.join(ROOT, "game_data.py")
src = open(path, encoding="utf-8", newline="").read()
new = "TEAM_FIELD_SEEDS: dict = {\n" + "\n".join(rows) + "\n}\n"
src = re.sub(r"TEAM_FIELD_SEEDS: dict = \{.*?\}\r?\n", lambda m: new.replace("\n", "\r\n"), src, count=1, flags=re.S)
open(path, "w", encoding="utf-8", newline="").write(src)
