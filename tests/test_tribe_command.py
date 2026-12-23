"""
/tribe as one command: everything the old /tribe menu, create, invite, leave, info, /expedition and /servergoal could do
is reachable from its buttons, with the same permissions.

Runs without pytest:  python tests/test_tribe_command.py
"""
import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_tribe_treasury as tt   # noqa: E402
import test_races as tr            # noqa: E402
import app                         # noqa: E402

run = tt.run
L, O, M, R, X = "8001", "8002", "8003", "8004", "8005"


def _setup(**k):
    tt._reset()
    app._tribe_find.clear()
    td = tt._mk_tribe("Pack", L, officers=[O], members=[M], recruits=[R], **k)
    tt._mk_user(X, level=7)
    return td


def walk(cs):
    for c in cs:
        yield c
        yield from walk(c.get("components", []))
        if c.get("accessory"):
            yield c["accessory"]


def text(p):
    return "\n".join(c["content"] for c in walk(p) if c["type"] == 10)


def ids(p):
    return [c["custom_id"] for c in walk(p) if c.get("custom_id")]


def check_caps(p):
    flat = list(walk(p))
    assert len(flat) <= 40 and len(text(p)) <= 4000
    assert len(ids(p)) == len(set(ids(p))) and all(len(i) <= 100 for i in ids(p))
    for c in flat:
        if c["type"] == 1:
            assert 1 <= len(c["components"]) <= 5
        if c["type"] == 3:
            assert 1 <= len(c["options"]) <= 25 and all(len(o["label"]) <= 100 for o in c["options"])
            assert all(len(o.get("description") or "") <= 100 for o in c["options"])


def press(uid, cid, values=None):
    """Click through the real dispatcher; returns (last panel, messages)."""
    with tr.Harness() as h:
        saved, app._dm_user_v2 = app._dm_user_v2, _no_dm
        loop, app.bot.loop = getattr(app.bot, "loop", None), asyncio.get_event_loop()
        try:
            run(app._dispatch_component(tr.FakeInteraction(uid, cid, values)))
        finally:
            app._dm_user_v2 = saved
            app.bot.loop = loop
    for p in h.panels:
        check_caps(p)
    return (h.panels[-1] if h.panels else None), h.ephemerals


async def _no_dm(*a, **k):
    return None


def _cmd(uid, **kw):
    seen = []
    with tr.Harness():
        async def follow(interaction, comps, *, ephemeral=False):
            seen.append(comps)
        app.send_v2_followup = follow
        run(app.tribe_cmd.callback(tr.FakeInteraction(uid, "x"), **kw))
    check_caps(seen[-1])
    return seen[-1]


def test_there_is_one_command_and_the_old_ones_are_gone():
    names = {c.name: c for c in app.bot.tree.get_commands()}
    assert not hasattr(names["tribe"], "commands") and len(names["tribe"].description) < 60
    assert "expedition" not in names and "servergoal" not in names


def test_a_player_without_a_tribe_can_create_look_around_and_answer_an_invite():
    _setup()
    p = _cmd(X)
    assert {f"tribe_create:{X}", f"tfind:page:0:{X}", f"sgoal:view:{X}"} <= set(ids(p))
    found, _ = press(X, f"tfind:page:0:{X}")
    ref = app._tribe_ref("Pack")
    assert f"tribeinfo:main:{ref}:{X}" in ids(found)
    info, _ = press(X, f"tribeinfo:main:{ref}:{X}")
    assert f"<@{L}>" in text(info)                             # who to ask for an invite
    # the invite: same screen, one tap
    _, _ = press(O, f"tribe:invitepick:{O}", [X])
    assert app.data[X]["tribe_inv"] == "Pack" and X in app.tribe_data["Pack"]["invites"]
    p = _cmd(X)
    assert "Pack" in text(p) and f"tribe_invite_accept:{X}:Pack" in ids(p) and f"tribe_invite_decline:{X}:Pack" in ids(p)
    p, _ = press(X, f"tribe_invite_accept:{X}:Pack")
    assert app.data[X]["tribe"] == "Pack" and X in app.tribe_data["Pack"]["roles"]["recruits"] and "Welcome" in text(p)
    p, _ = press(X, f"tribe_invite_accept:{X}:Pack")            # the same button again: nothing doubles
    assert app.tribe_data["Pack"]["roles"]["recruits"].count(X) == 1


