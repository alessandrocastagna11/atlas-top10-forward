# Alpha V2 sector concentration audit (2026-12-03)
Research only. 7 configurations x 4 independent starting windows = 28 local simulations. No PAPER modification. Original dates, pricing, membership, Huber, momentum, ordinary exits, fees, fiscal assumptions retained. Baseline full 3478 NAV values matched archived CSV within 7.3e-12 EUR, 604 orders. Results CSV is a rounded transcription of local results, not raw runtime artifact.
- Name limit blocks new names once sector is full; looks further down raw ranking to replace blocked candidates; raw rank exit remains >25 for 10 sessions. No forced sales for name caps.
- Combined version also limits purchase/top-up sector value to 30/40/50% of total gross NAV; trims above target +5 percentage points subject to current quote and minimum EUR100 trim. Not a strict hard weight cap; market moves may exceed target.
- Static sector mapping: 197 US symbols from sector_mapping.csv (GICS), 284 worldwide issuer keys from marketcap_text in annual global membership (all 11 categories, stable in frozen data). These are not verified time-vintage classifications. USA codes harmonized to 11 categories. Coverage 481/481. Historical universe differs from live 300.
- All windows restart in cash at EUR10000; not independent prospective tests. No optimization based on dates, but choosing best variant is in-sample. Data, accounting and licensing caveats inherited from recovered baseline.
- Private seed and source archives NOT transferred to GitHub. Code is adapted from local tested script to accept CLI paths; this adaptation has not been run on GitHub.
Run from repo root:
```sh
python research/global_predictive_alpha_v2/sector_audit/run_sector_audit.py --seed /private/Atlas_V2_Replay_Seed.npz --usa /private/H4_CANONICAL_R1_TOP100_PIT_2026-09-12.zip --global-archive /private/UPLOAD_TO_CHATGPT.zip --out /private/results.csv
```
Recommended challenger for prospective verification: max3_names. No decision to promote. Weight cap variant is a separate risk trade-off.
