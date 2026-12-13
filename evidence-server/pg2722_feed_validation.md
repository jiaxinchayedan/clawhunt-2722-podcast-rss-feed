# Feed 校验报告

- 生成时间：2026-12-13T14:08:26+08:00
- 检查项：85，失败：0
- 校验脚本：scripts/validate_feed.py
- XML 合法性用 lxml 解析替代 xmllint（本环境无 xmllint）

## feed: all

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| XML 合法（lxml 解析） | 通过 | etree.fromstring 成功 |
| rss version=2.0 | 通过 | version=2.0 |
| channel 必填标签齐全 | 通过 | title/link/description/language/copyright |
| channel itunes 标签齐全 | 通过 | author/owner/image/category/explicit/type |
| itunes:owner 含 name 与 email | 通过 |  |
| language=zh-cn | 通过 | language=zh-cn |
| itunes:type=episodic | 通过 | type=episodic |
| itunes:explicit 取值合法 | 通过 | explicit=false |
| channel 封面 为 JPG/PNG | 通过 | fixtures/media/cover-all.png PNG |
| channel 封面 1400–3000px 正方形 | 通过 | 2000x2000 |
| item 数量 | 通过 | items=3 |
| item#1 必填标签齐全 | 通过 |  |
| item#1 itunes 标签齐全 | 通过 |  |
| item#1 guid 为节目 UUID | 通过 | guid=c41a90fe-5555-4555-8555-000000000005 |
| item#1 guid isPermaLink=false | 通过 | isPermaLink=false |
| item#1 pubDate 为 RFC 2822 | 通过 | pubDate=Mon, 30 Nov 2026 01:00:00 +0000 |
| item#1 enclosure 属性齐全 | 通过 | url=https://cdn.podcast-fixture.invalid/audio/member-story-001.mp3 length=288000 type=audio/mpeg |
| item#1 enclosure HEAD 200/302 | 通过 | status=200 mode=stub |
| item#1 itunes:duration 为 HH:MM:SS | 通过 | duration=00:28:30 |
| item#1 itunes:episodeType=full | 通过 |  |
| item#1 封面 为 JPG/PNG | 通过 | fixtures/media/cover-member-story.png PNG |
| item#1 封面 1400–3000px 正方形 | 通过 | 2000x2000 |
| item#2 必填标签齐全 | 通过 |  |
| item#2 itunes 标签齐全 | 通过 |  |
| item#2 guid 为节目 UUID | 通过 | guid=7b1d4a90-2222-4222-8222-000000000002 |
| item#2 guid isPermaLink=false | 通过 | isPermaLink=false |
| item#2 pubDate 为 RFC 2822 | 通过 | pubDate=Mon, 16 Nov 2026 01:00:00 +0000 |
| item#2 enclosure 属性齐全 | 通过 | url=https://cdn.podcast-fixture.invalid/audio/founder-talk-002.mp3 length=301056 type=audio/mpeg |
| item#2 enclosure HEAD 200/302 | 通过 | status=200 mode=stub |
| item#2 itunes:duration 为 HH:MM:SS | 通过 | duration=00:34:00 |
| item#2 itunes:episodeType=full | 通过 |  |
| item#2 封面 为 JPG/PNG | 通过 | fixtures/media/cover-founder-talk.png PNG |
| item#2 封面 1400–3000px 正方形 | 通过 | 2000x2000 |
| item#3 必填标签齐全 | 通过 |  |
| item#3 itunes 标签齐全 | 通过 |  |
| item#3 guid 为节目 UUID | 通过 | guid=3f7c5e28-1111-4111-8111-000000000001 |
| item#3 guid isPermaLink=false | 通过 | isPermaLink=false |
| item#3 pubDate 为 RFC 2822 | 通过 | pubDate=Mon, 02 Nov 2026 01:00:00 +0000 |
| item#3 enclosure 属性齐全 | 通过 | url=https://cdn.podcast-fixture.invalid/audio/founder-talk-001.mp3 length=262144 type=audio/mpeg |
| item#3 enclosure HEAD 200/302 | 通过 | status=200 mode=stub |
| item#3 itunes:duration 为 HH:MM:SS | 通过 | duration=00:31:15 |
| item#3 itunes:episodeType=full | 通过 |  |
| item#3 封面 为 JPG/PNG | 通过 | fixtures/media/cover-founder-talk.png PNG |
| item#3 封面 1400–3000px 正方形 | 通过 | 2000x2000 |
| guid 唯一 | 通过 | 共 3 个，去重后 3 个 |
| 两次生成 guid 不变 | 通过 | 第一次=['c41a90fe-5555-4555-8555-000000000005', '7b1d4a90-2222-4222-8222-000000000002', '3f7c5e28-1111-4111-8111-000000000001'] 第二次=['c41a90fe-5555-4555-8555-000000000005', '7b1d4a90-2222-4222-8222-000000000002', '3f7c5e28-1111-4111-8111-000000000001'] |
| 两次生成 XML 完全一致 | 通过 |  |
| item 与数据库筛选一致（published + self_hosted） | 通过 | feed=['3f7c5e28-1111-4111-8111-000000000001', '7b1d4a90-2222-4222-8222-000000000002', 'c41a90fe-5555-4555-8555-000000000005'] db=['3f7c5e28-1111-4111-8111-000000000001', '7b1d4a90-2222-4222-8222-000000000002', 'c41a90fe-5555-4555-8555-000000000005'] |