def test_declining_clears_the_invite_and_a_dead_invite_blocks_nobody():
    _setup()
    press(L, f"tribe:invitepick:{L}", [X])
    press(X, f"tribe_invite_decline:{X}:Pack")
    assert app.data[X]["tribe_inv"] is None and X not in app.tribe_data["Pack"]["invites"]
    app.data[X]["tribe_inv"] = "A Tribe That Was Deleted"
    assert "invite" in text(_cmd(X)).lower() and f"tribe_create:{X}" in ids(_cmd(X))
    press(L, f"tribe:invitepick:{L}", [X])
    assert app.data[X]["tribe_inv"] == "Pack"


def test_only_the_leader_and_officers_invite():
    _setup()
    p, _ = press(M, f"tribe:invitepick:{M}", [X])
    assert app.data[X].get("tribe_inv") is None
    assert "invitepick" not in " ".join(ids(p))
    for page in ("invite", "banlist", f"member-{R}"):            # typed page names don't open the leaders' pages either
        assert not [i for i in ids(app.build_tribe_components(M, "Pack", page)) if "invitepick" in i or "mem" in i.split(":")[1]]
    p = app.build_tribe_components(L, "Pack", "invite")
    assert any(c["type"] == 5 for c in walk(p)) and f"tribe:action:invite:{L}" in ids(p)
    app.tribe_data["Pack"]["roles"]["recruits"] += [str(8300 + i) for i in range(20)]                    # full: says so and has the button for it
    assert "full" in text(app.build_tribe_components(L, "Pack", "invite"))


def test_other_tribes_can_be_looked_up_by_name():
    _setup()
    tt._mk_tribe("Wolf Den", "8101")
    tt._mk_tribe("Wolf Moon", "8102")
    assert "Wolf Den" in text(_cmd(M, name="wolf den")) and "8101" in text(_cmd(M, name="den"))
    both = _cmd(M, name="WOLF")
    assert "Wolf Den" in text(both) and "Wolf Moon" in text(both) and "Pack" not in text(both)
    none = _cmd(M, name="zebra")
    assert "No tribe" in text(none) and f"tfind:search:{M}" in ids(none) and f"tfind:all:{M}" in ids(none)
    p, _ = press(M, f"tfind:all:{M}")
    assert "Pack" in text(p)
    got = run(app._tribe_name_autocomplete(None, "wolf"))
    assert [c.name for c in got] == ["Wolf Den", "Wolf Moon"]


def test_the_jump_menu_has_every_page_the_expedition_and_the_server_goal():
    td = _setup()
    sel = next(c for c in walk(_cmd(L)) if c["type"] == 3)
    pages = {o["value"] for o in sel["options"]}
    assert pages == {"main", "contrib", "contracts", "roles", "log", "treasury", "party", "territory", "chest", "boss",
                     "emblem", "shop", "actions", "expedition", "goal", "find"}
    td["level"] = 30
    for who in (L, O, M, R):
        for pg in pages:
            p, _ = press(who, f"tribe:navsel:{who}", [pg])
            assert p, pg
            back = [i for i in ids(p) if i in (f"tribe:nav:main:{who}", f"nav:tribe:{who}", f"nav:menu:{who}")]
            assert back, pg                                       # never a dead end
            assert not any(i.startswith("tribe:sort") for i in ids(p))
    assert "Expedition" in text(press(L, f"tribe:navsel:{L}", ["expedition"])[0])
    assert "in a server" in text(press(L, f"tribe:navsel:{L}", ["goal"])[0])


