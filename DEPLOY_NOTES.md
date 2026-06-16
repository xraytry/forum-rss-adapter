# DEPLOY_NOTES

## Local Build Result

本机无法创建 `/home/lhb/forum-rss-adapter`，因为 macOS 的 `/home/lhb` 路径不可写；代码已完整实现于：

```text
/Users/apple/Documents/健康追踪/forum-rss-adapter
```

部署到 openclawonly/NAS 时建议放置到：

```text
/home/lhb/forum-rss-adapter
```

## Install

```bash
cd /home/lhb/forum-rss-adapter
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/fetch_once.py
.venv/bin/python scripts/validate_feed.py feeds/nodeseek.xml
```

## Run

同机 Nextflux：

```bash
BIND=127.0.0.1:8788 .venv/bin/python app.py
```

Nextflux 在另一台局域网机器时，只能绑定局域网 IP，例如：

```bash
BIND=192.168.1.10:8788 .venv/bin/python app.py
```

不要公网开放。

## Systemd User Service

```bash
mkdir -p ~/.config/systemd/user
cp deploy/forum-rss-adapter.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now forum-rss-adapter.service
systemctl --user status forum-rss-adapter.service
```

## Verify

```bash
curl http://127.0.0.1:8788/health
curl http://127.0.0.1:8788/debug/status
curl http://127.0.0.1:8788/feeds/nodeseek.xml
```

Nextflux 订阅地址：

```text
http://127.0.0.1:8788/feeds/nodeseek.xml
```

## Data

```text
data/items.sqlite
feeds/nodeseek.xml
logs/
```

## Boundaries

- 不登录
- 不使用 cookie/token
- 不绕 Cloudflare
- 不抓详情页
- 不批量翻历史页
- 失败时保留上一份成功 RSS
