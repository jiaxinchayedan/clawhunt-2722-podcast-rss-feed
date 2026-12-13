CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0007_podcast_feed

CREATE TABLE podcast_channel (
    id CHAR(32) NOT NULL, 
    org_id CHAR(32) NOT NULL, 
    site_id CHAR(32) NOT NULL, 
    created_at DATETIME NOT NULL, 
    created_by VARCHAR(64), 
    updated_at DATETIME NOT NULL, 
    deleted_at DATETIME, 
    column_code VARCHAR(64) NOT NULL, 
    is_aggregate BOOLEAN DEFAULT 0 NOT NULL, 
    title VARCHAR(200) NOT NULL, 
    link VARCHAR(500) NOT NULL, 
    description TEXT NOT NULL, 
    language VARCHAR(16) DEFAULT 'zh-cn' NOT NULL, 
    copyright VARCHAR(200) NOT NULL, 
    itunes_author VARCHAR(200) NOT NULL, 
    itunes_owner_name VARCHAR(200) NOT NULL, 
    itunes_owner_email VARCHAR(200) NOT NULL, 
    itunes_image_url VARCHAR(500) NOT NULL, 
    itunes_category VARCHAR(100) NOT NULL, 
    itunes_subcategory VARCHAR(100), 
    itunes_explicit BOOLEAN DEFAULT 0 NOT NULL, 
    itunes_type VARCHAR(20) DEFAULT 'episodic' NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_podcast_channel_org_code UNIQUE (org_id, column_code)
);

CREATE INDEX ix_podcast_channel_org_id ON podcast_channel (org_id);

CREATE INDEX ix_podcast_channel_site_id ON podcast_channel (site_id);

CREATE INDEX ix_podcast_channel_deleted_at ON podcast_channel (deleted_at);

CREATE INDEX ix_podcast_channel_column_code ON podcast_channel (column_code);

CREATE TABLE podcast_episode (
    id CHAR(32) NOT NULL, 
    org_id CHAR(32) NOT NULL, 
    site_id CHAR(32) NOT NULL, 
    created_at DATETIME NOT NULL, 
    created_by VARCHAR(64), 
    updated_at DATETIME NOT NULL, 
    deleted_at DATETIME, 
    channel_id CHAR(32) NOT NULL, 
    title VARCHAR(300) NOT NULL, 
    summary TEXT DEFAULT '' NOT NULL, 
    disclosure TEXT DEFAULT '' NOT NULL, 
    chapters JSON NOT NULL, 
    audio_url VARCHAR(500) NOT NULL, 
    audio_length_bytes BIGINT NOT NULL, 
    audio_type VARCHAR(60) DEFAULT 'audio/mpeg' NOT NULL, 
    duration_seconds INTEGER NOT NULL, 
    season INTEGER, 
    episode_number INTEGER, 
    episode_type VARCHAR(20) DEFAULT 'full' NOT NULL, 
    image_url VARCHAR(500), 
    link VARCHAR(500), 
    status VARCHAR(20) DEFAULT 'draft' NOT NULL, 
    hosting_mode VARCHAR(20) DEFAULT 'self_hosted' NOT NULL, 
    published_at DATETIME, 
    PRIMARY KEY (id), 
    FOREIGN KEY(channel_id) REFERENCES podcast_channel (id) ON DELETE CASCADE
);

CREATE INDEX ix_podcast_episode_org_id ON podcast_episode (org_id);

CREATE INDEX ix_podcast_episode_site_id ON podcast_episode (site_id);

CREATE INDEX ix_podcast_episode_deleted_at ON podcast_episode (deleted_at);

CREATE INDEX ix_podcast_episode_channel_id ON podcast_episode (channel_id);

CREATE INDEX ix_podcast_episode_status ON podcast_episode (status);

CREATE INDEX ix_podcast_episode_hosting_mode ON podcast_episode (hosting_mode);

INSERT INTO alembic_version (version_num) VALUES ('0007_podcast_feed') RETURNING version_num;

