import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from research.global_predictive_alpha_v2 import preflight
from research.global_predictive_alpha_v2.recovered_audit import audit_shared
from research.global_predictive_alpha_v2.research_inputs import ResearchInputs, load_research_inputs


class TestEvidence(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.manifest_path = self.root / "evidence.json"
        files = {}
        for role in preflight.REQUIRED_ROLES:
            data = role.encode()
            name = role + ".fixture"
            (self.root / name).write_bytes(data)
            files[role] = {"path": name, "sha256": hashlib.sha256(data).hexdigest(), "origin": "synthetic fixture"}
        self.manifest = {"schema": 1, "study": preflight.STUDY, "files": files}

    def verify(self):
        self.manifest_path.write_text(json.dumps(self.manifest))
        return preflight.verify_evidence(self.manifest_path)

    def test_hashes_original_inputs_without_executing_them(self):
        result = self.verify()
        self.assertEqual(result["status"], "ARTIFACT_INTEGRITY_VERIFIED")
        self.assertEqual(result["file_sha256"]["configuration"], self.manifest["files"]["configuration"]["sha256"])
        self.assertEqual(result["manifest_sha256"], preflight.file_sha256(self.manifest_path))

    def test_csv_results_are_insufficient_without_the_source(self):
        self.manifest["files"]["reference_results"] = self.manifest["files"].pop("source")
        with self.assertRaisesRegex(preflight.PreflightError, "Missing original artifacts: source"):
            self.verify()

    def test_fails_when_a_frozen_artifact_changes(self):
        (self.root / "configuration.fixture").write_text("different")
        with self.assertRaisesRegex(preflight.PreflightError, "configuration checksum mismatch"):
            self.verify()

    def test_rejects_escape_from_the_evidence_directory(self):
        self.manifest["files"]["source"]["path"] = "../source.fixture"
        with self.assertRaisesRegex(preflight.PreflightError, "path must stay"):
            self.verify()

    def test_cli_reports_a_missing_evidence_manifest(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = preflight.main(["evidence", str(self.manifest_path)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stderr.getvalue())["status"], "BLOCKED_PREFLIGHT")


class TestSharedInput(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.status_path = self.root / "latest_status.json"
        self.bundle = self.root / "latest.zip"
        self.session = date(2026, 11, 30)
        self.observed_at = datetime.fromisoformat("2026-12-01T11:47:02+00:00")
        self.cutoff = datetime.fromisoformat("2026-12-01T11:47:03+00:00")
        self.roster_sha = "1" * 64
        self.symbols = [f"S{i:03}" for i in range(300)]
        self.descriptor = {
            "schema": 1, "decision_session": "2026-11-30", "roster_recorded_date": "2026-11-30",
            "recorded_at_utc": "2026-12-01T11:46:12.930192+00:00", "roster_sha256": self.roster_sha,
            "path": preflight.SHARED_PATH, "frame_count": 301, "lossless_roundtrip_verified": True,
        }
        self.audit = {
            "status": "EXPANDED_ACTIVE", "active_roster_sha256": self.roster_sha,
            "active_roster_effective_date": "2026-11-30", "capture_timestamp_utc": "2026-11-28T15:00:00Z",
            "active_usa": 100, "active_nonusa": 200, "active_symbols": self.symbols,
        }
        self.status = {"decision_session": "2026-11-30", "shared_input": self.descriptor, "universe_transition_audit": self.audit}
        self.manifest = {k: self.descriptor[k] for k in ("schema", "decision_session", "roster_recorded_date", "recorded_at_utc", "roster_sha256")}
        roster = [{"symbol": symbol} for symbol in self.symbols]
        self.manifest["vintages"] = [["2026-11-30", "2026-11-28", self.roster_sha, roster[:100], roster[100:]]]
        self.manifest["frame_symbols"] = self.symbols + ["BENCHMARK"]
        self.frames = {}

    def write_bundle(self, *, extra=False):
        with ZipFile(self.bundle, "w") as archive:
            archive.writestr("manifest.json", json.dumps(self.manifest))
            archive.writestr("cash_rate.json", "{}")
            for index, symbol in enumerate(self.manifest["frame_symbols"]):
                archive.writestr(f"frames/{index}.json", json.dumps(self.frames.get(symbol, {})))
            if extra:
                archive.writestr("unexpected.json", "{}")
        self.descriptor["bytes"] = self.bundle.stat().st_size
        self.descriptor["sha256"] = preflight.file_sha256(self.bundle)

    def verify(self, *, write_bundle=True):
        if write_bundle:
            self.write_bundle()
        self.status_path.write_text(json.dumps(self.status))
        return preflight.verify_shared_input(
            self.status_path, self.bundle, self.session, self.observed_at, self.cutoff, self.roster_sha
        )

    def test_checks_a_complete_expanded_snapshot_without_executing_frames(self):
        result = self.verify()
        self.assertEqual(result["status"], "SHARED_ARCHIVE_VERIFIED")
        self.assertEqual(result["frame_count"], 301)
        self.assertEqual(result["archive_sha256"], self.descriptor["sha256"])

    def test_rejects_an_archive_observed_after_the_actual_cutoff(self):
        self.cutoff = datetime.fromisoformat("2026-11-30T21:00:00+00:00")
        with self.assertRaisesRegex(preflight.PreflightError, "observed the archive after the decision cutoff"):
            self.verify()

    def test_rejects_producer_timestamp_later_than_observation(self):
        self.observed_at = datetime.fromisoformat("2026-12-01T11:46:11+00:00")
        with self.assertRaisesRegex(preflight.PreflightError, "inconsistent with the observed input"):
            self.verify()

    def test_rejects_an_observation_captured_after_publication(self):
        self.audit["capture_timestamp_utc"] = "2026-12-01T12:00:00Z"
        with self.assertRaisesRegex(preflight.PreflightError, "later than the shared input"):
            self.verify()

    def test_waits_when_the_producer_publishes_no_fresh_descriptor(self):
        del self.status["shared_input"]
        with self.assertRaisesRegex(preflight.PreflightError, "descriptor must be a JSON object"):
            self.verify()

    def test_rejects_a_prior_session_even_with_a_valid_checksum(self):
        self.session = date(2026, 12, 1)
        with self.assertRaisesRegex(preflight.PreflightError, "Unexpected decision session"):
            self.verify()

    def test_rejects_archive_digest_mismatch(self):
        self.write_bundle()
        self.descriptor["sha256"] = "2" * 64
        with self.assertRaisesRegex(preflight.PreflightError, "archive checksum mismatch"):
            self.verify(write_bundle=False)

    def test_rejects_zip_manifest_mismatch(self):
        self.manifest["roster_sha256"] = "2" * 64
        with self.assertRaisesRegex(preflight.PreflightError, "ZIP manifest differs"):
            self.verify()

    def test_rejects_coverage_gaps_and_keeps_benchmark_frames_separate(self):
        self.manifest["frame_symbols"][7] = "ANOTHER_BENCHMARK"
        with self.assertRaisesRegex(preflight.PreflightError, "without a shared frame: S007"):
            self.verify()

    def test_rejects_duplicate_active_symbols(self):
        self.audit["active_symbols"] = self.symbols[:-1] + self.symbols[:1]
        with self.assertRaisesRegex(preflight.PreflightError, "Active universe contains duplicates"):
            self.verify()

    def test_rejects_archive_layout_changes(self):
        self.write_bundle(extra=True)
        with self.assertRaisesRegex(preflight.PreflightError, "members are missing or unexpected"):
            self.verify(write_bundle=False)

    def test_alpha_requires_its_original_benchmark_and_local_session_proofs(self):
        names = self.symbols + ["SPY"]
        self.manifest["frame_symbols"] = names
        expected = dict.fromkeys(names, "2026-11-30")
        observed = {**expected, "S015": "2026-11-27"}
        self.status["local_eod_quote_audit"] = {
            "calendar_unverified": ["S200"], "expected_session_by_symbol": expected, "observed_session_by_symbol": observed,
        }
        self.status["fx_freshness_audit"] = {"status": "COMPLETE"}
        self.write_bundle()
        self.status_path.write_text(json.dumps(self.status))
        result = audit_shared(self.status_path, self.bundle, self.session, self.observed_at, self.cutoff, self.roster_sha)
        self.assertEqual(result["status"], "BLOCKED_SHARED_INPUT")
        self.assertEqual(result["blockers"], {
            "missing_benchmark_symbols": ["EEM", "EFA"],
            "unverified_calendar_symbols": ["S200"],
            "stale_local_sessions": ["S015"],
        })
        self.assertEqual(result["ranking"], "NOT_EXECUTED")

    def test_complete_metadata_admits_the_separate_price_and_ranking_stage(self):
        names = self.symbols + ["SPY", "EFA", "EEM"]
        self.manifest["frame_symbols"] = names
        self.descriptor["frame_count"] = len(names)
        expected = dict.fromkeys(names, "2026-11-30")
        self.status["local_eod_quote_audit"] = {
            "calendar_unverified": [], "expected_session_by_symbol": expected, "observed_session_by_symbol": expected,
        }
        self.status["fx_freshness_audit"] = {"status": "COMPLETE"}
        self.write_bundle()
        self.status_path.write_text(json.dumps(self.status))
        result = audit_shared(self.status_path, self.bundle, self.session, self.observed_at, self.cutoff, self.roster_sha)
        self.assertEqual(result["status"], "SHARED_METADATA_CHECKS_PASSED")
        self.assertEqual(result["ranking"], "NOT_EXECUTED")

    def test_supplemental_closes_clear_only_matching_blockers(self):
        matching, mismatch = "MATCH.NS", "DIFFERENT.NS"
        for index, symbol in enumerate((matching, mismatch), start=200):
            self.symbols[index] = symbol
            self.manifest["vintages"][0][4][index - 100]["symbol"] = symbol
            self.frames[symbol] = {
                "index": ["2026-11-30T00:00:00"],
                "columns": ["listing_exchange_vendor", "quote_currency", "quote_unit_scale", "observed_at_utc", "raw_close"],
                "rows": [["NSI", "INR", 1, self.observed_at.isoformat(), 100.100001]],
            }
        names = self.symbols + ["SPY"]
        self.manifest["frame_symbols"] = names
        expected = dict.fromkeys(set(names) - {matching, mismatch}, "2026-11-30")
        self.status["local_eod_quote_audit"] = {
            "calendar_unverified": [matching, mismatch],
            "expected_session_by_symbol": expected, "observed_session_by_symbol": expected,
        }
        self.status["fx_freshness_audit"] = {"status": "COMPLETE"}
        self.verify()
        evidence = ResearchInputs(benchmarks={"EFA": {}, "EEM": {}},
                                  nse_closes={matching: Decimal("100.10"), mismatch: Decimal("100.11")})
        result = audit_shared(self.status_path, self.bundle, self.session, self.observed_at, self.cutoff,
                              self.roster_sha, evidence)
        self.assertEqual(result["blockers"], {"unverified_calendar_symbols": [mismatch]})
        self.assertEqual(result["supplemental_benchmark_symbols"], ["EEM", "EFA"])
        self.assertEqual(result["nse_closes_confirmed"], [matching])
        self.assertEqual(result["archive_sha256"], self.descriptor["sha256"])
        self.assertEqual(json.loads(self.status_path.read_text()), self.status)


class TestResearchInputs(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.session = date(2026, 12, 1)
        self.cutoff = datetime.fromisoformat("2026-12-02T18:00:00+00:00")
        self.chart = {
            "meta": {"symbol": "EFA", "currency": "USD", "instrumentType": "ETF",
                     "exchangeTimezoneName": "America/New_York"},
            "timestamp": [int(datetime.fromisoformat("2026-12-01T14:30:00+00:00").timestamp())],
            "indicators": {"quote": [{"close": [100.1]}], "adjclose": [{"adjclose": [99.2]}]},
        }
        self.source = self.root / "efa.json"
        self.descriptor = {
            "path": self.source.name, "observed_at_utc": self.cutoff.isoformat(),
            "url": "https://query2.finance.yahoo.com/v8/finance/chart/EFA",
        }
        self.files = {"EFA": self.descriptor}
        self.manifest = self.root / "evidence.json"

    def write_evidence(self):
        self.source.write_text(json.dumps({"chart": {"result": [self.chart], "error": None}}))
        self.descriptor["sha256"] = preflight.file_sha256(self.source)
        self.manifest.write_text(json.dumps({"schema": 1, "session": self.session.isoformat(), "files": self.files}))

    def load(self):
        return load_research_inputs(self.manifest, self.session, self.cutoff)

    def test_dated_benchmark_and_official_session_evidence(self):
        name = "BhavCopy_NSE_CM_0_0_0_20261201_F_0000.csv"
        archive = self.root / f"{name}.zip"
        with ZipFile(archive, "w") as data:
            data.writestr(name, "TradDt,BizDt,Sgmt,Src,SctySrs,TckrSymb,ClsPric,ISIN\n"
                          "2026-12-01,2026-12-01,CM,NSE,EQ,SAMPLE,100.10,INE000000000\n")
        self.files["NSE_CM"] = {
            "path": archive.name, "observed_at_utc": self.cutoff.isoformat(),
            "url": f"https://archives.nseindia.com/content/cm/{archive.name}", "sha256": preflight.file_sha256(archive),
        }
        self.write_evidence()
        result = self.load()
        self.assertEqual(result.benchmarks["EFA"]["index"], ["2026-12-01"])
        self.assertEqual(result.benchmarks["EFA"]["rows"][0][:2], [99.2, 100.1])
        self.assertEqual(result.nse_closes, {"SAMPLE.NS": Decimal("100.10")})

    def test_blocks_changed_source_bytes(self):
        self.write_evidence()
        self.source.write_text("{}")
        with self.assertRaisesRegex(preflight.PreflightError, "source hash mismatch"):
            self.load()

    def test_blocks_late_observation(self):
        self.descriptor["observed_at_utc"] = (self.cutoff + timedelta(seconds=1)).isoformat()
        self.write_evidence()
        with self.assertRaisesRegex(preflight.PreflightError, "source not observed by the cutoff"):
            self.load()

    def test_blocks_a_chart_seen_before_the_close(self):
        self.descriptor["observed_at_utc"] = "2026-12-01T20:59:59+00:00"
        self.write_evidence()
        with self.assertRaisesRegex(preflight.PreflightError, "regular New York close"):
            self.load()

    def test_blocks_different_instrument_and_future_session(self):
        self.chart["meta"]["symbol"] = "EEM"
        self.write_evidence()
        with self.assertRaisesRegex(preflight.PreflightError, "unexpected instrument metadata"):
            self.load()
        self.chart["meta"]["symbol"] = "EFA"
        self.chart["timestamp"][0] += 86_400
        self.write_evidence()
        with self.assertRaisesRegex(preflight.PreflightError, "missing, duplicate or future chart session"):
            self.load()


if __name__ == "__main__":
    unittest.main()
