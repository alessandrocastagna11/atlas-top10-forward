"""Single-command research replay, offline after installing the pinned runtime."""
from __future__ import annotations
import argparse
from pathlib import Path
import subprocess
import sys
from assemble_seed import assemble, ROOT

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "replay_check")
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    seed = assemble(out / "Atlas_V2_Replay_Seed.npz")
    panel = out / "reduced_panel.npz"
    results = out / "results"
    subprocess.run([sys.executable, "-m", "research.global_predictive_alpha_v2.recovered_audit",
                    "baseline", "--seed", str(seed)], cwd=ROOT.parents[2], check=True)
    subprocess.run([sys.executable, str(ROOT / "hydrate_seed.py"), "--seed", str(seed),
                    "--out", str(panel)], check=True)
    subprocess.run([sys.executable, str(ROOT / "replay_v2.py"), "--panel", str(panel),
                    "--out", str(results)], check=True)
    subprocess.run([sys.executable, str(ROOT / "verify_recovered.py"), "--replay", str(results)], check=True)
if __name__ == "__main__":
    main()
