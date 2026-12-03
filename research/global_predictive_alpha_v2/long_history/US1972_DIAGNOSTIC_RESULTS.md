# US 1972 diagnostic — completed 2026-12-03

Run: https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/47100867199
Executed commit: 15563c998aaf4b2318c33b994ad0ef98f003f52a
Artifact: 15716420459 (ZIP SHA256 4bfba6fda4585399e854ce1392c0a423ab96371f0ffdb456bb6b69a21b5aaaff; GitHub retention expires 2027-01-02).
Downloaded and inspected manifest and 56 result rows. Status COMPLETED_DIAGNOSTIC_NOT_CERTIFIED. All four expected snapshot hashes passed. 14,099 calendar sessions including warmup; 1,722 historical labels; mean/min active observed price coverage 99.9633%/99.0%. Not independent certification.

Full 1972-01-03–2025-11-28, rounded:
| Model | Net CAGR % | Max DD % | Final USD | Missing execution attempts | Writeoffs |
|---|---:|---:|---:|---:|---:|
| Passive US | 10.3330 | -54.2613 | 2004186.86 | 0 | 0 |
| Original fill H30 | 2.4422 | -79.6160 | 36713.97 | 751 | 47 |
| Original fill H50 | 3.8416 | -74.8820 | 76288.80 | 662 | 41 |
| Original fill H70 | 4.4911 | -70.7466 | 106766.79 | 493 | 29 |
| Strict observed H30 | 2.7414 | -79.9811 | 42965.70 | 721 | 44 |
| Strict observed H50 | 3.8149 | -80.8109 | 75240.21 | 646 | 39 |
| Strict observed H70 | 5.3324 | -70.7035 | 164493.01 | 466 | 27 |

H50 original-fill reset windows:
| Window | Alpha CAGR % | Alpha DD % | Passive CAGR % | Passive DD % | Missing attempts | Writeoffs |
|---|---:|---:|---:|---:|---:|---:|
| 1972–1981 | 5.54 | -43.80 | 5.49 | -46.16 | 92 | 9 |
| 1982–1999 | 9.03 | -73.30 | 15.69 | -29.88 | 439 | 25 |
| 1987–1988 | -13.38 | -49.06 | 6.12 | -28.41 | 70 | 4 |
| 2000–2002 | -16.57 | -57.88 | -14.63 | -48.52 | 32 | 1 |
| 2003–2007 | 7.64 | -44.86 | 9.85 | -13.13 | 60 | 3 |
| 2008–2011 | -17.79 | -68.08 | -0.83 | -51.29 | 0 | 0 |
| 2012–2025 | 5.17 | -49.41 | 12.35 | -30.60 | 16 | 1 |

Critical: original kernel writes off stale holdings after >20 sessions, even without a verified terminal event. Missing counts are attempts, not distinct trades. Need a security-level exit/terminal proceeds ledger, including suspensions and cash/stock mergers, before accepting full-period performance. Observed-only H50 GFC results are identical to original-fill H50, with zero flagged attempts or writeoffs; this is a stronger negative warning, not certified data quality. H70 overlap with both modes also has zero flags: CAGR 6.0280% vs passive 12.3465%, DD -45.0036% vs -30.5953%. Overall cannot infer universe-only causal effect: benchmark, currency, membership and vintage differ from original Atlas. No tuning or promotion based on these results. No changes to PAPER. This file is a rounded transcription from the downloaded artifact, not a byte-identical result export.
