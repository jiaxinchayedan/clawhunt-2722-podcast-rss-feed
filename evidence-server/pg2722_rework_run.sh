#!/usr/bin/env bash
# 2722 rework: real HTTP re-verification on PostgreSQL 16 + Redis db3
# A) unpublish -> item gone + redis key invalidated then rebuilt
# B) If-None-Match with unchanged content -> 304
# C) If-Modified-Since only, after unpublish -> 200
# D) Last-Modified (HTTP) vs PostgreSQL timestamptz
set -uo pipefail

WORK=/root/clawhunt-delivery/2722-rework
REPO=$WORK/repo
EV=$WORK/evidence-server
PY=/root/clawhunt-delivery/venv/bin/python
PORT=8113
BASE=http://127.0.0.1:$PORT
TARGET=3f7c5e28-1111-4111-8111-000000000001
REDISLOG=$EV/pg2722_rework_redis_keys.log
mkdir -p "$EV"
cd "$REPO"

LOGF=$EV/pg2722_rework_env.log
EXTRA=""
: > "$LOGF"
: > "$REDISLOG"

say() { printf '%s\n' "$*" | tee -a "$LOGF" ${EXTRA:+"$EXTRA"}; }
section() { LOGF=$EV/$1; printf '\n=== %s @ %s ===\n' "$1" "$(date -Is)" | tee -a "$LOGF"; }
hdr() { tr -d '\r' < "$1" | grep -i "^$2:" | head -1 | sed 's/^[^:]*:[[:space:]]*//'; }
dumphdr() { printf -- '--- raw response headers (%s) ---\n' "$1" | tee -a "$LOGF"; tr -d '\r' < "$1" | tee -a "$LOGF"; }
R() { docker exec clawhunt-redis redis-cli -p 6379 -n 3 "$@"; }
PSQL() { docker exec clawhunt-pg16 psql -U postgres -d clawhunt_2722 "$@"; }
rprobe() { local label=$1; shift; { printf -- '--- %s ---\n' "$label"; printf 'cmd: redis-cli -p 6379 -n 3 %s\n' "$*"; R "$@"; printf 'exit=%s\n' "$?"; } 2>&1 | tee -a "$REDISLOG" "$LOGF"; }
cachedump() { R --raw get "$1" | $PY -c 'import json,sys
raw=sys.stdin.read()
if not raw.strip():
    print("cached_value=absent")
else:
    d=json.loads(raw)
    print("cached_etag=" + d["etag"])
    print("cached_last_modified=" + d["last_modified"])
    print("cached_xml_bytes=" + str(len(d["xml"].encode("utf-8"))))'; }
guids_of() { $PY -c 'import re,sys
print(" ".join(re.findall(r"<guid[^>]*>([^<]*)</guid>", open(sys.argv[1], encoding="utf-8").read())))' "$1"; }
has_guid() { if guids_of "$1" | tr ' ' '\n' | grep -qx "$TARGET"; then echo yes; else echo no; fi; }
items_of() { if [ -f "$1" ]; then grep -c '<item>' "$1"; else echo 0; fi; }
fsize() { if [ -f "$1" ]; then wc -c < "$1" | tr -d ' '; else echo 0; fi; }
bodyfile() { if [ -f "$1" ]; then echo present; else echo absent; fi; }
mask() { sed -E 's#(://)[^@/]*@#\1***@#'; }

PGPASS=$(docker exec clawhunt-pg16 printenv POSTGRES_PASSWORD 2>/dev/null || true)
if [ -z "$PGPASS" ]; then echo 'POSTGRES_PASSWORD not found in container env'; exit 1; fi
export DATABASE_URL="postgresql+psycopg://postgres:${PGPASS}@127.0.0.1:55432/clawhunt_2722"
export CACHE_URL="redis://127.0.0.1:56379/3"
export FEED_CACHE_TTL=300
export FEED_BASE_URL="https://podcast.example.invalid"
export FEED_HEAD_MODE=stub
export ENABLE_ADMIN_STUB=1

section pg2722_rework_env.log
say '### 2722 rework: environment proof (PostgreSQL 16 + Redis db3) ###'
say "date: $(date -Is)"
say "host: $(hostname)"
say "repo: $REPO"
say "uploaded repo md5 check: $(grep -c ': OK' "$WORK/md5-check.txt") files OK (md5-check.txt)"
say "python: $($PY -V 2>&1)"
say "DATABASE_URL=$(printf '%s' "$DATABASE_URL" | mask)"
say "CACHE_URL=$CACHE_URL"
say "FEED_CACHE_TTL=$FEED_CACHE_TTL FEED_HEAD_MODE=$FEED_HEAD_MODE ENABLE_ADMIN_STUB=$ENABLE_ADMIN_STUB"
$PY - <<'PYEOF' 2>&1 | tee -a "$LOGF"
from app.cache import get_cache
from app.config import get_settings
s = get_settings()
url = s.database_url
print('settings.database_url=', url.split('://')[0] + '://***@' + url.split('@')[-1])
print('settings.cache_url=', s.cache_url)
print('settings.cache_ttl_seconds=', s.cache_ttl_seconds)
print('settings.enable_admin_stub=', s.enable_admin_stub)
print('cache_backend=', type(get_cache()).__name__)
PYEOF
say "settings_exit=${PIPESTATUS[0]}"
PSQL -c 'select version()' 2>&1 | tee -a "$LOGF"; say "pg_version_exit=${PIPESTATUS[0]}"
PSQL -c 'show timezone' 2>&1 | tee -a "$LOGF"
R info server 2>&1 | head -4 | tee -a "$LOGF"
say "redis_db3_dbsize=$(R dbsize)"

section pg2722_rework_alembic.log
say '### empty database -> alembic upgrade head ###'
say "date: $(date -Is)"
say "cmd: psql -U postgres -d clawhunt_2722 -c 'DROP TABLE IF EXISTS podcast_episode, podcast_channel, alembic_version CASCADE;'"
PSQL -c 'DROP TABLE IF EXISTS podcast_episode, podcast_channel, alembic_version CASCADE;' 2>&1 | tee -a "$LOGF"; say "drop_exit=${PIPESTATUS[0]}"
say '--- tables after drop (expect none) ---'
PSQL -c '\dt' 2>&1 | tee -a "$LOGF"; say "psql_dt_exit=${PIPESTATUS[0]}"
say "cmd: $PY -m alembic upgrade head"
$PY -m alembic upgrade head 2>&1 | tee -a "$LOGF"; say "alembic_exit=${PIPESTATUS[0]}"
say "cmd: $PY -m alembic current"
$PY -m alembic current 2>&1 | tee -a "$LOGF"; say "alembic_current_exit=${PIPESTATUS[0]}"
say '--- tables after upgrade ---'
PSQL -c '\dt' 2>&1 | tee -a "$LOGF"; say "psql_dt_exit=${PIPESTATUS[0]}"

section pg2722_rework_seed.log
say '### seed_fixtures.py --reset (truncate + FLUSHDB on redis db3) ###'
say "date: $(date -Is)"
say "cmd: $PY scripts/seed_fixtures.py --reset"
$PY scripts/seed_fixtures.py --reset 2>&1 | tee -a "$LOGF"; say "seed_exit=${PIPESTATUS[0]}"
PSQL -c 'select count(*) as channels from podcast_channel' 2>&1 | tee -a "$LOGF"
PSQL -c 'select count(*) as episodes from podcast_episode' 2>&1 | tee -a "$LOGF"
say "redis_db3_dbsize_after_seed=$(R dbsize)"

section pg2722_rework_uvicorn_start.log
say '### start real uvicorn (HTTP) ###'
say "date: $(date -Is)"
if ss -ltn | grep -q ":$PORT "; then say "port $PORT already in use"; exit 1; fi
say "cmd: $PY -m uvicorn app.main:app --host 127.0.0.1 --port $PORT"
nohup $PY -m uvicorn app.main:app --host 127.0.0.1 --port $PORT > "$EV/pg2722_rework_uvicorn.log" 2>&1 &
UVPID=$!
echo "$UVPID" > "$WORK/uvicorn.pid"
say "uvicorn_pid=$UVPID"
for i in $(seq 1 60); do
  if curl -sS -o /dev/null "$BASE/healthz" 2>/dev/null; then break; fi
  sleep 0.5
done
say '--- GET /healthz ---'
curl -sS -i "$BASE/healthz" 2>&1 | tee -a "$LOGF"; say "healthz_exit=${PIPESTATUS[0]}"
section pg2722_rework_ims.log
say '### If-Modified-Since / Last-Modified: PART 1 (before unpublish) ###'
say "date: $(date -Is)"
EXTRA=$EV/pg2722_rework_unpublish.log
say '--- baseline GET of both feeds (before unpublish) ---'
for f in all founder-talk; do
  H=$EV/pg2722_rework_curl_headers_${f}_before.txt
  B=$EV/pg2722_rework_feed_${f}_before.xml
  say "cmd: curl -sS -D $H -o $B $BASE/podcast/feed/$f.xml"
  curl -sS -D "$H" -o "$B" -w 'http_code=%{http_code} size_download=%{size_download} content_type=%{content_type}\n' "$BASE/podcast/feed/$f.xml" 2>&1 | tee -a "$LOGF" "$EXTRA"
  say "curl_exit=${PIPESTATUS[0]}"
  say "status_line=$(head -1 "$H" | tr -d '\r')"
  say "etag=$(hdr "$H" etag)"
  say "last-modified=$(hdr "$H" last-modified)"
  say "content-type=$(hdr "$H" content-type)"
  say "items=$(items_of "$B")"
  say "guids=$(guids_of "$B")"
  say "target_guid_in_guid_elements=$(has_guid "$B")"
  dumphdr "$H"
done
LM_ALL_BEFORE=$(hdr "$EV/pg2722_rework_curl_headers_all_before.txt" last-modified)
ETAG_ALL_BEFORE=$(hdr "$EV/pg2722_rework_curl_headers_all_before.txt" etag)
LM_FT_BEFORE=$(hdr "$EV/pg2722_rework_curl_headers_founder-talk_before.txt" last-modified)
ETAG_FT_BEFORE=$(hdr "$EV/pg2722_rework_curl_headers_founder-talk_before.txt" etag)
say "all.xml before: etag=$ETAG_ALL_BEFORE last-modified=$LM_ALL_BEFORE"
say "founder-talk.xml before: etag=$ETAG_FT_BEFORE last-modified=$LM_FT_BEFORE"
say '--- If-Modified-Since HIT test (before unpublish, content unchanged) ---'
H=$EV/pg2722_rework_curl_headers_all_ims_hit_before.txt
B=$EV/pg2722_rework_body_all_ims_hit_before.txt
say "cmd: curl -sS -D $H -o $B -H 'If-Modified-Since: $LM_ALL_BEFORE' $BASE/podcast/feed/all.xml"
curl -sS -D "$H" -o "$B" -w 'http_code=%{http_code} size_download=%{size_download}\n' -H "If-Modified-Since: $LM_ALL_BEFORE" "$BASE/podcast/feed/all.xml" 2>&1 | tee -a "$LOGF" "$EXTRA"
say "curl_exit=${PIPESTATUS[0]}"
say "status_line=$(head -1 "$H" | tr -d '\r')"
say "etag=$(hdr "$H" etag)"
say "last-modified=$(hdr "$H" last-modified)"
say "body_file=$(bodyfile "$B") body_bytes=$(fsize "$B")"
say 'expected: 304 (content unchanged since the Last-Modified just returned)'
dumphdr "$H"
EXTRA=""

section pg2722_rework_unpublish.log
say '### A. unpublish -> item disappears, redis key invalidated then rebuilt ###'
say "date: $(date -Is)"
say "target guid: $TARGET"
say '--- A0: state BEFORE unpublish (files captured above) ---'
for f in all founder-talk; do
  H=$EV/pg2722_rework_curl_headers_${f}_before.txt
  B=$EV/pg2722_rework_feed_${f}_before.xml
  say "[$f] status_line=$(head -1 "$H" | tr -d '\r') etag=$(hdr "$H" etag) last-modified=$(hdr "$H" last-modified)"
  say "[$f] items=$(items_of "$B") guids=$(guids_of "$B") target_guid_in_guid_elements=$(has_guid "$B")"
done
say '--- A1: redis db3 BEFORE unpublish ---'
rprobe 'keys podcast:feed:*' keys 'podcast:feed:*'
rprobe 'exists podcast:feed:all.xml' exists podcast:feed:all.xml
rprobe 'exists podcast:feed:founder-talk.xml' exists podcast:feed:founder-talk.xml
rprobe 'ttl podcast:feed:all.xml' ttl podcast:feed:all.xml
rprobe 'ttl podcast:feed:founder-talk.xml' ttl podcast:feed:founder-talk.xml
rprobe 'dbsize' dbsize
{ printf -- '--- cached payload podcast:feed:all.xml (before) ---\n'; cachedump podcast:feed:all.xml; } 2>&1 | tee -a "$REDISLOG" "$LOGF"
{ printf -- '--- cached payload podcast:feed:founder-talk.xml (before) ---\n'; cachedump podcast:feed:founder-talk.xml; } 2>&1 | tee -a "$REDISLOG" "$LOGF"
say '--- A2: POST /_stub/episodes/<target>/unpublish (no manual cache clear afterwards) ---'
say "cmd: curl -sS -i -X POST $BASE/_stub/episodes/$TARGET/unpublish"
curl -sS -i -X POST -w '\nhttp_code=%{http_code}\n' "$BASE/_stub/episodes/$TARGET/unpublish" 2>&1 | tee -a "$LOGF"
say "unpublish_curl_exit=${PIPESTATUS[0]}"
say '--- A3: redis db3 IMMEDIATELY after unpublish (no GET in between) ---'
rprobe 'keys podcast:feed:*' keys 'podcast:feed:*'
rprobe 'exists podcast:feed:all.xml' exists podcast:feed:all.xml
rprobe 'exists podcast:feed:founder-talk.xml' exists podcast:feed:founder-talk.xml
rprobe 'dbsize' dbsize
say '--- A4: GET both feeds again (no manual cache clear) ---'
for f in all founder-talk; do
  H=$EV/pg2722_rework_curl_headers_${f}_after.txt
  B=$EV/pg2722_rework_feed_${f}_after.xml
  say "cmd: curl -sS -D $H -o $B $BASE/podcast/feed/$f.xml"
  curl -sS -D "$H" -o "$B" -w 'http_code=%{http_code} size_download=%{size_download} content_type=%{content_type}\n' "$BASE/podcast/feed/$f.xml" 2>&1 | tee -a "$LOGF"
  say "curl_exit=${PIPESTATUS[0]}"
  say "status_line=$(head -1 "$H" | tr -d '\r')"
  say "etag=$(hdr "$H" etag)"
  say "last-modified=$(hdr "$H" last-modified)"
  say "items=$(items_of "$B")"
  say "guids=$(guids_of "$B")"
  say "target_guid_in_guid_elements=$(has_guid "$B")"
  dumphdr "$H"
done
say '--- A5: redis db3 AFTER the re-fetch (keys must be rebuilt) ---'
rprobe 'keys podcast:feed:*' keys 'podcast:feed:*'
rprobe 'exists podcast:feed:all.xml' exists podcast:feed:all.xml
rprobe 'exists podcast:feed:founder-talk.xml' exists podcast:feed:founder-talk.xml
rprobe 'ttl podcast:feed:all.xml' ttl podcast:feed:all.xml
rprobe 'ttl podcast:feed:founder-talk.xml' ttl podcast:feed:founder-talk.xml
rprobe 'dbsize' dbsize
{ printf -- '--- cached payload podcast:feed:all.xml (after) ---\n'; cachedump podcast:feed:all.xml; } 2>&1 | tee -a "$REDISLOG" "$LOGF"
{ printf -- '--- cached payload podcast:feed:founder-talk.xml (after) ---\n'; cachedump podcast:feed:founder-talk.xml; } 2>&1 | tee -a "$REDISLOG" "$LOGF"
say '--- A6: verdict ---'
say "all.xml items before=$(items_of "$EV/pg2722_rework_feed_all_before.xml") after=$(items_of "$EV/pg2722_rework_feed_all_after.xml")"
say "founder-talk.xml items before=$(items_of "$EV/pg2722_rework_feed_founder-talk_before.xml") after=$(items_of "$EV/pg2722_rework_feed_founder-talk_after.xml")"
say "target guid in all.xml guid elements after unpublish: $(has_guid "$EV/pg2722_rework_feed_all_after.xml") (no = gone)"
say "target guid in founder-talk.xml guid elements after unpublish: $(has_guid "$EV/pg2722_rework_feed_founder-talk_after.xml") (no = gone)"
say "response etag all.xml after=$(hdr "$EV/pg2722_rework_curl_headers_all_after.txt" etag)"
say "response etag founder-talk.xml after=$(hdr "$EV/pg2722_rework_curl_headers_founder-talk_after.txt" etag)"
section pg2722_rework_304.log
say '### B. If-None-Match with unchanged content -> 304 / empty body / same ETag ###'
say "date: $(date -Is)"
ETAG_ALL_AFTER=$(hdr "$EV/pg2722_rework_curl_headers_all_after.txt" etag)
ETAG_FT_AFTER=$(hdr "$EV/pg2722_rework_curl_headers_founder-talk_after.txt" etag)
for f in all founder-talk; do
  if [ "$f" = all ]; then E=$ETAG_ALL_AFTER; else E=$ETAG_FT_AFTER; fi
  H=$EV/pg2722_rework_curl_headers_${f}_inm.txt
  B=$EV/pg2722_rework_body_${f}_inm.txt
  say "--- GET /podcast/feed/$f.xml with If-None-Match: $E ---"
  say "cmd: curl -sS -D $H -o $B -H 'If-None-Match: $E' $BASE/podcast/feed/$f.xml"
  curl -sS -D "$H" -o "$B" -w 'http_code=%{http_code} size_download=%{size_download} content_type=%{content_type}\n' -H "If-None-Match: $E" "$BASE/podcast/feed/$f.xml" 2>&1 | tee -a "$LOGF"
  say "curl_exit=${PIPESTATUS[0]}"
  say "status_line=$(head -1 "$H" | tr -d '\r')"
  say "etag=$(hdr "$H" etag)"
  say "last-modified=$(hdr "$H" last-modified)"
  say "body_file=$(bodyfile "$B") body_bytes=$(fsize "$B")"
  RESP=$(hdr "$H" etag)
  if [ "$RESP" = "$E" ]; then say 'etag_unchanged=yes'; else say 'etag_unchanged=no'; fi
  dumphdr "$H"
done
say '--- extra: pre-unpublish ETag must now return 200 with the new content ---'
H=$EV/pg2722_rework_curl_headers_all_oldetag.txt
B=$EV/pg2722_rework_feed_all_oldetag.xml
say "cmd: curl -sS -D $H -o $B -H 'If-None-Match: $ETAG_ALL_BEFORE' $BASE/podcast/feed/all.xml"
curl -sS -D "$H" -o "$B" -w 'http_code=%{http_code} size_download=%{size_download}\n' -H "If-None-Match: $ETAG_ALL_BEFORE" "$BASE/podcast/feed/all.xml" 2>&1 | tee -a "$LOGF"
say "curl_exit=${PIPESTATUS[0]}"
say "status_line=$(head -1 "$H" | tr -d '\r')"
say "etag=$(hdr "$H" etag)"
say "items=$(items_of "$B")"
dumphdr "$H"

section pg2722_rework_ims.log
say '### If-Modified-Since: PART 2 (after unpublish) ###'
say "date: $(date -Is)"
LM_ALL_AFTER=$(hdr "$EV/pg2722_rework_curl_headers_all_after.txt" last-modified)
LM_FT_AFTER=$(hdr "$EV/pg2722_rework_curl_headers_founder-talk_after.txt" last-modified)
say '--- C. only If-Modified-Since (pre-unpublish Last-Modified) must return 200 with new content ---'
for f in all founder-talk; do
  if [ "$f" = all ]; then L=$LM_ALL_BEFORE; else L=$LM_FT_BEFORE; fi
  H=$EV/pg2722_rework_curl_headers_${f}_ims_old.txt
  B=$EV/pg2722_rework_feed_${f}_ims_old.xml
  say "--- GET /podcast/feed/$f.xml with If-Modified-Since: $L (only this header) ---"
  say "cmd: curl -sS -D $H -o $B -H 'If-Modified-Since: $L' $BASE/podcast/feed/$f.xml"
  curl -sS -D "$H" -o "$B" -w 'http_code=%{http_code} size_download=%{size_download} content_type=%{content_type}\n' -H "If-Modified-Since: $L" "$BASE/podcast/feed/$f.xml" 2>&1 | tee -a "$LOGF"
  say "curl_exit=${PIPESTATUS[0]}"
  say "status_line=$(head -1 "$H" | tr -d '\r')"
  say "etag=$(hdr "$H" etag)"
  say "last-modified=$(hdr "$H" last-modified)"
  say "items=$(items_of "$B")"
  say "guids=$(guids_of "$B")"
  say "target_guid_in_guid_elements=$(has_guid "$B")"
  dumphdr "$H"
done
say '--- observation: If-Modified-Since with the NEW (post-unpublish) Last-Modified ---'
for f in all founder-talk; do
  if [ "$f" = all ]; then L=$LM_ALL_AFTER; else L=$LM_FT_AFTER; fi
  H=$EV/pg2722_rework_curl_headers_${f}_ims_new.txt
  B=$EV/pg2722_rework_body_${f}_ims_new.txt
  say "--- GET /podcast/feed/$f.xml with If-Modified-Since: $L ---"
  say "cmd: curl -sS -D $H -o $B -H 'If-Modified-Since: $L' $BASE/podcast/feed/$f.xml"
  curl -sS -D "$H" -o "$B" -w 'http_code=%{http_code} size_download=%{size_download}\n' -H "If-Modified-Since: $L" "$BASE/podcast/feed/$f.xml" 2>&1 | tee -a "$LOGF"
  say "curl_exit=${PIPESTATUS[0]}"
  say "status_line=$(head -1 "$H" | tr -d '\r')"
  say "etag=$(hdr "$H" etag)"
  say "body_file=$(bodyfile "$B") body_bytes=$(fsize "$B")"
  dumphdr "$H"
done

section pg2722_rework_last_modified_pg16.log
say '### Last-Modified (HTTP) vs PostgreSQL 16 timestamptz ###'
say "date: $(date -Is)"
PSQL -c "select column_name, data_type from information_schema.columns where table_name='podcast_episode' and column_name in ('created_at','updated_at','published_at','deleted_at') order by column_name" 2>&1 | tee -a "$LOGF"
PSQL -c "select column_name, data_type from information_schema.columns where table_name='podcast_channel' and column_name in ('created_at','updated_at','deleted_at') order by column_name" 2>&1 | tee -a "$LOGF"
PSQL -c 'select max(updated_at) as max_episode_updated_at from podcast_episode' 2>&1 | tee -a "$LOGF"
PSQL -c "select max(updated_at) as max_founder_talk_updated_at from podcast_episode where channel_id=(select id from podcast_channel where column_code='founder-talk')" 2>&1 | tee -a "$LOGF"
PSQL -c 'select column_code, updated_at from podcast_channel order by column_code' 2>&1 | tee -a "$LOGF"
PSQL -c 'select id, status, updated_at from podcast_episode order by updated_at desc limit 5' 2>&1 | tee -a "$LOGF"
say "HTTP last-modified all.xml before unpublish = $LM_ALL_BEFORE"
say "HTTP last-modified all.xml after unpublish  = $LM_ALL_AFTER"
say "HTTP last-modified founder-talk.xml before  = $LM_FT_BEFORE"
say "HTTP last-modified founder-talk.xml after   = $LM_FT_AFTER"
DBMAX=$(PSQL -t -A -c 'select max(updated_at) from podcast_episode')
say "db max(updated_at) raw = $DBMAX"
DBHTTP=$(printf '%s' "$DBMAX" | $PY -c 'import sys,datetime
v=sys.stdin.read().strip()
dt=datetime.datetime.fromisoformat(v)
print(dt.astimezone(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT"))')
say "db max(updated_at) rendered as HTTP-date = $DBHTTP"
if [ "$DBHTTP" = "$LM_ALL_AFTER" ]; then say 'all.xml last-modified == db max(updated_at): yes'; else say 'all.xml last-modified == db max(updated_at): no'; fi
DBFT=$(PSQL -t -A -c "select max(updated_at) from podcast_episode where channel_id=(select id from podcast_channel where column_code='founder-talk')")
DBFTHTTP=$(printf '%s' "$DBFT" | $PY -c 'import sys,datetime
v=sys.stdin.read().strip()
dt=datetime.datetime.fromisoformat(v)
print(dt.astimezone(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT"))')
say "db founder-talk max(updated_at) raw = $DBFT rendered = $DBFTHTTP"
if [ "$DBFTHTTP" = "$LM_FT_AFTER" ]; then say 'founder-talk.xml last-modified == db max(updated_at): yes'; else say 'founder-talk.xml last-modified == db max(updated_at): no'; fi

section pg2722_rework_shutdown.log
say '### stop uvicorn by recorded PID ###'
say "date: $(date -Is)"
UVPID=$(cat "$WORK/uvicorn.pid")
kill "$UVPID"; say "kill_exit=$?"
sleep 1
if kill -0 "$UVPID" 2>/dev/null; then say 'still_alive=yes'; else say 'still_alive=no'; fi
PORT_AFTER=$(ss -ltn | grep ":$PORT " || true)
if [ -z "$PORT_AFTER" ]; then say "port_${PORT}_after=none"; else say "port_${PORT}_after=$PORT_AFTER"; fi
say '--- uvicorn log tail ---'
tail -25 "$EV/pg2722_rework_uvicorn.log" 2>&1 | tee -a "$LOGF"
say '### DONE ###'
