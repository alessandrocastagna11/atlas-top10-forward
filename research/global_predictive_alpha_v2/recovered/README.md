# Recovered Atlas Global Predictive Alpha V2 — baseline for Codex

Status: **LOCAL REPLAY VERIFIED; EXACT REDUCED SEED NOW INCLUDED IN GIT; CI REPLAY REQUIRED.** Research only. No PAPER activation, no live changes.

This directory contains the exact recovered standalone source files from the 2 December 2026 ChatGPT replay, not the byte-identical lost temporary files. The original source SHA-256 values are in RECOVERY_MANIFEST.json; compare these before editing. The result was reproduced locally on the full regenerated panel and on a reduced seed, with all 3,478 NAV values, all four window metrics and 604 orders in the full window identical. Reference comparison.csv is the actual recovered four-window output. The original NAV CSV and historical comparison/sensitivity evidence are now also in reference/.

## Start here (Codex)

- Read replay_v2.py, prepare.py, config_free.json and RECOVERY_MANIFEST.json.
- Keep the pre-existing preflight in the parent directory. Do not overwrite or refactor the frozen baseline; use separate challenger files.
- Historic study: 10 holdings, no broad market protection, no monthly order cap, 252-session Huber, 10 consecutive ranks worse than 25 to exit, target Top10 entries, concentration trim above 25% toward 20%. The final score is 0.5 * percentile(Huber T) + 0.5 * percentile(mean(raw 12-1 and 6-1 momentum)). The percentile of the average raw momentum is NOT the average of two percentiles. Huber uses a EUR 60/30/10 SPY/EFA/EEM benchmark, four robust reweights after OLS, minimum 200 valid and 150 effective observations. Entry uses the previous session ranking, execution at the next observed adjusted close with finite raw quote, same-close sizing approximation. Fractional total-return units and simplified taxes, fees, levy; no cash yield. See code for exact rules. config_free.json documents the hardcoded original config; it is not read by the runner.
- Historic membership is USA100 + worldwide Global200, deduplicated (~216 active companies, 481 symbols across all dates). Do not confuse it with the live USA100 + non-USA200 roster.
- Before a PAPER proposal, audit execution timing, identifiers, corporate actions, FX, taxes and missing prices. Perform a genuine parameter sensitivity study around risk=free and use independent forward data. Report mismatches rather than optimize them away.

## Reproduce directly from GitHub (no private attachment needed)

Use Python 3.13.5 and requirements.txt. The exact 18,281,775-byte reduced seed is checked in as 47 binary parts; seed_chunks.json identifies every part and the original complete SHA-256. It contains actual adjusted EUR prices, frozen Huber values, membership masks, benchmark values and quote-validity flags. No replacement data are downloaded. The raw quote magnitudes and original source archives are not included; their independent audit is separate.

From repository root:

    python -m pip install -r research/global_predictive_alpha_v2/recovered/requirements.txt
    python research/global_predictive_alpha_v2/recovered/run_frozen_replay.py

The command assembles and verifies the exact seed, verifies the baseline hashes, hydrates the panel, runs risk=free for all four windows, and checks both result CSV hashes against the archived outputs. Results go in recovered/replay_check/results. GitHub Actions executes the same procedure in the existing research workflow. No PAPER or live operation is involved.

For a separate sensitivity run use replay_v2.py with --all-configs, the reconstructed reduced_panel.npz and a separate output directory. Do not equate this with a new independent out-of-sample study.

For the full original panel, use replay_v2.py --panel /private/path/frozen_panel.npz instead. Verify its SHA-256 in RECOVERY_MANIFEST.json.

Optional full source regeneration, only from trusted original archives (legacy pickle loading is executable; do not use untrusted ZIPs):

    python prepare.py --inputs /private/source_archives --out /private/path/frozen_panel.npz

The original four source archive hashes are recorded in input_hashes.json. The raw source archives remain outside this public repository; their independent audit requires authorized access. The reduced seed is not byte-identical to the full panel, but local hydration and replay produced identical output CSV SHA-256 hashes. Independent runner differences in floating-point serialization should be investigated and not silently accepted as byte parity.

Optional --all-configs replays the original grid. Only risk=free (four windows) has been newly verified. Most of the sensitivity grid was centered around a progressive risk regime, not the free version.

## Audit limitations

Recovered source and local numerical parity do not prove financial validity or generalization. Global membership is reconstructed, FX partially approximate, identifier mapping and delisting settlements incomplete. US-calendar alignment omits some local sessions. Adjusted total-return prices are not actual fills; taxes and bollo simplified, levy may haircut units, no distinct dividend withholding. Recent 2021–2025 CAGR was 6.17%; most excess performance was concentrated in 2017–2020. The published derived replay seed is limited to the data required to verify the requested historical replay; raw source archives remain unpublished. Preserve all existing live branches, workflows, positions and report schedules. No brokerage credentials and no real-money operations.
