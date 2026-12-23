"""
/fight as one command: a hub to challenge someone, records, the top list and the rules.

Runs without pytest:  python tests/test_fight_command.py
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_races as tr            # noqa: E402
import test_tribe_command as tc    # noqa: E402
import app                         # noqa: E402

run, ids, text, walk, check_caps = tr.run, tc.ids, tc.text, tc.walk, tc.check_caps
A, B, X, NEW = "300000000000000701", "300000000000000702", "300000000000000703", "300000000000000704"


async def _noop(*a, **k):
    return None


app._save_runtime_now = _noop
app.bot.get_guild = lambda gid: object() if gid == 77 else None      # the one server the bot is in


def _setup(**k):
    tr._reset()
    app._duels.clear()
    app._fd_locks.clear()
    for u in (A, B, X):
        tr._mk_user(u, **{"level": 100, "money": 1_000_000, **k})
    app.data.pop(NEW, None)


class Seen:
    pass


def go(make, uid, cid="x", values=None, guild=77):
    """Run a handler; .panels = edits of the clicked message, .posts = [(new message, private?)], .eph = short answers."""
    out = Seen()
    out.posts, out.edits, out.modals, out.pings = [], [], [], []
    with tr.Harness() as h:
        async def follow(interaction, comps, *, ephemeral=False, ping=None):
            interaction.response.done = True
            out.pings.append(ping)
            check_caps(comps)
            out.posts.append((comps, ephemeral))
            return {"id": "9001", "channel_id": "42"}

        async def edit(d):
            out.edits.append(d["id"])
        app.send_v2_followup = follow
        saved, app._fd_edit = app._fd_edit, edit

        async def body():
            it = tr.FakeInteraction(uid, cid, values)
            it.guild_id = guild

            async def send_modal(m):
                it.response.done = True
                out.modals.append(m)
            it.response.send_modal = send_modal
            await make(it)
        try:
            run(body())
        finally:
            app._fd_edit = saved
    out.panels, out.eph = h.panels, h.ephemerals
    for p in out.panels:
        check_caps(p)
    return out


def click(uid, cid, values=None, **k):
    return go(app._dispatch_component, uid, cid, values, **k)


def cmd(uid, user=None, bet="0", **k):
    class M:
        def __init__(self, i): self.id, self.bot, self.mention = int(i), False, f"<@{i}>"
    return go(lambda it: app.fight_cmd.callback(it, M(user) if user else None, bet), uid, **k)


def test_there_is_one_command_that_only_shows_in_servers():
    c = {c.name: c for c in app.bot.tree.get_commands()}["fight"]
    assert not hasattr(c, "commands") and len(c.description) < 60
    assert [(p.name, p.required) for p in c.parameters] == [("user", False), ("bet", False)]
    assert c.allowed_contexts.guild and not c.allowed_contexts.dm_channel and not c.allowed_installs.user


def test_the_hub_reaches_everything_the_old_commands_did():
    _setup()
    app.data[B]["duel"] = {"w": 9, "l": 3, "t": 1, "streak": 2, "best": 4, "rating": 1101, "net": -500}
    hub = cmd(A).posts[0][0]
    assert {f"fight:hub:{v}:{A}" for v in ("pick", "record", "top", "rules")} | {f"nav:menu:{A}"} == set(ids(hub))
    p = click(A, f"fight:hub:record:{A}").panels[-1]
    assert "Your record" in text(p) and f"fight:hub:look:{A}" in ids(p) and f"fight:hub:main:{A}" in ids(p)
    p = click(A, f"fight:hub:look:{A}", [B]).panels[-1]
    assert "1,101" in text(p) and "-◈ 500" in text(p) and app.get_username(B) in text(p)
    p = click(A, f"fight:hub:top:{A}").panels[-1]
    assert app.get_username(B) in text(p) and "after 5 duels" in text(p)
    p = click(A, f"fight:hub:rules:{A}").panels[-1]
    assert all(w in text(p) for w in ("Sharpshot", "Sweep", "Thicket", "10%", "sudden death"))
    p = click(A, f"nav:fight:{A}").panels[-1]                        # the button in /menu
    assert ids(p) == ids(app.build_fight_hub(A))


def test_challenge_by_picking_a_hunter_then_a_stake():
    _setup()
    p = click(A, f"fight:hub:pick:{A}", [B]).panels[-1]
    top = min(app.gamble_max_bet(A), app.gamble_max_bet(B), 1_000_000)
    gos = [i for i in ids(p) if i.startswith("fight:go:")]
    assert f"fight:go:{B}:0:{A}" in gos and f"fight:go:{B}:{top}:{A}" in gos and len(gos) == 4
    assert not app._duels
    r = click(A, f"fight:go:{B}:{top}:{A}")
    (card, private), = r.posts
    d, = app._duels.values()
    assert not private and f"fight:acc:{d['id']}" in ids(card)       # its own public message
    assert (d["bet"], d["msg"], d["chan"]) == (top, 9001, 42) and app.data[A]["money"] == 1_000_000
    assert "Challenge sent" in text(r.panels[-1])
    r = click(A, f"fight:go:{B}:{top}:{A}")                          # second click
    assert len(app._duels) == 1 and not r.posts and "already have a standoff" in text(r.panels[-1])
    click(B, f"fight:acc:{d['id']}")
    assert d["status"] == "active" and app.data[A]["money"] == app.data[B]["money"] == 1_000_000 - top


def test_the_stake_form_and_its_mistakes():
    _setup()
    assert app._cid_opens_modal(["fight", "custom", B, A], [])
    r = click(A, f"fight:custom:{B}:{A}")
    m, = r.modals

    async def send(it, v):
        m.stake_input._value = v
        await m.on_submit(it)
    r = go(lambda it: send(it, "lots"), A)
    assert "not an amount" in text(r.panels[-1]) and f"fight:custom:{B}:{A}" in ids(r.panels[-1])
    for v, why in (("5", "lowest stake"), ("1B", "highest stake")):
        r = go(lambda it: send(it, v), A)
        assert why in text(r.panels[-1]) and f"fight:custom:{B}:{A}" in ids(r.panels[-1]) and not app._duels
    r = go(lambda it: send(it, "1.5K"), A)
    d, = app._duels.values()
    assert d["bet"] == 1500 and len(r.posts) == 1 and "Challenge sent" in text(r.panels[-1])


def test_the_typed_way_still_challenges_at_once():
    _setup()
    r = cmd(A, B, "2K")
    d, = app._duels.values()
    assert d["bet"] == 2000 and d["msg"] == 9001 and f"fight:acc:{d['id']}" in ids(r.posts[0][0])
    assert r.pings == [B]                                           # the challenged hunter hears about it, nobody else
    app._duels.clear()
    cmd(A, B)
    assert next(iter(app._duels.values()))["bet"] == 0
    app._duels.clear()
    for user, bet, why in ((B, "abc", "valid stake"), (A, "0", "yourself"), (B, "3", "lowest"), (NEW, "1K", "level 5")):
        r = cmd(A, user, bet)
        assert why in r.eph[0] and not app._duels and not r.posts, bet
    app.data.pop(NEW, None)
    assert "Choose who" in text(cmd(A, None, "5K").posts[0][0])


def test_who_cant_duel_is_told_why_and_nothing_starts():
    _setup()
    r = click(A, f"fight:hub:pick:{A}", [NEW])
    assert "hasn't started" in text(r.panels[-1]) and NEW not in app.data
    app.data[A]["level"] = 2
    p = app.build_fight_hub(A)
    assert "level 5" in text(p) and any(c["type"] == 5 for c in walk(p))                     # friendly duels only
    click(A, f"fight:go:{B}:1000:{A}")
    assert not app._duels
    app.data[A]["level"] = 100
    app._fd_day(A)["n"] = app.FD_DAILY_LIMIT
    assert next(c for c in walk(app.build_fight_hub(A)) if c["type"] == 5)["disabled"]
    app._fd_day(A)["n"] = 0
    r = click(A, f"fight:go:{B}:0:{A}", guild=None)                  # the hub opened from /menu in a private chat
    assert "server" in text(r.panels[-1]) and not app._duels
    click(A, f"fight:go:{B}:0:{A}", guild=78)                        # a server that doesn't have the bot
    assert not app._duels
    app.data[B]["money"] = 10
    p = app.build_fight_stake(A, B)
    assert [i for i in ids(p) if i.startswith("fight:go")] == [f"fight:go:{B}:0:{A}"]


def test_someone_elses_hub_opens_your_own():
    _setup()
    for cid in (f"fight:go:{X}:0:{A}", f"fight:hub:record:{A}", f"fight:custom:{X}:{A}"):
        r = click(B, cid)
        (p, private), = r.posts
        assert private and ids(p) == ids(app.build_fight_hub(B)) and not app._duels and not r.modals


def test_the_card_says_what_happened_and_has_a_way_on():
    _setup()
    for by, sub, why in ((A, "can", "took the challenge back"), (B, "dec", "said no")):
        app._duels.clear()
        cmd(A, B, "1K")
        d, = app._duels.values()
        assert "<t:" in text(app.build_duel_card(d))
        click(by, f"fight:{sub}:{d['id']}")
        p = app.build_duel_card(d)
        assert why in text(p) and "0 : 0" not in text(p) and f"fight:hub:main:{A}" in ids(p)
    d.update(status="active", bet=0)
    app._fd_begin_round(d)
    assert "<t:" in text(app.build_duel_card(d))
    for p in (app.build_duel_card(d), app.build_fight_rules(A), app.build_fight_top(A), app.build_fight_record(A, B), app.build_fight_stake(A, B)):
        check_caps(p)
        assert "—" not in json.dumps(p, ensure_ascii=False)


if __name__ == "__main__":
    tc.main(globals())
