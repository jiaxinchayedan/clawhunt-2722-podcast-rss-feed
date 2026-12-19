## 做了什么

交付会员空间平台播客栏目的对外 RSS 2.0 Feed 接口、按栏目过滤、条件请求、缓存与失效、数据模型与迁移、接口测试与校验脚本。示例数据全部虚构，代码以公开 GitHub 仓库交付，仓库内不含客户名称、真实数据与密钥。

- **Feed 接口**：`GET /podcast/feed/{column_code}.xml` 与 `GET /podcast/feed/all.xml`（聚合频道为 `column_code='all'` 的频道行，同一路由覆盖），入口 `repo/app/main.py`；未知栏目返回 404。
- **按频道过滤**：item 只包含 `status=published` 且 `hosting_mode=self_hosted` 且未软删除的节目，逻辑在 `repo/app/service.py`、`repo/app/feed.py`。
- **channel / item 字段**：channel 输出 title、link、description、language=zh-cn、copyright、itunes:author、itunes:owner（name + email）、itunes:image、itunes:category、itunes:explicit、itunes:type=episodic；item 输出 guid（节目 UUID，`isPermaLink="false"`，取自主键因此不随生成重算）、title、description（合作披露 + 节目介绍 + 章节时间点）、pubDate（RFC 2822）、enclosure（url / length / type）、itunes:duration（HH:MM:SS）、itunes:season、itunes:episode、itunes:episodeType=full、itunes:image。XML 由 lxml 建树序列化，不拼字符串、不用 CDATA。
- **条件请求**：响应带 `ETag`（body 的 SHA-256）与 `Last-Modified`；`If-None-Match` / `If-Modified-Since` 命中返回 304 空 body，内容变更后旧 ETag 返回 200 与新内容。
- **缓存与失效**：`repo/app/cache.py` 提供 `MemoryCache` 与 `RedisCache` 同一接口（get/set/delete/flushdb），设 `CACHE_URL` 即切到 Redis；下架调用 `invalidate()` 同时失效该栏目与聚合 Feed。
- **迁移与数据**：`repo/app/models.py`（含 id/org_id/site_id/created_at/created_by/updated_at/deleted_at）、Alembic 迁移 `repo/alembic/versions/0007_podcast_feed.py`、fixtures `repo/fixtures/podcast.json`（3 个频道、5 期节目）。
- **校验脚本**：`repo/scripts/validate_feed.py` 输出 Markdown 报告，覆盖 XML 合法、rss version=2.0、channel/item 必填标签齐全、guid 为 UUID 且唯一且 isPermaLink=false、两次生成 guid 不变、封面 1400–3000px 正方形 JPG/PNG、enclosure HEAD 返回 200 或 302、pubDate 为 RFC 2822、itunes:duration 为 HH:MM:SS、item 与数据库筛选一致。
- **依赖工单**：节目下架以接口桩承接（`POST /_stub/episodes/{id}/unpublish`，`ENABLE_ADMIN_STUB=1`，生产置 0），对接点写在 `repo/README.md`。

## 逐条验收对照

**标准 1：validate_feed.py 对 seed 数据生成的两个 Feed 全部检查通过，报告附在 PR。**
怎么满足：对 seed 数据生成的 `all` 与 `founder-talk` 两个 Feed 运行 `scripts/validate_feed.py`，共 85 项检查、失败 0 项，报告随仓库提交；`tests/test_validate_feed.py` 断言失败列表为空且报告含 `checks_failed=0`。
证据：`repo/reports/feed_validation.md`（第 8 行 `## feed: all`、第 22 行 `items=3`；第 61 行 `## feed: founder-talk`、第 75 行 `items=2`；第 105 行 `checks_total=85 checks_failed=0`）；`evidence-server/pg2722_feed_validation.md`（PG16 + Redis 上重跑，同样 `checks_total=85 checks_failed=0`）；`evidence-server/pg2722_validate.log`（`validate_exit=0`）；`repo/reports/junit.xml` 中 `tests.test_validate_feed` 3 项通过。

