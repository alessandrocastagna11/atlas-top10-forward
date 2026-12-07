import datetime as dt,unittest
from unittest.mock import patch
import numpy as np
from research.global_predictive_alpha_v2.audited_kernel import advance_audited
from research.global_predictive_alpha_v2.forward_kernel import empty_state,serialize
from research.global_predictive_alpha_v2.exact_forward import plan,transition,PROFILE
from research.global_predictive_alpha_v2.migration_bridge import fingerprint
class AdapterTests(unittest.TestCase):
    def test_trace_matches_reference_over_shocks(self):
        rng=np.random.default_rng(42);n=100;k=15
        P=100*np.exp(np.cumsum(rng.normal(0,.1,(n,k)),axis=0));raw=P.copy()
        rank=np.argsort(np.argsort(rng.normal(size=(n,k)),axis=1),axis=1).astype(float)+1.
        mask=np.ones(P.shape,bool);mask[30:50,0]=False;rank[~mask]=np.nan
        order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
        _,_,st,events=advance_audited(P,raw,rank,order,mask,np.ones(n),np.full(n,2026,dtype=np.int64),1,n-1,empty_state(k))
        self.assertEqual(st['orders'],sum(x['action'] in ('BUY','SELL') for x in events))
    def test_real_daily_conditional_and_guards(self):
        symbols=['A%02d'%j for j in range(12)]
        state={'session':'2026-12-07','symbols':symbols,'kernel':serialize(dict(empty_state(12),last_index=0)),'origin':{},'legacy_stamp_liability_eur':.05,'nav_net_eur':9999.95,'events':[],'equity':{'2026-12-07':9999.95},'profile':PROFILE,'real_money_orders':0}
        sig={'session':'2026-12-07','ranking':[{'symbol':s,'rank':j+1} for j,s in enumerate(symbols)],'producer_commit':'a','archive_sha256':'b'}
        marks={s:{'session':'2026-12-07','adjusted_eur':100.,'eur':100.} for s in symbols}
        before=fingerprint(state);created=dt.datetime(2026,12,7,23,tzinfo=dt.timezone.utc)
        p=plan(state,sig,marks,created)
        current={s:{'session':'2026-12-08','adjusted_eur':101.,'eur':101.} for s in symbols}
        anchors={s:100. for s in symbols};end=dt.datetime(2026,12,8,22,tzinfo=dt.timezone.utc)
        new=transition(state,p,sig,current,anchors,created,end)
        self.assertEqual(new['kernel']['orders'],10)
        self.assertEqual(fingerprint(state),before)
        self.assertEqual(new['legacy_stamp_liability_eur'],.05)
        with self.assertRaises(ValueError):transition(state,p,sig,current,anchors,end,end)
        anchors[symbols[0]]=99.
        with self.assertRaisesRegex(ValueError,'ANCHOR_REVISED'):transition(state,p,sig,current,anchors,created,end)
    def test_nse_deadline_is_not_an_alias_for_bse(self):
        from research.global_predictive_alpha_v2.exact_forward import cutoff_for
        c,limit=cutoff_for(['RELIANCE.NS','AAPL'],'2026-12-08')
        self.assertEqual(c['RELIANCE.NS'],'2026-12-08T10:00:00+00:00')
        self.assertEqual(limit.isoformat(),'2026-12-08T09:55:00+00:00')
    def test_new_roster_member_cannot_trade_using_yesterdays_rank(self):
        symbols=['A%02d'%j for j in range(12)]
        state={'session':'2026-12-07','symbols':symbols,'kernel':serialize(dict(empty_state(12),last_index=0)),'origin':{},'legacy_stamp_liability_eur':0.,'nav_net_eur':10000.,'events':[],'equity':{'2026-12-07':10000.},'profile':PROFILE,'real_money_orders':0}
        sig={'session':'2026-12-07','ranking':[{'symbol':s,'rank':j+1} for j,s in enumerate(symbols)],'producer_commit':'a','archive_sha256':'b'}
        marks={s:{'session':'2026-12-07','adjusted_eur':100.,'eur':100.} for s in symbols}
        created=dt.datetime(2026,12,7,23,tzinfo=dt.timezone.utc)
        p=plan(state,sig,marks,created)
        current={s:{'session':'2026-12-08','adjusted_eur':101.,'eur':101.} for s in symbols+['NEW']}
        new=transition(state,p,sig,current,{s:100. for s in symbols},created,dt.datetime(2026,12,8,22,tzinfo=dt.timezone.utc))
        self.assertEqual(new['kernel']['q'][new['symbols'].index('NEW')],0.)

    def test_quarantined_unowned_top10_deferred_without_replacement(self):
        symbols=['A%02d'%j for j in range(12)]
        state={'session':'2026-12-07','symbols':symbols,'kernel':serialize(dict(empty_state(12),last_index=0)),'origin':{},'legacy_stamp_liability_eur':0.,'nav_net_eur':10000.,'events':[],'equity':{'2026-12-07':10000.},'profile':PROFILE,'real_money_orders':0}
        sig={'session':'2026-12-07','ranking':[{'symbol':s,'rank':j+1} for j,s in enumerate(symbols)],'producer_commit':'a','archive_sha256':'b'}
        marks={s:{'session':'2026-12-07','adjusted_eur':100.,'eur':100.} for s in symbols}
        created=dt.datetime(2026,12,7,23,tzinfo=dt.timezone.utc)
        p=plan(state,sig,marks,created)
        current={s:{'session':'2026-12-08','adjusted_eur':101.,'eur':101.} for s in symbols}
        with patch.dict('os.environ',{'ATLAS_EXECUTION_QUARANTINE':'{"A00":{}}'}):
            new=transition(state,p,sig,current,{s:100. for s in symbols},created,dt.datetime(2026,12,8,22,tzinfo=dt.timezone.utc))
        self.assertEqual(new['kernel']['orders'],9)
        self.assertEqual(new['kernel']['q'][new['symbols'].index('A00')],0.)
        self.assertEqual(new['kernel']['q'][new['symbols'].index('A10')],0.)
        self.assertTrue(any(x['action']=='QUARANTINE_DEFERRED_BUY' for x in new['events']))