def test_managing_a_member_goes_through_their_card():
    td = _setup()
    p = app.build_tribe_components(L, "Pack", "actions")
    pick = next(c for c in walk(p) if c.get("custom_id") == f"tribe:mempick:{L}")
    assert [o["value"] for o in pick["options"]] == [O, M, R]
    p, _ = press(L, f"tribe:mempick:{L}", [M])
    assert f"tribe:memdo:promote:{M}:{L}" in ids(p) and f"tribe:memask:kick:{M}:{L}" in ids(p)
    p, _ = press(L, f"tribe:memdo:promote:{M}:{L}")
    assert M in td["roles"]["officer"] and f"tribe:memdo:demote:{M}:{L}" in ids(p)      # the card shows the new role
    press(L, f"tribe:memdo:promote:{M}:{L}")                      # double click
    assert td["roles"]["officer"].count(M) == 1
    press(L, f"tribe:memdo:demote:{M}:{L}")
    assert M in td["roles"]["members"] and M not in td["roles"]["officer"]
    # kick, ban and transfer ask first
    p, _ = press(L, f"tribe:memask:kick:{M}:{L}")
    assert app.data[M]["tribe"] == "Pack" and f"tribe:memdo:kick:{M}:{L}" in ids(p)
    press(L, f"tribe:memdo:kick:{M}:{L}")
    assert app.data[M]["tribe"] is None and app.data[M]["tribe_left_ts"] > 0 and M not in td["roles"]["members"]
    press(L, f"tribe:memdo:ban:{R}:{L}")
    assert app.data[R]["tribe"] is None and td["banned"] == [R]
    p = app.build_tribe_components(L, "Pack", "banlist")
    opts = next(c for c in walk(p) if c["type"] == 3)["options"]
    assert opts[0]["label"] == "@" + app.get_username(R)          # names, not bare ids
    press(L, f"tribe:unban_action:{L}", [f"unban:{R}"])
    assert td["banned"] == []
    press(L, f"tribe:memdo:transfer:{O}:{L}")
    assert td["roles"]["leader"] == O and L in td["roles"]["officer"] and td["roles"]["officer"].count(L) == 1


def test_what_a_role_may_not_do_is_refused_even_with_a_made_up_button():
    td = _setup()
    before = {k: list(v) if isinstance(v, list) else v for k, v in td["roles"].items()}
    for who, act, whom in ((M, "kick", R), (R, "ban", M), (O, "promote", M), (O, "transfer", O), (O, "kick", L), (O, "ban", L),
                           (L, "transfer", M), (L, "promote", R), (L, "kick", L), (L, "kick", X), (M, "unban", X)):
        press(who, f"tribe:memdo:{act}:{whom}:{who}")
        assert {k: td["roles"][k] for k in before} == before, (who, act, whom)
    app.data[O]["tribe"] = None                                   # clicking someone else's panel never acts on it
    press(O, f"tribe:memdo:kick:{M}:{L}")
    assert M in td["roles"]["members"]


def test_leaving_asks_first_and_a_leader_names_the_next_one():
    td = _setup()
    p, _ = press(M, f"tribe:nav:leave:{M}")
    assert app.data[M]["tribe"] == "Pack" and f"tribe:leavego:-:{M}" in ids(p) and "48 hours" in text(p)
    p, _ = press(M, f"tribe:leavego:-:{M}")
    assert app.data[M]["tribe"] is None and M not in td["roles"]["members"] and f"tribe_create:{M}" in ids(p)
    p, _ = press(L, f"tribe:nav:leave:{L}")
    assert f"tribe:leavego:-:{L}" not in ids(p) and [o["value"] for o in next(c for c in walk(p) if c["type"] == 3)["options"]] == [O, R]
    press(L, f"tribe:leavego:-:{L}")                              # a made-up or old confirm button
    assert td["roles"]["leader"] == L
    p, _ = press(L, f"tribe:leavesel:{L}", [R])
    assert td["roles"]["leader"] == L and f"tribe:leavego:{R}:{L}" in ids(p)
    press(L, f"tribe:leavego:{X}:{L}")                            # not a member
    assert td["roles"]["leader"] == L
    press(L, f"tribe:leavego:{R}:{L}")
    assert td["roles"]["leader"] == R and app.data[L]["tribe"] is None and R not in td["roles"]["recruits"]
    # the last one out deletes the tribe, and is told so
    tt._mk_tribe("Solo", "8201")
    assert "deleted" in text(app.build_tribe_components("8201", "Solo", "leave"))
    press("8201", "tribe:leavego:-:8201")
    assert "Solo" not in app.tribe_data and app.data["8201"]["tribe"] is None