**标准 2：节目下架后重新请求 Feed，该期 item 消失（有测试）。**
怎么满足：`tests/test_unpublish.py::test_unpublish_removes_item_from_channel_and_all` 先确认目标 guid 在 `founder-talk` 中、`all.xml` 为 3 期，调用下架桩返回 200 后不手工清缓存，断言 `founder-talk` items=1、`all.xml` items=2 且目标 guid 不再出现；同文件另有桩关闭返回 404、未知节目返回 404 两项。
证据：`repo/tests/test_unpublish.py`（第 16、34、40 行）；`repo/reports/check_304.txt`（第 4 步下架 `status=200`，第 5 步 `目标 guid 仍在 Feed 中=False`、`founder-talk 下架后 status=200 items=1`）；`repo/reports/junit.xml` 中 `tests.test_unpublish` 3 项通过。

**标准 3：带 If-None-Match 的请求在内容未变时返回 304（有测试）。**
怎么满足：`tests/test_304.py::test_if_none_match_returns_304_when_unchanged` 断言第二次请求 `status_code==304`、body 为空、ETag 不变；同文件覆盖 If-Modified-Since 返回 304、内容变更后旧 ETag 返回 200 且 ETag 变化、下架后只带 If-Modified-Since 返回 200 与新内容、伪造 ETag 返回 200。
证据：`repo/tests/test_304.py`（第 8、21、27、36、56 行）；`repo/reports/check_304.txt`（第 2 步 `If-None-Match status=304`，第 3 步 `If-Modified-Since status=304`，第 5 步旧 ETag 再取 `status=200` 且 ETag 已变）；`repo/reports/junit.xml` 中 `tests.test_304` 5 项通过。

**标准 4：节目标题含 &、<、> 时，Feed 仍能被标准 XML 解析器解析（单元测试）。**
怎么满足：`tests/test_escaping.py::test_title_with_special_characters_is_parsable` 插入标题含 `&`、`<`、`>` 的节目，请求 Feed 后用 `lxml.etree.fromstring` 解析不抛异常、回读标题与原串相等，并断言原始字节含 `&amp;` 与转义后的尖括号。
证据：`repo/tests/test_escaping.py`（第 43 行）；`repo/reports/junit_escaping.xml`（`tests="1" failures="0" errors="0" skipped="0"`）。

**订单描述中的硬性要求（非编号标准）**：item 只含 published + self_hosted、guid 永不改变，有测试与校验报告双重覆盖。
证据：`repo/tests/test_feed_channel.py`（第 18、34、50、66、74 行）、`repo/tests/test_guid_stable.py`（第 17、31、41 行）；`repo/reports/feed_validation.md` 中「item 与数据库筛选一致」「两次生成 guid 不变」「guid 唯一」三项均为通过。

## 运行与验证

```bash
make dev            # 检查依赖 + 建 .local/
make media          # 生成 fixtures/media 下的封面与占位音频
make seed-reset     # 清空两张表 + 清缓存 + 重灌 fixtures
uvicorn app.main:app --port 8000
make validate       # python scripts/validate_feed.py --out reports/feed_validation.md
make test           # python -m pytest --junitxml=reports/junit.xml
```

实际跑过的结果：

