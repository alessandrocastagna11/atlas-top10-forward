"""Verify artifacts and the published Atlas data contract before any V2 replay."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path


STUDY = "ATLAS_GLOBAL_PREDICTIVE_ALPHA_V2"
REQUIRED_ROLES = ("source", "configuration", "frozen_inputs")
SHARED_PATH = "shared_inputs/latest.zip"
SHA256 = re.compile(r"[0-9a-f]{64}")


class PreflightError(ValueError):
    """The supplied evidence or shared input is insufficient for this check."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise PreflightError(message)


def object_value(value: object, label: str) -> dict:
    require(isinstance(value, dict), f"{label} must be a JSON object")
    return value


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_document(path: Path) -> tuple[dict, str]:
    payload = path.read_bytes()
    return object_value(json.loads(payload), path.name), hashlib.sha256(payload).hexdigest()


def normalized_sha(value: object, label: str) -> str:
    require(isinstance(value, str) and SHA256.fullmatch(value) is not None, f"{label} must be a SHA-256 digest")
    return value


def string_value(value: object, label: str) -> str:
    require(isinstance(value, str) and bool(value.strip()), f"{label} is required")
    return value


def session_date(value: object, label: str) -> date:
    day = string_value(value, label)
    try:
        parsed = date.fromisoformat(day)
    except ValueError as exc:
        raise PreflightError(f"{label} must be an ISO session date") from exc
    require(parsed.isoformat() == day, f"{label} must be in YYYY-MM-DD format")
    return parsed


def timestamp(value: object, label: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(string_value(value, label))
    except ValueError as exc:
        raise PreflightError(f"{label} must be a timezone-aware ISO timestamp") from exc
    require(parsed.utcoffset() is not None, f"{label} must include a timezone")
    return parsed.astimezone(timezone.utc)


def verify_evidence(manifest_path: Path) -> dict:
    """Check exact bytes and keep provenance claims distinct from reproducibility."""
    manifest, manifest_sha = read_document(manifest_path)
    require(manifest.get("schema") == 1 and manifest.get("study") == STUDY, "Unexpected evidence manifest")
    files = object_value(manifest.get("files"), "Evidence files")
    missing = [role for role in REQUIRED_ROLES if role not in files]
    require(not missing, "Missing original artifacts: " + ", ".join(missing))
    root = manifest_path.parent.resolve()
    seen: set[Path] = set()
    hashes = {}
    for role, value in files.items():
        artifact = object_value(value, role)
        relative = Path(string_value(artifact.get("path"), f"{role} path"))
        require(not relative.is_absolute() and ".." not in relative.parts, f"{role} path must stay in the evidence directory")
        path = (root / relative).resolve()
        require(path.is_relative_to(root) and path.is_file(), f"{role} file is missing or outside the evidence directory")
        require(path not in seen, "Evidence roles must reference distinct files")
        string_value(artifact.get("origin"), f"{role} origin")
        expected = normalized_sha(artifact.get("sha256"), f"{role} hash")
        require(file_sha256(path) == expected, f"{role} checksum mismatch")
        seen.add(path)
        hashes[role] = expected
    return {"status": "ARTIFACT_INTEGRITY_VERIFIED", "manifest_sha256": manifest_sha, "file_sha256": hashes}


def symbol_list(value: object, label: str) -> list[str]:
    require(isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value),
            f"{label} must be a list of symbols")
    require(len(value) == len(set(value)), f"{label} contains duplicates")
    return value


