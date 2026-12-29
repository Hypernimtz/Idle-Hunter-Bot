"""
backend.py — Persistence, locking, transaction helpers, typed models, and migration.

Deliberately imports nothing from bot.py, game_data.py, or discord so it can
be used in tests and analysis scripts without a running bot.
"""
from __future__ import annotations

import asyncio
import copy
import csv
import hashlib
import itertools
import json
import logging
import os
import sqlite3
import time
from contextlib import asynccontextmanager, AsyncExitStack
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional, Any, Callable

logger = logging.getLogger(__name__)

DEGRADED_MODE = False

# Set once this process has lost (or never won) the single-instance lock. From
# then on our in-memory state is stale relative to whoever holds the lock, so
# every bulk write below becomes a no-op — otherwise the shutdown flush would
# overwrite the live instance's newer data with ours.
SAVES_DISABLED = False

def disable_saves() -> None:
    global SAVES_DISABLED
    SAVES_DISABLED = True

# backend.py - Add these imports at the top
import aiosqlite
from contextlib import asynccontextmanager
import json

# Replace the PostgreSQL/Redis section with SQLite:

_pool: Optional[aiosqlite.Connection] = None
_db_path = os.getenv("SQLITE_PATH", "idle_hunter.db")

async def init_databases():
    """Initialize SQLite database connection and create tables"""
    global _pool
    _pool = await aiosqlite.connect(_db_path)
    await _pool.execute("PRAGMA journal_mode=WAL")  # Better concurrency
    await _pool.execute("PRAGMA foreign_keys=ON")
    # WAL + NORMAL is the standard safe pairing (fsync only at checkpoints, still
    # crash-consistent); busy_timeout makes a briefly-locked DB wait, not error.
    await _pool.execute("PRAGMA synchronous=NORMAL")
    await _pool.execute("PRAGMA busy_timeout=5000")
    await init_schema()

def _backup_dir(backup_dir: str | None = None) -> Path:
    return Path(backup_dir or os.getenv("BACKUP_DIR", "") or (Path(_db_path).resolve().parent / "backups"))

_backup_lock = asyncio.Lock()              # one backup at a time: the names only differ by the second

BACKUP_KEEP_NEWEST = 3        # the last few restarts ...
BACKUP_KEEP_DAYS   = 7        # ... plus the newest backup of today and of each of the six days before


def backups_to_delete(names: list, today: date, keep: int = BACKUP_KEEP_NEWEST, days: int = BACKUP_KEEP_DAYS) -> list:
    """Which backup files (idle_hunter-YYYYMMDD-HHMMSS.db, UTC) may go: not one of the newest `keep`, and not the newest of
    its day within the last `days` days. A name that isn't a backup's is never touched."""
    dated = {}
    for n in names:
        try:
            dated[n] = datetime.strptime(n, "idle_hunter-%Y%m%d-%H%M%S.db")
        except ValueError:
            pass
    newest_first = sorted(dated, key=dated.get, reverse=True)
    spare = set(newest_first[:keep])
    seen = set()
    for n in newest_first:
        day = dated[n].date()
        if day not in seen:
            seen.add(day)
            if (today - day).days < days:
                spare.add(n)
    return [n for n in newest_first if n not in spare]


async def backup_database(backup_dir: str | None = None, keep: int = BACKUP_KEEP_NEWEST) -> str | None:
    async with _backup_lock:
        return await _backup_database(backup_dir, keep)

