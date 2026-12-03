"""Private, dated evidence for benchmark closes and NSE equity sessions."""
from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from .preflight import file_sha256, normalized_sha, object_value, read_document, require, timestamp

BENCHMARK = {"SPY": 0.6, "EFA": 0.3, "EEM": 0.1}


@dataclass
class ResearchInputs:
    benchmarks: dict[str, dict] = field(default_factory=dict)
    nse_closes: dict[str, Decimal] = field(default_factory=dict)
    sources: dict[str, dict] = field(default_factory=dict)


def benchmark_frame(path: Path, symbol: str, session: date, observed: datetime) -> dict:
    chart = json.loads(path.read_bytes())["chart"]
    require(chart.get("error") is None and len(chart.get("result") or []) == 1, f"{symbol}: invalid chart response")
    result = chart["result"][0]
    meta = result["meta"]
    require(meta.get("symbol") == symbol and meta.get("currency") == "USD" and meta.get("instrumentType") == "ETF" and
            meta.get("exchangeTimezoneName") == "America/New_York", f"{symbol}: unexpected instrument metadata")
    ny = ZoneInfo("America/New_York")
    dates = [datetime.fromtimestamp(value, ny).date() for value in result["timestamp"]]
    require(dates == sorted(set(dates)) and dates[-1:] == [session], f"{symbol}: missing, duplicate or future chart session")
    raw = result["indicators"]["quote"][0]["close"]
    adjusted = result["indicators"]["adjclose"][0]["adjclose"]
    require(len(raw) == len(adjusted) == len(dates), f"{symbol}: incomplete chart columns")
    require(all(isinstance(value, (int, float)) and math.isfinite(value) and value > 0
                for value in (raw[-1], adjusted[-1])), f"{symbol}: closing price is missing")
    return {
        "index": [day.isoformat() for day in dates],
        "columns": ["adj_close", "raw_close", "observed_at_utc", "quote_currency", "quote_unit_scale"],
        "rows": [[adj, close, observed.isoformat(), "USD", 1.0] for adj, close in zip(adjusted, raw)],
    }


def nse_eod(path: Path, session: date) -> dict[str, Decimal]:
    expected = f"BhavCopy_NSE_CM_0_0_0_{session:%Y%m%d}_F_0000.csv"
    closes = {}
    with ZipFile(path) as archive:
        require(archive.namelist() == [expected], "Unexpected NSE archive member")
        with io.TextIOWrapper(archive.open(expected), encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["SctySrs"] != "EQ":
                    continue
                require(row["TradDt"] == row["BizDt"] == session.isoformat() and
                        row["Sgmt"] == "CM" and row["Src"] == "NSE", "Incorrect NSE equity bulletin date or market")
                symbol = row["TckrSymb"] + ".NS"
                close = Decimal(row["ClsPric"])
                require(symbol not in closes and close.is_finite() and close > 0 and bool(row["ISIN"]),
                        f"{symbol}: ambiguous or invalid NSE closing price")
                closes[symbol] = close
    require(bool(closes), "NSE equity bulletin is empty")
    return closes


def load_research_inputs(manifest_path: Path | None, session: date, cutoff: datetime) -> ResearchInputs:
    if manifest_path is None:
        return ResearchInputs()
    document, _ = read_document(manifest_path)
    require(document.get("schema") == 1 and document.get("session") == session.isoformat(),
            "Unexpected research evidence session or format")
    result = ResearchInputs()
    files = object_value(document.get("files"), "Research evidence files")
    require(set(files) <= {"EFA", "EEM", "NSE_CM"}, "Unknown research evidence file type")
    root = manifest_path.parent.resolve()
    for name, value in files.items():
        descriptor = object_value(value, name)
        observed = timestamp(descriptor.get("observed_at_utc"), f"{name} observation")
        require(session <= observed.date() and observed <= cutoff, f"{name}: source not observed by the cutoff")
        path = (root / descriptor["path"]).resolve()
        require(path.is_relative_to(root) and path.is_file(), f"{name}: source file is missing or outside the evidence directory")
        digest = normalized_sha(descriptor.get("sha256"), name)
        require(file_sha256(path) == digest, f"{name}: source hash mismatch")
        url = urlparse(descriptor["url"])
        if name == "NSE_CM":
            filename = f"BhavCopy_NSE_CM_0_0_0_{session:%Y%m%d}_F_0000.csv.zip"
            require(url.scheme == "https" and url.netloc in {"archives.nseindia.com", "nsearchives.nseindia.com"} and
                    url.path == f"/content/cm/{filename}", "Unexpected source for NSE equity bulletin")
            result.nse_closes = nse_eod(path, session)
        else:
            require(url.scheme == "https" and url.netloc in {"query1.finance.yahoo.com", "query2.finance.yahoo.com"} and
                    url.path == f"/v8/finance/chart/{name}", f"{name}: unexpected benchmark source")
            # This input is an end-of-day close. Treat observations before the
            # regular New York close as incomplete even if a chart row exists.
            ny_observed = observed.astimezone(ZoneInfo("America/New_York"))
            require(ny_observed.date() > session or (ny_observed.date() == session and ny_observed.hour >= 16),
                    f"{name}: captured before the regular New York close")
            result.benchmarks[name] = benchmark_frame(path, name, session, observed)
        result.sources[name] = {"url": descriptor["url"], "sha256": digest, "observed_at_utc": observed.isoformat()}
    return result


def confirmed_nse_closes(archive: ZipFile, frames: list[str], symbols: set[str], evidence: ResearchInputs,
                         session: date, observed: datetime) -> set[str]:
    frame_numbers = {symbol: number for number, symbol in enumerate(frames)}
    confirmed = set()
    for symbol in symbols & evidence.nse_closes.keys():
        frame = json.loads(archive.read(f"frames/{frame_numbers[symbol]}.json"))
        if frame["index"][-1] != session.isoformat() + "T00:00:00":
            continue
        row = dict(zip(frame["columns"], frame["rows"][-1]))
        if (row["listing_exchange_vendor"] != "NSI" or row["quote_currency"] != "INR" or row["quote_unit_scale"] != 1
                or timestamp(row["observed_at_utc"], f"{symbol} observation") > observed):
            continue
        close = Decimal(str(row["raw_close"]))
        if close.is_finite() and round(close, 2) == evidence.nse_closes[symbol]:
            confirmed.add(symbol)
    return confirmed