def verify_shared_input(
    status_path: Path, bundle: Path, expected_session: date, observed_at: datetime, cutoff: datetime,
    expected_roster_sha: str,
) -> dict:
    """Audit the existing Confidence70 bundle in read-only mode."""
    require(observed_at.utcoffset() is not None and cutoff.utcoffset() is not None, "Input times must include a timezone")
    observed_at = observed_at.astimezone(timezone.utc)
    cutoff = cutoff.astimezone(timezone.utc)
    require(observed_at <= cutoff, "The consumer observed the archive after the decision cutoff")
    status, status_sha = read_document(status_path)
    descriptor = object_value(status.get("shared_input"), "Shared input descriptor")
    require(descriptor.get("schema") == 1 and descriptor.get("path") == SHARED_PATH, "Unsupported shared input format")
    require(descriptor.get("lossless_roundtrip_verified") is True, "Missing producer round-trip attestation")
    for record in (status, descriptor):
        require(session_date(record.get("decision_session"), "Decision session") == expected_session, "Unexpected decision session")

    roster_sha = normalized_sha(expected_roster_sha, "Expected roster hash")
    require(descriptor.get("roster_sha256") == roster_sha, "Descriptor roster differs from the expected roster")
    recorded_at = timestamp(descriptor.get("recorded_at_utc"), "Producer recording")
    require(expected_session <= recorded_at.date() and recorded_at <= observed_at, "Producer timestamp is inconsistent with the observed input")
    roster_date = session_date(descriptor.get("roster_recorded_date"), "Roster date")
    require(roster_date <= expected_session, "Roster is dated after the decision session")

    universe = object_value(status.get("universe_transition_audit"), "Universe audit")
    require(universe.get("status") == "EXPANDED_ACTIVE", "Expanded universe is not attested by Confidence70")
    require(universe.get("active_roster_sha256") == roster_sha, "Universe audit roster differs from the expected roster")
    require(session_date(universe.get("active_roster_effective_date"), "Effective roster date") == roster_date, "Universe audit roster date mismatch")
    capture = timestamp(universe.get("capture_timestamp_utc"), "Universe capture")
    require(capture <= recorded_at, "Universe capture is later than the shared input recording")
    active = symbol_list(universe.get("active_symbols"), "Active universe")
    require(universe.get("active_usa") == 100 and universe.get("active_nonusa") == 200 and len(active) == 300,
            "Expected 100 US and 200 non-US active symbols")

    bundle_sha = normalized_sha(descriptor.get("sha256"), "Shared input hash")
    require(bundle.is_file() and bundle.stat().st_size == descriptor.get("bytes"), "Shared archive is missing or has the wrong size")
    require(file_sha256(bundle) == bundle_sha, "Shared archive checksum mismatch")
    with zipfile.ZipFile(bundle) as archive:
        manifest = object_value(json.loads(archive.read("manifest.json")), "Shared archive manifest")
        for field in ("schema", "decision_session", "roster_sha256", "roster_recorded_date", "recorded_at_utc"):
            require(manifest.get(field) == descriptor[field], f"ZIP manifest differs from descriptor: {field}")
        frames = symbol_list(manifest.get("frame_symbols"), "ZIP frame symbols")
        require(len(frames) == descriptor.get("frame_count"), "ZIP frame count mismatch")
        expected_files = {"manifest.json", "cash_rate.json", *(f"frames/{i}.json" for i in range(len(frames)))}
        members = archive.namelist()
        require(len(members) == len(expected_files) and set(members) == expected_files, "ZIP members are missing or unexpected")
        vintages = manifest.get("vintages")
        require(isinstance(vintages, list) and bool(vintages), "Missing ZIP roster vintage")
        last = vintages[-1]
        require(isinstance(last, list) and len(last) >= 3 and last[0] == roster_date.isoformat() and last[2] == roster_sha,
                "ZIP last vintage roster mismatch")
        require(archive.testzip() is None, "ZIP archive has a corrupt member")

    missing = sorted(set(active) - set(frames))
    require(not missing, "Active symbols without a shared frame: " + ", ".join(missing))
    return {
        "status": "SHARED_ARCHIVE_VERIFIED", "decision_session": expected_session.isoformat(),
        "producer_recorded_at_utc": recorded_at.isoformat(), "observed_at_utc": observed_at.isoformat(),
        "cutoff_utc": cutoff.isoformat(),
        "status_sha256": status_sha, "archive_sha256": bundle_sha, "roster_sha256": roster_sha,
        "active_usa": 100, "active_nonusa": 200, "frame_count": len(frames),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    checks = parser.add_subparsers(dest="check", required=True)
    evidence = checks.add_parser("evidence", help="Verify the original backtest artifacts")
    evidence.add_argument("manifest", type=Path)
    shared = checks.add_parser("shared-input", help="Verify a published Confidence70 status and its ZIP")
    shared.add_argument("--status", required=True, type=Path)
    shared.add_argument("--bundle", required=True, type=Path)
    shared.add_argument("--session", required=True)
    shared.add_argument("--observed-at", required=True, help="Actual timestamp the pinned archive was obtained")
    shared.add_argument("--cutoff", required=True)
    shared.add_argument("--roster-sha", required=True)
    args = parser.parse_args(argv)
    try:
        if args.check == "evidence":
            result = verify_evidence(args.manifest)
        else:
            result = verify_shared_input(
                args.status, args.bundle, session_date(args.session, "Expected session"),
                timestamp(args.observed_at, "Consumer observation"), timestamp(args.cutoff, "Decision cutoff"),
                args.roster_sha,
            )
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print(json.dumps({"status": "BLOCKED_PREFLIGHT", "check": args.check, "reason": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
