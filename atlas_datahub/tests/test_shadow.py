import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from atlas_datahub.acquisition import Acquisition, Request
from atlas_datahub.eodhd import EODHD
from atlas_datahub.shadow import ingest
from atlas_datahub.store import Store, digest


class LegacyDecoder:
    RELATIVE_PATH = "shared_inputs/latest.zip"

    def load(self, root, descriptor, session, roster):
        with ZipFile(Path(root) / self.RELATIVE_PATH) as archive:
            manifest = json.loads(archive.read("manifest.json"))
        if manifest["decision_session"] != session or manifest["vintages"][-1][2] != roster:
            raise ValueError("Wrong legacy input")


class PublicationTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.store = Store(self.root / "shadow.db")
        self.decoder = LegacyDecoder()
        self.session = "2026-12-04"
        self.roster = "a" * 64
        self.bundle = self.root / self.decoder.RELATIVE_PATH
        self.bundle.parent.mkdir()
        with ZipFile(self.bundle, "w") as archive:
            archive.writestr("manifest.json", json.dumps({
                "decision_session": self.session, "roster_recorded_date": self.session,
                "recorded_at_utc": "2026-12-05T00:00:00Z", "frame_symbols": ["TEST"],
                "vintages": [[self.session, self.session, self.roster]],
            }))
            archive.writestr("frames/0.json", '{"rows":[[5]]}')
            archive.writestr("cash_rate.json", '{"rows":[[0.01]]}')
        self.descriptor = {"sha256": digest(self.bundle.read_bytes())}

    def publish(self):
        return ingest(self.store, self.root, self.descriptor, self.session, self.roster, self.decoder)

    def test_roundtrip_byte_exact(self):
        key = self.publish()
        status = self.store.status(key)
        self.assertEqual(self.bundle.read_bytes(), self.store.read(status["legacy_sha256"]))
        self.assertEqual("EXECUTION_BLOCKED", status["state"])
        self.assertEqual(7, len(status["engines"]))

    def test_concurrent_idempotent_publication(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            keys = set(pool.map(lambda _: self.publish(), range(16)))
        self.assertEqual(1, len(keys))
        with self.store.transaction() as con:
            self.assertEqual(1, con.execute("SELECT COUNT(*) FROM publications").fetchone()[0])

    def test_corruption(self):
        key = self.publish()
        with self.store.transaction() as con:
            con.execute("UPDATE objects SET payload=? WHERE digest=?", (b"{}", key))
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.status(key)

    def test_wrong_session_rejected(self):
        self.session = "2026-12-03"
        with self.assertRaises(ValueError):
            self.publish()

    def test_interrupted_transaction_rolls_back(self):
        with self.store.transaction() as con:
            con.execute(
                """CREATE TRIGGER fail_publication BEFORE INSERT ON publications
                   BEGIN SELECT RAISE(ABORT, 'interrupted'); END"""
            )
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            self.publish()
        with self.store.transaction() as con:
            self.assertEqual(0, con.execute("SELECT COUNT(*) FROM objects").fetchone()[0])

    def test_revision_and_causal_read(self):
        old = {"instrument": "TEST", "provider": "p", "session": self.session,
               "available_at": "2026-12-04T22:00:00Z", "raw_close": 10}
        new = dict(old, available_at="2026-12-05T00:00:00Z", raw_close=11)
        self.store.observe(old, "HEALTHY")
        self.store.observe(new, "HEALTHY")
        self.assertEqual(10, self.store.lookup("TEST", "p", self.session, old["available_at"])["raw_close"])
        self.assertEqual(11, self.store.lookup("TEST", "p", self.session, new["available_at"])["raw_close"])


class StubProvider:
    name = "test"

    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = 0

    async def fetch(self, request):
        self.calls += 1
        value = next(self.responses)
        if isinstance(value, Exception):
            raise value
        return value


class AcquisitionTests(unittest.IsolatedAsyncioTestCase):
    request = Request("TEST", "2026-12-04", "GBP", "GBp", "2026-12-04T17:00:00Z", "fixture")
    cutoff = "2026-12-04T22:00:00Z"
    row = {
        "instrument": "TEST", "session": "2026-12-04", "currency": "GBP",
        "unit": "GBp", "kind": "EOD", "raw_close": 100, "adjusted_close": 98,
        "available_at": "2026-12-04T21:00:00Z",
    }

    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.store = Store(Path(work.name) / "shadow.db")

    def acquisition(self, *responses):
        return Acquisition(self.store, StubProvider(*responses), minimum_interval=0, backoff=0)

    async def test_stale_and_wrong_unit_and_currency(self):
        for row, expected in (
            (dict(self.row, session="2026-12-03"), "STALE_REQUIRED_DATA"),
            (dict(self.row, unit="GBP"), "DATA_QUARANTINED"),
            (dict(self.row, currency="USD"), "DATA_QUARANTINED"),
        ):
            self.assertEqual(expected, await self.acquisition(row).acquire(self.request, self.cutoff))

    async def test_http_500_then_recovery_and_deduplication(self):
        service = self.acquisition(HTTPError("", 500, "", {}, None), self.row)
        states = await asyncio.gather(*(service.acquire(self.request, self.cutoff) for _ in range(10)))
        self.assertEqual(["HEALTHY"] * 10, states)
        self.assertEqual("HEALTHY", await service.acquire(self.request, self.cutoff))
        self.assertEqual(2, service.provider.calls)

    async def test_http_429_opens_circuit(self):
        service = self.acquisition(HTTPError("", 429, "", {"Retry-After": "60"}, None))
        for _ in range(2):
            self.assertEqual("DEGRADED_PROVIDER", await service.acquire(self.request, self.cutoff))
        self.assertEqual(1, service.provider.calls)

    async def test_timeout_breaker(self):
        service = self.acquisition(TimeoutError(), TimeoutError(), TimeoutError())
        for _ in range(2):
            self.assertEqual("DEGRADED_PROVIDER", await service.acquire(self.request, self.cutoff))
        self.assertEqual(3, service.provider.calls)

    async def test_wait_before_close(self):
        service = self.acquisition()
        self.assertEqual("WAITING_FOR_LOCAL_CLOSE", await service.acquire(self.request, "2026-12-04T16:00:00Z"))
        self.assertEqual(0, service.provider.calls)

    async def test_eodhd_exact_mapped_listing(self):
        def opener(request, timeout):
            self.assertIn("/api/eod/TEST.LSE?", request.full_url)
            return io.BytesIO(b'[{"date":"2026-12-04","close":100,"adjusted_close":98}]')

        client = EODHD("fixture", {"TEST": {
            "ticker": "TEST.LSE", "mic": "XLON", "currency": "GBP", "unit": "GBp",
        }}, opener=opener)
        async def run_transport(call):
            return call()

        with patch("atlas_datahub.eodhd.asyncio.to_thread", run_transport):
            row = await client.fetch(self.request)
        self.assertEqual(("XLON", "GBp", 100, 98), (
            row["mic"], row["unit"], row["raw_close"], row["adjusted_close"],
        ))
        self.assertLessEqual(datetime.fromisoformat(row["available_at"]), datetime.now(timezone.utc))
