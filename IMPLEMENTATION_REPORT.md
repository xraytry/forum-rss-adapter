# IMPLEMENTATION_REPORT

## Phase 0

`https://www.nodeseek.com/` 普通 HTTP 请求返回 Cloudflare challenge：

```text
HTTP_STATUS=403
SIZE=5663
FINAL_URL=https://www.nodeseek.com/
```

响应体包含：

```text
Just a moment
cloudflare
challenge
```

常见路径检查：

```text
https://www.nodeseek.com/rss.xml status=200 size=12179 final=https://rss.nodeseek.com/
https://www.nodeseek.com/feed status=403 size=5696 final=https://www.nodeseek.com/feed
https://www.nodeseek.com/atom.xml status=403 size=5708 final=https://www.nodeseek.com/atom.xml
https://www.nodeseek.com/sitemap.xml status=403 size=5717 final=https://www.nodeseek.com/sitemap.xml
```

结论：官方 RSS 可用，不做页面抓取 adapter。

## Implementation

- 使用官方 RSS `https://rss.nodeseek.com/` 作为上游。
- FastAPI 提供本地订阅地址 `/feeds/nodeseek.xml`。
- SQLite 按任务给定 schema 建立 `sources` / `items` / `fetch_logs`。
- 成功抓取后原子写入 `feeds/nodeseek.xml`。
- 失败时不覆盖旧 RSS。
- 后台 loop 按 `sources.interval_minutes` 刷新。
- backoff:
  - 403: 6 小时
  - 503 / timeout: 2 小时

## Commands

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/fetch_once.py
.venv/bin/python scripts/validate_feed.py feeds/nodeseek.xml
BIND=127.0.0.1:8788 .venv/bin/python app.py
```

`config.example.yaml` is a future configuration reference only; the current runtime reads environment variables.
