# Crisis overlay audit results — 2026-12-03
GitHub run 47124080513, executed commit 076ed82df5d966ac39056da0772c482e2b19ee9b, artifact 15731483885 SHA256 45347b549ac048d3bd217bab470a96b9a499652969209018d511cd809bb71db3, retention until 2027-01-02. Downloaded, inspected manifest and 191 result rows, 100% breadth valid on historical source. Parity vs last quote run 47122918162 (artifact 15730684777 SHA256 05b29287c08bdcfb657d6623b3b026a4040ce48e20ca36ad99c45c508cb2d383): all 36 matching rows identical CAGR, DD, orders, ending value. Same price/cap/benchmark hashes, all policies zero automatic writeoffs. All full runs unresolved_end=0 under assumed settlement, NOT actual terminal proceeds verified. No changes to ranking or PAPER. No parameter tuning in historical experiment. Test was designed after observing previous crisis results, not independent OOS.
## Full 1972-2024; 100% last quote recovery, nominal USD
| Universe | Policy | CAGR % | DD % | Orders |
|---|---|---:|---:|---:|
| Full | no_filter | 11.5950 | -66.2758 | 2485 |
| Full | sma200_half | 10.6506 | -56.0837 | 4054 |
| Full | sma200_cash | 9.4345 | -45.5545 | 4702 |
| Full | breadth_half | 10.0539 | -48.9739 | 4219 |
| Full | dual_half | 10.0898 | -43.1225 | 5324 |
| Top100 | no_filter | 10.3443 | -58.4810 | 1753 |
| Top100 | sma200_half | 9.1235 | -48.4401 | 3343 |
| Top100 | sma200_cash | 8.2486 | -33.9371 | 4270 |
| Top100 | breadth_half | 8.7316 | -53.5666 | 3508 |
| Top100 | dual_half | 8.1340 | -36.1232 | 4676 |
| Top200 | no_filter | 10.5094 | -63.9928 | 2275 |
| Top200 | sma200_half | 10.1197 | -41.5921 | 3792 |
| Top200 | sma200_cash | 8.8506 | -38.2689 | 4521 |
| Top200 | breadth_half | 10.0319 | -57.0864 | 3955 |
| Top200 | dual_half | 9.4454 | -36.5138 | 5084 |
| FF passive | passive | 10.1704 | -54.2613 | 2 |

80% recovery stress Top200 no_filter 9.6878/-66.4223, sma200_half 9.6772/-46.0597, orders 2274/3802. Top100 no_filter 9.8161/-61.3262, sma200_cash 7.8952/-33.9371. Full no_filter 10.4552/-67.7181, dual_half 8.9329/-50.0160. Robust risk reduction but not robust superiority in CAGR vs passive. Top100 reset window DDs 1973-74 no_filter/sma200_half/cash/dual/passive -39.58/-20.86/-7.96/-12.90/-48.33; 1987-88 -34.71/-33.42/-31.11/-25.96/-28.41; 2000-02 -55.22/-45.98/-24.87/-37.25/-48.52; 2008-11 -55.90/-33.31/-21.73/-19.78/-51.29; 2020 -29.86/-19.87/-10.59/-14.39/-33.50; 2022 -24.74/-18.69/-17.02/-19.55/-25.73. Top100 2008-11 no_filter/cash CAGR -10.3984/+0.62 rounded. These are reset windows, not slices of a continuous account.

## Continuous account risk attribution, original unfiltered last_quote_100
Daily net NAV returns vs reconstructed FF passive net NAV using exact FF zip (hash 96c23b88e651cbfff3740a53f8225e59ee39893371e96385a1d8125ec2cd9c89). Full/Top100/Top200 annualized vol 22.5727/19.2296/20.4189%; beta 1.0632/.9712/1.0045; down-day beta 1.1096/.9639/1.0306; actual mean exposure 99.0943/99.1993/99.1515%. In 1987–88 full-universe beta 1.424, window-local continuous DD -45.69%, same-date market -29.32%; 2008–11 beta .963, window-local DD -66.21%, same-date market -45.19%. Top100 dotcom continuous DD -52.97%, same peak/trough market -39.56%; excess loss cannot be explained solely by a market beta. Relative strength ranks maintain near-total exposure; concentration and slow momentum are plausible mechanisms, not verified historical sector attribution. No factor-level causal attribution or actual corporate settlement proof.

## Original Atlas EUR frozen panel, complementary checks
Original baseline recovered replay exact final EUR 68686.75567370452 and 604 orders. Local first-stage logs report 90 simulations (3 universes x 5 rules x 6 reset windows); second-stage 90 including repeated baseline, 72 new runs (original progressive reg, 5/10-session confirmed half, AND half). Original broader parent universe breadth coverage only 76.51% days at 90% gate; neutral fallback, so breadth comparisons here provisional. Not directly comparable across currency/benchmark to historical US; compare deltas within source. Full-period no_filter 14.9583/-30.3134/3.6412 orders per month; sma200_half 9.6279/-26.6874/6.5891; sma200_cash 7.1272/-32.5691/9.2717; breadth_half 10.7041/-26.5537/8.0540; dual_half 7.9345/-33.1137/10.4111; original_progressive 10.7172/-25.7095/5.4979; confirmed half 5 10.6341/-31.7554/4.6298; confirmed half 10 11.7950/-26.9661/4.1656. On original USA100, original_progressive 10.0396/-17.5014/4.6359 vs no_filter 11.3654/-24.5734/2.7490. No automatic writeoffs in local checks; missing attempts remain. No universal improvement. Research candidate: simple half exposure on US Top200, reduce whipsaw with fixed confirmation in next independent comparison, consider exposure-matched passive to separate market timing from alpha. Do not select solely on full historical sample or promote to PAPER. This markdown is rounded transcription, not raw artifact export.
