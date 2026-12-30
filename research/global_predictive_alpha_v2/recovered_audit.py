"""Read-only checks on the recovered files and the existing shared input bundle."""
from __future__ import annotations

import argparse
import os
from datetime import date
import json
import sys
import zipfile
from pathlib import Path

from .preflight import (
    PreflightError, file_sha256, normalized_sha, object_value, read_document, require,
    session_date, symbol_list, timestamp, verify_shared_input,
)
from .research_inputs import BENCHMARK, ResearchInputs, confirmed_nse_closes, load_research_inputs


RECOVERED = Path(__file__).with_name("recovered")
BENCHMARK_SYMBOLS = set(BENCHMARK)
FROZEN_SOURCE = {"prepare.py", "replay_v2.py", "config_free.json", "requirements.txt", "input_hashes.json"}


def audit_recovered(root: Path = RECOVERED, seed: Path | None = None) -> dict:
    manifest, manifest_sha = read_document(root / "RECOVERY_MANIFEST.json")
    sources = object_value(manifest.get("source_sha256"), "Recovered source hashes")
    require(set(sources) == FROZEN_SOURCE, "Unexpected recovered source inventory")
    for name, digest in sources.items():
        require(file_sha256(root / name) == normalized_sha(digest, name), f"Recovered source checksum mismatch: {name}")
    expected = manifest["expected_output_sha256"]["comparison.csv"]
    require(file_sha256(root / "reference" / "comparison.csv") == normalized_sha(expected, "Comparison hash"),
            "Recovered reference comparison checksum mismatch")

    if seed is not None:
        descriptor = object_value(manifest.get("reduced_seed"), "Reduced seed")
        require(seed.is_file() and seed.stat().st_size == descriptor["bytes"], "Reduced seed is missing or has the wrong size")
        require(file_sha256(seed) == normalized_sha(descriptor.get("sha256"), "Seed hash"), "Reduced seed checksum mismatch")
    return {
        "status": "RECOVERED_ARTIFACTS_VERIFIED",
        "manifest_sha256": manifest_sha,
        "source_files_verified": sorted(sources),
        "reference_comparison_sha256": expected,
        "reduced_seed": "HASH_VERIFIED" if seed is not None else "NOT_SUPPLIED",
        "historical_replay": "NOT_EXECUTED",
    }


def roster_symbols(rows: object, label: str) -> list[str]:
    require(isinstance(rows, list), f"{label} must be a list of securities")
    return symbol_list([object_value(row, label).get("symbol") for row in rows], label)


def suspended_nse(archive,frames,candidates,evidence,session,observed_at,eod):
    """Only stale, dated NSE frames with a current official bulletin can be isolated."""
    if os.environ.get("ATLAS_PAPER_FLEX")!="1" or os.environ.get("ATLAS_NATIVE_FORWARD"):
        return set()
    result=set()
    for symbol in candidates & evidence.nse_closes.keys():
        if not symbol.endswith(".NS"):
            continue
        frame=json.loads(archive.read(f"frames/{frames.index(symbol)}.json"))
        value=eod["observed_session_by_symbol"].get(symbol)
        if not value or not 1<=(session-date.fromisoformat(value)).days<=7:
            continue
        row=dict(zip(frame["columns"],frame["rows"][-1]))
        if (frame["index"][-1]==value+"T00:00:00" and row["listing_exchange_vendor"]=="NSI"
            and row["quote_currency"]=="INR" and row["quote_unit_scale"]==1
            and timestamp(row["observed_at_utc"],symbol)<=observed_at):
            result.add(symbol)
    return result


