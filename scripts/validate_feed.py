from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def validate(path: Path) -> int:
    root = ET.parse(path).getroot()
    channel = root.find("channel")
    items = channel.findall("item") if channel is not None else []
    errors: list[str] = []
    if root.tag != "rss":
        errors.append(f"root tag is {root.tag}, expected rss")
    if channel is None:
        errors.append("missing channel")
    if not items:
        errors.append("missing items")
    for idx, item in enumerate(items, 1):
        for tag in ("title", "link", "guid", "pubDate"):
            if not (item.findtext(tag) or "").strip():
                errors.append(f"item {idx} missing {tag}")
    if errors:
        print("INVALID")
        for error in errors:
            print(error)
        return 1
    print("VALID")
    print(f"items={len(items)}")
    print(f"title={channel.findtext('title')}")
    return 0


if __name__ == "__main__":
    feed_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("feeds/nodeseek.xml")
    raise SystemExit(validate(feed_path))
