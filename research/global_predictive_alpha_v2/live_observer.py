"""Publish verified live-input signals for the isolated Alpha V2 PAPER observation."""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

import exchange_calendars as calendars
import pandas as pd

from .preflight import file_sha256, normalized_sha, object_value, read_document, require
from .recovered_audit import audit_shared
from .research_inputs import load_research_inputs
from .shared_ranking import rank_shared, recent_market_trends

REPOSITORY = "alessandrocastagna11/atlas-top10-forward"
SOURCE_BRANCH = "atlas-v4-confidence70-live-paper"
SOURCE_DIR = "strict_shadow/v4_exact_source/forward"
ENGINE = "ATLAS_GLOBAL_PREDICTIVE_ALPHA_V2"
INPUT_ERRORS = (OSError, URLError, ValueError, LookupError, TypeError, ArithmeticError, BadZipFile)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def closed_session(instant: datetime) -> date:
    instant = pd.Timestamp(instant)
    calendar = calendars.get_calendar("XNYS")
    ny_day = instant.tz_convert("America/New_York").date()
    session = calendar.date_to_session(ny_day, direction="previous")
    if instant < calendar.session_close(session):
        session = calendar.previous_session(session)
    return session.date()


def fetch(url: str, limit: int) -> bytes:
    request = Request(url, headers={"User-Agent": "Atlas-Alpha-V2-Paper/1.0", "Cache-Control": "no-cache"})
    with urlopen(request, timeout=20) as response:
        body = response.read(limit + 1)
    require(len(body) <= limit, "Downloaded input exceeds its size limit")
    return body


