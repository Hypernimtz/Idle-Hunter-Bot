"""Armor: ten sets of four pieces, less damage in fights, wear, repair kits, the shop pages. Run: python tests/test_armor.py"""
import json
import os
import random
import sys

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import test_explore as te  # noqa: E402

app, U = te.app, te.U
import game_data as gd  # noqa: E402

BIOME = list(gd.BIOME_ANIMALS)[-3]
LOOP = te.asyncio.new_event_loop()
te.asyncio.set_event_loop(LOOP)


def _user(level=1000, money=10 ** 12, **kw):
    d = te._fresh(level=level, tool="Longbow", owned_tools=["Longbow"])
    d.update(money=money, armor={}, items={}, fight=None, **kw)
    return d


def _parts(c):
    if isinstance(c, list):
        return sum(map(_parts, c))
    return 1 + _parts(c.get("components", [])) + (1 if c.get("accessory") else 0)


def test_every_piece_and_kit_has_a_picture_a_price_and_a_level_that_go_up():
    art = app.looks.own_art("emojis")
    for k in gd.ARMOR_SETS:
        assert f"fix_{k}" in art and all(f"armor_{k}_{sl}" in art and f"armor_{k}_{sl}" in gd.EMOJI for sl in gd.ARMOR_SLOTS)
    for col in (1, 2):
        row = [s[col] for s in gd.ARMOR_SETS.values()]
        assert row == sorted(set(row))
    assert len(gd.ARMOR_KITS) == 10 and all(n in gd.ITEMS and not gd.ITEMS[n]["tradable"] for n in gd.ARMOR_KITS)


def test_the_best_piece_is_worn_and_broken_ones_give_nothing():
    d = _user()
    assert app.armor_pct(U) == 0 and not app.armor_lines(U)
    d["armor"] = {f"royal_{sl}": 60 for sl in gd.ARMOR_SLOTS}
    assert app.armor_pct(U) == 20 and "Godly Armor" in app.armor_lines(U)[0]
    d["armor"]["wooden_helmet"] = 60
    assert app.armor_worn(U)["helmet"] == "royal_helmet"
    d["armor"]["royal_helmet"] = 1
    assert "Godly Helmet" in app.armor_hit(U) and not app.armor_hit(U)                  # said once
    assert app.armor_worn(U)["helmet"] == "wooden_helmet" and app.armor_pct(U) == 15.5 and d["armor"]["royal_boots"] == 58
    app.FEATURE_ARMOR = False
    try:
        assert app.armor_pct(U) == 0 and not app.armor_hit(U) and d["armor"]["royal_boots"] == 58
    finally:
        app.FEATURE_ARMOR = True


def test_buying_pays_once_and_only_for_what_is_missing():
    d = _user(level=60, money=1_000_000)
    assert "closed" in app.armor_buy(U, "golden", ["helmet"]) and d["money"] == 1_000_000
    assert "Iron Helmet" in app.armor_buy(U, "iron", ["helmet"]) and d["money"] == 880_000
    assert "already" in app.armor_buy(U, "iron", ["helmet"]) and d["money"] == 880_000
    assert "3 pieces" in app.armor_buy(U, "iron", list(gd.ARMOR_SLOTS)) and d["money"] == 520_000 and app.armor_pct(U) == 8
    d["money"] = 5
    assert "You need" in app.armor_buy(U, "chain", ["boots"]) and "chain_boots" not in d["armor"] and d["money"] == 5


def test_kits_make_the_whole_set_new_and_are_not_wasted():
    d = _user()
    d["armor"] = {f"lava_{sl}": n for sl, n in zip(gd.ARMOR_SLOTS, (0, 60, 20, 5))}
    d["items"] = {"Lava Repair Kit": 2, "Iron Repair Kit": 1}
    assert app.armor_kits_ready(U) == ["Lava Repair Kit"]
    assert "like new" in app.armor_use_kits(U) and set(d["armor"].values()) == {60} and d["items"] == {"Lava Repair Kit": 1, "Iron Repair Kit": 1}
    assert "no kit" in app.armor_use_kits(U) and d["items"]["Lava Repair Kit"] == 1
    said = []

    async def say(text, color):
        said.append(text)
    use = lambda: LOOP.run_until_complete(app._use_generic_item_and_show(None, U, "Lava Repair Kit", say))
    use()
    assert "keep the kit" in said[-1] and d["items"]["Lava Repair Kit"] == 1
    d["armor"]["lava_boots"] = 3
    use()
    assert "like new" in said[-1] and "Lava Repair Kit" not in d["items"] and d["armor"]["lava_boots"] == 60


