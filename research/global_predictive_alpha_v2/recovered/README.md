# Recovered Atlas Global Predictive Alpha V2 — baseline for Codex

Status: **LOCAL REPLAY VERIFIED; GITHUB REPLAY BLOCKED UNTIL AUTHORIZED FROZEN INPUT IS AVAILABLE.** Research only. No PAPER activation, no live changes.

This directory contains the exact recovered standalone source files from the 2 December 2026 ChatGPT replay, not the byte-identical lost temporary files. The original source SHA-256 values are in RECOVERY_MANIFEST.json; compare these before editing. The result was reproduced locally on the full regenerated panel and on a reduced seed, with all 3,478 NAV values, all four window metrics and 604 orders in the full window identical. Reference comparison.csv is the actual recovered four-window output. The SHA-256 of the entire original NAV CSV permits exact verification without publishing the daily curve.

## Start here (Codex)

- Read replay_v2.py, prepare.py, config_free.json and RECOVERY_MANIFEST.json.
- Keep the pre-existing preflight in the parent directory. Do not overwrite or refactor the frozen baseline; use separate challenger files.
- Historic study: 10 holdings, no broad market protection, no monthly order cap, 252-session Huber, 10 consecutive ranks worse than 25 to exit, target Top10 entries, concentration trim above 25% toward 20%. The final score is 0.5 * percentile(Huber T) + 0.5 * percentile(mean(raw 12-1 and 6-1 momentum)). The percentile of the average raw momentum is NOT the average of two percentiles. Huber uses a EUR 60/30/10 SPY/EFA/EEM benchmark, four robust reweights after OLS, minimum 200 valid and 150 effective observations. Entry uses the previous session ranking, execution at the next observed adjusted close with finite raw quote, same-close sizing approximation. Fractional total-return units and simplified taxes, fees, levy; no cash yield. See code for exact rules. config_free.json documents the hardcoded original config; it is not read by the runner.
- Historic membership is USA100 + worldwide Global200, deduplicated (~216 active companies, 481 symbols across all dates). Do not confuse it with the live USA100 + non-USA200 roster.
- Before a PAPER proposal, audit execution timing, identifiers, corporate actions, FX, taxes and missing prices. Perform a genuine parameter sensitivity study around risk=free and use independent forward data. Report mismatches rather than optimize them away.

## Run locally with a private input

Use Python 3.13.5 and requirements.txt. Full original panel or the 18,281,775-byte reduced seed must be supplied by an authorized private source. Neither is in this public branch; no fake or replacement data should be used to claim parity. The reduced seed contains the actual adjusted EUR panel and frozen Huber values, and can recreate every array the baseline replay needs. Raw quote magnitudes are omitted, retaining only their finite mask; full source-level audit requires the original archives. The seed is for historical replay, not a data feed.

Commands from this directory:

    python -m pip install -r requirements.txt
    python hydrate_seed.py --seed /private/path/Atlas_V2_Replay_Seed.npz --out /private/path/reduced_panel.npz
    python replay_v2.py --panel /private/path/reduced_panel.npz --out replay_check
    python verify_recovered.py --replay replay_check

For the full original panel, use replay_v2.py --panel /private/path/frozen_panel.npz instead. Verify its SHA-256 in RECOVERY_MANIFEST.json.

Optional full source regeneration, only from trusted original archives (legacy pickle loading is executable; do not use untrusted ZIPs):

    python prepare.py --inputs /private/source_archives --out /private/path/frozen_panel.npz

The original four source archive hashes are recorded in input_hashes.json. Use an independently authorized data transfer channel, not the public Git repository. The reduced seed is not byte-identical to the full panel, but local hydration and replay produced identical output CSV SHA-256 hashes. Independent runner differences in floating-point serialization should be investigated and not silently accepted as byte parity.

Optional --all-configs replays the original grid. Only risk=free (four windows) has been newly verified. Most of the sensitivity grid was centered around a progressive risk regime, not the free version.

## Audit limitations

Recovered source and local numerical parity do not prove financial validity or generalization. Global membership is reconstructed, FX partially approximate, identifier mapping and delisting settlements incomplete. US-calendar alignment omits some local sessions. Adjusted total-return prices are not actual fills; taxes and bollo simplified, levy may haircut units, no distinct dividend withholding. Recent 2021–2025 CAGR was 6.17%; most excess performance was concentrated in 2017–2020. Do not publish market data with uncertain redistribution rights. Preserve all existing live branches, workflows, positions and report schedules. No brokerage credentials and no real-money operations.
