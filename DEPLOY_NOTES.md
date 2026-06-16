# DEPLOY_NOTES

## Scope

本文只记录部署思路和检查项。本次仓库整理不部署、不连接远端服务、不创建 systemd 服务、不修改 Caddy、不修改服务转发、不修改 Nextflux。

## Preflight

在目标机器上先确认实际用户、目录和 Python：

```bash
whoami
echo $HOME
pwd
python --version
```

不要假设目标用户或家目录名称。部署模板里的 `__APP_DIR__`、`__PYTHON_BIN__`、`__DB_PATH__`、`__USER__` 必须根据这些命令的输出替换。

## Install

```bash
cd __APP_DIR__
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

Nextflux / Miniflux 后端才是实际拉取 RSS 的组件。`127.0.0.1` 只适合同一实例 / 同一网络命名空间；跨 LightOS / LPK / 容器 namespace 时，必须使用 Nextflux 后端可达的内网地址，或单独设计服务转发。当前阶段不要公网开放 adapter，也不加认证；如果未来需要跨实例访问，必须单独设计安全暴露方案。

## Systemd Service Template

仓库只提供 `deploy/forum-rss-adapter.service.example`。使用前先复制到目标机器自己的服务目录，并替换所有占位符：

- `__APP_DIR__`
- `__PYTHON_BIN__`
- `__DB_PATH__`
- `__USER__`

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
