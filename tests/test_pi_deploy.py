"""The Raspberry Pi deployer against a fake panel: no network, no real git."""
import json
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
os.environ["PANEL_API_KEY"] = "test-key"
import pi_backup as pb
import pi_deploy as pd


class Fake:
    """Stands in for the panel and GitHub; records every call."""

    def __init__(self, conclusion="success", state="running"):
        self.conclusion, self.state, self.calls = conclusion, state, []

    def request(self, url, *, method="GET", body=None, headers=None, timeout=60, tries=3):
        self.calls.append((method, url))
        if "api.github.com" in url:
            done = self.conclusion is not None
            return json.dumps({"check_runs": [{"id": 1, "status": "completed" if done else "in_progress",
                                               "conclusion": self.conclusion}]}).encode()
        if "files/list" in url:
            names = ["idle_hunter-20261220-000000.db", "idle_hunter-20261221-000000.db"] if "backups" in url \
                else ["app.py", "runtime_state.json"]
            return json.dumps({"data": [{"attributes": {"name": n}} for n in names]}).encode()
        if url.endswith("/resources"):
            return json.dumps({"attributes": {"current_state": self.state}}).encode()
        return b""

    def uploads(self):
        return [u for m, u in self.calls if "files/write" in u]

    def restarts(self):
        return [u for m, u in self.calls if u.endswith("/power")]


def _setup(fake):
    pd.DATA = Path(tempfile.mkdtemp())
    pd.request = fake.request
    pd.pull = lambda: None
    pd.git = lambda *a: "abc1234"
    pd.time.sleep = lambda s: None
    return {}


def test_upload_list_matches_the_github_workflow():
    yml = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
    listed = re.search(r"for f in (app\.py[^;]*); do", yml).group(1).split()
    assert tuple(listed) == pd.FILES
    assert all((ROOT / f).is_file() for f in pd.FILES)


def test_passing_tests_upload_everything_then_restart_once():
    fake = Fake()
    state = _setup(fake)
    pd.deploy(state)
    assert len(fake.uploads()) == len(pd.FILES) and len(fake.restarts()) == 1
    assert fake.calls.index(("POST", fake.restarts()[0])) > fake.calls.index(("POST", fake.uploads()[-1]))
    fake.calls.clear()
    pd.deploy(state)                                 # nothing new: not even a request
    assert fake.calls == [] and pd.load_state()["deployed"] == state["deployed"]


def test_failing_or_unfinished_tests_never_deploy():
    for conclusion in ("failure", None):
        fake = Fake(conclusion=conclusion)
        state = _setup(fake)
        pd.deploy(state)
        assert not fake.uploads() and not fake.restarts() and "deployed" not in state


def test_a_bot_that_starts_slowly_is_not_restarted_again():
    fake = Fake(state="starting")
    state = _setup(fake)
    pd.deploy(state)
    pd.deploy(state)
    assert len(fake.restarts()) == 1


def test_backup_keeps_the_newest_database_and_checks_it():
    fake = Fake()
    state = _setup(fake)
    fetched = []

    def download(api, remote, dest):
        fetched.append(remote)
        if dest.suffix == ".db":
            con = sqlite3.connect(dest)
            con.execute("create table t(x)")
            con.commit()
            con.close()
        else:
            dest.write_text("{}")
    real, pd.download = pd.download, download
    try:
        pd.backup(state)
        assert fetched == ["/backups/idle_hunter-20261221-000000.db", "/runtime_state.json"]
        assert (pd.DATA / "backups" / "idle_hunter-20261221-000000.db").is_file()
        fetched.clear()
        pd.backup(state)                             # checked less than 6 hours ago
        assert fetched == []
    finally:
        pd.download = real


def test_a_damaged_download_is_thrown_away():
    fake = Fake()
    state = _setup(fake)
    real, pd.download = pd.download, lambda api, remote, dest: dest.write_bytes(b"not a database")
    try:
        try:
            pd.backup(state)
            raise AssertionError("expected an error")
        except RuntimeError:
            pass
        assert not list((pd.DATA / "backups").glob("*.db")) and "backup_checked" not in state
    finally:
        pd.download = real