## feed: founder-talk

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| XML 合法（lxml 解析） | 通过 | etree.fromstring 成功 |
| rss version=2.0 | 通过 | version=2.0 |
| channel 必填标签齐全 | 通过 | title/link/description/language/copyright |
| channel itunes 标签齐全 | 通过 | author/owner/image/category/explicit/type |
| itunes:owner 含 name 与 email | 通过 |  |
| language=zh-cn | 通过 | language=zh-cn |
| itunes:type=episodic | 通过 | type=episodic |
| itunes:explicit 取值合法 | 通过 | explicit=false |
| channel 封面 为 JPG/PNG | 通过 | fixtures/media/cover-founder-talk.png PNG |
| channel 封面 1400–3000px 正方形 | 通过 | 2000x2000 |
| item 数量 | 通过 | items=2 |
| item#1 必填标签齐全 | 通过 |  |
| item#1 itunes 标签齐全 | 通过 |  |
| item#1 guid 为节目 UUID | 通过 | guid=7b1d4a90-2222-4222-8222-000000000002 |
| item#1 guid isPermaLink=false | 通过 | isPermaLink=false |
| item#1 pubDate 为 RFC 2822 | 通过 | pubDate=Mon, 16 Nov 2026 01:00:00 +0000 |
| item#1 enclosure 属性齐全 | 通过 | url=https://cdn.podcast-fixture.invalid/audio/founder-talk-002.mp3 length=301056 type=audio/mpeg |
| item#1 enclosure HEAD 200/302 | 通过 | status=200 mode=stub |
| item#1 itunes:duration 为 HH:MM:SS | 通过 | duration=00:34:00 |
| item#1 itunes:episodeType=full | 通过 |  |
| item#1 封面 为 JPG/PNG | 通过 | fixtures/media/cover-founder-talk.png PNG |
| item#1 封面 1400–3000px 正方形 | 通过 | 2000x2000 |
| item#2 必填标签齐全 | 通过 |  |
| item#2 itunes 标签齐全 | 通过 |  |
| item#2 guid 为节目 UUID | 通过 | guid=3f7c5e28-1111-4111-8111-000000000001 |
| item#2 guid isPermaLink=false | 通过 | isPermaLink=false |
| item#2 pubDate 为 RFC 2822 | 通过 | pubDate=Mon, 02 Nov 2026 01:00:00 +0000 |
| item#2 enclosure 属性齐全 | 通过 | url=https://cdn.podcast-fixture.invalid/audio/founder-talk-001.mp3 length=262144 type=audio/mpeg |
| item#2 enclosure HEAD 200/302 | 通过 | status=200 mode=stub |
| item#2 itunes:duration 为 HH:MM:SS | 通过 | duration=00:31:15 |
| item#2 itunes:episodeType=full | 通过 |  |
| item#2 封面 为 JPG/PNG | 通过 | fixtures/media/cover-founder-talk.png PNG |
| item#2 封面 1400–3000px 正方形 | 通过 | 2000x2000 |
| guid 唯一 | 通过 | 共 2 个，去重后 2 个 |
| 两次生成 guid 不变 | 通过 | 第一次=['7b1d4a90-2222-4222-8222-000000000002', '3f7c5e28-1111-4111-8111-000000000001'] 第二次=['7b1d4a90-2222-4222-8222-000000000002', '3f7c5e28-1111-4111-8111-000000000001'] |
| 两次生成 XML 完全一致 | 通过 |  |
| item 与数据库筛选一致（published + self_hosted） | 通过 | feed=['3f7c5e28-1111-4111-8111-000000000001', '7b1d4a90-2222-4222-8222-000000000002'] db=['3f7c5e28-1111-4111-8111-000000000001', '7b1d4a90-2222-4222-8222-000000000002'] |

## 汇总

checks_total=85 checks_failed=0