async def _backup_database(backup_dir: str | None, keep: int) -> str | None:
    """Write a consistent snapshot of the live DB (online backup API — safe while the
    bot is running, unlike copying the file) and prune the old ones (see backups_to_delete).
    Returns the new backup's path, or None if there is no open DB."""
    if _pool is None:
        return None
    dest_dir = _backup_dir(backup_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"idle_hunter-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.db"
    # Copy from a SEPARATE read-only connection, in a worker thread. Both obvious
    # options on the shared connection fail: VACUUM INTO errors with "cannot VACUUM
    # from within a transaction" and the backup API spins forever — the bot's one
    # connection nearly always has some coroutine's uncommitted write pending. In
    # WAL mode a second connection just reads the last committed snapshot and never
    # blocks (or is blocked by) the bot's writers.
    src_path = str(Path(_db_path).resolve())

    def _copy() -> None:
        src = sqlite3.connect(f"file:{Path(src_path).as_posix()}?mode=ro", uri=True, timeout=30)
        try:
            dst = sqlite3.connect(str(dest))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()

    try:
        await asyncio.wait_for(asyncio.to_thread(_copy), timeout=120)
    except BaseException:
        try:
            dest.unlink()
        except OSError:
            pass
        raise
    old = backups_to_delete([p.name for p in dest_dir.glob("idle_hunter-*.db")], datetime.now(timezone.utc).date(), keep)
    for name in old if keep > 0 else []:
        try:
            (dest_dir / name).unlink()
        except OSError:
            pass
    return str(dest)

async def close_databases():
    """Close SQLite connection (idempotent)."""
    global _pool
    if _pool is not None:
        try:
            await _pool.close()
        finally:
            _pool = None

async def init_schema():
    """Create all tables if they don't exist"""
    async with _pool.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            data TEXT NOT NULL,  -- JSON stored as TEXT
            username TEXT,
            level INTEGER DEFAULT 1,
            money INTEGER DEFAULT 0,
            prestige INTEGER DEFAULT 0,
            last_active TEXT DEFAULT CURRENT_TIMESTAMP,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """): pass
    
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS tribes (
            name TEXT PRIMARY KEY,
            data TEXT NOT NULL,
            level INTEGER DEFAULT 1,
            member_count INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS economy_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            source TEXT NOT NULL,
            delta INTEGER NOT NULL,
            balance_after INTEGER NOT NULL,
            currency TEXT DEFAULT 'money',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await _pool.execute("""
        CREATE INDEX IF NOT EXISTS idx_economy_log_currency_created
        ON economy_log(currency, created_at)
    """)

    # What is left of economy_log rows older than ECONOMY_LOG_DAYS once economy_log_trim deletes them: permanent
    # totals per day, and the same amounts per player, because the all-time figures leave out whoever is a tester now.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS economy_daily (
            day TEXT NOT NULL, currency TEXT NOT NULL, source TEXT NOT NULL,
            earned INTEGER NOT NULL, spent INTEGER NOT NULL,
            PRIMARY KEY (day, currency, source)
        ) WITHOUT ROWID
    """)
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS economy_user_totals (
            currency TEXT NOT NULL, source TEXT NOT NULL, user_id TEXT NOT NULL,
            earned INTEGER NOT NULL, spent INTEGER NOT NULL, last_at TEXT,
            PRIMARY KEY (currency, source, user_id)
        ) WITHOUT ROWID
    """)

    # Product analytics — funnel + retention events (Idle Hunter V2). Never
    # holds anything a player couldn't see about themselves; metadata is a small
    # JSON blob. Written through the buffered helpers further down this file.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS analytics_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            event TEXT NOT NULL,
            metadata TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Per-guild cooperative weekly goals (Idle Hunter V2, Phase 33-34). Kept in
    # SQLite rather than runtime_state.json so thousands of guilds scale.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS guild_progress (
            guild_id TEXT PRIMARY KEY,
            week_tag TEXT NOT NULL,
            progress INTEGER DEFAULT 0,
            goal INTEGER DEFAULT 0,
            reward_sent INTEGER DEFAULT 0,
            data TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS guild_contributions (
            guild_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            week_tag TEXT NOT NULL,
            contribution INTEGER DEFAULT 0,
            PRIMARY KEY (guild_id, user_id, week_tag)
        )
    """)
    for _col in ("day TEXT DEFAULT ''", "day_n INTEGER DEFAULT 0"):     # how much of the daily limit is used
        try:
            await _pool.execute(f"ALTER TABLE guild_contributions ADD COLUMN {_col}")
        except Exception:
            pass     # already there

    # Referral program (Idle Hunter V2, Phase 35-39). A player has exactly one
    # referrer forever (referred_id PRIMARY KEY); the reward only fires once the
    # referred account actually plays (see qualification checks in app.py).
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS referral_codes (
            user_id TEXT UNIQUE NOT NULL,
            code TEXT PRIMARY KEY NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS referrals (
            referred_id TEXT PRIMARY KEY,
            referrer_id TEXT NOT NULL,
            code TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            qualified_at TEXT,
            reward_claimed INTEGER DEFAULT 0
        )
    """)

    # Referral delivery tracking (crash-safe payouts): qualification is recorded once with a fixed sequence
    # number (so each milestone belongs to exactly one referral), and each side's reward is flagged delivered
    # only AFTER it was saved on the player. NULL qual_seq = a pre-migration row (already paid).
    for _col in ("qual_seq INTEGER", "referred_paid INTEGER DEFAULT 0", "referrer_paid INTEGER DEFAULT 0"):
        try:
            await _pool.execute(f"ALTER TABLE referrals ADD COLUMN {_col}")
        except Exception:
            pass     # already there
    await _pool.execute(
        "UPDATE referrals SET referred_paid = 1, referrer_paid = 1 "
        "WHERE reward_claimed = 1 AND qual_seq IS NULL AND referred_paid = 0 AND referrer_paid = 0")
    await _pool.commit()

    # Single-row table used to enforce "only one live bot instance" (see
    # claim_instance_lock). Two instances on one token double every payout / DM.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS bot_instance (
            id          INTEGER PRIMARY KEY CHECK (id = 1),
            instance_id TEXT NOT NULL,
            hostname    TEXT,
            pid         INTEGER,
            claimed_at  TEXT DEFAULT CURRENT_TIMESTAMP,
            heartbeat   REAL NOT NULL
        )
    """)

    # Player market listings (2026-09-27). One JSON row per active listing; the
    # listed items are held here (escrow), not in the seller's inventory.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS market_listings (
            listing_id TEXT PRIMARY KEY,
            data       TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # economy_log: which item / who it concerned, and which command or button did it (older rows: blank).
    for _col in ("detail", "ctx"):
        try:
            await _pool.execute(f"ALTER TABLE economy_log ADD COLUMN {_col} TEXT DEFAULT ''")
        except Exception:
            pass     # already there

    # Item ledger (/inspect): every change to a tracked inventory, with the command or
    # button that caused it. economy_log already covers ◈ and 💎; this covers ammo, crates,
    # items, trophies, shards, crystals, gemstones, healing items and tools.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS item_log (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       TEXT NOT NULL,
            kind          TEXT NOT NULL,
            name          TEXT NOT NULL,
            delta         INTEGER NOT NULL,
            balance_after INTEGER NOT NULL,
            source        TEXT NOT NULL,
            created_at    TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_item_log_user ON item_log(user_id, created_at)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_item_log_name ON item_log(name, created_at)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_item_log_created ON item_log(created_at)")   # the daily prune
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_economy_log_user ON economy_log(user_id, created_at)")

    # Giveaways / loot drops / number guesses / hunt races (/giveaway). One JSON row
    # each so a restart resumes them; ended rows linger a while for a reroll (/giveaway list).
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS giveaways (
            giveaway_id TEXT PRIMARY KEY,
            data        TEXT NOT NULL,
            updated_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Mythical creatures that beat a player and are still loose in a server, one JSON row each. The row goes away in the
    # same transaction that pays for the creature, so it can never be paid twice.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS loose_creatures (
            creature_id TEXT PRIMARY KEY,
            guild_id    TEXT NOT NULL,
            data        TEXT NOT NULL,
            updated_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Who holds the crown of which region today, one JSON row per server ({"day": ..., "r": {region: [player, animal, when]}}).
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS server_crowns (
            guild_id    TEXT PRIMARY KEY,
            data        TEXT NOT NULL,
            updated_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # The backgrounds players sent for their profile card, one small JPEG each. `version` is the time it was sent: the team
    # approves one version, never whatever is there by then.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS card_backgrounds (
            user_id     TEXT PRIMARY KEY,
            version     INTEGER NOT NULL,
            jpeg        BLOB NOT NULL
        )
    """)
    # The same for the pictures players sent for the banner at the top of the card.
    await _pool.execute("""
        CREATE TABLE IF NOT EXISTS card_banners (
            user_id     TEXT PRIMARY KEY,
            version     INTEGER NOT NULL,
            jpeg        BLOB NOT NULL
        )
    """)

    # Create indexes
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_users_level ON users(level DESC)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_users_money ON users(money DESC)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_users_prestige ON users(prestige DESC)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_tribes_level ON tribes(level DESC)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_analytics_event ON analytics_events(event, created_at)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_analytics_user ON analytics_events(user_id, created_at)")
    await _pool.execute("CREATE INDEX IF NOT EXISTS idx_referrals_referrer ON referrals(referrer_id)")
    await _pool.commit()

# Upsert that keeps immutable columns (created_at, last_active) intact — plain
# INSERT OR REPLACE deletes + re-inserts the row, resetting those defaults.
_USER_UPSERT = """
    INSERT INTO users (user_id, data, username, level, money, prestige, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
    ON CONFLICT(user_id) DO UPDATE SET
        data=excluded.data, username=excluded.username, level=excluded.level,
        money=excluded.money, prestige=excluded.prestige, updated_at=excluded.updated_at
"""

# Rows serialised + written per step. json.dumps of every player used to run in one
# uninterrupted burst on the event loop (and one giant commit on the single DB
# connection), stalling every click behind it. Chunking bounds each stall to a few
# ms and lets small saves (a form submit, a purchase) interleave with a full save.
_SAVE_CHUNK = 40

# What each player's row on disk holds: uid -> fingerprint of its JSON text. This is what lets the autosave skip
# rows that didn't change, so it may only ever err towards writing:
#   - the fingerprint is dropped BEFORE a write is queued and put back only once that write is committed, and only
#     if no later write of the same player was queued meanwhile. Failed, canceled or overlapping = unknown = written.
#   - it is compared with the player's whole JSON, never with a "changed" flag, so a change made anywhere counts.
#   - it starts empty, so the first autosave after a restart writes everybody, as does one every few hours.
_saved_sig: dict[str, bytes] = {}
_save_seq: dict[str, int] = {}                 # uid -> number of the last write queued for it
_save_counter = itertools.count(1)
_FULL_SAVE_EVERY = 6 * 3600
_last_full_save = 0.0

def _user_row(uid: str, data: dict) -> tuple:
    return (uid, json.dumps(data), data.get("username", ""),
            data.get("level", 1), data.get("money", 0), data.get("prestige", 0))

def _row_sig(row: tuple) -> bytes:
    return hashlib.blake2b(row[1].encode("utf-8", "surrogatepass"), digest_size=16).digest()

def _rows_queued(uids) -> int:
    """These players' rows are about to be written (or deleted): what is on disk is unknown until it lands."""
    n = next(_save_counter)
    for uid in uids:
        _saved_sig.pop(uid, None)
        _save_seq[uid] = n
    return n

def _rows_landed(n: int, sigs: dict[str, bytes]) -> None:
    for uid, sig in sigs.items():
        if _save_seq.get(uid) == n:
            _saved_sig[uid] = sig

async def _write_user_rows(rows: list[tuple]) -> None:
    """Write and commit these rows as one unit on the connection's own thread: all of them or none, and no other
    coroutine's statement can land between the write and its commit."""
    sigs = {r[0]: _row_sig(r) for r in rows}
    n = _rows_queued(sigs)

    def work(conn):
        conn.execute("SAVEPOINT user_rows")
        try:
            conn.executemany(_USER_UPSERT, rows)
            conn.execute("RELEASE user_rows")
        except BaseException:
            try:
                conn.execute("ROLLBACK TO user_rows")
                conn.execute("RELEASE user_rows")
            except sqlite3.Error:
                pass                                  # the first error is the one to report
            raise
        conn.commit()

    await _pool._execute(work, _pool._conn)
    _rows_landed(n, sigs)

async def bulk_save_users(users: dict[str, dict]):
    """Save many users, a chunk at a time, yielding to the event loop between
    chunks. Each user is serialised atomically within one loop step, so every row
    is a consistent snapshot even though the whole save spans several steps."""
    uids = list(users)                   # snapshot of membership; values read per chunk
    for start in range(0, len(uids), _SAVE_CHUNK):
        if SAVES_DISABLED:
            return
        rows = [_user_row(uid, users[uid]) for uid in uids[start:start + _SAVE_CHUNK] if uid in users]
        if rows:
            await _write_user_rows(rows)
        if start + _SAVE_CHUNK < len(uids):
            await asyncio.sleep(0)

async def save_changed_users(users: dict[str, dict], step: int = 10) -> list[str]:
    """Write the users whose data differs from what is on disk, a few per loop step. Never raises for a bad row:
    each one that fails is retried on its own, and the ids still unsaved are returned (the next run tries again)."""
    global _last_full_save
    if time.monotonic() - _last_full_save >= _FULL_SAVE_EVERY:
        _last_full_save = time.monotonic()
        _saved_sig.clear()
    failed: list[str] = []
    uids = list(users)
    for start in range(0, len(uids), step):
        if SAVES_DISABLED:
            return failed
        part, rows = [u for u in uids[start:start + step] if u in users], []
        try:
            rows = [r for r in (_user_row(u, users[u]) for u in part) if _saved_sig.get(r[0]) != _row_sig(r)]
            if rows:
                await _write_user_rows(rows)
        except Exception as e:
            print(f"saving {len(rows) or len(part)} players failed, retrying one by one: {e}")
            for u in part:
                try:
                    row = _user_row(u, users[u]) if u in users and not SAVES_DISABLED else None
                    if row and _saved_sig.get(u) != _row_sig(row):
                        await _write_user_rows([row])
                except Exception as e2:
                    failed.append(u)
                    print(f"  could not save {u}: {e2}")
        if start + step < len(uids):
            await asyncio.sleep(0)
    return failed

async def delete_user(user_id: str) -> None:
    """Permanently remove a user row from SQLite."""
    _rows_queued([str(user_id)])
    await _pool.execute("DELETE FROM users WHERE user_id = ?", (str(user_id),))
    await _pool.commit()

_TRIBE_UPSERT = """
    INSERT INTO tribes (name, data, level, member_count, updated_at)
    VALUES (?, ?, ?, ?, datetime('now'))
    ON CONFLICT(name) DO UPDATE SET
        data=excluded.data, level=excluded.level,
        member_count=excluded.member_count, updated_at=excluded.updated_at
"""

def _tribe_row(name: str, data: dict) -> tuple:
    _r = data.get("roles", {})
    member_count = (1 + len(_r.get("officer", [])) + len(_r.get("members", []))
                    + len(_r.get("recruits", [])))
    return (name, json.dumps(data), data.get("level", 1), member_count)

_dirty_tribes: set[str] = set()
_dirty_all_tribes = False

def mark_tribes_dirty(*names: str) -> None:
    """Record which tribes a transaction touched so the flush rewrites only those.
    No names = "could have been any" -> the next flush writes every tribe."""
    global _dirty_all_tribes
    if names:
        _dirty_tribes.update(names)
    else:
        _dirty_all_tribes = True

def take_dirty_tribes() -> tuple[set[str], bool]:
    """Pop and return (dirty tribe names, all_dirty)."""
    global _dirty_all_tribes
    names, all_dirty = set(_dirty_tribes), _dirty_all_tribes
    _dirty_tribes.clear()
    _dirty_all_tribes = False
    return names, all_dirty

async def delete_tribe(name: str) -> None:
    """Remove a disbanded tribe's row — without this it reloaded from SQLite on the
    next restart, resurrecting a tribe whose leader had already left."""
    if SAVES_DISABLED:
        return
    await _pool.execute("DELETE FROM tribes WHERE name = ?", (name,))
    await _pool.commit()

# ── Player market ──────────────────────────────────────────────
async def market_load() -> dict[str, dict]:
    if _pool is None:
        return {}
    async with _pool.execute("SELECT listing_id, data FROM market_listings") as cur:
        return {row[0]: json.loads(row[1]) for row in await cur.fetchall()}

async def market_save(listing: dict) -> None:
    if SAVES_DISABLED or _pool is None:
        return
    await _pool.execute(
        """INSERT INTO market_listings (listing_id, data, updated_at)
           VALUES (?, ?, datetime('now'))
           ON CONFLICT(listing_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at""",
        (listing["id"], json.dumps(listing)))
    await _pool.commit()

def market_upsert_sql(listing: dict) -> tuple:
    """(sql, params) for a listing row, for a transaction's `extra` list (see multi_user_transaction)."""
    return ("""INSERT INTO market_listings (listing_id, data, updated_at)
               VALUES (?, ?, datetime('now'))
               ON CONFLICT(listing_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at""",
            (listing["id"], json.dumps({k: v for k, v in listing.items() if k != "pending"})))

def market_delete_sql(listing_id: str) -> tuple:
    return ("DELETE FROM market_listings WHERE listing_id = ?", (listing_id,))

async def market_delete(listing_id: str) -> None:
    if SAVES_DISABLED or _pool is None:
        return
    await _pool.execute("DELETE FROM market_listings WHERE listing_id = ?", (listing_id,))
    await _pool.commit()

# ── Loose creatures ("the one that got away") ──────────────────
async def loose_load() -> dict[str, dict]:
    if _pool is None:
        return {}
    async with _pool.execute("SELECT creature_id, data FROM loose_creatures") as cur:
        return {row[0]: json.loads(row[1]) for row in await cur.fetchall()}

def loose_upsert_sql(c: dict) -> tuple:
    """(sql, params) for a transaction's `extra` list (see multi_user_transaction)."""
    return ("""INSERT INTO loose_creatures (creature_id, guild_id, data, updated_at)
               VALUES (?, ?, ?, datetime('now'))
               ON CONFLICT(creature_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at""",
            (c["id"], c["g"], json.dumps(c)))

def loose_delete_sql(creature_id: str) -> tuple:
    return ("DELETE FROM loose_creatures WHERE creature_id = ?", (creature_id,))

async def loose_delete(creature_ids) -> None:
    if SAVES_DISABLED or _pool is None:
        return
    await _pool.executemany("DELETE FROM loose_creatures WHERE creature_id = ?", [(i,) for i in creature_ids])
    await _pool.commit()

# ── Crowns ("the rarest catch of the day") ─────────────────────
async def crowns_load() -> dict[str, dict]:
    if _pool is None:
        return {}
    async with _pool.execute("SELECT guild_id, data FROM server_crowns") as cur:
        return {row[0]: json.loads(row[1]) for row in await cur.fetchall()}

def crowns_upsert_sql(guild_id: str, state: dict) -> tuple:
    """(sql, params) for a transaction's `extra` list (see multi_user_transaction)."""
    return ("""INSERT INTO server_crowns (guild_id, data, updated_at) VALUES (?, ?, datetime('now'))
               ON CONFLICT(guild_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at""",
            (guild_id, json.dumps(state)))

async def crowns_delete(guild_ids) -> None:
    if SAVES_DISABLED or _pool is None:
        return
    await _pool.executemany("DELETE FROM server_crowns WHERE guild_id = ?", [(g,) for g in guild_ids])
    await _pool.commit()

# ── Players' own pictures on the profile card: "bg" the background, "bn" the banner ──
_CARD_TABLES = {"bg": "card_backgrounds", "bn": "card_banners"}

async def background_get(user_id: str, version: int, kind: str = "bg") -> bytes | None:
    if _pool is None:
        return None
    async with _pool.execute(f"SELECT jpeg FROM {_CARD_TABLES[kind]} WHERE user_id = ? AND version = ?", (str(user_id), int(version))) as cur:
        row = await cur.fetchone()
    return bytes(row[0]) if row else None

def background_upsert_sql(user_id: str, version: int, jpeg: bytes, kind: str = "bg") -> tuple:
    """(sql, params) for a transaction's `extra` list (see multi_user_transaction)."""
    return (f"""INSERT INTO {_CARD_TABLES[kind]} (user_id, version, jpeg) VALUES (?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET version=excluded.version, jpeg=excluded.jpeg""", (str(user_id), int(version), jpeg))

def background_delete_sql(user_id: str, kind: str = "bg") -> tuple:
    return (f"DELETE FROM {_CARD_TABLES[kind]} WHERE user_id = ?", (str(user_id),))

# ── Item ledger (/inspect) ─────────────────────────────────────
_item_buffer: list[tuple] = []
_ITEM_BUFFER_MAX = 20_000

def log_item_event(user_id, kind: str, name: str, delta: int, balance_after: int, source: str) -> None:
    """Queue one inventory change. Synchronous and cheap — the periodic task writes it."""
    if not delta:
        return
    if len(_item_buffer) >= _ITEM_BUFFER_MAX:         # DB stuck? drop the oldest half, never grow forever
        del _item_buffer[:_ITEM_BUFFER_MAX // 2]
    _item_buffer.append((str(user_id), kind, name, int(delta), int(balance_after), (source or "system")[:80]))

async def flush_item_buffer() -> int:
    """Write everything queued. Returns rows written."""
    global _item_buffer
    if not _item_buffer:
        return 0
    rows, _item_buffer = _item_buffer, []
    if SAVES_DISABLED or _pool is None:
        return 0
    try:
        await _pool.executemany(
            "INSERT INTO item_log (user_id, kind, name, delta, balance_after, source) VALUES (?, ?, ?, ?, ?, ?)", rows)
        await _pool.commit()
    except Exception:
        _item_buffer = (rows + _item_buffer)[-_ITEM_BUFFER_MAX:]     # keep them for the next try
        raise
    return len(rows)

async def item_log_prune(days: int = 45) -> int:
    if _pool is None:
        return 0
    cur = await _pool.execute("DELETE FROM item_log WHERE created_at < datetime('now', ?)", (f"-{int(days)} days",))
    await _pool.commit()
    return cur.rowcount or 0

def _ledger_where(kinds, search, days):
    conds, params = [], []
    if kinds:
        conds.append("kind IN (%s)" % ",".join("?" * len(kinds)))
        params += list(kinds)
    if search:
        conds.append("(LOWER(source) LIKE ? OR LOWER(name) LIKE ? OR LOWER(detail) LIKE ? OR LOWER(ctx) LIKE ?)")
        like = "%" + search.lower().replace("%", "").replace("_", "") + "%"
        params += [like, like, like, like]
    if days:
        conds.append("created_at >= datetime('now', ?)")
        params.append(f"-{int(days)} days")
    return (" WHERE " + " AND ".join(conds)) if conds else "", params

_LEDGER_UNION = """(
    SELECT created_at, currency AS kind, source, delta, balance_after, '' AS name,
           COALESCE(detail, '') AS detail, COALESCE(ctx, '') AS ctx, id AS rid, 0 AS t
      FROM economy_log WHERE user_id = ?
    UNION ALL
    SELECT created_at, kind, source, delta, balance_after, name, '' AS detail, source AS ctx, id AS rid, 1 AS t
      FROM item_log WHERE user_id = ?
)"""

async def ledger_query(user_id: str, *, kinds=None, search: str = "", days: int | None = None,
                       limit: int = 10, offset: int = 0) -> tuple[list[dict], int]:
    """One player's merged money / gem / item history, newest first. Returns (rows, total)."""
    await flush_economy_buffer()
    await flush_item_buffer()
    if _pool is None:
        return [], 0
    where, wp = _ledger_where(kinds, search, days)
    base = [str(user_id), str(user_id)]
    async with _pool.execute(f"SELECT COUNT(*) FROM {_LEDGER_UNION}{where}", base + wp) as cur:
        total = (await cur.fetchone())[0]
    async with _pool.execute(
        f"SELECT created_at, kind, name, source, delta, balance_after, detail, ctx FROM {_LEDGER_UNION}{where} "
        f"ORDER BY created_at DESC, t, rid DESC LIMIT ? OFFSET ?", base + wp + [limit, offset]) as cur:
        rows = [dict(zip(("created_at", "kind", "name", "source", "delta", "balance_after", "detail", "ctx"), r))
                for r in await cur.fetchall()]
    return rows, total

async def item_provenance(user_id: str, name: str, days: int | None = None) -> dict:
    """How one player got (and lost) one item: totals per source, most recent first-seen/last-seen."""
    await flush_item_buffer()
    out = {"gained": [], "spent": [], "recent": []}
    if _pool is None:
        return out
    since, sp = ("", [])
    if days:
        since, sp = " AND created_at >= datetime('now', ?)", [f"-{int(days)} days"]
    for key, cmp_ in (("gained", ">"), ("spent", "<")):
        async with _pool.execute(
            f"SELECT source, SUM(delta), COUNT(*), MIN(created_at), MAX(created_at) FROM item_log "
            f"WHERE user_id = ? AND LOWER(name) = LOWER(?) AND delta {cmp_} 0{since} "
            f"GROUP BY source ORDER BY ABS(SUM(delta)) DESC LIMIT 12", [str(user_id), name] + sp) as cur:
            out[key] = [dict(zip(("source", "total", "count", "first", "last"), r)) for r in await cur.fetchall()]
    async with _pool.execute(
        f"SELECT created_at, source, delta, balance_after FROM item_log "
        f"WHERE user_id = ? AND LOWER(name) = LOWER(?){since} ORDER BY created_at DESC, id DESC LIMIT 10",
        [str(user_id), name] + sp) as cur:
        out["recent"] = [dict(zip(("created_at", "source", "delta", "balance_after"), r)) for r in await cur.fetchall()]
    return out

async def item_who(name: str, days: int = 7, limit: int = 12) -> list[dict]:
    """Who gained the most of one item lately, with their biggest source."""
    await flush_item_buffer()
    if _pool is None:
        return []
    async with _pool.execute(
        """SELECT user_id,
                  SUM(CASE WHEN delta > 0 THEN delta ELSE 0 END),
                  SUM(CASE WHEN delta < 0 THEN -delta ELSE 0 END),
                  COUNT(*)
             FROM item_log
            WHERE LOWER(name) = LOWER(?) AND created_at >= datetime('now', ?)
            GROUP BY user_id ORDER BY 2 DESC LIMIT ?""", (name, f"-{int(days)} days", limit)) as cur:
        rows = await cur.fetchall()
    out = []
    for uid, gained, spent, n in rows:
        async with _pool.execute(
            """SELECT source, SUM(delta) FROM item_log
                WHERE user_id = ? AND LOWER(name) = LOWER(?) AND delta > 0 AND created_at >= datetime('now', ?)
                GROUP BY source ORDER BY 2 DESC LIMIT 1""", (uid, name, f"-{int(days)} days")) as cur:
            top = await cur.fetchone()
        out.append({"user_id": uid, "gained": gained or 0, "spent": spent or 0, "events": n,
                    "top_source": top[0] if top else "", "top_amount": top[1] if top else 0})
    return out

async def user_flow(user_id: str, days: int = 1) -> dict:
    """◈ / 💎 earned and spent by one player over the last `days`, plus their biggest source each way."""
    await flush_economy_buffer()
    out = {}
    if _pool is None:
        return out
    for cur_name in ("money", "gems"):
        async with _pool.execute(
            """SELECT COALESCE(SUM(CASE WHEN delta > 0 THEN delta ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN delta < 0 THEN -delta ELSE 0 END), 0)
                 FROM economy_log WHERE user_id = ? AND currency = ? AND created_at >= datetime('now', ?)""",
            (str(user_id), cur_name, f"-{int(days)} days")) as cur:
            earned, spent = await cur.fetchone()
        async with _pool.execute(
            """SELECT source, SUM(delta) FROM economy_log
                WHERE user_id = ? AND currency = ? AND delta > 0 AND created_at >= datetime('now', ?)
                GROUP BY source ORDER BY 2 DESC LIMIT 3""", (str(user_id), cur_name, f"-{int(days)} days")) as cur:
            top = list(await cur.fetchall())
        out[cur_name] = {"earned": earned, "spent": spent, "top": top}
    return out

# ── Giveaways ──────────────────────────────────────────────────
async def giveaways_load() -> dict[str, dict]:
    if _pool is None:
        return {}
    async with _pool.execute("SELECT giveaway_id, data FROM giveaways") as cur:
        return {r[0]: json.loads(r[1]) for r in await cur.fetchall()}

def giveaway_stmt(g: dict) -> tuple:
    """The (sql, params) that stores a giveaway, for multi_user_transaction(extra=...): money and card in one write."""
    return ("""INSERT INTO giveaways (giveaway_id, data, updated_at)
               VALUES (?, ?, datetime('now'))
               ON CONFLICT(giveaway_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at""",
            (g["id"], json.dumps(g)))


async def giveaway_save(g: dict) -> None:
    if SAVES_DISABLED or _pool is None:
        return
    await _pool.execute(*giveaway_stmt(g))
    await _pool.commit()

async def giveaway_delete(giveaway_id: str) -> None:
    if SAVES_DISABLED or _pool is None:
        return
    await _pool.execute("DELETE FROM giveaways WHERE giveaway_id = ?", (giveaway_id,))
    await _pool.commit()

async def bulk_save_tribes(tribes_dict: dict):
    """Bulk save multiple tribes — one executemany + one commit, mirroring
    bulk_save_users (a per-tribe save_tribe() loop committed once per tribe,
    which gets slow as the tribe count grows)."""
    if not tribes_dict or SAVES_DISABLED:
        return
    await _pool.executemany(_TRIBE_UPSERT, [
        _tribe_row(name, tribe_data) for name, tribe_data in tribes_dict.items()
    ])
    await _pool.commit()

# Simple cache helpers (replace Redis)
class SessionManager:
    """Simple in-memory session storage (or use dict with TTL)"""
    _sessions: dict[str, dict] = {}
    
    @staticmethod
    async def set(user_id: str, key: str, value: Any, ttl: int = 3600):
        SessionManager._sessions[f"{user_id}:{key}"] = {
            "value": value,
            "expires": time.time() + ttl
        }
    
    @staticmethod
    async def get(user_id: str, key: str) -> Any:
        data = SessionManager._sessions.get(f"{user_id}:{key}")
        if data and data["expires"] > time.time():
            return data["value"]
        SessionManager._sessions.pop(f"{user_id}:{key}", None)
        return None
    
    @staticmethod
    async def delete(user_id: str, key: str):
        SessionManager._sessions.pop(f"{user_id}:{key}", None)

class RateLimiter:
    """Simple in-memory rate limiting"""
    _hunt_cooldowns: dict[str, float] = {}
    _gamble_cooldowns: dict[str, float] = {}
    
    @staticmethod
    async def can_hunt(user_id: str, cooldown_seconds: int = 3) -> tuple[bool, float]:
        last = RateLimiter._hunt_cooldowns.get(user_id, 0)
        elapsed = time.time() - last
        if elapsed < cooldown_seconds:
            return False, cooldown_seconds - elapsed
        RateLimiter._hunt_cooldowns[user_id] = time.time()
        return True, 0
    
    @staticmethod
    async def can_gamble(user_id: str, cooldown_seconds: int = 0) -> tuple[bool, float]:
        if cooldown_seconds == 0:
            return True, 0
        last = RateLimiter._gamble_cooldowns.get(user_id, 0)
        elapsed = time.time() - last
        if elapsed < cooldown_seconds:
            return False, cooldown_seconds - elapsed
        RateLimiter._gamble_cooldowns[user_id] = time.time()
        return True, 0

# Economy log with SQLite (remove CSV file)
_economy_buffer = []
_BUFFER_SIZE = 100
_BUFFER_LOCK = asyncio.Lock()

async def log_economy_event_buffered(
    user_id: str,
    source: str,
    delta: int,
    balance_after: int,
    currency: str = "money",
    detail: str = "",
    ctx: str = "",
):
    """Buffer economy events for batch writing"""
    if delta == 0:
        return

    to_write = None
    async with _BUFFER_LOCK:
        _economy_buffer.append({
            "user_id": user_id,
            "source": source,
            "delta": delta,
            "balance_after": balance_after,
            "currency": currency,
            "detail": (detail or "")[:120],
            "ctx": (ctx or "")[:80],
        })
        if len(_economy_buffer) >= _BUFFER_SIZE:
            # Detach the batch while we still hold the lock, then write it OUTSIDE
            # the lock — calling flush_economy_buffer() here would re-acquire the
            # same non-reentrant lock and deadlock forever.
            to_write = _economy_buffer[:]
            _economy_buffer.clear()

    if to_write:
        await _write_economy_rows(to_write)

async def _write_economy_rows(rows: list) -> None:
    if not rows or _pool is None:
        return
    await _pool.executemany("""
        INSERT INTO economy_log (user_id, source, delta, balance_after, currency, detail, ctx)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, [(e["user_id"], e["source"], e["delta"], e["balance_after"], e["currency"],
           e.get("detail", ""), e.get("ctx", "")) for e in rows])
    await _pool.commit()

async def flush_economy_buffer():
    """Drain and persist whatever is currently buffered. Safe to call on its own
    (shutdown, periodic flush) — never from inside the buffer lock."""
    global _economy_buffer
    async with _BUFFER_LOCK:
        if not _economy_buffer:
            return
        buffer = _economy_buffer[:]
        _economy_buffer = []
    await _write_economy_rows(buffer)


async def economy_summary(currency: str = "money", top_n: int = 5,
                          exclude_users=(), exclude_admin: bool = True) -> dict:
    """All-time and last-24h minted/burned totals for one currency, plus the
    top sources on each side (what's paying players, what's draining them).
    Flushes the in-memory buffer first so nothing recent is missing.

    ``exclude_users`` (e.g. tester accounts) and ``exclude_admin`` (the
    "admin grant" / "admin set" / "admin remove" sources) are left out of every
    figure, so staff testing doesn't drown out what real players are doing."""
    await flush_economy_buffer()
    if _pool is None:
        return {"minted_all": 0, "burned_all": 0, "minted_24h": 0, "burned_24h": 0,
                "top_earn": [], "top_spend": [], "top_earn_7d": [], "last_event_at": None}
    where, params = "+currency = ?", [currency]
    if exclude_admin:
        where += " AND source NOT LIKE 'admin %'"
    users = [str(u) for u in exclude_users]
    if users:
        where += f" AND user_id NOT IN ({','.join('?' * len(users))})"
        params += users
    # One pass, one row per source; the totals and top lists are added up from those rows. "+currency" keeps
    # SQLite off the (currency, created_at) index: it matches nearly every row, so walking it means one random
    # read per row, several times slower than reading the table front to back.
    sql = f"""SELECT source,
             SUM(CASE WHEN delta > 0 THEN delta ELSE 0 END),
             SUM(CASE WHEN delta < 0 THEN -delta ELSE 0 END),
             SUM(CASE WHEN delta > 0 AND created_at >= datetime('now', '-1 day') THEN delta ELSE 0 END),
             SUM(CASE WHEN delta < 0 AND created_at >= datetime('now', '-1 day') THEN -delta ELSE 0 END),
             SUM(CASE WHEN delta > 0 AND created_at >= datetime('now', '-7 days') THEN delta ELSE 0 END),
             MAX(created_at)
           FROM economy_log WHERE {where} GROUP BY source"""
    old_sql = f"SELECT source, SUM(earned), SUM(spent), MAX(last_at) FROM economy_user_totals WHERE {where} GROUP BY source"
    # On a SEPARATE read-only connection in a worker thread (as backup_database does): on the bot's only
    # connection, every player save would queue behind this scan.
    src_path = Path(_db_path).resolve().as_posix()

    def _read() -> list:
        conn = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True, timeout=30)
        try:
            conn.execute("BEGIN")          # both reads see the same moment, even while old rows are being trimmed
            by_source = {r[0]: list(r) for r in conn.execute(sql, params)}
            for source, earned, spent, last_at in conn.execute(old_sql, params):    # already trimmed into totals
                r = by_source.setdefault(source, [source, 0, 0, 0, 0, 0, None])
                r[1] += earned
                r[2] += spent
                r[6] = max(r[6] or "", last_at or "") or None
            return list(by_source.values())
        finally:
            conn.close()

    rows = await asyncio.to_thread(_read)

    def _top(col: int) -> list:
        return sorted(((r[0], r[col]) for r in rows if r[col] > 0), key=lambda r: (-r[1], r[0]))[:top_n]

    minted_all, burned_all, minted_24h, burned_24h = (sum(r[c] for r in rows) for c in (1, 2, 3, 4))
    last_event_at = max((r[6] for r in rows if r[6]), default=None)
    # Last-7-days earn sources — all-time totals are dominated by history from
    # before a rebalance, so this is the view that shows whether a nerf worked.
    top_earn, top_spend, top_earn_7d = _top(1), _top(2), _top(5)
    return {
        "minted_all": minted_all, "burned_all": burned_all,
        "minted_24h": minted_24h, "burned_24h": burned_24h,
        "top_earn": list(top_earn), "top_spend": list(top_spend),
        "top_earn_7d": list(top_earn_7d),
        "last_event_at": last_event_at,
    }


ECONOMY_LOG_DAYS = 90                      # how long single money / gem events are kept

async def vote_counts() -> dict[str, int]:
    """{player: votes paid out} as far as the money log goes back."""
    if _pool is None:
        return {}
    async with _pool.execute("SELECT user_id, COUNT(*) FROM economy_log WHERE currency = 'money' AND source = 'vote' AND delta > 0 "
                             "GROUP BY user_id") as cur:
        return {str(u): int(n) for u, n in await cur.fetchall()}


async def _backup_covers_trim(cutoff: str) -> bool:
    """True once a readable backup from today holds every row the trim is about to delete (made now if need be)."""
    where = "SELECT COUNT(*) FROM economy_log WHERE created_at < ?"

    def _count(path) -> int:
        conn = sqlite3.connect(f"file:{Path(path).resolve().as_posix()}?mode=ro", uri=True, timeout=30)
        try:
            return conn.execute(where, (cutoff,)).fetchone()[0]
        except sqlite3.Error:
            return -1
        finally:
            conn.close()

    async with _backup_lock:               # the daily backup may be writing its file right now
        found = sorted(_backup_dir().glob(f"idle_hunter-{datetime.now(timezone.utc):%Y%m%d}-*.db"))
    need = await asyncio.to_thread(_count, _db_path)
    if found and need >= 0 and await asyncio.to_thread(_count, found[-1]) >= need:
        return True
    path = await backup_database()
    return bool(path) and need >= 0 and await asyncio.to_thread(_count, path) >= need

async def economy_log_trim(days: int = ECONOMY_LOG_DAYS, batch: int = 200, pause: float = 0.25) -> int:
    """Turn economy_log rows older than ``days`` into permanent totals and delete them. Returns rows removed.
    Each small batch adds its totals and deletes its rows in ONE transaction, so whatever happens in between, a row
    is counted exactly once: in the log or in the totals. Player balances are not involved."""
    if _pool is None or SAVES_DISABLED:
        return 0
    async with _pool.execute("SELECT datetime('now', ?)", (f"-{int(days)} days",)) as cur:
        cutoff = (await cur.fetchone())[0]
    pick = "SELECT id, user_id, currency, source, delta, created_at FROM economy_log WHERE currency = ? AND created_at < ? LIMIT ?"

    def work(conn, currency):
        rows = conn.execute(pick, (currency, cutoff, batch)).fetchall()
        if not rows:
            return 0
        daily, users = {}, {}
        for _, uid, cur_, source, delta, at in rows:
            for totals, key in ((daily, (at[:10], cur_, source)), (users, (cur_, source, uid))):
                t = totals.setdefault(key, [0, 0, at])
                t[0 if delta > 0 else 1] += abs(delta)
                t[2] = max(t[2], at)
        conn.execute("SAVEPOINT economy_trim")
        try:
            # Added up in Python: SQLite would silently turn a sum past 2^63 into an inexact number, this raises.
            for (day, cur_, source), (earned, spent, _) in daily.items():
                old = conn.execute("SELECT earned, spent FROM economy_daily WHERE day = ? AND currency = ? AND source = ?",
                                   (day, cur_, source)).fetchone() or (0, 0)
                conn.execute("INSERT OR REPLACE INTO economy_daily (day, currency, source, earned, spent) VALUES (?, ?, ?, ?, ?)",
                             (day, cur_, source, old[0] + earned, old[1] + spent))
            for (cur_, source, uid), (earned, spent, at) in users.items():
                old = conn.execute("SELECT earned, spent, last_at FROM economy_user_totals WHERE currency = ? AND source = ? "
                                   "AND user_id = ?", (cur_, source, uid)).fetchone() or (0, 0, "")
                conn.execute("INSERT OR REPLACE INTO economy_user_totals (currency, source, user_id, earned, spent, last_at) "
                             "VALUES (?, ?, ?, ?, ?, ?)",
                             (cur_, source, uid, old[0] + earned, old[1] + spent, max(old[2] or "", at)))
            gone = conn.executemany("DELETE FROM economy_log WHERE id = ?", [(r[0],) for r in rows]).rowcount
            if gone != len(rows):
                raise RuntimeError(f"trim expected to delete {len(rows)} rows, deleted {gone}")
            conn.execute("RELEASE economy_trim")
        except BaseException:
            try:
                conn.execute("ROLLBACK TO economy_trim")
                conn.execute("RELEASE economy_trim")
            except sqlite3.Error:
                pass                                  # the first error is the one to report
            raise
        conn.commit()
        return len(rows)

    removed, currency, checked = 0, "", False
    while True:
        # Walk the currencies through the (currency, created_at) index instead of reading the table.
        async with _pool.execute("SELECT MIN(currency) FROM economy_log WHERE currency > ?", (currency,)) as cur:
            currency = (await cur.fetchone())[0]
        if currency is None:
            return removed
        while not SAVES_DISABLED:
            async with _pool.execute(pick, (currency, cutoff, 1)) as cur:
                if await cur.fetchone() is None:
                    break
            if not checked:
                # The first deletion on this database needs a backup from today; no backup, no deletion.
                async with _pool.execute("SELECT 1 FROM economy_user_totals LIMIT 1") as cur:
                    first = await cur.fetchone() is None
                if first and not await _backup_covers_trim(cutoff):
                    raise RuntimeError("no usable backup from today, so no old economy rows were deleted")
                checked = True
            removed += await _pool._execute(work, _pool._conn, currency)
            await asyncio.sleep(pause)     # player saves go first
        if SAVES_DISABLED:
            return removed


# ─────────────────────────────────────────────
# PRODUCT ANALYTICS  (funnel + retention events)
# ─────────────────────────────────────────────
# Same buffered fire-and-forget shape as the economy log. `log_analytics` is the
# sync entry point used from anywhere; the row is flushed on size, on the 20s
# autosave loop, and on shutdown. Nothing here is Discord-aware.

_analytics_buffer: list[dict] = []
_ANALYTICS_BUFFER_SIZE = 40
_ANALYTICS_LOCK = asyncio.Lock()


async def log_analytics_buffered(user_id, event: str, metadata: dict | None = None) -> None:
    to_write = None
    async with _ANALYTICS_LOCK:
        _analytics_buffer.append({
            "user_id": (str(user_id) if user_id is not None else None),
            "event": str(event)[:64],
            "metadata": (json.dumps(metadata, default=str)[:2000] if metadata else None),
        })
        if len(_analytics_buffer) >= _ANALYTICS_BUFFER_SIZE:
            to_write = _analytics_buffer[:]
            _analytics_buffer.clear()
    if to_write:
        await _write_analytics_rows(to_write)


async def _write_analytics_rows(rows: list) -> None:
    if not rows or _pool is None:
        return
    await _pool.executemany(
        "INSERT INTO analytics_events (user_id, event, metadata) VALUES (?, ?, ?)",
        [(e["user_id"], e["event"], e["metadata"]) for e in rows],
    )
    await _pool.commit()


async def flush_analytics_buffer() -> None:
    """Drain the analytics buffer. Safe to call standalone (autosave, shutdown)."""
    global _analytics_buffer
    async with _ANALYTICS_LOCK:
        if not _analytics_buffer:
            return
        buf = _analytics_buffer[:]
        _analytics_buffer = []
    await _write_analytics_rows(buf)


async def prune_analytics(days: int = 120) -> int:
    """Delete analytics rows older than `days`. Returns rows removed."""
    if _pool is None:
        return 0
    cur = await _pool.execute(
        "DELETE FROM analytics_events WHERE created_at < datetime('now', ?)",
        (f"-{int(days)} days",),
    )
    await _pool.commit()
    return cur.rowcount or 0


def log_analytics(user_id, event: str, metadata: dict | None = None) -> None:
    """Fire-and-forget analytics write. No-op when no event loop is running."""
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(log_analytics_buffered(user_id, event, metadata))
    except RuntimeError:
        pass


# ─────────────────────────────────────────────
# ANALYTICS / GUILD-GOAL / REFERRAL  read+write helpers
# ─────────────────────────────────────────────

async def analytics_counts(events: list[str], since_days: int = 7) -> dict[str, int]:
    """{event: distinct-user count in the window} — powers the admin funnel view."""
    if _pool is None or not events:
        return {}
    out: dict[str, int] = {}
    qs = ",".join("?" for _ in events)
    async with _pool.execute(
        f"""SELECT event, COUNT(DISTINCT COALESCE(user_id,'?')) FROM analytics_events
            WHERE event IN ({qs}) AND created_at >= datetime('now', ?)
            GROUP BY event""",
        (*events, f"-{int(since_days)} days"),
    ) as cur:
        for ev, n in await cur.fetchall():
            out[ev] = n
    return {e: out.get(e, 0) for e in events}


# Acquisition→retention funnel step definitions, in order. Each step counts a
# cohort member (a user_created in the window) who ever fired ANY of its
# events — not just within the window — so a step's number only grows as the
# cohort matures (e.g. day_7_return needs the account to be 7+ days old).
FUNNEL_STEPS: list[tuple[str, str, tuple[str, ...]]] = [
    ("new_players",        "New players",         ("user_created",)),
    ("started_onboarding", "Started onboarding",  ("onboarding_started",)),
    ("first_hunt",         "First hunt",          ("onboarding_first_track", "hunt")),
    ("first_sell",         "First sell",          ("onboarding_first_sell", "sell")),
    ("first_upgrade",      "First upgrade",       ("upgrade",)),
    ("ten_hunts",          "10 hunts",            ("hunts_10",)),
    ("day_1_return",       "Returned D1",         ("day_1_return",)),
    ("day_3_return",       "Returned D3",         ("day_3_return",)),
    ("day_7_return",       "Returned D7",         ("day_7_return",)),
]


async def funnel_report(since_days: int = 30) -> list[dict]:
    """Cohort funnel for players who joined in the last `since_days`: how many
    of them ever reached each later milestone. Powers the /funnel admin
    command. Returns FUNNEL_STEPS order as [{key, label, count}, ...]."""
    if _pool is None:
        return [{"key": k, "label": lbl, "count": 0} for k, lbl, _ in FUNNEL_STEPS]
    case_lines = []
    params: list = []
    for key, _label, events in FUNNEL_STEPS[1:]:
        qs = " OR ".join("ae.event = ?" for _ in events)
        case_lines.append(f"COUNT(DISTINCT CASE WHEN {qs} THEN ae.user_id END) AS {key}")
        params.extend(events)
    sql = f"""
        WITH cohort AS (
            SELECT DISTINCT user_id FROM analytics_events
            WHERE event = 'user_created' AND user_id IS NOT NULL
              AND created_at >= datetime('now', ?)
        )
        SELECT (SELECT COUNT(*) FROM cohort), {", ".join(case_lines)}
        FROM analytics_events ae
        JOIN cohort c ON c.user_id = ae.user_id
    """
    async with _pool.execute(sql, (f"-{int(since_days)} days", *params)) as cur:
        row = await cur.fetchone()
    counts = [row[0] if row else 0] + (list(row[1:]) if row else [0] * (len(FUNNEL_STEPS) - 1))
    return [{"key": k, "label": lbl, "count": int(c or 0)}
            for (k, lbl, _), c in zip(FUNNEL_STEPS, counts)]


async def player_sources(since_days: int = 30) -> dict:
    """Where the players of the last `since_days` came from: {"sources": [(source, players, of those who hunted)] most
    first, "guilds": servers they came from, "added" / "removed": servers, "share_clicks"}. "" = logged before sources were."""
    out = {"sources": [], "guilds": 0, "added": 0, "removed": 0, "share_clicks": 0}
    if _pool is None:
        return out
    since = f"-{int(since_days)} days"
    async with _pool.execute(
        """SELECT ae.user_id, MIN(ae.metadata), EXISTS(SELECT 1 FROM analytics_events h
                  WHERE h.user_id = ae.user_id AND h.event IN ('onboarding_first_track', 'hunt'))
           FROM analytics_events ae
           WHERE ae.event = 'user_created' AND ae.user_id IS NOT NULL AND ae.created_at >= datetime('now', ?)
           GROUP BY ae.user_id""", (since,)) as cur:
        rows = await cur.fetchall()
    count: dict[str, list[int]] = {}
    guilds = set()
    for _uid, meta, hunted in rows:
        try:
            m = json.loads(meta or "{}") or {}
        except ValueError:
            m = {}
        c = count.setdefault(str(m.get("source") or ""), [0, 0])
        c[0] += 1
        c[1] += bool(hunted)
        if m.get("guild"):
            guilds.add(m["guild"])
    out["sources"] = sorted(((s, n, h) for s, (n, h) in count.items()), key=lambda r: -r[1])
    out["guilds"] = len(guilds)
    async with _pool.execute(
        """SELECT event, COUNT(*) FROM analytics_events
           WHERE event IN ('guild_added', 'guild_removed', 'share_hunt_click') AND created_at >= datetime('now', ?)
           GROUP BY event""", (since,)) as cur:
        n = dict(await cur.fetchall())
    out.update(added=n.get("guild_added", 0), removed=n.get("guild_removed", 0), share_clicks=n.get("share_hunt_click", 0))
    return out


async def guild_goal_get(guild_id: str) -> dict | None:
    if _pool is None:
        return None
    async with _pool.execute(
        "SELECT guild_id, week_tag, progress, goal, reward_sent, data "
        "FROM guild_progress WHERE guild_id = ?",
        (str(guild_id),),
    ) as cur:
        row = await cur.fetchone()
    if not row:
        return None
    try:
        extra = json.loads(row[5] or "{}")
    except Exception:
        extra = {}
    return {"guild_id": row[0], "week_tag": row[1], "progress": row[2],
            "goal": row[3], "reward_sent": bool(row[4]), "data": extra}


async def guild_goal_set(guild_id: str, week_tag: str, progress: int,
                         goal: int, data: dict | None = None,
                         reward_sent: int = 0) -> None:
    """Create/replace the single row for a guild (used at weekly rollover)."""
    if _pool is None:
        return
    await _pool.execute(
        """INSERT INTO guild_progress (guild_id, week_tag, progress, goal, reward_sent, data, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
           ON CONFLICT(guild_id) DO UPDATE SET
             week_tag=excluded.week_tag, progress=excluded.progress,
             goal=excluded.goal, reward_sent=excluded.reward_sent,
             data=excluded.data, updated_at=excluded.updated_at""",
        (str(guild_id), week_tag, int(progress), int(goal), int(reward_sent),
         json.dumps(data or {}, default=str)),
    )
    await _pool.commit()


async def guild_goal_claim_reward_once(guild_id: str, week_tag: str) -> bool:
    """Atomically flip reward_sent 0→1 for this guild's week. Returns True to the
    ONE caller that won the flip — that caller (and only it) distributes rewards.
    A crash after this returns True means some contributors miss out; a crash
    before means the next rollover retries. Never double-pays."""
    if _pool is None:
        return False
    cur = await _pool.execute(
        "UPDATE guild_progress SET reward_sent = 1 "
        "WHERE guild_id = ? AND week_tag = ? AND reward_sent = 0",
        (str(guild_id), week_tag),
    )
    await _pool.commit()
    return (cur.rowcount or 0) > 0


async def guild_goal_contribute(guild_id: str, user_id: str, week_tag: str,
                                amount: int, day: str = "", day_cap: int = 0) -> tuple[int, int, int]:
    """Add `amount` to this guild's weekly total and the player's own tally. With `day_cap`, a player adds at most that
    much per `day` (the limit is checked by the database itself, so it survives a restart).
    Returns (new_guild_progress, new_user_contribution, what was added)."""
    if _pool is None:
        return (0, 0, 0)
    cur = await _pool.execute(
        """INSERT INTO guild_contributions (guild_id, user_id, week_tag, contribution, day, day_n)
           VALUES (?1, ?2, ?3, ?4, ?5, ?4)
           ON CONFLICT(guild_id, user_id, week_tag) DO UPDATE SET
             contribution = contribution + excluded.contribution,
             day_n = CASE WHEN day = excluded.day THEN day_n + excluded.day_n ELSE excluded.day_n END,
             day = excluded.day
           WHERE ?6 <= 0 OR day <> excluded.day OR day_n + excluded.day_n <= ?6""",
        (str(guild_id), str(user_id), week_tag, int(amount), day, int(day_cap)),
    )
    added = int(amount) if (cur.rowcount or 0) > 0 else 0
    if added:
        await _pool.execute(
            "UPDATE guild_progress SET progress = progress + ?, updated_at = datetime('now') "
            "WHERE guild_id = ? AND week_tag = ?",
            (added, str(guild_id), week_tag),
        )
    await _pool.commit()
    async with _pool.execute(
        "SELECT progress FROM guild_progress WHERE guild_id = ?", (str(guild_id),),
    ) as cur:
        gp = await cur.fetchone()
    async with _pool.execute(
        "SELECT contribution FROM guild_contributions WHERE guild_id=? AND user_id=? AND week_tag=?",
        (str(guild_id), str(user_id), week_tag),
    ) as cur:
        uc = await cur.fetchone()
    return ((gp[0] if gp else 0), (uc[0] if uc else 0), added)


async def guild_goal_contributors(guild_id: str, week_tag: str,
                                  min_contribution: int = 1) -> list[tuple[str, int]]:
    if _pool is None:
        return []
    async with _pool.execute(
        """SELECT user_id, contribution FROM guild_contributions
           WHERE guild_id = ? AND week_tag = ? AND contribution >= ?
           ORDER BY contribution DESC""",
        (str(guild_id), week_tag, int(min_contribution)),
    ) as cur:
        return [(r[0], r[1]) for r in await cur.fetchall()]


async def referral_code_get_or_make(user_id: str, mint) -> str:
    """Return this player's referral code, minting one with `mint()` if needed.
    `mint` is a callable returning a fresh candidate code string."""
    if _pool is None:
        return ""
    async with _pool.execute(
        "SELECT code FROM referral_codes WHERE user_id = ?", (str(user_id),),
    ) as cur:
        row = await cur.fetchone()
    if row:
        return row[0]
    for _ in range(12):
        cand = mint()
        try:
            await _pool.execute(
                "INSERT INTO referral_codes (user_id, code) VALUES (?, ?)",
                (str(user_id), cand),
            )
            await _pool.commit()
            return cand
        except Exception:
            continue
    return ""


async def referral_code_owner(code: str) -> str | None:
    if _pool is None:
        return None
    async with _pool.execute(
        "SELECT user_id FROM referral_codes WHERE code = ?", (code.strip().upper(),),
    ) as cur:
        row = await cur.fetchone()
    return row[0] if row else None


async def referral_of(referred_id: str) -> dict | None:
    if _pool is None:
        return None
    async with _pool.execute(
        """SELECT referred_id, referrer_id, code, qualified_at, reward_claimed
           FROM referrals WHERE referred_id = ?""", (str(referred_id),),
    ) as cur:
        row = await cur.fetchone()
    if not row:
        return None
    return {"referred_id": row[0], "referrer_id": row[1], "code": row[2],
            "qualified_at": row[3], "reward_claimed": bool(row[4])}


async def referral_record(referred_id: str, referrer_id: str, code: str) -> bool:
    """Bind a referred player to a referrer. False if they already have one."""
    if _pool is None:
        return False
    try:
        await _pool.execute(
            "INSERT INTO referrals (referred_id, referrer_id, code) VALUES (?, ?, ?)",
            (str(referred_id), str(referrer_id), code.strip().upper()),
        )
        await _pool.commit()
        return True
    except Exception:
        return False


async def claim_referral_reward_once(referred_id: str) -> bool:
    """Atomically mark this referral qualified + reward-claimed in ONE statement.
    Returns True only to the single caller that won the flip (reward_claimed 0→1);
    that caller alone hands out both sides' rewards. Concurrent callers get False.
    A crash after True means the pair may miss the reward (never a double pay)."""
    if _pool is None:
        return False
    cur = await _pool.execute(
        "UPDATE referrals SET reward_claimed = 1, "
        "qualified_at = COALESCE(qualified_at, datetime('now')) "
        "WHERE referred_id = ? AND reward_claimed = 0",
        (str(referred_id),),
    )
    await _pool.commit()
    return (cur.rowcount or 0) > 0


async def referral_qualify(referred_id: str) -> dict | None:
    """Record qualification ONCE, in a single statement, giving the referral its sequence number among the
    referrer's qualified referrals (so a milestone can never be paid twice or skipped when two qualify at
    once). Returns {referrer_id, qual_seq} to the one caller that recorded it, else None."""
    if _pool is None:
        return None
    cur = await _pool.execute(
        "UPDATE referrals SET qualified_at = datetime('now'), reward_claimed = 1, "
        "qual_seq = (SELECT COUNT(*) FROM referrals r2 WHERE r2.referrer_id = referrals.referrer_id "
        "            AND r2.qual_seq IS NOT NULL) + 1 "
        "WHERE referred_id = ? AND qual_seq IS NULL AND reward_claimed = 0",
        (str(referred_id),),
    )
    await _pool.commit()
    if (cur.rowcount or 0) <= 0:
        return None
    async with _pool.execute("SELECT referrer_id, qual_seq FROM referrals WHERE referred_id = ?",
                             (str(referred_id),)) as c2:
        row = await c2.fetchone()
    return {"referrer_id": row[0], "qual_seq": row[1]} if row else None


async def referral_delivery(referred_id: str) -> dict | None:
    if _pool is None:
        return None
    async with _pool.execute(
        "SELECT referred_id, referrer_id, qual_seq, referred_paid, referrer_paid FROM referrals "
        "WHERE referred_id = ? AND qual_seq IS NOT NULL", (str(referred_id),)) as cur:
        row = await cur.fetchone()
    if not row:
        return None
    return {"referred_id": row[0], "referrer_id": row[1], "qual_seq": row[2],
            "referred_paid": bool(row[3]), "referrer_paid": bool(row[4])}


async def referral_mark_paid(referred_id: str, side: str) -> None:
    """Flag one side's reward as delivered (call only after it was saved on the player)."""
    if _pool is None or side not in ("referred", "referrer"):
        return
    await _pool.execute(f"UPDATE referrals SET {side}_paid = 1 WHERE referred_id = ?", (str(referred_id),))
    await _pool.commit()


async def referral_undelivered(limit: int = 200) -> list[str]:
    """Referred ids whose qualification was recorded but whose rewards aren't both delivered yet."""
    if _pool is None:
        return []
    async with _pool.execute(
        "SELECT referred_id FROM referrals WHERE qual_seq IS NOT NULL AND (referred_paid = 0 OR referrer_paid = 0) "
        "LIMIT ?", (int(limit),)) as cur:
        rows = await cur.fetchall()
    return [r[0] for r in rows]


async def referral_mark_qualified(referred_id: str) -> None:
    """Record that a referral hit the play threshold (without paying yet)."""
    if _pool is None:
        return
    await _pool.execute(
        "UPDATE referrals SET qualified_at = datetime('now') "
        "WHERE referred_id = ? AND qualified_at IS NULL",
        (str(referred_id),),
    )
    await _pool.commit()


async def referral_stats(referrer_id: str) -> dict:
    """{invited, qualified} counts for a referrer's /refer panel."""
    if _pool is None:
        return {"invited": 0, "qualified": 0}
    async with _pool.execute(
        """SELECT COUNT(*), COUNT(qualified_at) FROM referrals WHERE referrer_id = ?""",
        (str(referrer_id),),
    ) as cur:
        row = await cur.fetchone()
    return {"invited": (row[0] if row else 0), "qualified": (row[1] if row else 0)}

# Leaderboard using SQLite
async def update_leaderboard(user_id: str, stat: str, value: int):
    """Placeholder - leaderboard queries directly from SQLite"""
    pass  # We'll query directly from the table

async def get_leaderboard(stat: str, limit: int = 10) -> list[tuple[str, int]]:
    """Get top N from leaderboard using SQLite"""
    if stat == "money":
        query = "SELECT user_id, money FROM users ORDER BY money DESC LIMIT ?"
    elif stat == "level":
        query = "SELECT user_id, level FROM users ORDER BY level DESC, data->>'xp' DESC LIMIT ?"
    else:
        return []
    
    async with _pool.execute(query, (limit,)) as cursor:
        rows = await cursor.fetchall()
        return [(row[0], row[1]) for row in rows]


# ─────────────────────────────────────────────
# LOCK REGISTRY
# ─────────────────────────────────────────────

# Per-user locks — serialise concurrent interactions for the same user.
# Acquiring order rule to prevent deadlock:
#   user lock THEN tribe_lock  (never the reverse)
_user_locks: dict[str, asyncio.Lock] = {}


def get_user_lock(user_id: str) -> asyncio.Lock:
    """Return (and lazily create) the asyncio.Lock for this user."""
    if user_id not in _user_locks:
        _user_locks[user_id] = asyncio.Lock()
    return _user_locks[user_id]


# Single global lock for tribe_data mutations.
tribe_lock = asyncio.Lock()

# Legacy alias kept so any existing bot.py references still resolve.
state_lock = tribe_lock


# ─────────────────────────────────────────────
# SINGLE-INSTANCE LOCK  (DB-backed)
# ─────────────────────────────────────────────
# Every "duplicate DM / double payout / verify loop" bug traces back to two bot
# processes on the same token. These three helpers let the process that owns the
# DB row be the only one that serves interactions:
#   • on_ready  → claim_instance_lock()  (refuse to start if another is live)
#   • every 3s → refresh_instance_lock() (bump heartbeat; shut down if lost)
#   • shutdown  → release_instance_lock()

INSTANCE_LOCK_TTL = 12   # seconds; a heartbeat older than this is stale → takeover.
# Keep this well above the heartbeat loop's interval (app.py, instance_heartbeat)
# — otherwise a live, healthy process can look abandoned before its next beat
# and a second instance takes over while the first is still serving interactions.


async def claim_instance_lock(instance_id: str, hostname: str = "",
                              pid: int = 0) -> tuple[bool, Optional[dict]]:
    """Try to become the single active instance.

    Returns ``(True, None)`` on success. Returns ``(False, holder)`` when another
    instance holds a *fresh* lock (``holder`` = dict describing it). A lock whose
    heartbeat is older than ``INSTANCE_LOCK_TTL`` is considered abandoned and is
    taken over.
    """
    now = time.time()
    # One atomic UPSERT: insert if absent, else overwrite only when the row is
    # already ours or its heartbeat has gone stale.
    await _pool.execute(
        """
        INSERT INTO bot_instance (id, instance_id, hostname, pid, claimed_at, heartbeat)
        VALUES (1, ?, ?, ?, datetime('now'), ?)
        ON CONFLICT(id) DO UPDATE SET
            instance_id = excluded.instance_id,
            hostname    = excluded.hostname,
            pid         = excluded.pid,
            claimed_at  = excluded.claimed_at,
            heartbeat   = excluded.heartbeat
        WHERE bot_instance.instance_id = excluded.instance_id
           OR bot_instance.heartbeat  < ?
        """,
        (instance_id, hostname, pid, now, now - INSTANCE_LOCK_TTL),
    )
    await _pool.commit()

    async with _pool.execute(
        "SELECT instance_id, hostname, pid, heartbeat FROM bot_instance WHERE id = 1"
    ) as cur:
        row = await cur.fetchone()

    if row and row[0] == instance_id:
        return True, None
    if not row:
        return False, None
    return False, {"instance_id": row[0], "hostname": row[1], "pid": row[2],
                   "age_s": round(now - row[3], 1)}


async def refresh_instance_lock(instance_id: str) -> bool:
    """Bump our heartbeat. Returns ``False`` if the row is no longer ours (another
    instance took over) — the caller should shut this process down."""
    cur = await _pool.execute(
        "UPDATE bot_instance SET heartbeat = ? WHERE id = 1 AND instance_id = ?",
        (time.time(), instance_id),
    )
    await _pool.commit()
    return cur.rowcount > 0


async def release_instance_lock(instance_id: str) -> None:
    """Drop the lock on graceful shutdown (only if it is still ours)."""
    try:
        await _pool.execute(
            "DELETE FROM bot_instance WHERE id = 1 AND instance_id = ?", (instance_id,)
        )
        await _pool.commit()
    except Exception:
        pass


# ─────────────────────────────────────────────
# SAVE CALLBACKS (NOW USING SQLITE)
# ─────────────────────────────────────────────

_save_users_fn:  Callable | None = None
_save_tribes_fn: Callable | None = None


def register_save_callbacks(save_users: Callable, save_tribes: Callable) -> None:
    """
    Wire up the async flush functions used by transaction context managers.
    Each must be a zero-arg *coroutine function* — the transaction managers
    `await` it directly, so the DB write is guaranteed to have landed before
    the transaction (and whatever Discord response follows it) completes.
    Call once from app.py after data globals are initialised.
    """
    global _save_users_fn, _save_tribes_fn
    _save_users_fn = save_users
    _save_tribes_fn = save_tribes


class SaveFailed(RuntimeError):
    """A transaction's changes could not be written to the database. The transaction managers roll the
    in-memory state back and re-raise this, so the action is NOT confirmed to the player (no "purchase
    complete" for something a crash would erase)."""


async def _flush_users(*uids: str) -> None:
    """Flush users to SQLite - awaited by transaction context managers so the
    write finishes before the transaction (and any reply built on its result)
    does — no fire-and-forget task that could still be in flight on crash.
    ``uids`` are the accounts this transaction touched: only a failure to save THEM raises SaveFailed
    (someone else's unsavable row is retried and logged, but can't block everybody)."""
    if _save_users_fn is not None:
        try:
            await _save_users_fn(tuple(uids))
        except TypeError:
            await _save_users_fn()           # a callback registered without the argument


async def _flush_tribes() -> None:
    """Flush tribes to SQLite - see _flush_users. Raises SaveFailed when the write fails."""
    if _save_tribes_fn is not None:
        await _save_tribes_fn()


async def _flush_atomic(uids=(), tribe_names=(), extra=()) -> None:
    """Write these users, these tribes and any extra (sql, params) statements in ONE SQLite transaction:
    either every row lands or none does. (Two separate flushes could leave the first one saved when the
    second failed; a market sale could pay the players but not remove the listing, or the reverse.)
    Runs as a single unit on the connection's own thread, so no other coroutine's statement can slip in
    between, and inside a SAVEPOINT so a failure only undoes this write. Raises SaveFailed on any error.
    Falls back to the plain sequential flushes when there is no live database (tests / analysis scripts)."""
    uids = tuple(dict.fromkeys(str(u) for u in uids))
    live = _pool is not None and not SAVES_DISABLED and _users_ref is not None
    if not live:
        if uids:
            await _flush_users(*uids)
        if tribe_names:
            await _flush_tribes()
        return
    tribe_rows, tribe_gone = [], []
    try:
        user_rows = [(uid, json.dumps(_users_ref[uid]), _users_ref[uid].get("username", ""), _users_ref[uid].get("level", 1),
                      _users_ref[uid].get("money", 0), _users_ref[uid].get("prestige", 0)) for uid in uids if uid in _users_ref]
        for name in tribe_names:
            if _tribes_ref is not None and name in _tribes_ref:
                tribe_rows.append(_tribe_row(name, _tribes_ref[name]))
            else:
                tribe_gone.append(name)                   # a disbanded tribe: its row goes in the same transaction
    except Exception as e:                                # unserialisable data: nothing was written
        raise SaveFailed(f"atomic save failed: {e}") from e
    extra = list(extra)
    sigs = {r[0]: _row_sig(r) for r in user_rows}
    queued = _rows_queued(sigs)

    def work(conn):
        conn.execute("SAVEPOINT atomic_flush")
        try:
            if user_rows:
                conn.executemany(_USER_UPSERT, user_rows)
            if tribe_rows:
                conn.executemany(_TRIBE_UPSERT, tribe_rows)
            for name in tribe_gone:
                conn.execute("DELETE FROM tribes WHERE name = ?", (name,))
            for sql, params in extra:
                conn.execute(sql, params)
            conn.execute("RELEASE atomic_flush")
            conn.commit()
        except BaseException:
            conn.execute("ROLLBACK TO atomic_flush")
            conn.execute("RELEASE atomic_flush")
            raise

    try:
        await _pool._execute(work, _pool._conn)
    except Exception as e:
        raise SaveFailed(f"atomic save failed: {e}") from e
    _rows_landed(queued, sigs)
    if tribe_names:
        _dirty_tribes.difference_update(tribe_names)      # written: nothing left to retry


# ─────────────────────────────────────────────
# TRANSACTION CONTEXT MANAGERS  —  snapshot + rollback
# ─────────────────────────────────────────────
#
# The managers below lock, then take a deep-copy snapshot of the state they
# guard. If the body raises, the snapshot is restored *before* the flush, so a
# crash between "deduct" and "deliver" can no longer leave money or items in a
# half-applied state — the DB ends up matching the pre-transaction memory.
#
# app.py registers the live dicts via register_state_refs(); until it does (e.g.
# in tests / analysis scripts) snapshotting is a no-op and behavior is exactly
# as before.

_users_ref:  Optional[dict] = None
_tribes_ref: Optional[dict] = None
_MISSING = object()


def register_state_refs(users: dict, tribes: dict) -> None:
    """Give the transaction managers direct access to the in-memory state dicts
    so they can snapshot / roll back. Call once, after the data is loaded."""
    global _users_ref, _tribes_ref
    _users_ref, _tribes_ref = users, tribes


def _snap_user(uid: str):
    if _users_ref is None:
        return _MISSING
    cur = _users_ref.get(uid, _MISSING)
    if cur is _MISSING:
        return _MISSING
    # The unsold animals can be thousands of names, and copying them one by one was most of the cost of a click.
    # Names are plain strings, which nothing can change in place, so a copy of the list is already a full copy.
    memo = {}
    inv = cur.get("inv")
    if type(inv) is list and set(map(type, inv)) <= {str}:
        memo[id(inv)] = inv[:]                 # deepcopy uses this instead of making its own
    return copy.deepcopy(cur, memo)


def _restore_user(uid: str, snap) -> None:
    if _users_ref is None:
        return
    if snap is _MISSING:
        _users_ref.pop(uid, None)          # user didn't exist before the txn
        return
    cur = _users_ref.get(uid)
    if isinstance(cur, dict):
        cur.clear(); cur.update(snap)          # keep the dict object identity
    else:
        _users_ref[uid] = snap


def _snap_tribes():
    return _MISSING if _tribes_ref is None else copy.deepcopy(_tribes_ref)


def _restore_tribes(snap) -> None:
    if _tribes_ref is None or snap is _MISSING:
        return
    for k in [k for k in _tribes_ref if k not in snap]:
        del _tribes_ref[k]
    for k, v in snap.items():
        cur = _tribes_ref.get(k)
        if isinstance(cur, dict):
            cur.clear(); cur.update(v)
        else:
            _tribes_ref[k] = v


def _snap_tribe(name: str):
    """Snapshot a single tribe (or _MISSING if it doesn't exist yet — e.g. the
    transaction is about to create it). Cheap alternative to _snap_tribes()
    for the common case of a transaction touching one known tribe."""
    if _tribes_ref is None:
        return _MISSING
    cur = _tribes_ref.get(name, _MISSING)
    return _MISSING if cur is _MISSING else copy.deepcopy(cur)


def _restore_tribe(name: str, snap) -> None:
    if _tribes_ref is None:
        return
    if snap is _MISSING:
        _tribes_ref.pop(name, None)         # tribe didn't exist before the txn
        return
    cur = _tribes_ref.get(name)
    if isinstance(cur, dict):
        cur.clear(); cur.update(snap)           # keep the dict object identity
    else:
        _tribes_ref[name] = snap


@asynccontextmanager
async def user_transaction(user_id: str):
    """
    Serialise all mutations to data[user_id], roll back on error, flush on exit.

        async with user_transaction(user_id):
            data[user_id]["money"] += 100
            # flushed automatically; reverted + flushed if the body raises
    """
    async with get_user_lock(user_id):
        snap = _snap_user(user_id)
        try:
            yield
        except BaseException:
            _restore_user(user_id, snap)
            try:
                await _flush_users(user_id)
            except SaveFailed:
                pass                          # the original error is the one that propagates
            raise
        try:
            await _flush_users(user_id)
        except SaveFailed:
            _restore_user(user_id, snap)      # not durable -> not done
            raise


@asynccontextmanager
async def multi_user_transaction(*user_ids: str, extra: Optional[list] = None, atomic: bool = False):
    """Serialise mutations to several users at once, roll back all on error.

    Locks are taken in a globally consistent order (sorted, de-duplicated) so two
    interactions that touch the same pair of users — e.g. A gifting B while B
    gifts A — can never each hold one lock while waiting on the other.

    ``atomic=True`` (implied by ``extra``) writes every user in ONE SQLite transaction — all or nothing —
    together with the (sql, params) statements the body appended to the ``extra`` list (e.g. a market
    listing delete), so a sale can't pay the players without removing the listing, or the reverse.

        async with multi_user_transaction(sender_id, recipient_id):
            spend_money(sender_id, n, "gift"); add_money(recipient_id, n, "gift")
    """
    uniq = sorted({str(u) for u in user_ids})
    async with AsyncExitStack() as stack:
        for uid in uniq:
            await stack.enter_async_context(get_user_lock(uid))
        snaps = {uid: _snap_user(uid) for uid in uniq}
        use_atomic = atomic or extra is not None
        try:
            yield
        except BaseException:
            for uid, s in snaps.items():
                _restore_user(uid, s)
            try:
                if use_atomic:
                    await _flush_atomic(uniq)
                else:
                    await _flush_users(*uniq)
            except SaveFailed:
                pass
            raise
        try:
            if use_atomic:
                await _flush_atomic(uniq, (), extra or ())
            else:
                await _flush_users(*uniq)
        except SaveFailed:
            for uid, s in snaps.items():
                _restore_user(uid, s)
            raise


async def _flush_both_legacy(user_id: str) -> None:
    """The no-tribe-names form can touch any tribe, so it keeps the all-tribes sweep (user first, then tribes)."""
    await _flush_users(user_id)
    await _flush_tribes()


@asynccontextmanager
async def user_tribe_transaction(user_id: str, *tribe_names: str):
    """
    Serialise mutations to both data[user_id] and the given tribe(s), roll back
    on error, flush both. Acquires user lock first, tribe_lock second — never
    reversed.

    Pass the name of every tribe the transaction body will mutate (almost
    always just the caller's own tribe) — only those are deep-copied for
    rollback instead of the whole tribe_data structure, which gets expensive
    as the tribe count grows. A tribe that doesn't exist yet (the body is
    about to create it) snapshots as "absent" and is dropped again on error.
    Call sites that can't name their tribe(s) up front may omit tribe_names,
    which falls back to the old full-tribe_data snapshot.

        async with user_tribe_transaction(user_id, tribe_name):
            data[user_id]["tribe"] = tribe_name
            tribe_data[tribe_name]["roles"]["members"].append(user_id)
    """
    async with get_user_lock(user_id):
        async with tribe_lock:
            usnap = _snap_user(user_id)
            if tribe_names:
                tsnaps = {name: _snap_tribe(name) for name in tribe_names}
                full_snap = _MISSING
            else:
                tsnaps = None
                full_snap = _snap_tribes()
            def _undo():
                _restore_user(user_id, usnap)
                if tsnaps is not None:
                    for name, s in tsnaps.items():
                        _restore_tribe(name, s)
                else:
                    _restore_tribes(full_snap)

            try:
                yield
            except BaseException:
                _undo()
                mark_tribes_dirty(*tribe_names)
                try:
                    await _flush_atomic((user_id,), tribe_names) if tribe_names else await _flush_both_legacy(user_id)
                except SaveFailed:
                    pass
                raise
            mark_tribes_dirty(*tribe_names)
            try:
                # the user row and the tribe row(s) are written in ONE SQLite transaction: if it fails nothing was
                # written, so rolling memory back leaves the database and memory in agreement
                if tribe_names:
                    await _flush_atomic((user_id,), tribe_names)
                else:
                    await _flush_both_legacy(user_id)
            except SaveFailed:
                _undo()
                raise


@asynccontextmanager
async def tribe_only_transaction(*tribe_names: str):
    """
    Serialise mutations to tribe_data when there is no single owning user
    (e.g. lottery draw, an expedition payout to a member who already left).
    Prefer user_tribe_transaction when a user is involved.

    Pass the tribe name(s) being mutated to snapshot only those; omit for a
    call site that may touch any tribe (e.g. an all-tribes maintenance sweep),
    which falls back to the old full-tribe_data snapshot.
    """
    async with tribe_lock:
        if tribe_names:
            tsnaps = {name: _snap_tribe(name) for name in tribe_names}
            full_snap = _MISSING
        else:
            tsnaps = None
            full_snap = _snap_tribes()
        def _undo():
            if tsnaps is not None:
                for name, s in tsnaps.items():
                    _restore_tribe(name, s)
            else:
                _restore_tribes(full_snap)

        try:
            yield
        except BaseException:
            _undo()
            mark_tribes_dirty(*tribe_names)
            try:
                await _flush_tribes()
            except SaveFailed:
                pass
            raise
        mark_tribes_dirty(*tribe_names)
        try:
            await _flush_tribes()
        except SaveFailed:
            _undo()
            raise


# ─────────────────────────────────────────────
# LEGACY ASYNC WRAPPERS
# ─────────────────────────────────────────────

async def mutate_users_state(mutator: Callable) -> None:
    async with state_lock:
        mutator()
        await _flush_users()


async def mutate_users_and_tribes_state(mutator: Callable) -> None:
    async with state_lock:
        mutator()
        mark_tribes_dirty()
        await _flush_users()
        await _flush_tribes()


# ─────────────────────────────────────────────
# ECONOMY LOG
# ─────────────────────────────────────────────

# Sync, fire-and-forget: economy log entries are analytics, not player state,
# so losing one on a crash is fine — unlike the save path above, this must
# stay non-blocking.
def log_economy_event(
    user_id: str,
    source: str,
    delta: int,
    balance_after: int,
    currency: str = "money",
    detail: str = "",
    ctx: str = "",
) -> None:
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(log_economy_event_buffered(user_id, source, delta, balance_after, currency, detail, ctx))
    except RuntimeError:
        pass  # no running loop (e.g. in tests)


# ─────────────────────────────────────────────
# SCHEMA VERSION
# ─────────────────────────────────────────────

CURRENT_SCHEMA: int = 15  # bump whenever a new migration is added


# ─────────────────────────────────────────────
# NESTED MODELS
# ─────────────────────────────────────────────

@dataclass
class VerifyState:
    needed: bool = False
    time:   int  = 250
    code:   str  = ""

    @classmethod
    def from_dict(cls, d: dict) -> "VerifyState":
        return cls(
            needed=bool(d.get("needed", False)),
            time=int(d.get("time", 250)),
            code=str(d.get("code", "")),
        )

    def to_dict(self) -> dict:
        return {"needed": self.needed, "time": self.time, "code": self.code}


@dataclass
class Boosts:
    luck: int = 0
    sell: int = 0
    xp:   int = 0

    @classmethod
    def from_dict(cls, d: dict) -> "Boosts":
        return cls(
            luck=int(d.get("luck", 0)),
            sell=int(d.get("sell", 0)),
            xp=int(d.get("xp", 0)),
        )

    def to_dict(self) -> dict:
        return {"luck": self.luck, "sell": self.sell, "xp": self.xp}


@dataclass
class IdleState:
    active:            bool      = False
    stacks:            int       = 0       # number of hunters stationed at the camp
    started_at:        float     = 0.0     # timestamp catches accumulate from
    camp_biome:        str       = "village"
    haul:              list[str] = field(default_factory=list)  # caught animals awaiting collection
    capacity_upgrades: int       = 0

    @classmethod
    def from_dict(cls, d: dict) -> "IdleState":
        return cls(
            active=bool(d.get("active", False)),
            stacks=int(d.get("stacks", 0)),
            started_at=float(d.get("started_at", 0)),
            camp_biome=str(d.get("camp_biome", "village") or "village"),
            haul=list(d.get("haul", [])),
            capacity_upgrades=int(d.get("capacity_upgrades", 0)),
        )

    def to_dict(self) -> dict:
        return {
            "active":            self.active,
            "stacks":            self.stacks,
            "started_at":        self.started_at,
            "camp_biome":        self.camp_biome,
            "haul":              self.haul,
            "capacity_upgrades": self.capacity_upgrades,
        }


@dataclass
class Stats:
    ammo_used:         int       = 0
    lottery_wins:      int       = 0
    tools_used:        list[str] = field(default_factory=list)
    events_completed:  int       = 0
    total_xp_earned:   int       = 0
    bj_wins:           int       = 0
    cf_wins:           int       = 0
    rl_wins:           int       = 0
    rps_wins:          int       = 0
    slots_wins:        int       = 0
    ammo_variety_done: bool      = False
    game_master_score: int       = 0
    myths_killed:      int       = 0
    myths_died:        int       = 0
    myths_fled:        int       = 0
    # Idle Hunter V2 counters
    crates_opened:            int = 0
    lifetime_hunts:           int = 0
    active_days:              int = 0
    tracks_started:           int = 0
    tracks_completed:         int = 0
    tracks_lost:              int = 0
    sightings_joined:         int = 0
    shares_posted:            int = 0
    regions_explored:         int = 0
    world_conditions_hunted:  int = 0
    expedition_contrib:       int = 0
    # Idle Hunter V2.1 — animal combat counters
    animal_fights_started:    int = 0
    animal_fights_won:        int = 0
    animal_fights_lost:       int = 0
    animal_fights_fled:       int = 0
    # Animals caught across the account's whole life — never wiped by /prestige or /reset
    # (the top-level total_caught is the current run and IS wiped).
    lifetime_caught:          int = 0

    # Anything not modeled above (older or future keys) is preserved verbatim.
    _extra: dict = field(default_factory=dict, repr=False)

    _INT_FIELDS = (
        "ammo_used", "lottery_wins", "events_completed", "total_xp_earned",
        "bj_wins", "cf_wins", "rl_wins", "rps_wins", "slots_wins",
        "game_master_score", "myths_killed", "myths_died", "myths_fled",
        "crates_opened", "lifetime_hunts", "active_days", "tracks_started",
        "tracks_completed", "tracks_lost", "sightings_joined", "shares_posted",
        "regions_explored", "world_conditions_hunted", "expedition_contrib",
        "animal_fights_started", "animal_fights_won", "animal_fights_lost",
        "animal_fights_fled", "lifetime_caught",
    )

    @classmethod
    def from_dict(cls, d: dict) -> "Stats":
        d = d or {}
        s = cls(
            tools_used=list(d.get("tools_used", [])),
            ammo_variety_done=bool(d.get("ammo_variety_done", False)),
            **{k: int(d.get(k, 0) or 0) for k in cls._INT_FIELDS},
        )
        known = set(cls._INT_FIELDS) | {"tools_used", "ammo_variety_done"}
        s._extra = {k: v for k, v in d.items() if k not in known}
        return s

    def to_dict(self) -> dict:
        out = {k: getattr(self, k) for k in self._INT_FIELDS}
        out["tools_used"] = self.tools_used
        out["ammo_variety_done"] = self.ammo_variety_done
        out.update(self._extra)
        return out


@dataclass
class BanRecord:
    active:       bool = False
    reason:       str  = ""
    expires_ts:   int  = 0   # 0 = permanent
    issued_ts:    int  = 0
    appeals_used: int  = 0
    appeals_max:  int  = 2

    @classmethod
    def from_dict(cls, d: dict) -> "BanRecord":
        return cls(
            active=bool(d.get("active", False)),
            reason=str(d.get("reason", "")),
            expires_ts=int(d.get("expires_ts", 0)),
            issued_ts=int(d.get("issued_ts", 0)),
            appeals_used=int(d.get("appeals_used", 0)),
            appeals_max=int(d.get("appeals_max", 2)),
        )

    def to_dict(self) -> dict:
        return {
            "active":       self.active,
            "reason":       self.reason,
            "expires_ts":   self.expires_ts,
            "issued_ts":    self.issued_ts,
            "appeals_used": self.appeals_used,
            "appeals_max":  self.appeals_max,
        }

    def is_active(self) -> bool:
        if not self.active:
            return False
        if self.expires_ts != 0 and time.time() > self.expires_ts:
            return False
        return True


@dataclass
class AnimalRecord:
    count:        int            = 0
    total_earned: int            = 0
    tools:        dict[str, int] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "AnimalRecord":
        return cls(
            count=int(d.get("count", 0)),
            total_earned=int(d.get("total_earned", 0)),
            tools=dict(d.get("tools", {})),
        )

    def to_dict(self) -> dict:
        return {
            "count":        self.count,
            "total_earned": self.total_earned,
            "tools":        self.tools,
        }


@dataclass
class AchievementProgress:
    claimed_up_to: int = -1  # index of last claimed tier; -1 = none

    @classmethod
    def from_dict(cls, d: dict) -> "AchievementProgress":
        return cls(claimed_up_to=int(d.get("claimed_up_to", -1)))

    def to_dict(self) -> dict:
        return {"claimed_up_to": self.claimed_up_to}


@dataclass
class BadgeState:
    tier:          int  = 0
    notified_gold: bool = False
    notified_plat: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "BadgeState":
        return cls(
            tier=int(d.get("tier", 0)),
            notified_gold=bool(d.get("notified_gold", False)),
            notified_plat=bool(d.get("notified_plat", False)),
        )

    def to_dict(self) -> dict:
        return {
            "tier":          self.tier,
            "notified_gold": self.notified_gold,
            "notified_plat": self.notified_plat,
        }


@dataclass
class GiftMail:
    sender_id:   str  = ""
    sender_name: str  = ""
    fmt:         str  = "money"   # "money" | "gems"
    amt_str:     str  = ""
    message:     str  = ""
    ts:          int  = 0
    read:        bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "GiftMail":
        return cls(
            sender_id=str(d.get("sender_id", "")),
            sender_name=str(d.get("sender_name", "")),
            fmt=str(d.get("fmt", d.get("format", "money"))),
            amt_str=str(d.get("amt_str", "")),
            message=str(d.get("message", "")),
            ts=int(d.get("ts", 0)),
            read=bool(d.get("read", False)),
        )

    def to_dict(self) -> dict:
        return {
            "sender_id":   self.sender_id,
            "sender_name": self.sender_name,
            "fmt":         self.fmt,
            "amt_str":     self.amt_str,
            "message":     self.message,
            "ts":          self.ts,
            "read":        self.read,
        }


# ─────────────────────────────────────────────
# USER MODEL
# ─────────────────────────────────────────────

@dataclass
class User:
    # Identity
    schema_version:     int = CURRENT_SCHEMA
    username:           str = ""

    # Economy
    money:              int = 10_000
    gems:               int = 100
    total_money_earned: int = 0

    # Progression
    level:        int = 1
    xp:           int = 0
    prestige:     int = 0
    total_caught: int = 0

    # Inventory & gear
    inv:            list[str]      = field(default_factory=list)
    owned_tools:    list[str]      = field(default_factory=lambda: ["Bare Hands"])
    tool:           str            = "Bare Hands"
    ammo_inv:       dict[str, int] = field(default_factory=dict)
    equipped_ammo:  str | None     = None
    vehicle:        str            = "None"
    owned_vehicles: list[str]      = field(default_factory=list)
    myth_items:     dict[str, int] = field(default_factory=dict)  # mythic-creature trophies
    crate_inv:      dict[str, int] = field(default_factory=dict)  # crate name -> count
    shards:         dict[str, int] = field(default_factory=dict)  # rarity -> count
    crystals:       dict[str, int] = field(default_factory=dict)  # rarity -> count
    gemstones:      dict[str, int] = field(default_factory=dict)  # rarity -> count (decor)
    craft_queue:    list[dict]     = field(default_factory=list)  # [{rarity, done_ts}] crystal crafts

    # Location
    biome:  str          = "village"
    travel: dict | None  = None   # {dest, depart_ts, arrive_ts, mins} while in transit

    # Cooldowns (unix timestamps)
    hunt_cd:  float = 0.0
    daily_cd: float = 0.0

    # Daily streak
    daily_streak:      int = 0
    best_daily_streak: int = 0
    last_daily_date:   str = ""
    joined_date:       str = ""

    # Cosmetics
    color:          str        = "green"
    equipped_title: str | None = None
    earned_titles:  list[str]  = field(default_factory=list)
    featured_badge: str        = ""   # badge key shown next to the name in lists
    special_badges: list[str]  = field(default_factory=list)  # admin-granted badge keys

    # Social
    tribe:                 str | None = None
    tribe_inv:             str | None = None
    tribe_inv_read:        bool       = False
    tribe_inv_notice_seen: str        = ""
    servers:               list[str]  = field(default_factory=list)

    # Mail
    mail_read_dev:         bool           = False
    mail_dev_content_read: str            = ""
    mail_dev_notice_seen:  str            = ""
    gift_mails:            list[GiftMail] = field(default_factory=list)
    gift_mail_notice_seen: str            = ""

    # Nested state
    verify: VerifyState = field(default_factory=VerifyState)
    boosts: Boosts      = field(default_factory=Boosts)
    idle:   IdleState   = field(default_factory=IdleState)
    stats:  Stats       = field(default_factory=Stats)
    ban:    BanRecord   = field(default_factory=BanRecord)

    # Progress tracking
    record:       dict[str, AnimalRecord]        = field(default_factory=dict)
    achievements: dict[str, AchievementProgress] = field(default_factory=dict)
    badges:       dict[str, BadgeState]          = field(default_factory=dict)
    log:          list[dict]                     = field(default_factory=list)
    warnings:     list[dict]                     = field(default_factory=list)

    # Misc flags
    premium:      bool  = False
    is_tester:    bool  = False   # admin-set: maxed test account, hidden from leaderboards

    # Tribe progression (Phase 1)
    tribe_day:     dict  = field(default_factory=dict)  # {tag, hunts, daily, tasks} daily caps
    tribe_left_ts: float = 0.0                          # last tribe departure (rejoin cooldown)

    # Global events
    event:     dict = field(default_factory=dict)  # {key, started, …per-event mini-game state}
    event_day: dict = field(default_factory=dict)  # {tag, n} — daily rewarded-attempt counter
    last_suggest: float = 0.0
    last_report:  float = 0.0
    last_gamble:  float = 0.0

    # Idle Hunter V2
    onboarding:       dict = field(default_factory=lambda: {
        "version": 2, "completed": True, "step": "done", "starter_pack": None})
    guide_seen:       list[str]   = field(default_factory=list)  # biome keys hunted in
    tracking:         dict | None = None                          # active tracking sequence
    referral_pending: str         = ""

    # Everything the raw store carries that no field above models (e.g. _boss,
    # quests, temp_boosts, lb_snap, _hunt_times, notif, _a_day, _ref_done…).
    # Round-tripped verbatim so user_from_store → user_to_store never loses data.
    _extra: dict = field(default_factory=dict, repr=False)

    # Ephemeral — in-memory only, excluded from to_dict()
    _cf_bet:        int = field(default=0,  repr=False)
    _cf_last_pick:  str = field(default="", repr=False)
    _slots_bet:     int = field(default=0,  repr=False)
    _roulette_bet:  int = field(default=0,  repr=False)
    _roulette_pick: str = field(default="", repr=False)
    _rps_bet:       int = field(default=0,  repr=False)
    _rps_last_pick: str = field(default="", repr=False)
    _display_name:  str = field(default="", repr=False)

    _EPHEMERAL = frozenset({
        "_cf_bet", "_cf_last_pick", "_slots_bet",
        "_roulette_bet", "_roulette_pick",
        "_rps_bet", "_rps_last_pick", "_display_name",
    })

    @classmethod
    def from_dict(cls, d: dict) -> "User":
        u = cls(
            schema_version=int(d.get("schema_version", 0)),
            username=str(d.get("username", "")),
            money=int(d.get("money", 10_000)),
            gems=int(d.get("gems", 100)),
            total_money_earned=int(d.get("total_money_earned", 0)),
            level=int(d.get("level", 1)),
            xp=int(d.get("xp", 0)),
            prestige=int(d.get("prestige", 0)),
            total_caught=int(d.get("total_caught", 0)),
            inv=list(d.get("inv", [])),
            owned_tools=list(d.get("owned_tools", ["Bare Hands"])),
            tool=str(d.get("tool", "Bare Hands")),
            ammo_inv=dict(d.get("ammo_inv", {})),
            equipped_ammo=d.get("equipped_ammo"),
            vehicle=str(d.get("vehicle", "None")),
            owned_vehicles=list(d.get("owned_vehicles", [])),
            myth_items=dict(d.get("myth_items", {})),
            crate_inv=dict(d.get("crate_inv", {})),
            shards=dict(d.get("shards", {})),
            crystals=dict(d.get("crystals", {})),
            gemstones=dict(d.get("gemstones", {})),
            craft_queue=list(d.get("craft_queue", [])),
            biome=str(d.get("biome", "village")),
            travel=d.get("travel"),
            hunt_cd=float(d.get("hunt_cd", 0)),
            daily_cd=float(d.get("daily_cd", 0)),
            daily_streak=int(d.get("daily_streak", 0)),
            best_daily_streak=int(d.get("best_daily_streak", 0)),
            last_daily_date=str(d.get("last_daily_date", "")),
            joined_date=str(d.get("joined_date", "")),
            color=str(d.get("color", "green")),
            equipped_title=d.get("equipped_title"),
            earned_titles=list(d.get("earned_titles", [])),
            featured_badge=str(d.get("featured_badge", "")),
            special_badges=list(d.get("special_badges", [])),
            tribe=d.get("tribe"),
            tribe_inv=d.get("tribe_inv"),
            tribe_inv_read=bool(d.get("tribe_inv_read", False)),
            tribe_inv_notice_seen=str(d.get("tribe_inv_notice_seen", "")),
            servers=list(d.get("servers", [])),
            mail_read_dev=bool(d.get("mail_read_dev", False)),
            mail_dev_content_read=str(d.get("mail_dev_content_read", "")),
            mail_dev_notice_seen=str(d.get("mail_dev_notice_seen", "")),
            gift_mails=[GiftMail.from_dict(g) for g in d.get("gift_mails", [])],
            gift_mail_notice_seen=str(d.get("gift_mail_notice_seen", "")),
            verify=VerifyState.from_dict(d.get("verify") or {}),
            boosts=Boosts.from_dict(d.get("boosts") or {}),
            idle=IdleState.from_dict(d.get("idle") or {}),
            stats=Stats.from_dict(d.get("stats") or {}),
            ban=BanRecord.from_dict(d.get("ban") or {}),
            record={
                k: AnimalRecord.from_dict(v)
                for k, v in d.get("record", {}).items()
            },
            achievements={
                k: AchievementProgress.from_dict(v)
                for k, v in d.get("achievements", {}).items()
            },
            badges={
                k: BadgeState.from_dict(v)
                for k, v in d.get("badges", {}).items()
            },
            log=list(d.get("log", [])),
            warnings=list(d.get("warnings", [])),
            premium=bool(d.get("premium", False)),
            is_tester=bool(d.get("is_tester", False)),
            tribe_day=dict(d.get("tribe_day", {})),
            tribe_left_ts=float(d.get("tribe_left_ts", 0)),
            event=dict(d.get("event", {})),
            event_day=dict(d.get("event_day", {})),
            last_suggest=float(d.get("last_suggest", 0)),
            last_report=float(d.get("last_report", 0)),
            last_gamble=float(d.get("last_gamble", 0)),
            onboarding=dict(d.get("onboarding") or {
                "version": 2, "completed": True, "step": "done", "starter_pack": None}),
            guide_seen=list(d.get("guide_seen", [])),
            tracking=d.get("tracking"),
            referral_pending=str(d.get("referral_pending", "")),
        )
        # Restore ephemeral gamble state if it somehow survived a restart
        u._cf_bet        = int(d.get("_cf_bet", 0))
        u._cf_last_pick  = str(d.get("_cf_last_pick", ""))
        u._slots_bet     = int(d.get("_slots_bet", 0))
        u._roulette_bet  = int(d.get("_roulette_bet", 0))
        u._roulette_pick = str(d.get("_roulette_pick", ""))
        u._rps_bet       = int(d.get("_rps_bet", 0))
        u._rps_last_pick = str(d.get("_rps_last_pick", ""))
        # Preserve any key the model doesn't name (verbatim, minus ephemerals).
        _modeled = set(_USER_MODELED_KEYS) | cls._EPHEMERAL
        u._extra = {k: v for k, v in d.items() if k not in _modeled}
        return u

    def to_dict(self) -> dict:
        out = {
            "schema_version":         self.schema_version,
            "username":               self.username,
            "money":                  self.money,
            "gems":                   self.gems,
            "total_money_earned":     self.total_money_earned,
            "level":                  self.level,
            "xp":                     self.xp,
            "prestige":               self.prestige,
            "total_caught":           self.total_caught,
            "inv":                    self.inv,
            "owned_tools":            self.owned_tools,
            "tool":                   self.tool,
            "ammo_inv":               self.ammo_inv,
            "equipped_ammo":          self.equipped_ammo,
            "vehicle":                self.vehicle,
            "owned_vehicles":         self.owned_vehicles,
            "myth_items":             self.myth_items,
            "crate_inv":              self.crate_inv,
            "shards":                 self.shards,
            "crystals":               self.crystals,
            "gemstones":              self.gemstones,
            "craft_queue":            self.craft_queue,
            "biome":                  self.biome,
            "travel":                 self.travel,
            "hunt_cd":                self.hunt_cd,
            "daily_cd":               self.daily_cd,
            "daily_streak":           self.daily_streak,
            "best_daily_streak":      self.best_daily_streak,
            "last_daily_date":        self.last_daily_date,
            "joined_date":            self.joined_date,
            "color":                  self.color,
            "equipped_title":         self.equipped_title,
            "earned_titles":          self.earned_titles,
            "featured_badge":         self.featured_badge,
            "special_badges":         self.special_badges,
            "tribe":                  self.tribe,
            "tribe_inv":              self.tribe_inv,
            "tribe_inv_read":         self.tribe_inv_read,
            "tribe_inv_notice_seen":  self.tribe_inv_notice_seen,
            "servers":                self.servers,
            "mail_read_dev":          self.mail_read_dev,
            "mail_dev_content_read":  self.mail_dev_content_read,
            "mail_dev_notice_seen":   self.mail_dev_notice_seen,
            "gift_mails":             [g.to_dict() for g in self.gift_mails],
            "gift_mail_notice_seen":  self.gift_mail_notice_seen,
            "verify":                 self.verify.to_dict(),
            "boosts":                 self.boosts.to_dict(),
            "idle":                   self.idle.to_dict(),
            "stats":                  self.stats.to_dict(),
            "ban":                    self.ban.to_dict(),
            "record":                 {k: v.to_dict() for k, v in self.record.items()},
            "achievements":           {k: v.to_dict() for k, v in self.achievements.items()},
            "badges":                 {k: v.to_dict() for k, v in self.badges.items()},
            "log":                    self.log,
            "warnings":               self.warnings,
            "premium":                self.premium,
            "is_tester":              self.is_tester,
            "tribe_day":              self.tribe_day,
            "tribe_left_ts":          self.tribe_left_ts,
            "event":                  self.event,
            "event_day":              self.event_day,
            "last_suggest":           self.last_suggest,
            "last_report":            self.last_report,
            "last_gamble":            self.last_gamble,
            "onboarding":             self.onboarding,
            "guide_seen":             self.guide_seen,
            "tracking":               self.tracking,
            "referral_pending":       self.referral_pending,
        }
        out.update(self._extra)   # carry unmodeled keys through unchanged
        return out


# Keys that User.to_dict() emits directly — used by from_dict to compute _extra.
_USER_MODELED_KEYS = frozenset({
    "schema_version", "username", "money", "gems", "total_money_earned", "level",
    "xp", "prestige", "total_caught", "inv", "owned_tools", "tool", "ammo_inv",
    "equipped_ammo", "vehicle", "owned_vehicles", "myth_items", "crate_inv",
    "shards", "crystals", "gemstones", "craft_queue", "biome", "travel", "hunt_cd",
    "daily_cd", "daily_streak", "best_daily_streak", "last_daily_date",
    "joined_date", "color", "equipped_title", "earned_titles", "featured_badge",
    "special_badges", "tribe", "tribe_inv", "tribe_inv_read",
    "tribe_inv_notice_seen", "servers", "mail_read_dev", "mail_dev_content_read",
    "mail_dev_notice_seen", "gift_mails", "gift_mail_notice_seen", "verify",
    "boosts", "idle", "stats", "ban", "record", "achievements", "badges", "log",
    "warnings", "premium", "is_tester", "tribe_day", "tribe_left_ts", "event",
    "event_day", "last_suggest", "last_report", "last_gamble", "onboarding",
    "guide_seen", "tracking", "referral_pending",
})


# ─────────────────────────────────────────────
# TRIBE MODELS
# ─────────────────────────────────────────────

@dataclass
class TribeRoles:
    leader:   str       = "0"
    officer:  list[str] = field(default_factory=list)
    members:  list[str] = field(default_factory=list)
    recruits: list[str] = field(default_factory=list)   # 24h probation

    @classmethod
    def from_dict(cls, d: dict) -> "TribeRoles":
        return cls(
            leader=str(d.get("leader", "0")),
            officer=list(d.get("officer", [])),
            members=list(d.get("members", [])),
            recruits=list(d.get("recruits", [])),
        )

    def to_dict(self) -> dict:
        return {
            "leader":   self.leader,
            "officer":  self.officer,
            "members":  self.members,
            "recruits": self.recruits,
        }

    def all_member_ids(self) -> list[str]:
        return [self.leader] + self.officer + self.members + self.recruits

    def count(self) -> int:
        return 1 + len(self.officer) + len(self.members) + len(self.recruits)


@dataclass
class Tribe:
    description:      str | None = None
    creator:          str        = "0"
    roles:            TribeRoles = field(default_factory=TribeRoles)
    banned:           list[str]  = field(default_factory=list)
    level:            int        = 1
    xp:               int        = 0
    invites:          list[str]  = field(default_factory=list)
    premium:          bool       = False
    max_members:      int        = 5
    luck_boost:       int        = 0
    sell_price_boost: int        = 0
    xp_boost:         int        = 0

    @classmethod
    def from_dict(cls, d: dict) -> "Tribe":
        return cls(
            description=d.get("description"),
            creator=str(d.get("creator", "0")),
            roles=TribeRoles.from_dict(d.get("roles") or {}),
            banned=list(d.get("banned", [])),
            level=int(d.get("level", 1)),
            xp=int(d.get("xp", 0)),
            invites=list(d.get("invites", [])),
            premium=bool(d.get("premium", False)),
            max_members=int(d.get("max_members", 5)),
            luck_boost=int(d.get("luck_boost", 0)),
            sell_price_boost=int(d.get("sell_price_boost", 0)),
            xp_boost=int(d.get("xp_boost", 0)),
        )

    def to_dict(self) -> dict:
        return {
            "description":      self.description,
            "creator":          self.creator,
            "roles":            self.roles.to_dict(),
            "banned":           self.banned,
            "level":            self.level,
            "xp":               self.xp,
            "invites":          self.invites,
            "premium":          self.premium,
            "max_members":      self.max_members,
            "luck_boost":       self.luck_boost,
            "sell_price_boost": self.sell_price_boost,
            "xp_boost":         self.xp_boost,
        }

    def is_full(self) -> bool:
        return self.roles.count() >= self.max_members


# ─────────────────────────────────────────────
# MIGRATION LAYER
# ─────────────────────────────────────────────
# Rules:
#   - Each function receives ONE raw user dict and returns it upgraded
#   - Migrations are idempotent and additive — never remove fields
#   - To add: write _migrate_vN, bump CURRENT_SCHEMA, append to MIGRATIONS

def _migrate_v1(d: dict) -> dict:
    """v0 → v1: ensure stats sub-dict exists."""
    d.setdefault("stats", {})
    for key, default in [
        ("ammo_used", 0), ("lottery_wins", 0), ("tools_used", []),
        ("events_completed", 0), ("total_xp_earned", 0),
        ("bj_wins", 0), ("cf_wins", 0), ("rl_wins", 0),
        ("rps_wins", 0), ("slots_wins", 0),
    ]:
        d["stats"].setdefault(key, default)
    return d


def _migrate_v2(d: dict) -> dict:
    """v1 → v2: ban record, achievements, badges, titles, gift mail fields."""
    d.setdefault("ban", {
        "active": False, "reason": "", "expires_ts": 0,
        "issued_ts": 0, "appeals_used": 0, "appeals_max": 2,
    })
    d.setdefault("achievements", {})
    d.setdefault("badges", {})
    d.setdefault("earned_titles", [])
    d.setdefault("equipped_title", None)
    d.setdefault("gift_mails", [])
    d.setdefault("gift_mail_notice_seen", "")
    d.setdefault("tribe_inv_read", False)
    d.setdefault("tribe_inv_notice_seen", "")
    return d


def _migrate_v3(d: dict) -> dict:
    """v2 → v3: normalise ammo_inv values to int, ensure vehicle fields."""
    ammo = d.get("ammo_inv", {})
    d["ammo_inv"] = {k: int(v) for k, v in ammo.items() if int(v) > 0}
    if "equipped_ammo" not in d:
        d["equipped_ammo"] = None
    if not d.get("vehicle"):
        d["vehicle"] = "None"
    d.setdefault("owned_vehicles", [])
    return d


def _migrate_v4(d: dict) -> dict:
    """v3 → v4: add crate_luck to boosts, ensure crate_inv exists."""
    d.setdefault("crate_inv", {})
    boosts = d.setdefault("boosts", {})
    boosts.setdefault("crate_luck", 0)
    return d


def _migrate_v5(d: dict) -> dict:
    """v4 → v5: Hunting Camp idle rework — camp biome, haul buffer, storage upgrades.

    Existing idle ``stacks`` (hunters) and ``started_at`` carry over unchanged; the
    camp starts in whatever biome the player currently hunts.
    """
    idle = d.setdefault("idle", {})
    idle.setdefault("camp_biome", d.get("biome", "village") or "village")
    idle.setdefault("haul", [])
    idle.setdefault("capacity_upgrades", 0)
    return d


def _migrate_v6(d: dict) -> dict:
    """v5 → v6: mythical-creature boss encounters + Earth-biome travel.

    Adds the trophy inventory, the pending-encounter / travel scratch fields, and
    the new hunt stats. No animal or biome remap — biome keys are unchanged.
    """
    d.setdefault("myth_items", {})
    d.setdefault("_boss", None)
    d.setdefault("travel", None)
    st = d.setdefault("stats", {})
    for k in ("myths_killed", "myths_died", "myths_fled"):
        st.setdefault(k, 0)
    return d


def _migrate_v7(d: dict) -> dict:
    """v6 → v7: the desert-turned-water biome key 'large_desert' → 'sunken_coast'.
    Remap every place a player record stores a biome key."""
    OLD, NEW = "large_desert", "sunken_coast"
    if d.get("biome") == OLD:
        d["biome"] = NEW
    idle = d.get("idle")
    if isinstance(idle, dict) and idle.get("camp_biome") == OLD:
        idle["camp_biome"] = NEW
    boss = d.get("_boss")
    if isinstance(boss, dict) and boss.get("biome") == OLD:
        boss["biome"] = NEW
    tr = d.get("travel")
    if isinstance(tr, dict):
        for k in ("dest", "origin"):
            if tr.get(k) == OLD:
                tr[k] = NEW
    for e in d.get("log", []):
        if isinstance(e, dict) and e.get("biome") == OLD:
            e["biome"] = NEW
    for q in d.get("quests", []):
        req = q.get("requires") if isinstance(q, dict) else None
        if isinstance(req, dict) and req.get("biome") == OLD:
            req["biome"] = NEW
    return d


def _migrate_v8(d: dict) -> dict:
    """v7 → v8: add ``featured_badge`` — the one badge shown next to the player's
    name in leaderboard rows and tribe rosters. Empty here; app.py backfills it to
    the player's first-earned badge and keeps it in sync as badges are earned."""
    d.setdefault("featured_badge", "")
    return d


def _migrate_v9(d: dict) -> dict:
    """v8 → v9: the shard / crystal / crate crafting economy.
    Shards drop from catches, fuse (9→1, timed) into crystals via /craft, and
    9 crystals buy a crate in the crate shop. Gemstones are a decorative 5%
    crate-open bonus. All start empty; the old direct hunt-crate drop is gone."""
    d.setdefault("crate_inv", {})
    d.setdefault("shards", {})
    d.setdefault("crystals", {})
    d.setdefault("gemstones", {})
    d.setdefault("craft_queue", [])
    return d


def _migrate_v12(d: dict) -> dict:
    """v11 → v12: per-player global-event mini-game state + daily attempt counter.
    Both empty — populated only while an activity event is running."""
    d.setdefault("event", {})
    d.setdefault("event_day", {})
    return d


def _migrate_v11(d: dict) -> dict:
    """v10 → v11: tribe progression — per-member daily tribe-XP caps and the
    rejoin-cooldown timestamp. Tribe-side fields are backfilled at load time by
    app._ensure_tribe_fields (tribes are stored as raw dicts, not migrated here)."""
    d.setdefault("tribe_day", {})
    d.setdefault("tribe_left_ts", 0.0)
    return d


def _migrate_v10(d: dict) -> dict:
    """v9 → v10: admin-granted special badges + the TESTER account flag.
    ``special_badges`` holds badge keys from game_data.SPECIAL_BADGES; ``is_tester``
    marks a maxed test account that is hidden from every leaderboard. Both empty
    here — set only by an admin."""
    d.setdefault("special_badges", [])
    d.setdefault("is_tester", False)
    return d


def _migrate_v13(d: dict) -> dict:
    """v12 → v13: interactive onboarding (Idle Hunter V2).

    Every EXISTING player is marked ``completed`` — only brand-new accounts (via
    init_user) start the guided first-hunt flow. Also seeds the V2 exploration
    counters so the Field Guide / tracking / world-condition code can assume them.
    """
    d.setdefault("onboarding", {
        "version": 2, "completed": True, "step": "done", "starter_pack": None,
    })
    st = d.setdefault("stats", {})
    for k in ("tracks_started", "tracks_completed", "tracks_lost",
              "sightings_joined", "shares_posted", "regions_explored",
              "world_conditions_hunted", "expedition_contrib",
              "lifetime_hunts", "active_days"):
        st.setdefault(k, 0)
    d.setdefault("guide_seen", [])        # biome keys the player has hunted in
    d.setdefault("tracking", None)         # active tracking sequence, or None
    d.setdefault("referral_pending", "")   # code entered before it was bound
    return d


def _migrate_v14(d: dict) -> dict:
    """v13 → v14: persistent player HP + animal combat + healing + rookie systems.

    HP becomes a real, persistent player stat instead of a fresh 100 every
    mythic fight. EXISTING players start at full HP with rookie protection
    already spent (they don't get the new-player free-rescue); brand-new
    accounts get rookie_revive_used=False via init_user's own defaults.
    """
    d.setdefault("health", {
        "hp": 100, "max_hp": 100, "last_regen_ts": time.time(),
        "injuries": [], "rookie_revive_used": True,
    })
    d.setdefault("healing_inv", {})
    d.setdefault("trial_tool", None)       # {"tool", "expires_at"} during the onboarding loan
    d.setdefault("rookie_goals", {
        "catch_5": False, "reach_level_5": False, "discover_5": False,
        "buy_tool": False, "view_world": False,
    })
    d.setdefault("rookie_chest_claimed", False)
    d.setdefault("fight", None)            # active normal-animal encounter, or None
    st = d.setdefault("stats", {})
    for k in ("animal_fights_started", "animal_fights_won", "animal_fights_lost",
              "animal_fights_fled"):
        st.setdefault(k, 0)
    return d


def _migrate_v15(d: dict) -> dict:
    """v14 → v15: Collection rework — mythic kills get their own record instead
    of discovery being inferred from trophy ownership, and trophies become
    equippable relics instead of sellable junk. `myth_items` is left alone
    (still the per-trophy count, still where equip options come from)."""
    d.setdefault("myth_record", {})        # creature -> {kills, first_kill_ts, best_hp_left}
    d.setdefault("equipped_trophies", [])  # trophy names, length capped by unlocked slots
    return d


MIGRATIONS: list[tuple[int, Any]] = [
    (1, _migrate_v1),
    (2, _migrate_v2),
    (3, _migrate_v3),
    (4, _migrate_v4),
    (5, _migrate_v5),
    (6, _migrate_v6),
    (7, _migrate_v7),
    (8, _migrate_v8),
    (9, _migrate_v9),
    (10, _migrate_v10),
    (11, _migrate_v11),
    (12, _migrate_v12),
    (13, _migrate_v13),
    (14, _migrate_v14),
    (15, _migrate_v15),
]


def migrate_user_dict(d: dict) -> dict:
    """Apply all pending migrations to a single raw user dict."""
    current = int(d.get("schema_version", 0))
    for target_version, fn in MIGRATIONS:
        if current < target_version:
            d = fn(d)
            d["schema_version"] = target_version
            current = target_version
    return d


def migrate_all_users(raw: dict[str, dict]) -> dict[str, dict]:
    """Migrate every user in the raw JSON blob. Returns the same structure."""
    return {uid: migrate_user_dict(udict) for uid, udict in raw.items()}


# ─────────────────────────────────────────────
# STORE CONVENIENCE HELPERS
# ─────────────────────────────────────────────

def user_from_store(store: dict[str, dict], user_id: str) -> User:
    """Return a typed User from the raw store, migrating on the fly."""
    return User.from_dict(migrate_user_dict(store.get(user_id, {})))


def user_to_store(store: dict[str, dict], user_id: str, user: User) -> None:
    """Write a typed User back into the raw store (ready for JSON dump)."""
    store[user_id] = user.to_dict()


def tribe_from_store(store: dict[str, dict], name: str) -> Tribe:
    return Tribe.from_dict(store.get(name, {}))


def tribe_to_store(store: dict[str, dict], name: str, tribe: Tribe) -> None:
    store[name] = tribe.to_dict()


# ─────────────────────────────────────────────
# ADMIN TOOLS  (/bot, How it goes · /inspect, What happened)
# ─────────────────────────────────────────────

async def admin_read(work):
    """Run ``work(conn)`` on a SEPARATE read-only connection in a worker thread: counting never holds up the bot or a save."""
    await flush_economy_buffer()
    await flush_item_buffer()
    await flush_analytics_buffer()
    if _pool is None:
        return None
    path = Path(_db_path).resolve().as_posix()

    def go():
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
        try:
            return work(conn)
        finally:
            conn.close()
    return await asyncio.to_thread(go)


def _utc(ts: float) -> str:
    """The way created_at is written."""
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def admin_numbers(conn, now: float, exclude=()) -> dict:
    """{"active" / "new" / "hunts" / "money_in" / "money_out" / "gems_in" / "gems_out": [today so far, yesterday until this
    time, all of yesterday]}, "again": (of yesterday's players, here today), "next_day": [(new players, came back the next
    day) in the last 7 complete days, the 7 before], "guilds": {event: n in 7 days}. ``exclude``: testers."""
    skip, day = {str(u) for u in exclude}, now - now % 86400
    spans = [(_utc(day), _utc(now + 60)), (_utc(day - 86400), _utc(now - 86400)), (_utc(day - 86400), _utc(day))]

    def people(event, lo, hi):
        return {u for u, in conn.execute("SELECT DISTINCT user_id FROM analytics_events WHERE event = ? AND created_at >= ? "
                                         "AND created_at < ?", (event, lo, hi)) if u and u not in skip}
    active = [people("daily_active", *s) for s in spans]
    out = {"active": [len(a) for a in active], "new": [len(people("user_created", *s)) for s in spans],
           "hunts": [conn.execute("SELECT COUNT(*) FROM analytics_events WHERE event = 'hunt' AND created_at >= ? AND created_at < ?",
                                  s).fetchone()[0] for s in spans],
           "again": (len(active[2]), len(active[2] & active[0])), "next_day": []}
    for first, last in ((8, 1), (15, 8)):                 # they joined on one of these days, so the day after is over
        joined = people("user_created", _utc(day - first * 86400), _utc(day - last * 86400))
        back = people("day_1_return", _utc(day - first * 86400), _utc(day - (last - 1) * 86400))
        out["next_day"].append((len(joined), len(joined & back)))
    for cur in ("money", "gems"):
        for way, sign in (("in", ">"), ("out", "<")):
            out[f"{cur}_{way}"] = [conn.execute(
                f"SELECT COALESCE(SUM(ABS(delta)), 0) FROM economy_log WHERE currency = ? AND created_at >= ? AND created_at < ? "
                f"AND delta {sign} 0 AND source NOT LIKE 'admin %' AND user_id NOT IN ({','.join('?' * len(skip))})",
                (cur, *s, *skip)).fetchone()[0] for s in spans]
    out["guilds"] = dict(conn.execute("SELECT event, COUNT(*) FROM analytics_events WHERE event IN ('guild_added', 'guild_removed') "
                                      "AND created_at >= ? GROUP BY event", (_utc(now - 7 * 86400),)).fetchall())
    return out


def admin_usage(conn, now: float, events, exclude=()) -> dict:
    """{event: [people in 24 h, times in 24 h, people in 7 days, times in 7 days]}"""
    skip, out, day_ago = {str(u) for u in exclude}, {}, _utc(now - 86400)
    for ev in events:
        n, people, day = [0, 0], set(), set()
        for uid, at in conn.execute("SELECT user_id, created_at FROM analytics_events WHERE event = ? AND created_at >= ?",
                                    (ev, _utc(now - 7 * 86400))):
            if uid in skip:
                continue
            n[1] += 1
            people.add(uid)
            if at >= day_ago:
                n[0] += 1
                day.add(uid)
        out[ev] = [len(day - {None}), n[0], len(people - {None}), n[1]]
    return out


_ADMIN_ROW = ("ref", "created_at", "kind", "name", "source", "delta", "detail", "ctx")
_ADMIN_ECO = "SELECT 'e' || id, created_at, currency, '', source, delta, COALESCE(detail, ''), COALESCE(ctx, '') FROM economy_log WHERE user_id = ? "
_ADMIN_ITEM = "SELECT 'i' || id, created_at, kind, name, source, delta, '', source FROM item_log WHERE user_id = ? "


def admin_events(conn, user_id: str, limit: int = 500) -> list[dict]:
    """One player's newest money, gem and item changes, newest first. "ref" names the row for admin_event."""
    rows = [r for sql in (_ADMIN_ECO, _ADMIN_ITEM)
            for r in conn.execute(sql + "ORDER BY created_at DESC, id DESC LIMIT ?", (str(user_id), limit))]
    return sorted((dict(zip(_ADMIN_ROW, r)) for r in rows), key=lambda r: r["created_at"], reverse=True)[:limit]


def admin_event(conn, user_id: str, ref: str) -> tuple[dict | None, list[dict]]:
    """(this one change of this player, what else changed for them in the same moment)"""
    if ref[:1] not in "ei" or not ref[1:].isdigit():
        return None, []
    row = conn.execute((_ADMIN_ECO if ref[0] == "e" else _ADMIN_ITEM) + "AND id = ?", (str(user_id), int(ref[1:]))).fetchone()
    if row is None:
        return None, []
    near = [dict(zip(_ADMIN_ROW, r)) for sql in (_ADMIN_ECO, _ADMIN_ITEM) for r in conn.execute(
        sql + "AND created_at BETWEEN datetime(?, '-2 seconds') AND datetime(?, '+2 seconds') LIMIT 20", (str(user_id), row[1], row[1]))]
    return dict(zip(_ADMIN_ROW, row)), [r for r in near if r["ref"] != ref]


def admin_jumps(conn, now: float, secs: float, least: dict[str, int], anew: dict[str, float] | None = None) -> list[tuple[str, str, int, list[tuple[str, int]]]]:
    """[(player, currency, won in the last ``secs``, [(source, amount), biggest first])] for everybody over ``least``. A source
    counts as a whole (the first word: "slots", "market", "gift"), so bets and what they win are one number.
    anew = {player: when they lost their money to a prestige or a reset}: money from before that does not count."""
    who: dict[tuple[str, str], dict[str, int]] = {}
    for cur in least:
        ask = "SELECT user_id, source, SUM(delta) FROM economy_log WHERE currency = ? AND created_at >= ? AND source NOT LIKE 'admin%'"
        late = (anew or {}) if cur == "money" else {}
        rows = [r for r in conn.execute(ask + " GROUP BY user_id, source", (cur, _utc(now - secs))) if r[0] not in late]
        for uid, at in late.items():
            # rows are written in batches, in order: what stands after the wipe's own row belongs to the new run. Without that row
            # (no money to wipe, or not written yet) the clock decides, with time for a last batch of the old run.
            wipe = conn.execute("SELECT MAX(id) FROM economy_log WHERE user_id = ? AND currency = ? AND source = 'reset wipe' AND created_at >= ?",
                                (uid, cur, _utc(at - 1))).fetchone()[0]
            rows += conn.execute(ask + " AND user_id = ? AND id > ? GROUP BY user_id, source",
                                 (cur, _utc(at if wipe else at + 120), uid, wipe or 0))
        for uid, source, total in rows:
            word = source.replace(":", " ").replace("_", " ").split(" ")[0]
            by = who.setdefault((uid, cur), {})
            by[word] = by.get(word, 0) + total
    out = []
    for (uid, cur), by in who.items():
        won = sorted(((s, n) for s, n in by.items() if n > 0), key=lambda r: -r[1])
        if sum(n for _s, n in won) >= least[cur]:
            out.append((uid, cur, sum(n for _s, n in won), won))
    return out


_USER_TABLES = ("item_log", "analytics_events", "guild_contributions", "referral_codes", "economy_user_totals")


async def user_rows(user_id: str) -> dict:
    """Everything the tables outside `users` hold about a player, for bring_back_user."""
    uid = str(user_id)

    def work(conn):
        conn.row_factory = sqlite3.Row
        out = {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t} WHERE user_id = ?", (uid,))] for t in _USER_TABLES}
        out["referrals"] = [dict(r) for r in conn.execute("SELECT * FROM referrals WHERE referred_id = ? OR referrer_id = ?", (uid, uid))]
        out["economy_log"] = [list(r) for r in conn.execute("SELECT id, user_id, COALESCE(detail, '') FROM economy_log WHERE user_id = ? OR detail LIKE ?",
                                                            (uid, f"%{uid}%"))]
        return out
    return await admin_read(work) or {}


async def bring_back_user(user_id: str, rows: dict, gone: str) -> None:
    """Undo forget_user with what user_rows saved before it. ``gone``: the stand-in name forget_user was given."""
    uid = str(user_id)
    if _pool is None:
        return

    def work(conn):
        def put(table, row):
            cols = [c[1] for c in conn.execute(f"PRAGMA table_info({table})") if c[1] in row]
            conn.execute(f"INSERT OR IGNORE INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [row[c] for c in cols])
        conn.execute("SAVEPOINT back")
        try:
            for table in _USER_TABLES:
                for row in rows.get(table, []):
                    put(table, row)
            for row in rows.get("economy_user_totals", []):
                conn.execute("UPDATE economy_user_totals SET earned = earned - ?, spent = spent - ? WHERE user_id = 'deleted' AND currency = ? AND source = ?",
                             (row["earned"], row["spent"], row["currency"], row["source"]))
            for row in rows.get("referrals", []):
                key = gone if row["referred_id"] == uid else row["referred_id"]
                if conn.execute("DELETE FROM referrals WHERE referred_id = ? AND ? IN (referred_id, referrer_id)", (key, gone)).rowcount:
                    put("referrals", row)
            for rid, owner, detail in rows.get("economy_log", []):
                conn.execute("UPDATE economy_log SET user_id = CASE WHEN user_id = 'deleted' THEN ? ELSE user_id END, detail = ? WHERE id = ?",
                             (owner, detail, rid))
            conn.execute("RELEASE back")
            conn.commit()
        except BaseException:
            conn.execute("ROLLBACK TO back")
            conn.execute("RELEASE back")
            raise
    await _pool._execute(work, _pool._conn)


async def forget_user(user_id: str, gone: str = "") -> None:
    """Take a deleted player out of every table. What the game needs as a sum (money made, invited friends) stays without
    the player's ID; ``gone`` stands in for it among the invited friends."""
    uid = str(user_id)
    await flush_economy_buffer()
    await flush_item_buffer()
    await flush_analytics_buffer()
    if _pool is None:
        return
    gone = gone or f"deleted:{os.urandom(6).hex()}"

    def work(conn):
        conn.execute("SAVEPOINT forget")
        try:
            for sql, args in (
                    ("DELETE FROM users WHERE user_id = ?", (uid,)),
                    ("DELETE FROM card_backgrounds WHERE user_id = ?", (uid,)),
                    ("DELETE FROM card_banners WHERE user_id = ?", (uid,)),
                    ("DELETE FROM item_log WHERE user_id = ?", (uid,)),
                    ("DELETE FROM analytics_events WHERE user_id = ?", (uid,)),
                    ("DELETE FROM guild_contributions WHERE user_id = ?", (uid,)),
                    ("DELETE FROM referral_codes WHERE user_id = ?", (uid,)),
                    ("UPDATE referrals SET referred_id = ?, code = '', referred_paid = 1 WHERE referred_id = ?", (gone, uid)),
                    ("UPDATE referrals SET referrer_id = ?, code = '', referrer_paid = 1 WHERE referrer_id = ?", (gone, uid)),
                    ("UPDATE economy_log SET user_id = 'deleted', detail = '' WHERE user_id = ?", (uid,)),
                    ("UPDATE economy_log SET detail = REPLACE(detail, ?, 'a deleted player') WHERE detail LIKE ?", (uid, f"%{uid}%")),
                    ("INSERT INTO economy_user_totals (currency, source, user_id, earned, spent, last_at) "
                     "SELECT currency, source, 'deleted', earned, spent, last_at FROM economy_user_totals WHERE user_id = ? "
                     "ON CONFLICT(currency, source, user_id) DO UPDATE SET earned = earned + excluded.earned, spent = spent + excluded.spent", (uid,)),
                    ("DELETE FROM economy_user_totals WHERE user_id = ?", (uid,))):
                conn.execute(sql, args)
            conn.execute("RELEASE forget")
            conn.commit()
        except BaseException:
            conn.execute("ROLLBACK TO forget")
            conn.execute("RELEASE forget")
            raise
    await _pool._execute(work, _pool._conn)