def _self_update(conclusion="success", changes=("app.py",), pip_fails=False):
    """Run self_update on a fake clone; returns (folder, git commands, restarts)."""
    _setup(Fake(conclusion=conclusion))
    repo = Path(tempfile.mkdtemp())
    for name in pd.FILES:
        (repo / name).write_text("old")
    ran, restarts = [], []

    def git(*a):
        ran.append(a)
        if a[0] == "merge":
            for name in changes:
                (repo / name).write_text("new")
        return "newsha" if "origin/main" in a else "oldsha"

    def pip():
        if pip_fails:
            raise RuntimeError("pip")
    real = pd.REPO, pd.restart_local_bot, pd.install_requirements
    pd.REPO, pd.git, pd.install_requirements = repo, git, pip
    pd.restart_local_bot = lambda: restarts.append(1)
    try:
        pd.self_update()
    except RuntimeError:
        pass
    finally:
        pd.REPO, pd.restart_local_bot, pd.install_requirements = real
    return repo, ran, restarts


def test_self_update_restarts_only_for_tested_bot_changes():
    assert len(_self_update()[2]) == 1
    assert _self_update(changes=("README.md",))[2] == []
    for conclusion in ("failure", None):
        _, ran, restarts = _self_update(conclusion=conclusion)
        assert restarts == [] and not any(a[0] == "merge" for a in ran)
    _, ran, restarts = _self_update(changes=("requirements.txt",), pip_fails=True)
    assert restarts == [] and ran[-1][:1] == ("reset",) and "--keep" in ran[-1]


def _migrate(broken=False, existing=False):
    fake = Fake(state="offline")
    _setup(fake)
    real_request = fake.request

    def request(url, **kw):
        if "files/list" in url:
            fake.calls.append(("GET", url))
            names = ["app.py", "idle_hunter.db", "token.env", "lottery.json"]
            return json.dumps({"data": [{"attributes": {"name": n}} for n in names]}).encode()
        if url.endswith("/power"):
            fake.calls.append(("POWER", json.loads(kw["body"])["signal"]))
            return b""
        return real_request(url, **kw)

    def download(api, remote, dest):
        if dest.name == "idle_hunter.db" and not broken:
            con = sqlite3.connect(dest)
            con.execute("create table t(x)")
            con.commit()
            con.close()
        else:
            dest.write_bytes(b"TOKEN=abc\nBACKUP_DIR=/home/container/b\n" if dest.name == "token.env" else b"junk")
    repo = Path(tempfile.mkdtemp())
    if existing:
        (repo / "idle_hunter.db").write_text("keep me")
    real = pd.REPO, pd.download
    pd.REPO, pd.download, pd.request = repo, download, request
    error = None
    try:
        pd.migrate()
    except Exception as e:
        error = e
    finally:
        pd.REPO, pd.download = real
    return repo, [v for k, v in fake.calls if k == "POWER"], error


def test_migrate_stops_the_panel_bot_and_moves_the_data():
    repo, signals, error = _migrate()
    assert error is None and signals == ["stop"]
    assert sorted(p.name for p in repo.iterdir()) == ["idle_hunter.db", "lottery.json", "token.env"]
    assert (repo / "token.env").read_text() == "TOKEN=abc\n# BACKUP_DIR=/home/container/b\n"


def test_a_failed_move_starts_the_panel_bot_again():
    repo, signals, error = _migrate(broken=True)
    assert error is not None and signals == ["stop", "start"] and list(repo.iterdir()) == []


def test_migrate_never_overwrites_a_database():
    repo, signals, error = _migrate(existing=True)
    assert error is not None and signals == [] and (repo / "idle_hunter.db").read_text() == "keep me"


def _backup_world():
    """A fake bot folder with data, and a real local git repository standing in for GitHub."""
    repo, data, remote = (Path(tempfile.mkdtemp()) for _ in range(3))
    con = sqlite3.connect(repo / "idle_hunter.db")
    con.execute("create table users(x)")
    con.execute("insert into users values (1)")
    con.commit()
    con.close()
    (repo / "lottery.json").write_text("{}")
    (repo / "token.env").write_text("TOKEN=secret")
    pb.REPO, pb.DATA = repo, data
    pb.is_public = lambda name: False
    pb.git("init", "--bare", "--quiet", str(remote))
    return repo, data, str(remote)