- **本地 pytest**：20 项通过、0 失败（SQLite + 内存缓存）。证据：`repo/reports/test.log`（`20 passed`）、`repo/reports/junit.xml`（`tests="20" failures="0"`）。
- **迁移（PG16 容器 `clawhunt-pg16`，库 `clawhunt_2722`）**：`alembic upgrade head` 退出码 0，`alembic current` → `0007_podcast_feed (head)` 退出码 0，`psql \dt` 退出码 0 并列出 `alembic_version`、`podcast_channel`、`podcast_episode`。证据：`evidence-server/pg2722_alembic.log`。
- **造数**：`python scripts/seed_fixtures.py --reset` 退出码 0，输出 `seeded channels=3 episodes=5 reset=yes`。证据：`evidence-server/pg2722_seed.log`。
- **真实 curl（远程 uvicorn，127.0.0.1:8103）**：`/podcast/feed/all.xml` → `http_code=200 size=4100 content_type=application/rss+xml; charset=utf-8`，items=3；`/podcast/feed/founder-talk.xml` → `http_code=200 size=3146`，items=2；未知栏目 `nope.xml` → `http_code=404`；响应头含 `etag` 与 `last-modified`。证据：`evidence-server/pg2722_curl.log`（第 209–211 行为 404 检查）、`pg2722_curl_headers_all.txt`、`pg2722_curl_headers_founder-talk.txt`、`pg2722_feed_all.xml`、`pg2722_feed_founder-talk.xml`。
- **xmllint**：`/usr/bin/xmllint --noout`（libxml 20914）对 curl 落盘的两个 XML 退出码均为 0。证据：`evidence-server/pg2722_xmllint.log`。
- **Redis**：`get_cache()` 返回 `RedisCache`；`redis-cli dbsize` 与 `info keyspace` 退出码 0（`db0:keys=2`），`keys 'podcast:feed:*'` 返回 `podcast:feed:founder-talk.xml`、`podcast:feed:all.xml`，`info server` → `redis_version:7.4.10`。证据：`evidence-server/pg2722_pg_redis_proof.log`（第 12、45–58 行）。
- **validate_feed**：本地报告与 PG16 + Redis 重跑均为 `checks_total=85 checks_failed=0`，退出码 0。证据：`repo/reports/feed_validation.md`、`evidence-server/pg2722_feed_validation.md`、`evidence-server/pg2722_validate.log`。
- **下架与 304 的请求级记录**：`repo/reports/check_304.txt`（`scripts/check_304.py` 生成）；`repo/reports/check_feed_all.txt`（`scripts/check_feed.py` 生成，`status=200`、`items=3`）。
- **服务收尾**：按记录的 PID 结束进程，退出码 0，进程已退出、8103 端口不再监听。证据：`evidence-server/pg2722_shutdown.log`。
- **返工复验环境（同一套 PostgreSQL 16 + Redis）**：容器 `clawhunt-pg16`（宿主机 55432，库 `clawhunt_2722`）+ `clawhunt-redis`（宿主机 56379，**db 3**，`CACHE_URL=redis://127.0.0.1:56379/3`，`cache_backend=RedisCache`）；先清空库（`DROP TABLE ... CASCADE` 后 `\dt` 无表）→ `alembic upgrade head`（exit 0，`alembic current` → `0007_podcast_feed (head)`）→ `python scripts/seed_fixtures.py --reset`（`seeded channels=3 episodes=5 reset=yes`，db3 `dbsize`=0）→ 真实 `uvicorn app.main:app --host 127.0.0.1 --port 8113` → curl 实测 → 按 PID 收尾（进程已退出、8113 不再监听）。证据：`evidence-server/pg2722_rework_env.log`、`pg2722_rework_alembic.log`、`pg2722_rework_seed.log`、`pg2722_rework_uvicorn_start.log`、`pg2722_rework_uvicorn.log`、`pg2722_rework_shutdown.log`、`pg2722_rework_run.sh`；上传到服务器的 `repo/` 副本 md5 校验 50/50 OK（`md5-upload-manifest.txt`、`md5-upload-check.txt`）。
- **下架后 item 消失、Redis 键失效并重建（真实 HTTP）**：下架前 `all.xml` 200 / items=3、`founder-talk.xml` 200 / items=2，目标 guid `3f7c5e28-1111-4111-8111-000000000001` 都在；db3 里 `podcast:feed:all.xml`、`podcast:feed:founder-talk.xml` 均存在（`exists`=1、TTL 300，缓存内 etag 与响应头一致）。`POST /_stub/episodes/3f7c5e28-1111-4111-8111-000000000001/unpublish` → `200 {"episode_id":"…","status":"unpublished"}`；**不手工清缓存**，紧接着查 db3：`keys podcast:feed:*` 为空、两个键 `exists`=0、`dbsize`=0（已失效）；再取两个 Feed：均 200，`all.xml` items=2、`founder-talk.xml` items=1，目标 guid 在两个 Feed 的 `<guid>` 元素中都不存在；随后 db3 两个键重新出现（`exists`=1、TTL 300），缓存内 etag 变为新响应的 `4f9b36e8…` / `e880bfd4…`（已重建）。证据：`evidence-server/pg2722_rework_unpublish.log`、`pg2722_rework_redis_keys.log`、`pg2722_rework_feed_all_before.xml`、`pg2722_rework_feed_all_after.xml`、`pg2722_rework_feed_founder-talk_before.xml`、`pg2722_rework_feed_founder-talk_after.xml`、`pg2722_rework_curl_headers_*_before.txt`、`pg2722_rework_curl_headers_*_after.txt`。
- **If-None-Match 内容未变返回 304（真实 HTTP）**：用下架后拿到的 ETag 请求两个 Feed，均 `HTTP/1.1 304 Not Modified`、`size_download=0`、curl 未写出 body 文件、响应头 `etag` 与请求的 ETag 相同（`etag_unchanged=yes`）；用下架前的旧 ETag 请求则返回 200 与新内容（items=2）。证据：`evidence-server/pg2722_rework_304.log`、`pg2722_rework_curl_headers_all_inm.txt`、`pg2722_rework_curl_headers_founder-talk_inm.txt`、`pg2722_rework_curl_headers_all_oldetag.txt`。
- **下架后只带 If-Modified-Since 返回 200（真实 HTTP）**：下架后只带下架前的 Last-Modified（`Wed, 25 Nov 2026 01:00:00 GMT` / `Sun, 22 Nov 2026 01:00:00 GMT`）请求，两个 Feed 均返回 200 与新内容（`all.xml` items=2、`founder-talk.xml` items=1，目标 guid 不在）。证据：`evidence-server/pg2722_rework_ims.log`、`pg2722_rework_feed_all_ims_old.xml`、`pg2722_rework_feed_founder-talk_ims_old.xml`、`pg2722_rework_curl_headers_*_ims_old.txt`。
- **Last-Modified 在 PostgreSQL 16 上的行为**：两张表的时间列在 PG16 上都是 `timestamp with time zone`（`information_schema.columns`），服务器 `TimeZone=Etc/UTC`。下架前 `all.xml` 的 `last-modified` 为 `Wed, 25 Nov 2026 01:00:00 GMT`（= 库内 `max(updated_at)` `2026-11-25 01:00:00+00`），`founder-talk.xml` 为 `Sun, 22 Nov 2026 01:00:00 GMT`（= 该栏目作用域内**全部**节目、含草稿与外站托管的 `max(updated_at)` `2026-11-22 01:00:00+00`，即本次修复后的口径）；下架后两者都变为 `Sat, 19 Dec 2026 12:29:20 GMT`，与库内 `max(updated_at)` `2026-12-19 12:29:20.136781+00` 渲染成 HTTP-date 的结果一致（比对 yes / yes）。`If-Modified-Since` 命中：下架前用刚返回的 Last-Modified 再取 → 304；下架后用下架前的 Last-Modified → 200。证据：`evidence-server/pg2722_rework_last_modified_pg16.log`、`pg2722_rework_ims.log`。

