# forum-rss-adapter

个人阅读工具：把公开论坛 feed 稳定缓存为本地 RSS 地址，供 Nextflux 订阅。

当前只支持 NodeSeek。Phase 0 发现 NodeSeek 已提供官方 RSS，因此本项目不抓取受 Cloudflare 保护的首页，不登录，不使用 cookie，不抓详情页。服务只读取官方公开 RSS 并做本地缓存、SQLite 去重、失败保护和状态查询。

## 运行

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/fetch_once.py
BIND=127.0.0.1:8788 .venv/bin/python app.py
```

Nextflux 订阅：

```text
http://127.0.0.1:8788/feeds/nodeseek.xml
```

如果 Nextflux 不在同一台机器，`BIND` 只能改成局域网地址，例如 `192.168.1.10:8788`，不要公网开放。

## API

- `GET /health`
- `GET /feeds/nodeseek.xml`
- `GET /debug/status`
- `POST /debug/fetch/nodeseek`

## 数据路径

- SQLite: `data/items.sqlite`
- RSS cache: `feeds/nodeseek.xml`
- Samples: `samples/`

## 安全边界

- 只读公开 RSS
- 不登录、不用 cookie/token
- 不绕 Cloudflare
- 不抓详情页全文
- 失败时保留上一份成功 RSS
