"""Reassemble the exact frozen historical replay seed from checked-in Git blobs."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parent
EXPECTED = "446b7ed02beec7a739e26bd82fd3819a2d8ce3712bf37de6cd321878bce31a20"
EXPECTED_SIZE = 18281775

def assemble(out: Path) -> Path:
    manifest = json.loads((ROOT / "seed_chunks.json").read_text())
    parts = manifest["parts"]
    if (manifest["schema"] != 1 or manifest["sha256"] != EXPECTED
            or manifest["bytes"] != EXPECTED_SIZE or len(parts) != 47):
        raise ValueError("Unexpected frozen-seed manifest")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    total = hashlib.sha256()
    size = 0
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as fp:
            temp = Path(fp.name)
            for i, part in enumerate(parts):
                expected_path = f"seed_parts/seed_{i:03d}.bin"
                if part["path"] != expected_path:
                    raise ValueError("Unexpected chunk path or order")
                data = (ROOT / expected_path).read_bytes()
                if len(data) != part["bytes"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
                    raise ValueError(f"Corrupt frozen chunk: {expected_path}")
                git_sha = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
                if git_sha != part["git_sha1"]:
                    raise ValueError(f"Git blob mismatch: {expected_path}")
                fp.write(data)
                size += len(data)
                total.update(data)
        if size != EXPECTED_SIZE or total.hexdigest() != EXPECTED:
            raise ValueError("Assembled frozen seed differs from the original")
        temp.replace(out)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()
    print(json.dumps({"status":"FROZEN_SEED_SHA256_VERIFIED","bytes":size,"sha256":total.hexdigest(),"parts":len(parts),"path":str(out)}))
    return out

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "replay_check" / "Atlas_V2_Replay_Seed.npz")
    assemble(p.parse_args().out)