def producer_head() -> str:
    target = "refs/heads/" + SOURCE_BRANCH
    try:
        # Git transport resolves the same live ref without using the runner's
        # shared anonymous REST quota. The value pins both subsequent downloads.
        output = subprocess.check_output(
            ["git", "-c", "credential.interactive=false", "ls-remote", "--exit-code", "--refs",
             f"https://github.com/{REPOSITORY}.git", target],
            timeout=20, text=True, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        url = f"https://api.github.com/repos/{REPOSITORY}/git/ref/heads/{SOURCE_BRANCH}"
        ref = json.loads(fetch(url, 80_000))
        require(ref["object"]["type"] == "commit", "Unexpected producer branch reference")
        commit, resolved = ref["object"]["sha"], ref["ref"]
    else:
        rows = output.splitlines()
        require(len(rows) == 1, "Unexpected producer branch reference")
        commit, _, resolved = rows[0].partition("\t")
    require(resolved == target and isinstance(commit, str) and
            len(commit) == 40 and all(c in "0123456789abcdef" for c in commit), "Unexpected producer branch reference")
    return commit


def get_shared(root: Path, day: date) -> tuple[str, Path, Path, datetime, str]:
    commit = producer_head()
    base = f"https://raw.githubusercontent.com/{REPOSITORY}/{commit}/{SOURCE_DIR}/"
    status_path = root / "latest_status.json"
    status_path.write_bytes(fetch(base + status_path.name, 2_000_000))
    status, _ = read_document(status_path)
    require(status.get("decision_session") == day.isoformat(), "Confidence70 has not published the expected session")
    bundle_meta = object_value(status.get("shared_input"), "Confidence70 shared input")
    roster = normalized_sha(status.get("universe_transition_audit", {}).get("active_roster_sha256"), "Producer roster")
    require(bundle_meta.get("path") == "shared_inputs/latest.zip", "Confidence70 has not published a supported archive")
    bundle = root / "latest.zip"
    bundle.write_bytes(fetch(base + "shared_inputs/latest.zip", 32_000_000))
    return commit, status_path, bundle, utc_now(), roster


def evidence_urls(name: str, day: date) -> list[str]:
    if name == "NSE_CM":
        path = f"/content/cm/BhavCopy_NSE_CM_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"
        return [f"https://{host}{path}" for host in ("archives.nseindia.com", "nsearchives.nseindia.com")]
    start = int(pd.Timestamp(day - timedelta(days=800), tz="UTC").timestamp())
    end = int(pd.Timestamp(day + timedelta(days=1), tz="UTC").timestamp())
    path = f"/v8/finance/chart/{name}?interval=1d&period1={start}&period2={end}"
    return [f"https://{host}{path}" for host in ("query2.finance.yahoo.com", "query1.finance.yahoo.com")]


def collect_evidence(root: Path, day: date, required: list[str]):
    files = {}
    manifest = root / "evidence.json"
    for name in required:
        for url in evidence_urls(name, day):
            try:
                path = root / (name + (".zip" if name == "NSE_CM" else ".json"))
                path.write_bytes(fetch(url, 12_000_000))
                observed = utc_now()
                descriptor = {"path": path.name, "url": url, "sha256": file_sha256(path),
                              "observed_at_utc": observed.isoformat()}
                manifest.write_text(json.dumps({"schema": 1, "session": day.isoformat(), "files": {name: descriptor}}))
                load_research_inputs(manifest, day, observed)
                files[name] = descriptor
                break
            except INPUT_ERRORS:
                continue
        else:
            raise ValueError(f"{name} closing evidence unavailable from configured providers")
    manifest.write_text(json.dumps({"schema": 1, "session": day.isoformat(), "files": files}))
    return load_research_inputs(manifest, day, utc_now())


def describe_ranking(ranking: pd.DataFrame, bundle: Path, trends: dict[str, dict]) -> list[dict]:
    with ZipFile(bundle) as archive:
        vintage = json.loads(archive.read("manifest.json"))["vintages"][-1]
    metadata = {entry["symbol"]: (entry, region) for region, group in zip(("us", "world"), vintage[3:5])
                for entry in group}
    require(len(metadata) == len(ranking) and set(metadata) == set(ranking.index),
            "Ranked instruments differ from the shared roster")
    rows = []
    for symbol, values in ranking.iterrows():
        company, region = metadata[symbol]
        rank = values["rank"]
        rows.append({
            "symbol": symbol,
            "name": company.get("company_name", ""),
            "country": company.get("country", ""),
            "sector": company.get("sector", ""),
            "currency": company.get("currency", ""),
            "region": region,
            "rank": int(rank) if pd.notna(rank) else None,
            "score": float(values["score"]) if pd.notna(rank) else None,
            "momentum_percentile": float(values["momentum_percentile"]) if pd.notna(values["momentum_percentile"]) else None,
            "huber_percentile": float(values["huber_percentile"]) if pd.notna(values["huber_percentile"]) else None,
        })
        if symbol in trends:
            rows[-1]["trend"] = trends[symbol]
    return rows


def calculate_signal(day: date) -> dict:
    with tempfile.TemporaryDirectory(prefix="atlas-alpha-live-") as directory:
        root = Path(directory)
        commit, status, bundle, observed, roster = get_shared(root, day)
        checks = audit_shared(status, bundle, day, observed, utc_now(), roster)
        blockers = checks["blockers"]
        required = list(blockers.get("missing_benchmark_symbols", []))
        require("SPY" not in required, "SPY is missing from the shared archive")
        if blockers.get("unverified_calendar_symbols"):
            required.append("NSE_CM")
        if set(blockers) - {"missing_benchmark_symbols", "unverified_calendar_symbols"}:
            raise ValueError("Shared input blocked: " + json.dumps(blockers, sort_keys=True))
        evidence = collect_evidence(root, day, required) if required else None
        cutoff = utc_now()
        checks = audit_shared(status, bundle, day, observed, cutoff, roster, evidence)
        require(not checks["blockers"], "Shared input blocked: " + json.dumps(checks["blockers"], sort_keys=True))
        ranking = rank_shared(status, bundle, day, observed, evidence, checks["nse_closes_confirmed"])
        trends = recent_market_trends(status, bundle, day, observed, checks["nse_closes_confirmed"])
        eligible = ranking.loc[ranking["rank"].notna()]
        require(len(eligible) >= 10, "Fewer than ten securities are rankable")
        published = utc_now()
        require(closed_session(published) == day, "A more recent US session closed while inputs were being acquired")
        top = [{"symbol": symbol, "rank": int(row["rank"]), "score": float(row["score"])}
               for symbol, row in eligible.head(10).iterrows()]
        return {"session": day.isoformat(), "cutoff_utc": cutoff.isoformat(), "computed_at_utc": published.isoformat(),
                "producer_commit": commit, "archive_sha256": checks["archive_sha256"], "roster_sha256": checks["roster_sha256"],
                "active_count": len(ranking), "eligible_count": len(eligible), "top": top,
                "ranking": describe_ranking(ranking, bundle, trends),
                "confirmed_nse_count": len(checks["nse_closes_confirmed"]), "evidence": checks["research_evidence"]}


def save(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    Path(stream.name).replace(path)


def complete_existing_signal(day: date, frozen: dict, previous: dict | None) -> dict:
    if "ranking" in frozen:
        return frozen
    identity = ("session", "archive_sha256", "roster_sha256", "active_count", "eligible_count", "top")
    if previous and "ranking" in previous and all(previous[key] == frozen[key] for key in identity):
        return previous
    try:
        current = calculate_signal(day)
        require(all(current[key] == frozen[key] for key in identity), "Recalculated ranking differs from the frozen signal")
        return {**frozen, "ranking": current["ranking"], "ranking_verified_at_utc": current["computed_at_utc"],
                "ranking_evidence": current["evidence"]}
    except INPUT_ERRORS:
        return frozen


def observe(directory: Path, instant: datetime, *, publish: bool = True) -> dict:
    day = closed_session(instant)
    latest = directory / "latest.json"
    previous, _ = read_document(latest) if latest.exists() else ({}, "")
    simulation = previous.get("simulation")
    if simulation and day < date.fromisoformat(simulation["first_decision_session"]):
        return previous
    require(previous.get("requested_session", "") <= day.isoformat(), "Refusing to rewind the observed session")
    archived = directory / "signals" / f"{day}.json"
    if archived.exists():
        signal, _ = read_document(archived)
        signal = complete_existing_signal(day, signal, previous.get("signal"))
    else:
        try:
            signal = calculate_signal(day)
        except INPUT_ERRORS as error:
            report = {"schema": 1, "engine": ENGINE, "status": "WAITING_FOR_INPUT", "requested_session": day.isoformat(),
                      "reason": str(error), "signal": previous.get("signal"), "real_money_authorized": False,
                      "portfolio": {"cash_eur": 10000, "orders_total": 0, "positions_count": 0}}
            if simulation:
                report["simulation"] = simulation
            if publish and report != previous:
                save(latest, report)
            return report
        save(archived, signal)
    report = {"schema": 1, "engine": ENGINE, "status": "OBSERVING_SIGNALS", "requested_session": day.isoformat(),
              "signal": signal, "real_money_authorized": False,
              "portfolio": {"cash_eur": 10000, "orders_total": 0, "positions_count": 0}}
    if simulation:
        report["simulation"] = simulation
    if publish and report != previous:
        save(latest, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("alpha_v2_live"))
    args = parser.parse_args()
    from .paper_runner import run_paper

    report = run_paper(args.output, utc_now())
    print(json.dumps({key: report[key] for key in ("status", "requested_session", "portfolio")}))
    if report.get("reason"):
        print(report["reason"])


if __name__ == "__main__":
    main()
