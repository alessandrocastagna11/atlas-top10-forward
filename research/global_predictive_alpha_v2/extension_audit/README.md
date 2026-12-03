# Historical extension audit — 2026-12-03

RESEARCH ONLY. Local run complete: 60 exploratory equity runs + six passive benchmark runs + two original-universe full-history checks. Original parity: 3478 daily NAV, 604 orders, EUR 68686.75567370452. Exact recovered panel permits extension from 2025-11-28 to 2025-12-10: CAGR 15.284%, DD -30.313%, 604 orders, EUR 71761.409. No 2026 equity panel available.

## Pre-2012 is a DIFFERENT universe
Source: https://github.com/lawcal/sp500-components-history/blob/580c2b76e6f0d11db7788f3dae960fd76854d0b3/data/components_history.csv
Intersect historical S&P membership with existing 197 USA price columns. Conservative start=max(date_added,created_at,2007-03-05); end=min(date_removed,2012-01-03), exclusive. Excluded AGN CB CEG GM DD KMI RTX GOOG GOOGL because identity/corporate-action ambiguity. 145 unique names, 129–145 eligible membership counts in 2008–2011. These are not full S&P500, not Atlas100plus200, not survivorship-bias-free: existing price panel selected from later Atlas universes, missing firms, reconstructed historical membership and unverified ticker identity. First decision with >=10 finite scores 2008-02-14. Retain original 252-session Huber and 6/12-month momentum and execution/accounting. Market tilt not tested because no global sleeve before 2012. Passive benchmark same adjusted EUR SPY from seed, one buy/one liquidation, daily stamp proxy and end tax. No stitching across universes. No promotion or optimization. Windows overlap, no independent validation.

## Main results (rounded)
2008-01-02 to 2011-12-30: original -3.3716% CAGR / -50.5407% DD / EUR 8720.50; SPY +1.1326% / -44.1280% / EUR 10459.84. 3/10 positive; 2/10 beat SPY; 0/10 improve DD. From May 2008 (warmup complete), original -6.170% CAGR, -52.005% DD versus SPY +2.713%, -40.406%. All five longer start-date original comparisons underperform SPY. These are warning signals, not certified out-of-sample results.

Local raw results and coverage not uploaded. SHA256 results 327ae229269808a725003bbce70822fec4303106c4f724eda201bdc24ff636de; coverage 48e251d6aeb2964d4895c30a9d06edb7c2131f732bed9b4bce14c99c63cf2b8b. Private seed not uploaded. No PAPER modification. GitHub execution not verified.

Run:
```sh
python research/global_predictive_alpha_v2/extension_audit/run_extension.py --seed /private/Atlas_V2_Replay_Seed.npz --baseline-dir research/global_predictive_alpha_v2/recovered --reference-nav /private/replay/nav.csv --membership research/global_predictive_alpha_v2/extension_audit/membership_groups.csv --out /private/extension_audit
```
