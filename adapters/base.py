from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FeedItem:
    title: str
    url: str
    guid: str
    author: str | None
    category: str | None
    summary: str | None
    post_time: str | None
    raw_hash: str | None


@dataclass
class FetchResult:
    status_code: int
    feed_xml: str
    items: list[FeedItem]
