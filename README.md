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

Nextflux / Miniflux 后端才是实际拉取 RSS 的组件。`http://127.0.0.1:8788/feeds/nodeseek.xml` 只适合同一实例 / 同一网络命名空间；如果 Nextflux 与 adapter 不在同一实例，`127.0.0.1` 不是同一个 localhost。

跨 LightOS / LPK / 容器 namespace 时，必须使用 Nextflux 后端可达的内网地址，或单独设计服务转发。当前阶段不公网暴露 adapter，不加认证；如果未来需要跨实例访问，必须单独设计安全暴露方案。本次仓库整理不改 Caddy、不改服务转发、不改 Nextflux。

## API

- `GET /health`
- `GET /feeds/nodeseek.xml`
- `GET /debug/status`
- `POST /debug/fetch/nodeseek`

## 数据路径

- SQLite: `data/items.sqlite`
- RSS cache: `feeds/nodeseek.xml`
- Samples: `samples/`

## 配置

当前运行配置主要通过环境变量控制：

- `BIND`: 监听地址，默认 `127.0.0.1:8788`
- `FORUM_RSS_DATA_DIR`: 数据目录
- `FORUM_RSS_FEEDS_DIR`: RSS 输出目录
- `FORUM_RSS_LOGS_DIR`: 日志目录
- `FORUM_RSS_DB`: SQLite 文件路径

`config.example.yaml` 只是后续配置化参考，当前 `app.py` 不读取它，也不需要 PyYAML。

## 部署前检查

部署模板中的占位符必须按目标机器实际情况替换，不要假设用户名或目录：

```bash
whoami
echo $HOME
pwd
python --version
```

根据输出替换 `deploy/forum-rss-adapter.service.example` 中的 `__APP_DIR__`、`__PYTHON_BIN__`、`__DB_PATH__`、`__USER__`。

## 安全边界

- 只读公开 RSS
- 不登录、不用 cookie/token
- 不绕 Cloudflare
- 不抓详情页全文
- 失败时保留上一份成功 RSS
