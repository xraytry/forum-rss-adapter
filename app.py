from __future__ import annotations

import asyncio
import ipaddress
import os
import shutil
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Response

from adapters import nodeseek
from adapters.base import FetchResult


APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("FORUM_RSS_DATA_DIR", APP_DIR / "data"))
FEEDS_DIR = Path(os.environ.get("FORUM_RSS_FEEDS_DIR", APP_DIR / "feeds"))
LOGS_DIR = Path(os.environ.get("FORUM_RSS_LOGS_DIR", APP_DIR / "logs"))
DB_PATH = Path(os.environ.get("FORUM_RSS_DB", DATA_DIR / "items.sqlite"))
FEED_PATH = FEEDS_DIR / "nodeseek.xml"
TZ = ZoneInfo("Asia/Shanghai")
ALLOWED_BIND_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)


SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  adapter TEXT NOT NULL,
  url TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  interval_minutes INTEGER NOT NULL DEFAULT 45,
  last_fetch_at TEXT,
  last_success_at TEXT,
  last_error TEXT,
  backoff_until TEXT
);

CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL REFERENCES sources(id),
  title TEXT,
  url TEXT NOT NULL,
  guid TEXT NOT NULL,
  author TEXT,
  category TEXT,
  summary TEXT,
  post_time TEXT,
  discovered_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  raw_hash TEXT,
  UNIQUE(source_id, guid)
);

CREATE TABLE IF NOT EXISTS fetch_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL REFERENCES sources(id),
  started_at TEXT NOT NULL,
  ended_at TEXT,
  status TEXT NOT NULL,
  http_status INTEGER,
  item_count INTEGER,
  error_type TEXT,
  error_message TEXT
);
"""


def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    FEEDS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        existing = conn.execute("SELECT id FROM sources WHERE name = ?", ("NodeSeek",)).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO sources (name, adapter, url, enabled, interval_minutes)
                VALUES (?, ?, ?, 1, 45)
                """,
                ("NodeSeek", "nodeseek", nodeseek.DEFAULT_URL),
            )


def get_source(conn: sqlite3.Connection, source_id: int | None = None) -> sqlite3.Row:
    if source_id is None:
        row = conn.execute("SELECT * FROM sources WHERE name = ?", ("NodeSeek",)).fetchone()
    else:
        row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="source not found")
    return row


def classify_error(exc: Exception, http_status: int | None = None) -> tuple[str, str, str | None]:
    message = str(exc)
    if http_status == 403:
        return "http_403_blocked", message, (datetime.now(TZ) + timedelta(hours=6)).isoformat(timespec="seconds")
    if http_status == 503:
        return "http_503_unavailable", message, (datetime.now(TZ) + timedelta(hours=2)).isoformat(timespec="seconds")
    if "timed out" in message.lower() or "timeout" in message.lower():
        return "timeout", message, (datetime.now(TZ) + timedelta(hours=2)).isoformat(timespec="seconds")
    return "feed_generation_error", message, None


def in_backoff(source: sqlite3.Row) -> bool:
    value = source["backoff_until"]
    if not value:
        return False
    try:
        return datetime.fromisoformat(value) > datetime.now(TZ)
    except ValueError:
        return False


def run_fetch(source_id: int | None = None, force: bool = False) -> dict:
    init_db()
    started_at = now_iso()
    with connect() as conn:
        source = get_source(conn, source_id)
        if not source["enabled"]:
            return {"ok": False, "skipped": True, "reason": "source_disabled"}
        if not force and in_backoff(source):
            return {"ok": False, "skipped": True, "reason": "backoff", "backoff_until": source["backoff_until"]}

        conn.execute("UPDATE sources SET last_fetch_at = ? WHERE id = ?", (started_at, source["id"]))
        conn.commit()

        try:
            result = fetch_source(source)
            if not result.items:
                raise ValueError("parse_empty")
            save_items(conn, source["id"], result)
            write_feed_atomically(result.feed_xml)
            ended_at = now_iso()
            conn.execute(
                """
                UPDATE sources
                SET last_success_at = ?, last_error = NULL, backoff_until = NULL
                WHERE id = ?
                """,
                (ended_at, source["id"]),
            )
            conn.execute(
                """
                INSERT INTO fetch_logs
                (source_id, started_at, ended_at, status, http_status, item_count)
                VALUES (?, ?, ?, 'success', ?, ?)
                """,
                (source["id"], started_at, ended_at, result.status_code, len(result.items)),
            )
            conn.commit()
            return {"ok": True, "item_count": len(result.items), "feed_path": str(FEED_PATH)}
        except Exception as exc:
            http_status = getattr(getattr(exc, "response", None), "status_code", None)
            error_type, error_message, backoff_until = classify_error(exc, http_status)
            if str(exc) == "parse_empty":
                error_type = "parse_empty"
            ended_at = now_iso()
            conn.execute(
                """
                UPDATE sources
                SET last_error = ?, backoff_until = ?
                WHERE id = ?
                """,
                (error_message, backoff_until, source["id"]),
            )
            conn.execute(
                """
                INSERT INTO fetch_logs
                (source_id, started_at, ended_at, status, http_status, item_count, error_type, error_message)
                VALUES (?, ?, ?, 'failed', ?, 0, ?, ?)
                """,
                (source["id"], started_at, ended_at, http_status, error_type, error_message),
            )
            conn.commit()
            return {"ok": False, "error_type": error_type, "error": error_message, "preserved_feed": FEED_PATH.exists()}


