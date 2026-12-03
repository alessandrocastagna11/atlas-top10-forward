# Two-factor sector Huber audit — 2026-12-03
RESEARCH ONLY — negative result. Do not promote.
Local execution on the recovered seed: 3478 baseline NAV points checked against archived daily reference within 1e-7 EUR, 604 orders, ending 68686.75567370452 EUR. 15 full/subperiod runs plus 387 rolling simulations (129 quarterly-entry matched windows: 51 one-year, 43 three-year, 35 five-year).
Sector factor is the log of one plus the equal-weight arithmetic return of same-sector peers, excluding the subject, requiring five other names with consecutive observed raw closes and prior-session active membership. Stock regression uses the original five-session fill rule; global benchmark unchanged. Two regressors: market log return and sector minus market log return. 252 sessions, >=200 finite triples, five robust weighted fits, >=150 effective observations, intercept sandwich-style t-stat. If new statistic absent use original statistic before cross-sectional rank; measured coverage 93.4264%, or 98.7765% from Feb 2013. Prefix truncation checks passed on sector and Huber panels. Static sector labels not independently PIT-certified; dates still US grid; no claim of independent OOS.
Original 50% raw blended momentum + 50% Huber; hybrid 50/25/25; neutral 50% momentum + 50% two-factor Huber. No sector admission cap. Original execution, costs, tax, position sizing and rank exits retained. Full neutral CAGR 13.03%, DD -37.45%; hybrid 13.19%, DD -30.64%; baseline 14.96%, -30.31%. The result also remains negative from Feb 2013 (baseline 15.83%, hybrid 14.22%, neutral 13.92%). Quarterly rolling results are paired deltas; overlapping windows.
The tested local code is manually transcribed here; rounded output tables are not byte-identical raw results. GitHub execution not verified. Private inputs not uploaded.
Run:
```sh
python research/global_predictive_alpha_v2/sector_audit/run_sector_huber.py --baseline-dir research/global_predictive_alpha_v2/recovered --seed /private/Atlas_V2_Replay_Seed.npz --usa /private/H4_CANONICAL_R1_TOP100_PIT_2026-09-12.zip --global-archive /private/UPLOAD_TO_CHATGPT.zip --reference-nav /private/replay/nav.csv --out /private/huber_sector
```
Original local SHA-256:
- runner 5c1e42d8e129f920ed4b44c48ea5c868c76c8dcc6d2e7687d1b0d0c9388fc552
- full.csv 5e629806339fae9c3478e345902fadd40baa3bff576409bee71e7a4f91c1d604
- summary.csv e9d3350b03510fc995e4ce51a196beb5604f26e2989460afe18b01796e38792e
- rolling.csv 22c1b3c2772f55bfe165371cd229106c56bb19d75f2645c9c449e6454fb2b335
No changes to main, live or PAPER.