## 已知限制

- 封面与音频的 HEAD 校验目前以 stub 模式运行（`FEED_HEAD_MODE=stub`，读 `repo/fixtures/head_responses.json`），地址为虚构 CDN；生产接入真实 CDN 时按 README 对接点切换为 live。
- 栏目频道设置与节目管理的正式接口由上游工单提供，本单以 fixtures 与下架桩承接，生产接入时按 README 对接点替换。
- 本单不含音频存储与 CDN 上传、封面素材、频道后台与生产部署，也不含在小宇宙 / 喜马拉雅 / Apple Podcasts 后台的登记提交。
- 下架后 item 消失、If-None-Match 返回 304、下架后只带 If-Modified-Since 返回 200，以及 Last-Modified 与 PG16 `timestamptz` 的对应关系，已在同一套 PostgreSQL 16 + Redis（db 3）上用真实 HTTP（uvicorn + curl）复验通过，证据见「运行与验证」与 `evidence-server/pg2722_rework_*.log`；`tests/test_unpublish.py`、`tests/test_304.py` 仍只在 SQLite + 内存缓存上运行，pytest 未在 PG16 上重跑。
- 写入类操作（下架 / 修改）把 `updated_at` 置为带微秒的当前时间，而响应头 `Last-Modified` 只精确到秒：刚变更后立刻用新拿到的 Last-Modified 发 `If-Modified-Since`，实测返回 200 与新内容而不是 304（`evidence-server/pg2722_rework_ims.log` 的 observation 段）。内容正确，只是这一秒内少一次 304，ETag 路径不受影响。

## 回滚方式

- 接口层：把 `app/main.py` 中 Feed 路由摘除即可，下游订阅方得到 404，不影响其他模块；本单不改任何既有表。
- 数据层：执行 `alembic downgrade -1` 回退迁移 `0007_podcast_feed`（仅删除本单新建的 `podcast_channel`、`podcast_episode` 两张表）。
- 缓存层：`make seed-reset` 会清空两张表并清缓存（内存实现等价 FLUSHDB，Redis 下为 `flushdb`）；也可只删 `podcast:feed:*` 键。
- 配置层：`ENABLE_ADMIN_STUB` 置 0 关闭下架桩；`CACHE_URL` 留空即退回内存缓存。