def audit_shared(status_path: Path, bundle: Path, session, observed_at, cutoff, roster_sha: str,
                 evidence: ResearchInputs | None = None) -> dict:
    upstream = verify_shared_input(status_path, bundle, session, observed_at, cutoff, roster_sha)
    status, _ = read_document(status_path)
    audit = object_value(status.get("universe_transition_audit"), "Universe audit")
    with zipfile.ZipFile(bundle) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    vintage = manifest["vintages"][-1]
    require(len(vintage) >= 5, "Roster vintage is missing the market partitions")
    usa = roster_symbols(vintage[3], "US roster")
    nonusa = roster_symbols(vintage[4], "Non-US roster")
    members = set(usa) | set(nonusa)
    require(len(usa) == 100 and len(nonusa) == 200 and not set(usa) & set(nonusa) and
            members == set(audit["active_symbols"]), "Roster partitions disagree with the published universe")
    frames = manifest["frame_symbols"]
    available = set(frames)
    supplemental = set(evidence.benchmarks) - available if evidence else set()
    available |= supplemental
    blockers = {}
    missing = sorted(BENCHMARK_SYMBOLS - available)
    if missing:
        blockers["missing_benchmark_symbols"] = missing

    eod = object_value(status.get("local_eod_quote_audit"), "Local session audit")
    unverified = set(symbol_list(eod.get("calendar_unverified"), "Unverified venue calendars"))
    confirmed = set()
    suspended=set()
    if evidence and evidence.nse_closes:
        with zipfile.ZipFile(bundle) as archive:
            confirmed = confirmed_nse_closes(archive, frames, members & unverified, evidence, session, observed_at)
            if confirmed:
                suspended=suspended_nse(archive,frames,(members & unverified)-confirmed,evidence,session,observed_at,eod)
    unverified -= confirmed
    if (unverified & members)-suspended:
        blockers["unverified_calendar_symbols"] = sorted((unverified & members)-suspended)
    session_proofs = dict.fromkeys(confirmed | supplemental, session.isoformat())
    expected_sessions = {**object_value(eod.get("expected_session_by_symbol"), "Expected local sessions"), **session_proofs}
    observed_sessions = {**object_value(eod.get("observed_session_by_symbol"), "Observed local sessions"), **session_proofs}
    required = members | (BENCHMARK_SYMBOLS & available)
    absent_sessions = required - set(expected_sessions) - unverified
    if absent_sessions:
        blockers["missing_local_session_proofs"] = sorted(absent_sessions)
    stale = sorted(symbol for symbol in required & set(expected_sessions) - unverified
                   if expected_sessions[symbol] != observed_sessions.get(symbol))
    frozen=status.get('frozen_symbols',{})
    stale=[s for s in stale if s not in members or s in BENCHMARK_SYMBOLS or
           frozen.get(s)!={'observed':observed_sessions.get(s),'expected':expected_sessions[s]}]
    if stale:
        blockers["stale_local_sessions"] = stale
    freshness = object_value(status.get("fx_freshness_audit"), "FX freshness audit")
    if freshness.get("status") != "COMPLETE":
        blockers["fx_freshness"] = freshness.get("status", "UNKNOWN")
    return {
        **upstream,
        "status": "BLOCKED_SHARED_INPUT" if blockers else "SHARED_METADATA_CHECKS_PASSED",
        "available_benchmark_symbols": sorted(BENCHMARK_SYMBOLS & available),
        "supplemental_benchmark_symbols": sorted(supplemental),
        "nse_closes_confirmed": sorted(confirmed),
        "nse_suspended": sorted(suspended),
        "research_evidence": evidence.sources if evidence else {},
        "blockers": blockers,
        "historical_replay": "NOT_EXECUTED",
        "ranking": "NOT_EXECUTED",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="check", required=True)
    evidence = commands.add_parser("baseline", help="Verify frozen sources and optionally the private seed")
    evidence.add_argument("--seed", type=Path)
    shared = commands.add_parser("shared-readiness", help="Check shared input coverage and metadata for this strategy")
    shared.add_argument("--status", required=True, type=Path)
    shared.add_argument("--bundle", required=True, type=Path)
    shared.add_argument("--session", required=True)
    shared.add_argument("--observed-at", required=True)
    shared.add_argument("--cutoff", required=True)
    shared.add_argument("--roster-sha", required=True)
    shared.add_argument("--rank", action="store_true", help="Calculate a research ranking after the input checks pass")
    shared.add_argument("--research-inputs", type=Path, help="Private benchmark and NSE evidence manifest")
    args = parser.parse_args(argv)
    try:
        if args.check == "baseline":
            result = audit_recovered(seed=args.seed)
        else:
            session = session_date(args.session, "Expected session")
            observed_at = timestamp(args.observed_at, "Consumer observation")
            cutoff = timestamp(args.cutoff, "Decision cutoff")
            evidence = load_research_inputs(args.research_inputs, session, cutoff)
            result = audit_shared(
                args.status, args.bundle, session, observed_at, cutoff, args.roster_sha, evidence,
            )
            if args.rank and not result["blockers"]:
                from .shared_ranking import rank_shared

                ranking = rank_shared(args.status, args.bundle, session, observed_at, evidence, result["nse_closes_confirmed"])
                result.update(status="RESEARCH_RANKING_COMPUTED", eligible_count=int(ranking["rank"].notna().sum()),
                              ranking=json.loads(ranking.rename_axis("symbol").reset_index().to_json(orient="records")))
    except (OSError, ValueError, LookupError, TypeError, ArithmeticError, zipfile.BadZipFile) as exc:
        print(json.dumps({"status": "BLOCKED_PREFLIGHT", "reason": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if result["status"] == "BLOCKED_SHARED_INPUT" else 0


if __name__ == "__main__":
    sys.exit(main())
