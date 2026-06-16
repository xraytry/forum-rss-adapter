from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app
from adapters.base import FeedItem, FetchResult


SAMPLE_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>NodeSeek</title>
    <item>
      <title>测试帖子</title>
      <description>摘要</description>
      <link>https://www.nodeseek.com/post-1-1</link>
      <guid>1</guid>
      <category>tech</category>
      <pubDate>Tue, 16 Jun 2026 11:10:45 GMT</pubDate>
    </item>
  </channel>
</rss>
"""


class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        app.DATA_DIR = base / "data"
        app.FEEDS_DIR = base / "feeds"
        app.LOGS_DIR = base / "logs"
        app.DB_PATH = app.DATA_DIR / "items.sqlite"
        app.FEED_PATH = app.FEEDS_DIR / "nodeseek.xml"
        app.init_db()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_schema_and_fetch_preserves_items(self) -> None:
        result = FetchResult(
            status_code=200,
            feed_xml=SAMPLE_FEED,
            items=[
                FeedItem(
                    title="测试帖子",
                    url="https://www.nodeseek.com/post-1-1",
                    guid="1",
                    author="alice",
                    category="tech",
                    summary="摘要",
                    post_time="2026-06-16T11:10:45+00:00",
                    raw_hash="abc",
                )
            ],
        )
        with patch.object(app, "fetch_source", return_value=result):
            first = app.run_fetch(force=True)
            second = app.run_fetch(force=True)
        self.assertTrue(first["ok"])
        self.assertTrue(second["ok"])
        self.assertTrue(app.FEED_PATH.exists())
        with app.connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            logs = conn.execute("SELECT COUNT(*) FROM fetch_logs WHERE status='success'").fetchone()[0]
        self.assertEqual(count, 1)
        self.assertEqual(logs, 2)

    def test_failed_fetch_does_not_overwrite_existing_feed(self) -> None:
        app.FEEDS_DIR.mkdir(parents=True, exist_ok=True)
        app.FEED_PATH.write_text("OLD FEED", encoding="utf-8")
        with patch.object(app, "fetch_source", side_effect=ValueError("parse_empty")):
            result = app.run_fetch(force=True)
        self.assertFalse(result["ok"])
        self.assertEqual(app.FEED_PATH.read_text(encoding="utf-8"), "OLD FEED")

    def test_parse_bind_allows_localhost_loopback_and_private_ipv4(self) -> None:
        self.assertEqual(app.parse_bind("localhost:8788"), ("localhost", 8788))
        self.assertEqual(app.parse_bind("127.0.0.1:8788"), ("127.0.0.1", 8788))
        self.assertEqual(app.parse_bind("10.1.2.3:1"), ("10.1.2.3", 1))
        self.assertEqual(app.parse_bind("172.16.0.1:65535"), ("172.16.0.1", 65535))
        self.assertEqual(app.parse_bind("172.31.255.254:8788"), ("172.31.255.254", 8788))
        self.assertEqual(app.parse_bind("192.168.1.10:8788"), ("192.168.1.10", 8788))

    def test_parse_bind_rejects_unsafe_or_malformed_values(self) -> None:
        invalid_values = [
            "0.0.0.0:8788",
            "8.8.8.8:8788",
            "127.0.0.2:8788",
            "169.254.1.1:8788",
            "172.32.0.1:8788",
            "192.168.300.1:8788",
            "127.0.0.1:0",
            "127.0.0.1:65536",
            "127.0.0.1:not-a-port",
            "127.0.0.1",
        ]
        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    app.parse_bind(value)


if __name__ == "__main__":
    unittest.main()
