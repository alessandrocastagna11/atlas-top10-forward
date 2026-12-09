import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from research.global_predictive_alpha_v2 import paper_flex as f, fresh_cycle as c

UTC=dt.timezone.utc
NOW=dt.datetime(2026,12,9,13,30,tzinfo=UTC)

class PaperFlexTests(unittest.TestCase):
    def fixtures(self):
        manifest={'real_money_authorized':False,'start_session':c.START,'initial_eur':10000.,
                  'old_account':{'orders':10}}
        st=c.blank(manifest)
        names=['BHP.AX']+['A%02d'%i for i in range(19)]
        sig={'session':'2026-12-08','computed_at_utc':'2026-12-09T09:46:00+00:00',
             'cutoff_utc':'2026-12-09T09:45:00+00:00',
             'ranking':[{'symbol':s,'rank':i+1} for i,s in enumerate(names)],
             'producer_commit':'a'*40,'archive_sha256':'b'*64}
        marks={s:{'session':sig['session'],'eur':100.,'adjusted_eur':100.} for s in names}
        return manifest,st,sig,marks

    def test_estimate_uses_unchanged_kernel_and_actual_execution_time(self):
        _,st,sig,marks=self.fixtures();before=f.fingerprint(st)
        new,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        self.assertEqual(f.fingerprint(st),before)
        self.assertEqual(new['session'],'2026-12-09')
        self.assertEqual(new['kernel']['orders'],10)
        self.assertEqual(new['real_money_orders'],0)
        self.assertEqual(receipt['approximate_orders'],10)
        self.assertFalse(receipt['strict_execution_parity'])
        self.assertEqual(receipt['quote_session'],'2026-12-08')
        self.assertEqual(receipt['executed_at_utc'],NOW.isoformat())
        self.assertTrue(all(e['session']=='2026-12-09' for e in new['events']))
        self.assertEqual(receipt['state_sha256'],f.fingerprint(new))
        # Same exact kernel at the same prices has identical financial fields.
        armed=c.arm(st,sig)
        before_cutoff=dt.datetime(2026,12,8,23,tzinfo=UTC)
        plan=f.x.plan(armed,sig,{},before_cutoff)
        closes={s:dict(m,session='2026-12-09') for s,m in marks.items()}
        strict=f.x.transition(armed,plan,sig,closes,{},before_cutoff,
                              dt.datetime(2026,12,9,22,tzinfo=UTC))
        self.assertEqual(strict['kernel'],new['kernel'])
        self.assertEqual(strict['nav_net_eur'],new['nav_net_eur'])

    def test_quarantine_does_not_replace_top_candidate(self):
        _,st,sig,marks=self.fixtures()
        new,receipt=f.initial_estimate(st,sig,marks,NOW,{'BHP.AX':{}})
        self.assertEqual(new['kernel']['orders'],9)
        self.assertEqual(receipt['deferred_symbols'],['BHP.AX'])
        buys={e['symbol'] for e in new['events'] if e['action']=='BUY'}
        self.assertNotIn('A09',buys)
        self.assertNotIn('BHP.AX',buys)

    def test_two_missing_prices_block_coverage(self):
        _,st,sig,marks=self.fixtures()
        marks['A00']['session']='2026-12-07'
        marks['A01']['eur']=float('nan')
        with self.assertRaisesRegex(ValueError,'COVERAGE'):
            f.initial_estimate(st,sig,marks,NOW,{})

    def test_stale_signal_and_future_input_rejected(self):
        _,st,sig,marks=self.fixtures()
        with self.assertRaisesRegex(ValueError,'STALE_SIGNAL'):
            f.initial_estimate(st,sig,marks,NOW+dt.timedelta(days=1),{})
        sig['computed_at_utc']='2026-12-09T14:00:00+00:00'
        with self.assertRaisesRegex(ValueError,'FUTURE_INPUT'):
            f.initial_estimate(st,sig,marks,NOW,{})

    def test_already_armed_or_funded_with_positions_rejected(self):
        _,st,sig,marks=self.fixtures()
        with self.assertRaisesRegex(ValueError,'ONLY_UNARMED'):
            f.initial_estimate(c.arm(st,sig),sig,marks,NOW,{})
        st['kernel']['orders']=1
        with self.assertRaisesRegex(ValueError,'ONLY_UNARMED'):
            f.initial_estimate(st,sig,marks,NOW,{})

    def test_same_day_run_is_idempotent(self):
        _,st,sig,marks=self.fixtures()
        new,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);out=root/'alpha_v2_dec08'
            env={'schema':1,'state':new,'state_sha256':f.fingerprint(new)}
            c.observer.save(out/'ledger.json',env)
            c.observer.save(out/'flex_receipts/2026-12-09.json',receipt)
            with patch.dict('os.environ',{'ATLAS_PAPER_FLEX':'1'}),patch.object(c,'run') as strict:
                self.assertEqual(f.run(root,NOW+dt.timedelta(minutes=1)),0)
                strict.assert_not_called()
            self.assertEqual(f.x.read(out/'ledger.json'),env)
            report=f.x.read(out/'latest.json')
            self.assertEqual(report['approximate_orders'],10)
            self.assertFalse(report['strict_execution_parity'])

    def test_disabled_mode_calls_only_strict(self):
        _,st,_,_=self.fixtures()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            c.observer.save(root/'alpha_v2_dec08/ledger.json',{'state':st,'state_sha256':f.fingerprint(st)})
            with patch.dict('os.environ',{'ATLAS_PAPER_FLEX':'0'}),patch.object(c,'run',return_value=2) as strict:
                self.assertEqual(f.run(root,NOW),2)
                strict.assert_called_once_with(root,NOW)
