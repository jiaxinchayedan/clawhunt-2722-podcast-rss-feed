PY ?= python

.PHONY: dev media seed-reset test validate check-feed check-304 evidence migration-sql clean

dev:
	$(PY) -c "import fastapi, sqlalchemy, alembic, lxml, redis, httpx, pytest; print('env ok')"
	$(PY) -c "import pathlib; pathlib.Path('.local').mkdir(exist_ok=True); print('.local ready')"

media:
	$(PY) scripts/make_fixture_media.py

# 等价于 TRUNCATE podcast_episode, podcast_channel + FLUSHDB + 重灌
seed-reset:
	$(PY) scripts/seed_fixtures.py --reset

test:
	$(PY) -m pytest --junitxml=reports/junit.xml

validate:
	$(PY) scripts/validate_feed.py --out reports/feed_validation.md

check-feed:
	$(PY) scripts/check_feed.py --path /podcast/feed/all.xml --out reports/check_feed_all.txt

check-304:
	$(PY) scripts/check_304.py

evidence: dev media seed-reset validate check-feed check-304 test

migration-sql:
	$(PY) -m alembic upgrade head --sql > reports/0007_podcast_feed.sql

clean:
	$(PY) -c "import shutil, pathlib; shutil.rmtree('.local', ignore_errors=True); shutil.rmtree('reports', ignore_errors=True); [p.unlink() for p in pathlib.Path('.').rglob('__pycache__') if p.is_file()]"