def _files(remote):
    return sorted(pb.git("--git-dir", remote, "ls-tree", "-r", "--name-only", "main").stdout.split())


def test_git_backup_uploads_the_data_but_never_the_token():
    repo, data, remote = _backup_world()
    pb.run("me/backups", remote)
    pb.run("me/backups", remote)                     # replaces its own commit, doesn't add one
    day = next((data / "daily").glob("*.db")).name
    files = day.replace("idle_hunter-", "files-").replace(".db", "")
    assert _files(remote) == [f"backups/{files}/lottery.json", f"backups/{day}", "lottery.json"]
    assert (data / "last_upload").is_file() and not list(data.glob("upload-*"))
    assert pb.git("--git-dir", remote, "rev-list", "--count", "main").stdout.strip() == "1"


def test_git_backup_keeps_fourteen_days():
    repo, data, remote = _backup_world()
    (data / "daily").mkdir()
    for d in range(1, 21):
        (data / "daily" / f"idle_hunter-202001{d:02d}.db").write_bytes(b"old")
    pb.snapshot()
    assert len(list((data / "daily").glob("*.db"))) == pb.KEEP_DAYS


def test_the_first_backup_from_a_new_pi_keeps_the_older_copies():
    repo, data, remote = _backup_world()
    (data / "daily" / "files-20200105").mkdir(parents=True)
    (data / "daily" / "files-20200105" / "lottery.json").write_text("{}")
    for d in range(1, 6):
        (data / "daily" / f"idle_hunter-202001{d:02d}.db").write_bytes(b"old")
    pb.run("me/backups", remote)
    pb.DATA = Path(tempfile.mkdtemp())               # a new card: nothing in the daily folder
    pb.run("me/backups", remote)
    names = _files(remote)
    assert sum(n.endswith(".db") for n in names) == 6 and "backups/files-20200105/lottery.json" in names
    for d in range(6, 26):                           # old copies still get trimmed, with their files
        (pb.DATA / "daily" / f"idle_hunter-202001{d:02d}.db").write_bytes(b"old")
    pb.run("me/backups", remote)
    names = _files(remote)
    assert sum(n.endswith(".db") for n in names) == pb.KEEP_DAYS
    assert "backups/files-20200105/lottery.json" not in names


def test_git_backup_refuses_a_database_without_players():
    repo, data, remote = _backup_world()
    pb.run("me/backups", remote)
    before = pb.git("--git-dir", remote, "rev-parse", "main").stdout
    con = sqlite3.connect(repo / "idle_hunter.db")
    con.execute("delete from users")
    con.commit()
    con.close()
    try:
        pb.run("me/backups", remote)
        raise AssertionError("expected an error")
    except RuntimeError:
        pass
    assert pb.git("--git-dir", remote, "rev-parse", "main").stdout == before


def test_git_backup_refuses_the_wrong_repository():
    repo, data, remote = _backup_world()
    other = Path(tempfile.mkdtemp())
    pb.git("init", "--quiet", cwd=other)
    (other / "work.txt").write_text("precious")
    pb.git("add", "--all", cwd=other)
    pb.git("commit", "--quiet", "-m", "my work", cwd=other)
    pb.git("push", "--quiet", remote, "HEAD:refs/heads/main", cwd=other)
    for name, public in (("me/backups", False), ("me/Idle-Hunter-Bot", False), ("me/open", True)):
        pb.is_public = lambda n, public=public: public
        try:
            pb.run(name, remote)
            raise AssertionError(f"{name} should have been refused")
        except RuntimeError:
            pass
    assert _files(remote) == ["work.txt"]


def test_git_backup_never_uploads_an_empty_database():
    repo, data, remote = _backup_world()
    (repo / "idle_hunter.db").unlink()
    sqlite3.connect(repo / "idle_hunter.db").close()
    try:
        pb.run("me/backups", remote)
        raise AssertionError("expected an error")
    except RuntimeError:
        pass
    assert not list((data / "daily").glob("*"))


if __name__ == "__main__":
    tests = sorted(n for n in globals() if n.startswith("test_"))
    for name in tests:
        globals()[name]()
        print(f"  ok {name}")
    print(f"all {len(tests)} tests passed")
