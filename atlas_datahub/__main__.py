"""Read verified status or ingest a legacy bundle into an isolated SQLite file."""
import argparse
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
    args = parser.parse_args()
    store = Store(args.db)
    key = args.sha256 if args.command == "status" else ingest(
        store, args.forward, json.loads(args.descriptor.read_text()), args.session,
        args.roster_sha256, importlib.import_module("shared_inputs"),
    )
    print(json.dumps(store.status(key), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
