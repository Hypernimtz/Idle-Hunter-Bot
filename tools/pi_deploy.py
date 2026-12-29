#!/usr/bin/env python3
"""Deploys Idle Hunter from a Raspberry Pi, and keeps copies of the live data on it.

Run by a systemd timer every few minutes (see pi_setup.sh). Each run:
  1. copies the newest database backup from the hosting panel to the Pi (every 6 hours), and
  2. if main has new bot files whose tests passed on GitHub, uploads them and restarts the bot.

When the Pi runs the bot itself instead (see pi_host_setup.sh):
  python3 pi_deploy.py --migrate      stop the bot on the panel and copy its data here (once)
  python3 pi_deploy.py --self-update  pull tested code and restart the bot running on this Pi

The panel modes need PANEL_API_KEY in the environment. Standard library only.
  python3 pi_deploy.py            normal run
  python3 pi_deploy.py --check    only check the key and find the bot folder; changes nothing
"""
import hashlib
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PANEL_HOST = os.getenv("PANEL_HOST", "https://panel.xsystemshosting.com")
SERVER_ID = os.getenv("SERVER_ID", "994c56ab")
BOT_DIR = os.getenv("BOT_DIR", "")
GITHUB_REPO = "Hypernimtz/Idle-Hunter-Bot"
REPO = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("DEPLOY_DATA", "") or (Path.home() / "idle-hunter-data"))

# Keep in step with the upload list in .github/workflows/deploy.yml (tests/test_pi_deploy.py checks it).
FILES = ("app.py", "backend.py", "game_data.py", "event_data.py", "event_scenes.py", "looks.py",
         "leaderboard_push.py", "pending_updates.json", "requirements.txt", "art.b64")
# A commit touching one of these starts the tests on GitHub.
TRIGGERS = ("*.py", "requirements.txt", "pending_updates.json", "art.b64", ".github/workflows/deploy.yml")
STATE_FILES = ("runtime_state.json", "config.json", "lottery.json")    # live data besides the database
SERVICE = "idle-hunter"             # the bot's systemd service when this Pi runs it
BACKUP_EVERY_S = 6 * 3600
KEEP_BACKUPS = 14


def log(msg: str) -> None:
    print(msg, flush=True)


def request(url: str, *, method: str = "GET", body: bytes | None = None, headers: dict | None = None,
            timeout: int = 60, tries: int = 3) -> bytes:
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"User-Agent": "idle-hunter-deploy", **(headers or {})})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == tries:      # a bad key or a wrong path won't fix itself
                raise
        except (urllib.error.URLError, OSError):
            if attempt == tries:
                raise
        time.sleep(5)


def panel(url: str, **kw) -> bytes:
    headers = {"Authorization": f"Bearer {os.environ['PANEL_API_KEY']}", "Accept": "application/json",
               **kw.pop("headers", {})}
    return request(url, headers=headers, **kw)


def find_api() -> str:
    """Hydrodactyl serves a server under /servers/wings/<id> or /servers/elytra/<id>."""
    errors = []
    for kind in ("wings", "elytra"):
        api = f"{PANEL_HOST}/api/client/servers/{kind}/{SERVER_ID}"
        try:
            panel(f"{api}/resources")
            return api
        except Exception as e:
            errors.append(f"{kind}: {e}")
    raise RuntimeError("the panel didn't answer (401/403 means a bad API key) — " + "; ".join(errors))


def list_files(api: str, directory: str) -> list:
    query = urllib.parse.urlencode({"directory": directory})
    return [f["attributes"] for f in json.loads(panel(f"{api}/files/list?{query}"))["data"]]


def find_bot_dir(api: str) -> str:
    """Only ever a folder that already holds app.py, so nothing new is created by mistake."""
    for directory in (BOT_DIR, "/", "/root", "/home/container"):
        if not directory:
            continue
        try:
            if any(f["name"] == "app.py" for f in list_files(api, directory)):
                return directory.rstrip("/")
        except urllib.error.HTTPError:
            pass
    raise RuntimeError("no app.py found on the server; set BOT_DIR to its folder")


# ── state ──
def load_state() -> dict:
    try:
        return json.loads((DATA / "state.json").read_text())
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "state.json").write_text(json.dumps(state))


# ── deploy ──
def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True,
                          text=True, timeout=300).stdout.strip()


def pull() -> None:
    """Move this clone forward to main. Fast-forward only, so it can never throw local work away."""
    git("fetch", "--quiet", "origin", "main")
    git("merge", "--quiet", "--ff-only", "origin/main")


