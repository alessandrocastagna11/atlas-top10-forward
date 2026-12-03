# Rolling start-date audit — 2026-12-03

Local execution completed: 496 matched windows × 5 configurations = 2,480 simulations. Each starts in cash with EUR 10,000 and uses the frozen recovered Alpha V2 inputs. Baseline 3,478 NAV points matched the archived reference within 7.3e-12 EUR; 604 orders. Monthly start dates are mapped to first available session; horizon 0 means through 2025-11-28 with at least five years remaining. Overlapping windows are dependent and do not constitute independent out-of-sample observations.

The rolling runner in this commit is an adaptation of the locally executed script, reusing the existing sector kernel; it has not been executed on GitHub. It preserves the same trading rules. The summary is rounded to six decimals from the actual local output. Full local rolling_results.csv SHA-256: c18f00b320bad54e3c41f31056cf6fb22c568a07283e59aaba7165fd63fb4a40. Local exact summary.csv SHA-256: e04c6d29d0267477ad9dd1b725f9882b31f68f1a46eeb76aa759c28e7898634d. Neither the full private price dataset nor raw per-window CSV is uploaded here.

```sh
python research/global_predictive_alpha_v2/sector_audit/run_rolling_audit.py --seed /private/Atlas_V2_Replay_Seed.npz --usa /private/H4_CANONICAL_R1_TOP100_PIT_2026-09-12.zip --global-archive /private/UPLOAD_TO_CHATGPT.zip --out /private/rolling_sector
```

Add --reference-nav /private/replay/nav.csv to check every daily NAV against the original. See the parent sector audit for data provenance and limitations. Delta values are matched-window differences, not differences of unconditional medians. A positive delta_dd is an improvement (less negative). The 30% weight cap is a purchase cap with a 5 percentage point trim tolerance; it is not a hard weight ceiling. No live or PAPER change.

Conclusion: 5-name cap preserves CAGR best on long windows. 3-name cap improves drawdown more consistently and reduces concentration, but median paired 5-year CAGR drops 0.95 pp. A combined 30% capital cap costs substantially more. Do not select or promote a challenger solely based on this in-sample audit.
