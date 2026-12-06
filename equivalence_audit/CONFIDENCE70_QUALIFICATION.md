# Confidence70 — equivalence qualification, 2026-12-06

## Release state

- Original operational PAPER branch is unchanged (baseline commit b750ff41af3c042a6b3c28c0354819c10ecfa25d).
- Candidate source commit 07796266887140709d5f76362255fcdfa5252f3d; shared T9 financial path qualification commit 6f53ca5371270ccf84bb668d1276e6f73bec0b73.
- CI 47710173478 succeeded (106 tests reported; three frozen observed-data replays).
- Prospective independent candidate workflow is configured; consult actual run and persisted proof before asserting activation. No authorization to promote or to start the formal 30-session DataHub validation.

## Matched-input result

The archived historical T9 and current live_simulator were compared with terminal liquidation enabled on BOTH paths, identical 10,000 EUR starting capital, and the historical minimum-trade parameter (500 EUR, 6% dynamic band). FLEX35 was forced on for this diagnostic to remove the pre-cutover additional lot veto, not as a historical operating claim. The allocation and tax ledgers, all serialized financial order fields, NAV/exposure series and 15 financial summary fields were compared. The original source was not edited.

| Entry | Sessions | Orders including test-end liquidation | Max daily NAV difference |
|---|---:|---:|---:|
| 2026-11-10 | 18 | 8 | 0 EUR |
| 2026-11-18 | 12 | 6 | 0 EUR |
| 2026-12-02 | 3 | 4 | 0 EUR |

Actual frozen bundle is as-recorded on 2026-12-04; not certified historical PIT for 2012–2025. No return claims for the missing original historical panel.

The continuing-account candidate uses no forced terminal liquidation, no experimental weekly entries, same original risk/cash/tax arithmetic, existing FLEX35 cutover and a 600 EUR absolute normal-purchase floor (a deliberate constraint distinct from historical dynamic threshold; defensive sales retain T9 rules). On the three observed windows the 600 EUR sensitivity matched the original continuing-profile orders and NAV. This is not a guarantee of matching orders for other capitals and market conditions.

## Migration and remaining gates

The legacy baseline is cash only: 10,000 EUR, zero orders, zero positions, no pending order, valuation 2026-12-04. The candidate starts from this balance and retains immutable source/legacy history references. Do not copy future legacy decisions into it. No backfill. Original W-FRI phase has four prior weekly decisions; next expected full review in the original sequence is 2026-12-07, whereas legacy anchored schedule indicates 2026-12-14. This calendar divergence is deliberate in the candidate and must be considered at eventual cutover.

Candidate proofs must be published before the next verified listing opening; exact data and previous order fingerprints are checked. Candidate refuses late or missing proofs, changed history, missing held quotes and skipped sessions. Existing legacy account remains authoritative until a prospective execution and report/state migration are validated. No 1:1 certification of complete historic financial outcomes is possible without the authorized original input panel. No real money execution.

## Evidence

- Matched qualification: https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/47710173478
- Candidate first observation: https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/47710639355