def test_armor_takes_away_damage_in_both_kinds_of_fights():
    def animal(armor, level=1000):
        random.seed(5)
        d = _user(level=level)
        d["armor"], lost = dict(armor), 0
        name = max(gd.BIOME_ANIMALS[BIOME], key=lambda a: app.animal_combat_stats(a, BIOME)["damage"][1])
        for _ in range(60):
            d["fight"], d["health"] = None, {"hp": 100, "max_hp": 100, "ts": 0}
            app.start_animal_encounter(U, name, BIOME)
            d["fight"]["mhp"] = 10 ** 6
            before = d["health"]["hp"]
            app.animal_fight_turn(U, "attack")
            lost += before - d["health"]["hp"]
            if armor:
                d["armor"] = dict(armor)
        d["fight"] = None
        return lost
    full = {f"royal_{sl}": 60 for sl in gd.ARMOR_SLOTS}
    bare, clad = animal({}), animal(full)
    assert bare > 0 and .68 < clad / bare < .88, (bare, clad)
    bare, kept = animal({}, 300), animal(full, 300)                                     # after a prestige: almost the same damage
    assert .95 < kept / bare < 1, (bare, kept)
    src = open(app.__file__, encoding="utf-8").read()
    assert src.count("armor_pct(user_id) / 100") == 2 and src.count("broke = armor_hit(user_id)") == 2          # animals and Mythicals


def test_every_page_and_equip_fit_and_the_prestige_keeps_it():
    for armor in ({}, {f"{k}_{sl}": 0 for k in gd.ARMOR_SETS for sl in gd.ARMOR_SLOTS}, {"iron_helmet": 60, "wooden_boots": 3}):
        for level in (1, 60, 1000):
            d = _user(level=level)
            d["armor"], d["items"] = dict(armor), {n: 9 for n in gd.ARMOR_KITS}
            for tab in ("armor", *(f"armor:{i}" for i in range(-1, 12))):
                comps = app.build_shop_components(U, tab, "a note")
                assert _parts(comps) <= 40 and app._panel_text_len(comps) < 4000, tab
            comps = app.build_equip_components(U)
            assert _parts(comps) <= 40
            for row in comps[0]["components"]:
                assert len(row.get("components", [])) <= 5
    text = json.dumps(comps, ensure_ascii=False)
    assert "Mixed armor" in text and "Fix armor" in text
    assert app.armor_page(U) == 9
    d["level"] = 100
    assert app.armor_page(U) == 3


def test_a_prestige_takes_the_armor_and_godly_stays_but_is_weak():
    d = _user()
    d["armor"] = {f"{k}_{sl}": 60 for k in ("royal", "shadow", "iron") for sl in gd.ARMOR_SLOTS}
    assert app.armor_pct(U) == 20
    d["money"] = 10 ** 12
    app.apply_account_reset(U, prestige=True)
    d = app.data[U]
    assert d["level"] == 1 and set(d["armor"]) == {f"royal_{sl}" for sl in gd.ARMOR_SLOTS}
    assert app.armor_pct(U) == 2 and "hit harder" in " ".join(app.armor_lines(U))        # as much as the full Wooden set
    d["level"], d["armor"]["leather_boots"] = 20, 60
    assert app.armor_worn(U)["boots"] == "leather_boots" and app.armor_pct(U) == 2.5      # a bought piece is worth it again
    d["level"] = 900
    assert app.armor_pct(U) == 20 and "hit harder" not in " ".join(app.armor_lines(U))
    assert "Godly Armor" in app._PRESTIGE_KEEPS and "armor (Godly" in " ".join(app._PRESTIGE_LOSE)


def test_the_buttons_buy_page_and_fix():
    d = _user(level=60, money=1_000_000)
    seen, real = [], app.smart_update_v2

    async def show(interaction, comps, *a, **k):
        seen.append(json.dumps(comps, ensure_ascii=False))
    app.smart_update_v2 = show
    press = lambda *a: LOOP.run_until_complete(app.armor_press(None, U, *a))
    try:
        press("armor", "2")
        assert "Chain Armor" in seen[-1]
        press("armor_buy", "iron_legs")
        press("armor_set", "iron")
        press("armor_kit", "iron")
        assert len(d["armor"]) == 4 and d["items"] == {"Iron Repair Kit": 1} and d["money"] == 1_000_000 - 480_000 - 12_000
        d["armor"]["iron_legs"] = 0
        press("armor_fix", "3")
        assert d["armor"]["iron_legs"] == 60 and not d["items"] and "like new" in seen[-1]
        press("armor_buy", "royal_legs")
        assert "royal_legs" not in d["armor"]
    finally:
        app.smart_update_v2 = real


if __name__ == "__main__":
    failed = 0
    for name in sorted(n for n in globals() if n.startswith("test_") and callable(globals()[n])):
        try:
            globals()[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    print(f"{failed} FAILED" if failed else "all passed", flush=True)
    os._exit(1 if failed else 0)
