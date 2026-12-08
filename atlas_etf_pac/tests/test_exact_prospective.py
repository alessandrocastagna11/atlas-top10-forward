import copy,datetime as dt,unittest
from unittest.mock import patch
import pandas as pd
from test_engine import pac,CFG
import exact_forward_adapter as a
class ExactProspective(unittest.TestCase):
    def test_cash_interest_zero_even_without_french_data(self):
        m={'rf_annualized':{'2026-09':3.,'2026-12':99.}}
        r=a.rf_proxy(m,'2026-12-04')
        self.assertIsNone(r['month'])
        self.assertEqual(r['daily_rate'],0.)
        self.assertEqual(r,a.rf_proxy(None,'2026-12-04'))
    def test_proof_rejects_late_publication_and_revised_history(self):
        c=dict(CFG)
        st={'last_session':'2026-12-04','core':{'units':1},'sat':{'units':0}}
        feeds={'session':'2026-12-04','equity':[{'date':'2026-12-04','close':100.}],
               'bond':[{'date':'2026-12-04','close':100.}],'bond_usable':True,
               'macro':{'rf_annualized':{'2026-09':3.}}}
        now=dt.datetime(2026,12,6,23,tzinfo=dt.timezone.utc)
        with patch.object(a.legacy,'signal',return_value={'core_in':True,'satellite_in':False,'pending_original_actions':[]}):
            p=a.build_plan(c,st,feeds,now)
        f=copy.deepcopy(feeds);f['session']='2026-12-07'
        end=dt.datetime(2026,12,7,21,tzinfo=dt.timezone.utc)
        with patch.object(a.legacy,'completed_cutoff',return_value=dt.date(2026,12,7)):
            a.verify_plan(c,st,p,f,now,end)
            with self.assertRaises(ValueError):a.verify_plan(c,st,p,f,end,end)
            f['equity'][0]['close']=101.
            with self.assertRaises(ValueError):a.verify_plan(c,st,p,f,now,end)
    def test_completed_session_survives_unavailable_next_proof(self):
        import tempfile
        from pathlib import Path
        st={'last_session':'2026-12-07','last_nav':1260.,'core':{'cash':0.},'sat':{'cash':625.},'def_cash':0.,'orders':[]}
        env={'origin':{'archived_order_count':2},'state':st,'state_sha256':a.digest(st),'nav':[{'date':'2026-12-07','nav':1260.}]}
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            with patch.object(a,'build_plan',side_effect=ValueError('NO_PROSPECTIVE_PLAN_WINDOW')):
                result=a.finalize_verified_session(CFG,env,{},d,dt.datetime(2026,12,8,17,tzinfo=dt.timezone.utc))
            self.assertEqual(result['status'],'EXACT_ACCOUNTING_PAPER_SHADOW_WAITING_NEXT_PLAN')
            self.assertEqual(result['next_plan_blocker'],'NO_PROSPECTIVE_PLAN_WINDOW')
            self.assertEqual(a.legacy.read(d/'ledger.json'),env)
            self.assertFalse((d/'plans/2026-12-07.json').exists())
            self.assertFalse(result['authoritative'])

    def test_supersession_preserves_state_and_original_signal(self):
        import tempfile
        from pathlib import Path
        st={'last_session':'2026-12-04','core':{'units':1},'sat':{'units':0}}
        c=dict(CFG);now=dt.datetime(2026,12,7,10,tzinfo=dt.timezone.utc)
        feeds={'session':'2026-12-04','equity':[],'bond':[],'bond_usable':True,'macro':{'rf_annualized':{'2026-09':3.}}}
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            with patch.object(a.legacy,'signal',return_value={'core_in':True,'satellite_in':False,'pending_original_actions':[]}):
                old=a.build_plan(c,st,feeds,now-dt.timedelta(hours=1))
            old['rf']={'month':'2026-09','daily_rate':.0001,'annualized_rate':.0255,'policy':'OLD'}
            path=root/'plans/2026-12-04.json'
            a.legacy.save(path,old);a.legacy.save(root/'ledger.json',{'state':st,'state_sha256':a.digest(st)})
            before=(root/'ledger.json').read_bytes()
            with patch.object(a,'publication',return_value=now-dt.timedelta(minutes=30)):
                with self.assertRaises(ValueError):a.migrate_sealed_plan(c,root,a.cutoff(c,'2026-12-07'))
                self.assertEqual(a.legacy.read(path),old)
                self.assertTrue(a.migrate_sealed_plan(c,root,now))
                self.assertFalse(a.migrate_sealed_plan(c,root,now))
            new=a.legacy.read(path)
            self.assertEqual(new['rf']['daily_rate'],0.)
            self.assertEqual(new['supersedes_sha256'],a.digest(old))
            self.assertEqual(a.legacy.read(root/'plans'/'superseded'/('2026-12-04_'+a.digest(old)+'.json')),old)
            for k in old:
                if k not in ('rf','created_at_utc'):self.assertEqual(new[k],old[k])
            self.assertEqual((root/'ledger.json').read_bytes(),before)

    def test_preclose_wait_preserves_sealed_plan_and_ledger(self):
        import tempfile
        from pathlib import Path
        now=dt.datetime(2026,12,8,8,tzinfo=dt.timezone.utc)
        created=dt.datetime(2026,12,7,20,tzinfo=dt.timezone.utc)
        st={'last_session':'2026-12-07','last_nav':1250.,'core':{'cash':0.,'units':1},
            'sat':{'cash':625.,'units':0},'def_cash':0.,'orders':[]}
        env={'origin':{'archived_order_count':2},'state':st,'state_sha256':a.digest(st),'nav':[{}]}
        macro={'rf_annualized':{}}
        p={'policy':a.POLICY,'decision_session':'2026-12-07','execution_session':'2026-12-08',
           'created_at_utc':created.isoformat(),'cutoff_utc':a.cutoff(CFG,'2026-12-08').isoformat(),
           'state_sha256':a.digest(st),'config_sha256':a.digest(CFG),'macro':macro,
           'macro_sha256':a.digest(macro),'rf':a.rf_proxy(macro,'2026-12-07'),'real_broker_orders':0}
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);path=root/'plans/2026-12-07.json'
            a.legacy.save(path,p);a.legacy.save(root/'ledger.json',env)
            before=(path.read_bytes(),(root/'ledger.json').read_bytes())
            with patch.object(a,'publication',return_value=created+dt.timedelta(minutes=1)):
                with patch.object(a.legacy,'completed_cutoff',return_value=dt.date(2026,12,7)):
                    result=a.wait_for_next_completed_session(CFG,env,root,now)
                    self.assertEqual(result['status'],'WAITING_NEXT_COMPLETED_SESSION')
                    self.assertEqual(result['session'],'2026-12-07')
                    self.assertEqual(result['nav_eur'],1250.)
                    self.assertEqual(result['real_broker_orders'],0)
                    self.assertEqual(before,(path.read_bytes(),(root/'ledger.json').read_bytes()))
                with patch.object(a.legacy,'completed_cutoff',return_value=dt.date(2026,12,8)):
                    self.assertIsNone(a.wait_for_next_completed_session(CFG,env,root,now+dt.timedelta(hours=12)))
            with patch.object(a.legacy,'completed_cutoff',return_value=dt.date(2026,12,7)):
                with patch.object(a,'publication',return_value=a.cutoff(CFG,'2026-12-08')):
                    with self.assertRaisesRegex(ValueError,'PLAN_NOT_PUBLISHED_BEFORE_CUTOFF'):
                        a.wait_for_next_completed_session(CFG,env,root,now)
