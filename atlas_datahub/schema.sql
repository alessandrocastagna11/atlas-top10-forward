CREATE TABLE IF NOT EXISTS objects (
    digest TEXT PRIMARY KEY,
    payload BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS publications (
    digest TEXT PRIMARY KEY REFERENCES objects(digest),
    legacy_digest TEXT NOT NULL REFERENCES objects(digest),
    session TEXT NOT NULL,
    published_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    digest TEXT PRIMARY KEY REFERENCES objects(digest),
    instrument TEXT NOT NULL,
    provider TEXT NOT NULL,
    session TEXT NOT NULL,
    available_at TEXT NOT NULL,
    state TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS observation_lookup
    ON observations(instrument, provider, session, available_at);

CREATE TABLE IF NOT EXISTS native_publications (
    digest TEXT PRIMARY KEY REFERENCES objects(digest),
    session TEXT NOT NULL,
    published_at TEXT NOT NULL
);
