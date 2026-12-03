# Matched-universe diagnostic — 2026-12-03

User requires uniform conditions across historical and original universe tests; universe differences are intentional.

## Original EUR benchmark, same frozen price panel

Full overlap 2012-02-01 to 2025-11-28, 3478 sessions, frozen original 50/50 Huber/momentum, same rank normalization, accounting, no calendar rotation. Original NAV parity <1e-7 EUR all 3478 values and 604 orders. Results:
| Universe | Median members | CAGR | MaxDD | Orders | Missing attempts | Writeoffs |
|---|---:|---:|---:|---:|---:|---:|
| USA100 | 99 | 11.3654 | -24.5734 | 456 | 0 | 0 |
| Global100 | 100 | 13.6331 | -24.2008 | 405 | 2 | 0 |
| Atlas100plus100 | 134 | 12.2696 | -27.7840 | 510 | 5 | 0 |
| Atlas100plus200 | 214 | 14.9583 | -30.3134 | 604 | 3 | 0 |

## Cross-source USD matched protocol

Recovered exact FF zip through run https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/47112849416 (artifact 15722647028). SHA256 matches historical 1972-run input 96c23b88e651cbfff3740a53f8225e59ee39893371e96385a1d8125ec2cd9c89. Trading date arrays match for 3478 evaluated sessions plus 252 preceding sessions. Passive reference recomputation matches historical artifact 15716420459 within 1e-7 on all three metrics. Original EUR prices converted to USD using frozen DEXUSEU benchmark archive, then Huber and momentum recomputed. Same extended kernel, 10 positions, 50/50, rank buffer 2.5, 10 confirms, 5-session signal fill, observed next close, identical fees, nominal USD tax/stamp simulation, no broad protection. Local execution completed four original universe runs, plus reused corresponding historical run and passive reference. Initial all-mode attempt hit local time limit; completed original-fill 50/50 only. Do not claim full sensitivity run. Code is adapted from local runner; GitHub execution of matched local script not verified.

| Universe | CAGR | MaxDD | Orders | Missing attempts | Writeoffs | Final USD |
|---|---:|---:|---:|---:|---:|---:|
| USA100 | 11.1796 | -25.7929 | 446 | 0 | 0 | 43273.7405 |
| Global100 | 15.0913 | -24.7455 | 386 | 1 | 0 | 69793.4708 |
| Atlas100plus100 | 12.4735 | -29.4829 | 500 | 3 | 0 | 50779.6822 |
| Atlas100plus200 | 12.4188 | -42.0659 | 582 | 1 | 0 | 50439.4311 |
| S&P500 PIT | 5.1690 | -49.4053 | 695 | 16 | 1 | 20070.7847 |
| FF US passive | 12.3465 | -30.5953 | 2 | 0 | 0 | 49992.4919 |

Important: original dataset and historical source still differ in vendor/vintage, identity and membership conventions, and the original international prices follow a US grid, not a fully synchronized execution-time audit. This does not isolate a causal universe-only effect across sources. Native universe comparisons better isolate roster effect. Same kernel still writes off stale holdings after 20 sessions without terminal-event verification. A common rule can be wrong for both; missing attempts/writeoffs must be reconciled, not concealed. No claim of certified alpha. Next: match securities and prices on overlap, audited delisting/merger proceeds with common kernel, same ranking IC and 3/5-year start-date windows. No PAPER modification.
