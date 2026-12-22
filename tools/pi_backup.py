#!/usr/bin/env python3
"""Uploads copies of the live data from the Pi to a PRIVATE GitHub repository, once a day.

The repository holds a single commit that is replaced each time, so it doesn't grow; inside it are the
last 14 daily database snapshots and the other data files. token.env is never uploaded.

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


def snapshot() -> None:
    """One consistent copy of the database per day, safe while the bot is writing to it."""
    folder = DATA / "daily"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"idle_hunter-{datetime.now(timezone.utc):%Y%m%d}.db"
    part = dest.with_name(dest.name + ".part")
    part.unlink(missing_ok=True)
    src = sqlite3.connect(f"file:{(REPO / 'idle_hunter.db').as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        dst = sqlite3.connect(part)
        try:
            src.backup(dst)
            sound = dst.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            tables = dst.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        finally:
            dst.close()
    finally:
        src.close()
    if not sound or not tables:          # never replace good copies with a broken or empty one
        part.unlink(missing_ok=True)
        raise RuntimeError("the database is damaged or empty; the last upload was left as it is")
    part.replace(dest)
    for old in sorted(folder.glob("idle_hunter-*.db"))[:-KEEP_DAYS]:
        old.unlink()


def upload(url: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        git("init", "--quiet", cwd=tmp)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=tmp)
        # Replacing the commit would wipe whatever is there, so only ever replace our own.
        if git("ls-remote", url, "refs/heads/main", cwd=tmp).stdout.strip():
            git("fetch", "--quiet", "--depth=1", url, "main", cwd=tmp)
            if git("log", "-1", "--format=%s", "FETCH_HEAD", cwd=tmp).stdout.strip() != MESSAGE:
                raise RuntimeError("that repository has other things in it; use a new, empty one")
        (Path(tmp) / "backups").mkdir()
        for path in sorted((DATA / "daily").glob("idle_hunter-*.db")):
            shutil.copy2(path, Path(tmp) / "backups" / path.name)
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