def test_double_clicking_leave_leaves_once():
    td = _setup()
    with tr.Harness() as h:
        run(tr._double_click(M, f"tribe:leavego:-:{M}"))
    assert app.data[M]["tribe"] is None and sum("left the tribe" in e["text"] for e in td["log"]) == 1
    assert len(h.panels) == 2


def test_buttons_on_old_messages_still_work():
    td = _setup()
    for val, want in (("kick", "actions"), ("promote", "actions"), ("banlist", "banlist"), ("invite", "invite"), ("leave", "leave")):
        p, _ = press(L, f"tribe:action_select:{L}", [val])
        assert ids(p) == ids(app.build_tribe_components(L, "Pack", want)), val
    press(L, f"tribe:sort:{L}")
    press(L, f"tribe:kick_confirm:{L}", [M])
    assert app.data[M]["tribe"] is None
    press(L, f"tribe:ban_action:{L}", [f"ban:{R}"])
    assert td["banned"] == [R]
    press(L, f"tribe:promote_confirm:{L}", ["none"])
    p, _ = press(M, f"tribe:nav:main:{M}")                        # an old panel of a tribe you left
    assert f"tribe_create:{M}" in ids(p)
    assert app._cid_opens_modal(["tribe", "action", "set_desc", L], []) and app._cid_opens_modal(["tribe", "action", "invite", L], [])
    assert not app._cid_opens_modal(["tribe", "action_select", L], ["leave"])


def test_a_huge_tribe_fits_discord():
    tt._reset()
    lead = "300000000000000001"
    folk = [str(300000000000000100 + i) for i in range(60)]
    td = tt._mk_tribe("W" * 32, lead, officers=folk[:10], members=folk[10:50], recruits=folk[50:], level=30)
    td.update(max_members=61, description="w" * 200, banned=[str(400000000000000000 + i) for i in range(40)])
    for u in [lead] + folk:
        app.data[u].update(level=123_456, username="w" * 27 + u[-5:])
    for pg in ("main", "actions", "actions-1", "actions-2", "leave", "leave-2", "banlist", "banlist-1", "invite", "roles-3",
               "treasury", "contrib", "log", f"member-{folk[0]}"):
        check_caps(app.build_tribe_components(lead, "W" * 32, pg))
    who = [c for pg in ("actions", "actions-1", "actions-2") for c in walk(app.build_tribe_components(lead, "W" * 32, pg))
           if c.get("custom_id") == f"tribe:mempick:{lead}"]
    assert sorted(o["value"] for c in who for o in c["options"]) == folk
    for i in range(60):
        app.tribe_data[f"T{i:02d}" + "w" * 28] = dict(td, level=i, banned=[])
    seen = set()
    for i in range(13):
        p = app.build_tribe_find_components(lead, i)
        check_caps(p)
        seen |= {x for x in ids(p) if x.startswith("tribeinfo")}
    assert len(seen) == 61


def main(g):
    """Run every test_ function of a module (shared by the other command tests)."""
    asyncio.set_event_loop(asyncio.new_event_loop())
    run(tt._ensure_db())
    failed = 0
    names = sorted(n for n in g if n.startswith("test_"))
    for name in names:
        try:
            g[name]()
            print(f"  ok   {name}", flush=True)
        except Exception:
            failed += 1
            import traceback
            print(f"  FAIL {name}", flush=True)
            traceback.print_exc()
    try:
        run(tt.backend.close_databases())
    except Exception:
        pass
    print(f"{failed} FAILED" if failed else f"all {len(names)} tests passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main(globals())
