import copy, datetime as dt, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from test_engine import pac, CFG
import exact_forward_adapter as a
import valuation_recovery as v


class Recovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dates = ['2026-12-18','2026-12-21','2026-12-22']
        rows = [dict(date=d,close=100.) for d in self.dates]
        self.f = dict(session=self.dates[-1], equity=rows, bond=rows.copy(), bond_usable=True)
        s = dict(last_session=self.dates[0], month='2026-12', last_nav=100., orders=[],
                 core=dict(units=1.,cash=0.),sat=dict(units=0.,cash=0.),def_cash=0.,
                 def_basis=0.,def_units=0.,stamp=0.,contributions=100.,twr=1.)
        self.env = dict(state=s,state_sha256=a.digest(s),nav=[])
        self.now = dt.datetime.fromisoformat('2026-12-22T21:00:00+00:00')
        self.issued = self.now - dt.timedelta(days=4)
        signal = dict(core_in=True,satellite_in=False,pending_original_actions=[])
        with patch.object(pac,'signal',return_value=signal):
            plan = a.build_plan(CFG,s,dict(self.f,session=self.dates[0],macro={'observed':1}),self.issued)
        pac.save(self.root/'plans/2026-12-18.json',plan)

    def replay(self, trade=False):
        def signal(rows,*args):
            d = rows[-1]['date']
            return SimpleNamespace(latest=dict(date=d,core_in=True,satellite_in=False,
                executed='CORE_EXIT' if trade and d==self.dates[-1] else '',pending_actions=[]))
        with patch.object(pac,'CausalStress'), patch.object(a,'publication',return_value=self.issued), patch.object(pac.v23,'replay_strategy',side_effect=signal):
            return v.recover(a,CFG,self.env,self.f,self.root,self.now)

    def test_only_unchanged_custody_and_never_new_plans(self):
        before=copy.deepcopy(self.env)
        out=self.replay()
        self.assertEqual(self.env,before)
        self.assertEqual(out,self.replay())
        self.assertEqual([r['date'] for r in out['nav']],self.dates[1:])
        self.assertEqual(out['state']['orders'],[])
        self.assertEqual(len(list((self.root/'plans').glob('*.json'))),1)

    def test_trade_rolls_back_whole_batch(self):
        with self.assertRaisesRegex(ValueError,'TRANSITION'):
            self.replay(True)
        self.assertFalse(self.env['nav'])

    def test_hole_and_revisions_rejected(self):
        self.f['equity'].pop(1)
        with self.assertRaisesRegex(ValueError,'GAP_IN'):
            self.replay()
        self.f['equity'][0]['close']=101.
        with self.assertRaisesRegex(ValueError,'REVISED'):
            self.replay()

    def test_incomplete_pair_does_not_override_seal(self):
        self.f['equity'].insert(0,dict(date='2026-12-17',close=99.))
        del self.f['equity'][1]
        with self.assertRaisesRegex(ValueError,'DIFFERS_FROM_SEAL'):
            v.reconcile(a,CFG,self.f)

    def test_late_plan_rejected(self):
        self.issued=self.now
        with self.assertRaisesRegex(ValueError,'UNVERIFIED'):
            self.replay()

    def test_paired_repair_never_overwrites_or_uses_future_seal(self):
        day='2026-12-30'
        rows=[dict(date=day,close=123.5)]
        feeds=dict(equity=rows,bond=rows,session=day)
        path=self.root/'plans'/(day+'.json')
        pac.save(path,dict(decision_session=day,prior_history_sha256=a.history_hash(feeds,day),
                            observed_closes=dict(equity=123.5,bond=123.5),real_broker_orders=0))
        missing=dict(feeds,bond=[])
        self.assertEqual(v.restore_sealed_pairs(a,missing,path.parent)['bond'],rows)
        self.assertEqual(missing['bond'],[])
        early=dict(missing,session='2026-12-29')
        self.assertEqual(v.restore_sealed_pairs(a,early,path.parent)['bond'],[])
        missing['equity']=[dict(date=day,close=123.)]
        with self.assertRaisesRegex(ValueError,'PAIR_DIFFERS_FROM_SEAL'):
            v.restore_sealed_pairs(a,missing,path.parent)
