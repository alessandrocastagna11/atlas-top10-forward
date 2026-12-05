"""Content-addressed SQLite storage with transactional publication."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3


def digest(payload):
    return sha256(payload).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def utc(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("A timezone offset is required")
    return stamp.astimezone(timezone.utc).isoformat(timespec="microseconds")


class Store:
    def __init__(self, path):
        self.path = Path(path)
        with self.transaction() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript(Path(__file__).with_name("schema.sql").read_text())

    @contextmanager
    def transaction(self):
        con = sqlite3.connect(self.path, timeout=5)
        try:
            con.execute("PRAGMA foreign_keys=ON")
            with con:
                yield con
        finally:
            con.close()

    @staticmethod
    def _put(con, payload):
        key = digest(payload)
        con.execute("INSERT OR IGNORE INTO objects VALUES (?, ?)", (key, payload))
        stored = con.execute("SELECT payload FROM objects WHERE digest=?", (key,)).fetchone()
        if stored != (payload,):
            raise ValueError("Existing object failed integrity verification")
        return key

    def publish(self, bundle, manifest):
        with self.transaction() as con:
            legacy = self._put(con, bundle)
            if manifest["legacy_sha256"] != legacy:
                raise ValueError("Manifest and bundle digest mismatch")
            key = self._put(con, encode(manifest))
            con.execute(
                "INSERT OR IGNORE INTO publications VALUES (?, ?, ?, ?)",
                (key, legacy, manifest["session"], datetime.now(timezone.utc).isoformat()),
            )
        return key

    def observe(self, observation, state):
        row = dict(observation, available_at=utc(observation["available_at"]), state=state)
        with self.transaction() as con:
            key = self._put(con, encode(row))
            con.execute(
                "INSERT OR IGNORE INTO observations VALUES (?, ?, ?, ?, ?, ?)",
                (key, row["instrument"], row["provider"], row["session"], row["available_at"], state),
            )
        return key

    def lookup(self, instrument, provider, session, as_of):
        with self.transaction() as con:
            rows = con.execute(
                """SELECT digest FROM observations WHERE instrument=? AND provider=?
                   AND session=? AND available_at<=? AND state='HEALTHY'
                   ORDER BY available_at DESC, digest LIMIT 2""",
                (instrument, provider, session, utc(as_of)),
            ).fetchall()
        if not rows:
            return None
        first = json.loads(self.read(rows[0][0]))
        if len(rows) == 2:
            second = json.loads(self.read(rows[1][0]))
            if first["available_at"] == second["available_at"]:
                raise ValueError("Conflicting observations with identical availability")
        return first

    def publish_native(self, manifest):
        with self.transaction() as con:
            for reference in manifest["observations"].values():
                row = con.execute(
                    "SELECT payload FROM objects JOIN observations USING(digest) WHERE digest=?",
                    (reference,),
                ).fetchone()
                if row is None or digest(row[0]) != reference:
                    raise ValueError("Invalid snapshot observation reference")
            key = self._put(con, encode(manifest))
            con.execute(
                "INSERT OR IGNORE INTO native_publications VALUES (?, ?, ?)",
                (key, manifest["session"], datetime.now(timezone.utc).isoformat()),
            )
        return key

    def read(self, key):
        with self.transaction() as con:
            row = con.execute("SELECT payload FROM objects WHERE digest=?", (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        if digest(row[0]) != key:
            raise ValueError("Stored object failed integrity verification")
        return row[0]

    def status(self, key):
        with self.transaction() as con:
            row = con.execute(
                "SELECT legacy_digest, published_at FROM publications WHERE digest=?", (key,)
            ).fetchone()
            native = con.execute(
                "SELECT published_at FROM native_publications WHERE digest=?", (key,)
            ).fetchone() if row is None else None
        if native is not None:
            manifest = json.loads(self.read(key))
            for reference in manifest["observations"].values():
                self.read(reference)
            return dict(manifest, snapshot_sha256=key, published_at=native[0])
        if row is None:
            raise KeyError(key)
        legacy, published_at = row
        manifest = json.loads(self.read(key))
        if legacy != manifest["legacy_sha256"]:
            raise ValueError("Publication reference mismatch")
        self.read(legacy)
        return dict(manifest, snapshot_sha256=key, published_at=published_at)
