"""Import original shared inputs losslessly via their existing decoder."""
from datetime import date
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .store import digest, utc

ENGINES = (
    "confidence70", "hybrid_v66", "top5_mom10", "ensemble40",
    "robust_allocation", "global_predictive_alpha_v2", "etf_pac_v23_original",
)
MAX_BUNDLE = 90 * 1024 * 1024
MAX_EXPANDED = 768 * 1024 * 1024


def ingest(store, forward, descriptor, session, roster_sha256, legacy):
    """Use a pinned trusted shared_inputs module and independently supplied expectations."""
    session = date.fromisoformat(session).isoformat()
    source = Path(forward) / legacy.RELATIVE_PATH
    with source.open("rb") as stream:
        bundle = stream.read(MAX_BUNDLE + 1)
    if len(bundle) > MAX_BUNDLE or digest(bundle) != descriptor["sha256"]:
        raise ValueError("Invalid source size or digest")
    with ZipFile(io.BytesIO(bundle)) as archive:
        members = archive.infolist()
        if len(members) != len({entry.filename for entry in members}):
            raise ValueError("Duplicate archive member")
        if sum(entry.file_size for entry in members) > MAX_EXPANDED:
            raise ValueError("Expanded input exceeds limit")
        original = json.loads(archive.read("manifest.json"))
        hashes = {
            symbol: digest(archive.read(f"frames/{index}.json"))
            for index, symbol in enumerate(original["frame_symbols"])
        }
        hashes["cash_rate"] = digest(archive.read("cash_rate.json"))
    with TemporaryDirectory() as work:
        path = Path(work) / legacy.RELATIVE_PATH
        path.parent.mkdir(parents=True)
        path.write_bytes(bundle)
        legacy.load(work, descriptor, session, roster_sha256)
    recorded_at = utc(original["recorded_at_utc"])
    manifest = {
        "schema_version": 2,
        "mode": "SHADOW",
        "session": session,
        "legacy_sha256": digest(bundle),
        "universe_sha256": roster_sha256,
        "universe_version": original["roster_recorded_date"],
        "source_recorded_at": recorded_at,
        "series_sha256": hashes,
        "sources": ["legacy_shared_inputs"],
        "coverage": {"imported_series": len(hashes) - 1, "required_series": None},
        "calendar_state": "CALENDAR_UNVERIFIED",
        "fx_state": "UNVERIFIED",
        "macro_state": "UNVERIFIED",
        "fallbacks": [],
        "state": "EXECUTION_BLOCKED",
        "engines": {name: "REQUIREMENTS_UNVERIFIED" for name in ENGINES},
    }
    return store.publish(bundle, manifest)
