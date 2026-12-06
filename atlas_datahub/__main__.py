"""Read verified status or ingest a legacy bundle into an isolated SQLite file."""
import argparse
import asyncio
import importlib
import json
from pathlib import Path

from .shadow import ingest
from .store import Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status")
    status.add_argument("sha256")
    load = commands.add_parser("ingest")
    load.add_argument("--forward", required=True)
    load.add_argument("--descriptor", required=True, type=Path)
    load.add_argument("--session", required=True)
    load.add_argument("--roster-sha256", required=True)
    acquire = commands.add_parser("capture-yahoo")
    acquire.add_argument("--plan", required=True, type=Path)
    macro = commands.add_parser("capture-pac-macro")
    macro.add_argument("--session", required=True)
    macro.add_argument("--config", required=True, type=Path)
    archive = commands.add_parser("import-pac-macro-archive")
    archive.add_argument("--archive", required=True, type=Path)
    archive.add_argument("--as-of", required=True)
    args = parser.parse_args()
    store = Store(args.db)
    if args.command == "import-pac-macro-archive":
        from .macro_archive import ingest_archive
        print(json.dumps(ingest_archive(store, args.archive, args.as_of), sort_keys=True, indent=2))
        return
    if args.command == "status":
        key = args.sha256
    elif args.command == "capture-yahoo":
        from .calendars import ExchangeCalendars
        from .native import capture
        from .yahoo import Yahoo

        plan = json.loads(args.plan.read_text())
        normalize = importlib.import_module("market_sessions").normalize_currency
        key = asyncio.run(capture(
            store, Yahoo(plan["listings"], normalize), ExchangeCalendars(), plan,
        ))
    elif args.command == "capture-pac-macro":
        from .macro import capture_original

        pac = importlib.import_module("atlas_v23_live")
        key = capture_original(store, pac, json.loads(args.config.read_text()), args.session)
    else:
        key = ingest(
            store, args.forward, json.loads(args.descriptor.read_text()), args.session,
            args.roster_sha256, importlib.import_module("shared_inputs"),
        )
    print(json.dumps(store.status(key), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
