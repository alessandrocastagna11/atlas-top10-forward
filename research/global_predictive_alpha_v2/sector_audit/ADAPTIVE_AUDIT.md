# Adaptive sector admission audit — 2026-12-03

RESEARCH ONLY. Local run: 6 new variants × 496 overlapping matched windows = 2,976 new rolling simulations; 36 additional full/subperiod runs (including 12 fixed controls). Baseline 3,478 NAV points matched the archived reference within 7.276e-12 EUR; 604 orders. Truncation checks passed for both correlation windows.

The rule takes median pairwise Pearson correlation of daily log EUR adjusted-price returns among the five highest raw-score eligible members of each sector (at least three members). A pair requires two thirds of the lookback with jointly observed consecutive prices, and all pairs must be valid; otherwise limit=3. Correlation coverage across sector/date observations: 96.03% for 63 and 96.46% for 126. Use previous decision row d=i-1, no forced sales when cap shrinks, no changes to top-ups or exit ranks. Admission cap is not a hard weight cap. Calendar alignment and other historical limitations remain.

Threshold pairs: .35/.60, .50/.75, .65/.85. Below low => 5 names, at/above high => 3, otherwise 4. Thresholds not optimized further. Fixed controls come from preceding local rolling study. Windows overlap; selection is in-sample, not OOS. Horizon 0 ends 2025-11-28 with at least five years remaining.

## Reproduce
Install frozen recovered requirements and obtain the private seed and original sector archives. Run preceding rolling audit to generate its raw rolling_results.csv, then:
```sh
python research/global_predictive_alpha_v2/sector_audit/run_adaptive_audit.py --baseline-dir research/global_predictive_alpha_v2/recovered --seed /private/Atlas_V2_Replay_Seed.npz --usa /private/H4_CANONICAL_R1_TOP100_PIT_2026-09-12.zip --global-archive /private/UPLOAD_TO_CHATGPT.zip --fixed-results /private/rolling_sector/rolling_results.csv --out /private/adaptive_sector
```
Optional --reference-nav points at original replay/nav.csv. Published runner is a transcription with explicit optional reference path and an extra code substitution assertion; it has not been run on GitHub. Rounded output tables transcribed from local results; private seed and raw per-window results are not uploaded.
Local raw hashes:
- runner: 4f8fb2bf0ca54cc1dd5f2fd55ad7c22b37d46d349444edbf095ca9225b58d03f
- full.csv: cc87ef9db995ed881432c738d7767fa82938583f4e239a6b4b69df929a6e86f4
- rolling_results.csv: bc539ad62e9188a585429f012f240f16127e99682367048a60e32f9a478183eb
- summary.csv: 445e950511ab7f0c9c4ee447acacca26a8728fe5b0245d0f177f9e378d2201e1

Conclusion: 63-session .35/.60 candidate preserves CAGR and has positive paired median CAGR deltas at 1/3/5 years. Full-period drawdown slightly worsens; median paired 5-year DD improvement only 0.033 pp. 2021–2025 CAGR 5.98% is below original 6.17% and fixed max3 7.44%. Max3 fixed remains stronger concentration protection. No promotion, no live or PAPER modifications. Codex may audit this challenger without changing the baseline.
