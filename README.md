# 播客 RSS Feed 生成接口（S6-POD-031）

对外播客 Feed：`GET /podcast/feed/{column_code}.xml` 与 `GET /podcast/feed/all.xml`，
RSS 2.0 + iTunes 命名空间，用 lxml 生成；带 Redis 兼容缓存、ETag / Last-Modified 与 304；
附校验脚本与校验报告。

仓库内所有节目名、音频外链、封面均为**虚构测试数据**，不含任何真实企业、个人信息或密钥。

## 目录

```
app/
  config.py        环境变量配置（数据库、缓存、HEAD 模式、桩开关）
  db.py            SQLAlchemy 引擎与会话（SQLite / PostgreSQL 同一套代码）
  models.py        podcast_channel / podcast_episode（统一审计与软删除字段）
  feed.py          RSS 2.0 + iTunes 生成器（lxml，纯函数）
  service.py       装配、缓存读写、失效、下架
  cache.py         缓存后端：MemoryCache（默认）/ RedisCache（同一接口）
  headcheck.py     enclosure HEAD 检查（stub / live）
  covercheck.py    封面尺寸检查（纯 Python 解析 PNG IHDR / JPEG SOF）
  stub_admin.py    节目管理工单接口桩：/_stub/episodes/{id}/unpublish
  seed.py          fixtures 装载与重置
  main.py          FastAPI 入口
alembic/versions/0007_podcast_feed.py   迁移 0007
scripts/
  seed_fixtures.py     灌 fixtures（--reset = 清库 + FLUSHDB + 重灌）
  validate_feed.py     Feed 校验，输出 reports/feed_validation.md
  check_feed.py        取 Feed 并打印状态 / 头 / item 数
  check_304.py         ETag / Last-Modified / 304 与下架验证
  make_fixture_media.py 生成合法测试封面与占位音频
fixtures/podcast.json          栏目与节目（虚构）
fixtures/head_responses.json   HEAD 桩响应
fixtures/media/                三张封面 + 占位音频
tests/                         6 个测试文件
reports/                       实际运行产物（校验报告、测试日志、junit、迁移 SQL）
```

## 运行

依赖：Python 3.11+、fastapi、sqlalchemy 2、alembic、lxml、redis、httpx、pytest（PostgreSQL 另需 psycopg）。

```bash
make dev            # 检查依赖 + 建 .local/
make media          # 生成 fixtures/media 下的封面与占位音频
make seed-reset     # 清空两张表（等价 TRUNCATE）+ 清缓存（等价 FLUSHDB）+ 重灌 fixtures
uvicorn app.main:app --port 8000
```

环境变量（全部只从环境读取，仓库内无密钥）：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./.local/podcast.db` | 换 PostgreSQL 时同一套代码可跑 |
| `CACHE_URL` / `REDIS_URL` | 空（内存缓存） | 设成 `redis://...` 即启用 Redis |
| `FEED_CACHE_TTL` | 300 | Feed 缓存秒数 |
| `FEED_BASE_URL` | `https://podcast.example.invalid` | atom:link self 的基址 |
| `FEED_HEAD_MODE` | `stub` | `stub` 读 fixtures/head_responses.json；`live` 真发 HEAD |
| `ENABLE_ADMIN_STUB` | 0 | 1 时启用下架桩 |

本机没有 make 时，直接跑等价命令：

```bash
python scripts/make_fixture_media.py
python scripts/seed_fixtures.py --reset
python -m uvicorn app.main:app --port 8000
```

数据库结构以 Alembic 为准：

```bash
DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/podcast alembic upgrade head
```

## 测试

```bash
make test           # python -m pytest --junitxml=reports/junit.xml
python -m pytest -v
```

测试默认用 SQLite 内存库（`sqlite://` + `create_all`）与内存缓存，不依赖外部服务。

## Feed 规则

- channel：title、link、description、language=zh-cn、copyright、itunes:author、itunes:owner
  （name + email）、itunes:image、itunes:category、itunes:explicit、itunes:type=episodic，
  取自 `podcast_channel`（栏目与频道设置工单落地后改为读其接口，字段不变）。
- item 只含 `status=published` 且 `hosting_mode=self_hosted` 且未软删除的节目。
- `guid` 取节目主键 UUID（不可变），`isPermaLink="false"`，两次生成完全一致；
  改标题、下架、清缓存都不会改变 guid。
- description = 合作披露文案 + 节目介绍纯文本 + 章节时间点列表。
- `enclosure` 带稳定音频外链、`length`（字节）、`type`；`itunes:duration` 为 HH:MM:SS。
- 响应带 `ETag`（内容 SHA-256）与 `Last-Modified`（频道与节目 `updated_at` 的最大值，
  不随生成时间漂移），`If-None-Match` / `If-Modified-Since` 命中返回 304。