def files_digest() -> str:
    h = hashlib.sha256()
    for name in FILES:
        h.update(name.encode() + b"\0" + (REPO / name).read_bytes() + b"\0")
    return h.hexdigest()


def test_result(ref: str = "HEAD") -> str:
    """'success', 'failure' or 'pending': GitHub's test job for the code at ``ref``."""
    last_code_change = git("log", "-1", "--format=%H", ref, "--", *TRIGGERS)
    for sha in git("log", "-n", "30", "--format=%H", ref).split():
        url = f"https://api.github.com/repos/{GITHUB_REPO}/commits/{sha}/check-runs?check_name=test"
        runs = json.loads(request(url, headers={"Accept": "application/vnd.github+json"}))["check_runs"]
        if runs:
            run = max(runs, key=lambda r: r["id"])
            if run["status"] != "completed":
                return "pending"
            return "success" if run["conclusion"] == "success" else "failure"
        if sha == last_code_change:      # anything older tested older code
            break
    return "pending"


def power(api: str, action: str) -> None:
    panel(f"{api}/power", method="POST", body=json.dumps({"signal": action}).encode(),
          headers={"Content-Type": "application/json"})


def upload_and_restart(api: str, bot_dir: str) -> None:
    for name in FILES:
        query = urllib.parse.urlencode({"file": f"{bot_dir}/{name}"})
        log(f"uploading {name}")
        panel(f"{api}/files/write?{query}", method="POST", body=(REPO / name).read_bytes(),
              headers={"Content-Type": "text/plain"})
    power(api, "restart")


def wait_until(api: str, wanted: str) -> bool:
    for _ in range(60):
        time.sleep(5)
        try:
            if json.loads(panel(f"{api}/resources"))["attributes"]["current_state"] == wanted:
                return True
        except Exception:
            pass
    return False


def deploy(state: dict) -> None:
    pull()
    digest = files_digest()
    if digest == state.get("deployed"):
        return
    sha = git("rev-parse", "--short", "HEAD")
    result = test_result()
    if result != "success":
        log(f"{sha}: not deploying, the tests on GitHub are {'failing' if result == 'failure' else 'not finished'}")
        return
    api = find_api()
    upload_and_restart(api, find_bot_dir(api))
    state["deployed"] = digest           # recorded now: a slow start must not restart the bot every few minutes
    save_state(state)
    log(f"{sha}: deployed, the bot is running" if wait_until(api, "running")
        else f"{sha}: files uploaded, but the bot didn't report 'running' within 5 minutes — check the panel")


# ── backups ──
def download(api: str, remote_path: str, dest: Path) -> None:
    query = urllib.parse.urlencode({"file": remote_path})
    url = json.loads(panel(f"{api}/files/download?{query}"))["attributes"]["url"]
    req = urllib.request.Request(url, headers={"User-Agent": "idle-hunter-deploy"})   # signed link, no API key
    part = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(req, timeout=600) as res, open(part, "wb") as out:
        shutil.copyfileobj(res, out)
    part.replace(dest)


def database_is_sound(path: Path) -> bool:
    try:
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        try:
            return con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        finally:
            con.close()
    except sqlite3.Error:
        return False


def backup(state: dict) -> None:
    if time.time() - state.get("backup_checked", 0) < BACKUP_EVERY_S:
        return
    api = find_api()
    bot_dir = find_bot_dir(api)
    folder = DATA / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    names = sorted(f["name"] for f in list_files(api, f"{bot_dir}/backups")
                   if f["name"].startswith("idle_hunter-") and f["name"].endswith(".db"))
    if not names:
        log("no database backup on the server yet")
        return
    newest = folder / names[-1]
    if not newest.exists():
        download(api, f"{bot_dir}/backups/{names[-1]}", newest)
        if not database_is_sound(newest):
            newest.unlink()
            raise RuntimeError(f"{names[-1]} arrived damaged; will try again")
        log(f"saved backup {names[-1]}")
    present = {f["name"] for f in list_files(api, bot_dir or "/")}
    (DATA / "live").mkdir(exist_ok=True)
    for name in STATE_FILES:
        if name in present:
            download(api, f"{bot_dir}/{name}", DATA / "live" / name)
    for old in sorted(folder.glob("idle_hunter-*.db"))[:-KEEP_BACKUPS]:
        old.unlink()
    state["backup_checked"] = time.time()
    save_state(state)


