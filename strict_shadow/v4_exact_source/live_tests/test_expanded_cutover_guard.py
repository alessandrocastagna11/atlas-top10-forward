"""Regression tests for the prospective universe cutover; no ledger writes."""
import csv
import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import live_model as lm


class ExpandedCutoverGuard(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        p=patch.object(lm,'LIVE',self.root)
        p.start()
        self.addCleanup(p.stop)

    def capture(self, day, expanded, prefix):
        d=self.root/'dataset'/'marketcap_observed'/'observations'/(day+'T180000Z')
        d.mkdir(parents=True)
        rows=[]
        for i in range(300):
            rows.append(dict(symbol=f'{prefix}{i:03d}', country='United States' if i<100 else 'Japan',
                currency='USD' if i<100 else 'JPY',sector='Financials',
                market_cap_usd=1_000_000-i,market_cap_vendor_rank=i+1))
        with (d/'ranking.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        meta={'capture_day':day,'observed_at_utc':day+'T18:00:00+00:00',
              'sufficient_for_100_usa_200_nonusa':True,'historical_pit_market_cap_verified':False,
              'candidate_pool_status':'EXPANDED_UP_TO_750_VERIFIED_CANDIDATES' if expanded else 'LEGACY',
              'candidate_pool_size':750 if expanded else 500,
              'crosswalk_non_usa':200,'crosswalk_total_verified':300}
        (d/'source.json').write_text(json.dumps(meta))
    
    def test_weekend_capture_is_not_a_legacy_vintage(self):
        self.capture('2026-11-27',False,'A')
        self.capture('2026-11-28',True,'B')
        friday=lm.latest_vintages(dt.date(2026,11,27))
        monday=lm.latest_vintages(dt.date(2026,11,30))
        self.assertEqual(monday[:-1],friday)
        self.assertEqual(monday[-1][0],dt.date(2026,11,30))
        self.assertEqual(monday[-1][1],dt.date(2026,11,28))
        self.assertEqual(lm.universe_transition_audit(monday,dt.date(2026,11,30))['status'],'EXPANDED_ACTIVE')
        self.assertEqual(lm.universe_transition_audit(monday,dt.date(2026,11,30))['source_age_calendar_days'],2)

    def test_no_legacy_fallback_after_cutover(self):
        self.capture('2026-11-27',False,'A')
        self.capture('2026-11-30',False,'C')
        with self.assertRaisesRegex(ValueError,'no legacy fallback'):
            lm.latest_vintages(dt.date(2026,11,30))

    def test_stale_expanded_snapshot_blocks(self):
        self.capture('2026-11-27',False,'A')
        self.capture('2026-11-28',True,'B')
        self.capture('2026-12-02',False,'C')
        with self.assertRaisesRegex(ValueError,'stale >3'):
            lm.latest_vintages(dt.date(2026,12,2))

    def test_fresh_expanded_snapshot_supersedes_stale_one(self):
        self.capture('2026-11-27',False,'A')
        self.capture('2026-11-28',True,'B')
        self.capture('2026-12-02',True,'D')
        vintages=lm.latest_vintages(dt.date(2026,12,2))
        self.assertEqual(vintages[-1][1],dt.date(2026,12,2))
        self.assertEqual(lm.universe_transition_audit(vintages,dt.date(2026,12,2))['source_freshness'],'CURRENT_DATE')


if __name__=='__main__':
    unittest.main()