- 缓存键 `podcast:feed:{column_code}.xml`；节目发布、下架、修改时 `service.invalidate()`
  同时失效该栏目与聚合 Feed。
- `all.xml` 是 `column_code='all'` 的聚合频道行，同一路由覆盖两个接口。

## 校验脚本

```bash
make validate       # python scripts/validate_feed.py --out reports/feed_validation.md
```

检查项：XML 合法、rss version=2.0、channel / item 必填标签齐全、language=zh-cn、
itunes:type=episodic、guid 为 UUID 且唯一且 `isPermaLink=false`、两次生成 guid 不变、
封面为 1400–3000px 正方形 JPG/PNG、enclosure 的 HEAD 返回 200 或 302、pubDate 为 RFC 2822、
itunes:duration 为 HH:MM:SS、item 与数据库筛选一致。

## 对接点

| 依赖 | 当前实现 | 正式对接 |
| --- | --- | --- |
| 栏目与频道设置工单 | `podcast_channel` 表 + fixtures seed | 改为读该工单接口，字段保持不变 |
| 节目管理工单（发布 / 下架 / 修改） | 桩 `POST /_stub/episodes/{id}/unpublish`（`ENABLE_ADMIN_STUB=1`） | 在该工单的事件里调用 `app.service.invalidate()` / `unpublish_episode()` |
| Redis | `MemoryCache`，接口与 `RedisCache` 一致（get/set/delete/flushdb） | 设 `CACHE_URL=redis://...` |
| CDN 只读地址 | `FEED_HEAD_MODE=stub` 读 fixtures/head_responses.json | 客户提供地址后设 `FEED_HEAD_MODE=live` |
| 真实音频与封面 | fixtures 下虚构文件 | 客户上传后替换 `audio_url` / `image_url` |

## 证据与限制

以下产物均为本机实际运行结果，保存在 `reports/`。

| 合同证据 | 状态 | 产物 |
| --- | --- | --- |
| `validate_feed` 对 seed 数据的两个 Feed 全部通过 | 已产出 | `reports/feed_validation.md`（`checks_total=85 checks_failed=0`） |
| all.xml 取到 200、item 数为 3 | 已产出（进程内 ASGI 客户端，非 curl） | `reports/check_feed_all.txt`（`status=200 items(lxml)=3 lines_with_<item>=3`） |
| 下架 `3f7c5e28` 后 founder-talk items=1 且 guid 消失 | 已产出 | `reports/check_304.txt` |
| If-None-Match 返回 304 | 已产出 | `reports/check_304.txt`（第 2 步 status=304） |
| `test_escaping` junit tests=1 failures=0 | 已产出 | `reports/junit_escaping.xml` |
| pytest 全量 | 已产出 | `reports/test.log`、`reports/junit.xml`（19 passed） |
| 迁移 0007 的 DDL | 已产出（SQLite 方言离线生成） | `reports/0007_podcast_feed.sql` |
| `xmllint` 退出 0 | 已产出（远程实跑） | `evidence-server/pg2722_xmllint.log`：对 curl 落盘的两个 XML 执行 `xmllint --noout`，退出码均为 0 |
| `curl` 抓 all.xml | 已产出（远程实跑） | `evidence-server/pg2722_curl.log`：真实 uvicorn + curl，all.xml 200 / items=3、founder-talk 200 / items=2、未知频道 404 |
| PostgreSQL 16 上运行 | 已验证（远程） | `evidence-server/pg2722_alembic.log`、`pg2722_pg_redis_proof.log`：`alembic upgrade head` exit 0、`select version()` → PostgreSQL 16.16、库内行数核对 |
| Redis 上运行 | 已验证（远程） | `evidence-server/pg2722_pg_redis_proof.log`：`redis-cli dbsize`=2、缓存键存在、`get_cache()` 返回 `RedisCache`、`redis_version:7.4.10` |

`docker-compose.yml`（pg16 + redis）已提供，但**本机无 docker，未启动过**；上表的 curl、xmllint、PG16、Redis 证据均在远程服务器上实跑，本机未复现。pytest 仍在本机 SQLite 上跑，未在 PG16 上重跑。
`alembic upgrade head --sql` 生成的 DDL 是 SQLite 方言（本机未装 psycopg，PostgreSQL 方言需在装了驱动的环境里生成）。

## 不在本单范围

真实音频存储与 CDN 上传、封面设计与素材制作、栏目与频道设置后台、节目管理工单的正式接口实现、
生产部署，以及在小宇宙 / 喜马拉雅 / Apple Podcasts 后台的登记提交。
