# Adaptive Market combination audit — 2026-12-03
Research only. Local runs completed on exact recovered seed. Baseline daily NAV parity within EUR 1e-7 across 3478 observations, 604 orders. Source-sleeve leadership and sector correlation prefix checks pass. Six configurations, 129 quarterly-start windows x 6 = 774 simulations and 390 monthly-start windows x 6 = 2340 simulations. Quarterly windows overlap monthly windows: do not count as independent. 30 full/subperiod runs per execution; identical full tables in both executions.
The combined configuration recomputes 63-session correlations using the new market-tilted ranking. Correlation thresholds .35/.60; fallback 3 when data insufficient; caps affect admissions only. Fixed controls 3 and 5. All other execution and accounting rules inherited. Source sleeves USA100 vs global complement, not certified geography. Static sector classification, US-grid and original dataset caveats remain. No PAPER modification.
Main conclusion: sleeve10_max3 highest full-period CAGR 15.3973%, DD -28.2485%, 611 orders vs baseline 14.9583%, -30.3134%, 604. Recent 2021–2025 9.8887%, -24.5809%. Monthly paired 5-year delta CAGR -0.7792 pp; DD +2.1272 pp, CAGR win 35.8491%, DD win 59.434%. Adaptive63 has better median paired 5-year CAGR (+0.4238 pp) but marginal median DD improvement. Combined adaptive variant loses -1.0734 pp median paired 5-year CAGR. No configuration meets all 15% CAGR / 25% DD / 4 monthly orders targets. No promotion without fresh OOS validation.
Published runner git blob exactly matches locally executed monthly runner (f686a9bd6e8b9813b1cb5eb3fb4b142993ecd6b0). SHA256 96bea5e18cf3a5f7a0a5827de7d55cbad5959a6448b047a221bf08c325bf577a. Quarterly run used same code before --frequency switch was added. Tables rounded to 4 decimals; raw local output hashes below. Private market data and raw per-window CSV not uploaded. GitHub run not yet performed.
- full.csv cf540696224ada17ef29febb3eeefa4051788dff390a296dad499619bf9caed3
- quarterly rolling.csv 658b6dc2b018eafa00bd57e803bf366737d3231801412632fdb76e0cb75dc852
- quarterly summary.csv 24060cc53cc8672d03dae6c0000d735dbcad33b63cb90721c649cef3394f716b
- monthly rolling.csv 73cd2a424a2045895bad75f55babc84f9172b30b44c3f34d6b4920564adaca59
- monthly summary.csv 312d7769e7911d71c3f8c3e457c184afb0d64148b42d28448089c42bc370cb65
Run:
```sh
python research/global_predictive_alpha_v2/sector_audit/run_combined.py --baseline-dir research/global_predictive_alpha_v2/recovered --seed /private/Atlas_V2_Replay_Seed.npz --usa /private/H4_CANONICAL_R1_TOP100_PIT_2026-09-12.zip --global-archive /private/UPLOAD_TO_CHATGPT.zip --reference-nav /private/replay/nav.csv --frequency MS --out /private/combined_monthly
```
For quarterly use --frequency QS and separate out path. Research evidence, not investment advice.