def fetch_source(source: sqlite3.Row) -> FetchResult:
    if source["adapter"] != "nodeseek":
        raise ValueError(f"unsupported adapter: {source['adapter']}")
    return nodeseek.fetch(source["url"])


def save_items(conn: sqlite3.Connection, source_id: int, result: FetchResult) -> None:
    seen_at = now_iso()
    for item in result.items:
        conn.execute(
            """
            INSERT INTO items
            (source_id, title, url, guid, author, category, summary, post_time, discovered_at, last_seen_at, raw_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id, guid) DO UPDATE SET
              title = excluded.title,
              url = excluded.url,
              author = excluded.author,
              category = excluded.category,
              summary = excluded.summary,
              post_time = excluded.post_time,
              last_seen_at = excluded.last_seen_at,
              raw_hash = excluded.raw_hash
            """,
            (
                source_id,
                item.title,
                item.url,
                item.guid,
                item.author,
                item.category,
                item.summary,
                item.post_time,
                seen_at,
                seen_at,
                item.raw_hash,
            ),
        )


def write_feed_atomically(feed_xml: str) -> None:
    FEEDS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = FEED_PATH.with_suffix(".xml.tmp")
    tmp_path.write_text(feed_xml, encoding="utf-8")
    shutil.move(str(tmp_path), str(FEED_PATH))


async def scheduler_loop(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            run_due_sources()
        except Exception:
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=60)
        except asyncio.TimeoutError:
            continue


def run_due_sources() -> None:
    init_db()
    with connect() as conn:
        sources = conn.execute("SELECT * FROM sources WHERE enabled = 1").fetchall()
    for source in sources:
        if in_backoff(source):
            continue
        last_success = source["last_success_at"]
        if last_success:
            try:
                due_at = datetime.fromisoformat(last_success) + timedelta(minutes=source["interval_minutes"])
                if due_at > datetime.now(TZ):
                    continue
            except ValueError:
                pass
        run_fetch(source["id"])


def status_payload() -> dict:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT
              s.*,
              (SELECT COUNT(*) FROM items i WHERE i.source_id = s.id) AS item_count
            FROM sources s
            ORDER BY s.id
            """
        ).fetchall()
        return {"ok": True, "sources": [dict(row) for row in rows], "feed_exists": FEED_PATH.exists()}


stop_event = asyncio.Event()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    task = asyncio.create_task(scheduler_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        await task


app = FastAPI(title="forum-rss-adapter", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    init_db()
    return {"ok": True, "service": "forum-rss-adapter", "time": now_iso()}


@app.get("/debug/status")
def debug_status() -> dict:
    return status_payload()


@app.post("/debug/fetch/nodeseek")
def fetch_nodeseek() -> dict:
    return run_fetch(force=True)


@app.get("/feeds/nodeseek.xml")
def nodeseek_feed() -> Response:
    if not FEED_PATH.exists():
        result = run_fetch(force=True)
        if not result.get("ok") and not FEED_PATH.exists():
            raise HTTPException(status_code=503, detail=result)
    return Response(FEED_PATH.read_text(encoding="utf-8"), media_type="application/rss+xml; charset=utf-8")


def parse_bind(value: str) -> tuple[str, int]:
    if ":" not in value:
        raise ValueError("bind must be HOST:PORT")
    host, port_text = value.rsplit(":", 1)

    if not host:
        raise ValueError("bind host must not be empty")

    if host == "localhost":
        pass
    else:
        try:
            ip = ipaddress.ip_address(host)
        except ValueError as exc:
            raise ValueError("bind host must be localhost, 127.0.0.1, or private IPv4 address") from exc
        if ip.version != 4:
            raise ValueError("bind host must be an IPv4 address")
        if str(ip) == "0.0.0.0":
            raise ValueError("bind host must not be 0.0.0.0")
        if ip != ipaddress.ip_address("127.0.0.1") and not any(ip in network for network in ALLOWED_BIND_NETWORKS):
            raise ValueError("bind host must be localhost, 127.0.0.1, or private IPv4 address")

    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError("bind port must be an integer") from exc
    if not 1 <= port <= 65535:
        raise ValueError("bind port must be 1-65535")
    return host, port


if __name__ == "__main__":
    import uvicorn

    bind = os.environ.get("BIND", "127.0.0.1:8788")
    host, port = parse_bind(bind)
    uvicorn.run("app:app", host=host, port=port, reload=False)
