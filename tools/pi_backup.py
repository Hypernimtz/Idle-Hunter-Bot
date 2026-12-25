#!/usr/bin/env python3
"""Uploads copies of the live data from the Pi to a PRIVATE GitHub repository, twice a day.

The repository holds a single commit that is replaced each time, so it doesn't grow; inside it are the
last 14 daily database snapshots (the second upload of a day replaces that day's first), each with the .json files from the same moment (files-<day>), plus the
newest data files. token.env is never uploaded: keep your own copy of it.

Needs BACKUP_REPO=owner/name in the environment (see pi_backup_setup.sh). Standard library only.
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("DEPLOY_DATA", "") or (Path.home() / "idle-hunter-data"))
KEY = Path.home() / ".ssh" / "idle_backup"
FILES = ("runtime_state.json", "config.json", "lottery.json", "admin_actions.log")
KEEP_DAYS = 14
MESSAGE = "Idle Hunter backup"


def git(*args: str, cwd=None, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0",
           "GIT_SSH_COMMAND": f'ssh -i "{KEY}" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new'}
    res = subprocess.run(["git", "-c", "user.name=Idle Hunter Pi", "-c", "user.email=pi@localhost",
                          "-c", "core.autocrlf=false", "-c", "credential.helper=", *args],
                         cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    if check and res.returncode:
        raise RuntimeError(f"git {args[0]} failed: {res.stderr.strip()[-300:]}")
    return res


def is_public(name: str) -> bool:
    """Anyone can list a public repository without signing in; a private one refuses."""
    return git("ls-remote", f"https://github.com/{name}.git", check=False).returncode == 0


def trim(folder: Path) -> None:
    """Keep the newest KEEP_DAYS databases, and the files that belong to them."""
    dbs = sorted(folder.glob("idle_hunter-*.db"))
    for old in dbs[:-KEEP_DAYS]:
        old.unlink()
    kept = {p.stem.split("-")[1] for p in dbs[-KEEP_DAYS:]}
    for old in folder.glob("files-*"):
        if old.name.split("-")[1] not in kept:
            shutil.rmtree(old)


def snapshot() -> None:
    """One consistent copy of the database per day (the newest of that day), safe while the bot is writing to it."""
    folder = DATA / "daily"
    folder.mkdir(parents=True, exist_ok=True)
    day = f"{datetime.now(timezone.utc):%Y%m%d}"
    dest = folder / f"idle_hunter-{day}.db"
    part = dest.with_name(dest.name + ".part")
    part.unlink(missing_ok=True)
    src = sqlite3.connect(f"file:{(REPO / 'idle_hunter.db').as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        dst = sqlite3.connect(part)
        try:
            src.backup(dst)
            good = (dst.execute("PRAGMA quick_check").fetchone()[0] == "ok"
                    and dst.execute("SELECT count(*) FROM users").fetchone()[0] > 0)
        except sqlite3.DatabaseError:
            good = False
        finally:
            dst.close()
    finally:
        src.close()
    if not good:                         # never replace good copies with a broken or empty one
        part.unlink(missing_ok=True)
        raise RuntimeError("the database is damaged or has no players; the last upload was left as it is")
    part.replace(dest)
    beside = folder / f"files-{day}"     # a duel or lottery only adds up with the database of the same moment
    beside.mkdir(exist_ok=True)
    for name in FILES:
        if name.endswith(".json") and (REPO / name).is_file():
            shutil.copy2(REPO / name, beside / name)
    trim(folder)


def upload(url: str) -> None:
    for left in DATA.glob("upload-*"):   # from a run that was cut off
        shutil.rmtree(left, ignore_errors=True)
    # On the card, not in /tmp: that can be in memory, and this needs many times the database's size.
    with tempfile.TemporaryDirectory(dir=DATA, prefix="upload-", ignore_cleanup_errors=True) as tmp:
        git("init", "--quiet", cwd=tmp)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=tmp)
        # Replacing the commit would wipe whatever is there, so only ever replace our own.
        if git("ls-remote", url, "refs/heads/main", cwd=tmp).stdout.strip():
            git("fetch", "--quiet", "--depth=1", url, "main", cwd=tmp)
            if git("log", "-1", "--format=%s", "FETCH_HEAD", cwd=tmp).stdout.strip() != MESSAGE:
                raise RuntimeError("that repository has other things in it; use a new, empty one")
            # Start from the copies already there, so a new Pi with an empty folder can't wipe them.
            git("checkout", "--quiet", "FETCH_HEAD", "--", "backups", cwd=tmp)
        shutil.copytree(DATA / "daily", Path(tmp) / "backups", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.part"))
        trim(Path(tmp) / "backups")
        for name in FILES:
            if (REPO / name).is_file():
                shutil.copy2(REPO / name, Path(tmp) / name)
        git("add", "--all", "--force", cwd=tmp)
        git("commit", "--quiet", "-m", MESSAGE, cwd=tmp)
        git("push", "--quiet", "--force", url, "main", cwd=tmp)


def run(name: str, url: str = "") -> None:
    if name.lower().endswith("/idle-hunter-bot"):
        raise RuntimeError("that is the bot's code repository; make a separate one for backups")
    if is_public(name):
        raise RuntimeError(f"{name} is public — players' data must go to a private repository")
    snapshot()
    upload(url or f"git@github.com:{name}.git")
    (DATA / "last_upload").write_text(datetime.now(timezone.utc).isoformat(timespec="seconds"))


def main() -> int:
    name = os.getenv("BACKUP_REPO", "").strip()
    if name.count("/") != 1:
        print("BACKUP_REPO must look like owner/name")
        return 1
    try:
        run(name)
    except Exception as e:
        print(f"backup upload failed: {e}")
        return 1
    print(f"backup uploaded to {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