# ── the Pi runs the bot itself ──
def restart_local_bot() -> None:
    """Ask the bot to save and exit; systemd starts it again. Needs no sudo: it's our own process."""
    pid = subprocess.run(["systemctl", "show", "-p", "MainPID", "--value", SERVICE],
                         capture_output=True, text=True, check=True).stdout.strip()
    if int(pid or 0) > 0:
        os.kill(int(pid), signal.SIGINT)


def install_requirements() -> None:
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "-r", str(REPO / "requirements.txt")],
                   check=True, timeout=1800)


def self_update() -> None:
    """Untested code never reaches this folder, so a crash restart can't load it either."""
    git("fetch", "--quiet", "origin", "main")
    old = git("rev-parse", "HEAD")
    if old == git("rev-parse", "origin/main"):
        return
    result = test_result("origin/main")
    if result != "success":
        log(f"not updating, the tests on GitHub are {'failing' if result == 'failure' else 'not finished'}")
        return
    before, needs = files_digest(), (REPO / "requirements.txt").read_bytes()
    git("merge", "--quiet", "--ff-only", "origin/main")
    if files_digest() == before:         # only docs, tests or tools changed
        return
    if (REPO / "requirements.txt").read_bytes() != needs:
        try:
            install_requirements()
        except Exception:
            git("reset", "--quiet", "--keep", old)     # try again next time
            raise
    restart_local_bot()
    log(f"updated to {git('rev-parse', '--short', 'HEAD')} and restarted the bot")


def check_moved_database(path: Path) -> None:
    con = sqlite3.connect(path)
    try:
        sound = con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        tables = con.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")      # fold the -wal file into the database
    finally:
        con.close()
    if not sound or not tables:
        raise RuntimeError("the database arrived damaged or empty")


def migrate() -> None:
    """Stop the bot on the panel and copy its data into this folder. The panel's files are left as
    they are; if anything goes wrong the bot there is started again."""
    if (REPO / "idle_hunter.db").exists():
        raise RuntimeError("there is already a database here; nothing was changed")
    api = find_api()
    bot_dir = find_bot_dir(api)
    missing = {"idle_hunter.db", "token.env"} - {f["name"] for f in list_files(api, bot_dir or "/")}
    if missing:
        raise RuntimeError(f"the server has no {', '.join(sorted(missing))}; nothing was changed")
    log("stopping the bot on the panel...")
    power(api, "stop")
    try:
        if not wait_until(api, "offline"):
            raise RuntimeError("the bot on the panel didn't stop")
        present = {f["name"] for f in list_files(api, bot_dir or "/")}
        wanted = ["idle_hunter.db", "idle_hunter.db-wal", "token.env", "admin_actions.log", *STATE_FILES]
        with tempfile.TemporaryDirectory(dir=REPO) as tmp:
            for name in wanted:
                if name in present:
                    log(f"copying {name}")
                    download(api, f"{bot_dir}/{name}", Path(tmp) / name)
            check_moved_database(Path(tmp) / "idle_hunter.db")
            env = Path(tmp) / "token.env"
            lines = env.read_bytes().splitlines(keepends=True)     # a BACKUP_DIR path from the host won't exist here
            env.write_bytes(b"".join(b"# " + x if x.lstrip().startswith(b"BACKUP_DIR") else x for x in lines))
            os.chmod(env, 0o600)
            # the database goes last: the bot's service only starts once it is there
            for name in sorted(wanted, key=lambda n: n == "idle_hunter.db"):
                if name != "idle_hunter.db-wal" and (Path(tmp) / name).exists():
                    (Path(tmp) / name).replace(REPO / name)
    except BaseException:
        log("that failed, so the bot on the panel is being started again")
        power(api, "start")
        raise
    log("your data is on the Pi; the bot on the panel is stopped — don't start it again")


def main() -> int:
    if "--self-update" in sys.argv:
        try:
            self_update()
        except Exception as e:
            log(f"update failed: {e}")
            return 1
        return 0
    if not os.getenv("PANEL_API_KEY"):
        log("PANEL_API_KEY is not set")
        return 1
    if "--check" in sys.argv:
        bot_dir = find_bot_dir(find_api())
        log(f"the panel accepts the key; the bot is in {bot_dir or '/'}")
        return 0
    if "--migrate" in sys.argv:
        try:
            migrate()
        except Exception as e:
            log(f"move failed: {e}")
            return 1
        return 0
    DATA.mkdir(parents=True, exist_ok=True)
    state = load_state()
    failed = 0
    for job in (backup, deploy):         # one failing never stops the other; the timer tries again
        try:
            job(state)
        except Exception as e:
            log(f"{job.__name__} failed: {e}")
            failed = 1
    return failed


if __name__ == "__main__":
    sys.exit(main())
