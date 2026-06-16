from __future__ import annotations

import hashlib
import html
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import httpx

from adapters.base import FeedItem, FetchResult


DEFAULT_URL = "https://rss.nodeseek.com/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml,application/xml,text/xml,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def fetch(url: str = DEFAULT_URL, timeout: float = 20.0) -> FetchResult:
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=timeout) as client:
        response = client.get(url)
    response.raise_for_status()
    feed_xml = response.text
    return FetchResult(
        status_code=response.status_code,
        feed_xml=feed_xml,
        items=parse_feed_items(feed_xml),
    )


def parse_feed_items(feed_xml: str) -> list[FeedItem]:
    root = ET.fromstring(feed_xml)
    channel = root.find("channel")
    if channel is None:
        return []

    ns_dc = "{http://purl.org/dc/elements/1.1/}"
    items: list[FeedItem] = []
    for node in channel.findall("item"):
        title = _text(node, "title")
        url = _text(node, "link")
        guid = _text(node, "guid") or url or _hash_node(node)
        summary = _text(node, "description")
        author = _text(node, f"{ns_dc}creator")
        category = _text(node, "category")
        pub_date = _normalize_pubdate(_text(node, "pubDate"))
        if not url:
            continue
        items.append(
            FeedItem(
                title=title,
                url=url,
                guid=guid,
                author=author,
                category=category,
                summary=summary,
                post_time=pub_date,
                raw_hash=_hash_text(ET.tostring(node, encoding="unicode")),
            )
        )
    return items


def _text(node: ET.Element, tag: str) -> str:
    value = node.findtext(tag) or ""
    return html.unescape(value).strip()


def _hash_node(node: ET.Element) -> str:
    return _hash_text(ET.tostring(node, encoding="unicode"))


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalize_pubdate(value: str) -> str | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).isoformat()
    except (TypeError, ValueError):
        return value
