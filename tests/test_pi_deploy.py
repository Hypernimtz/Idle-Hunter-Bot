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


if __name__ == "__main__":
    tests = sorted(n for n in globals() if n.startswith("test_"))
    for name in tests:
        globals()[name]()
        print(f"  ok {name}")
    print(f"all {len(tests)} tests passed")
