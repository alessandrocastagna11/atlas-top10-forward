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


    def test_contiguous_held_account_preserves_history_and_matches_kernel(self):
        _,st,sig,marks=self.fixtures()
        first,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        second_signal=dict(sig,session='2026-12-09',
            cutoff_utc='2026-12-10T09:10:00+00:00',computed_at_utc='2026-12-10T09:11:00+00:00')
        now=dt.datetime(2026,12,10,10,tzinfo=UTC)
        current={s:dict(m,session='2026-12-09',eur=101.,adjusted_eur=101.) for s,m in marks.items()}
        anchors={s:float(v) for s,v,q in zip(first['symbols'],first['kernel']['last'],first['kernel']['q']) if q>0}
        new,proof=f.estimate(first,second_signal,current,now,{},prior_receipt=receipt,prior_anchors=anchors)
        self.assertEqual(new['session'],'2026-12-10')
        self.assertEqual(new['events'][:len(first['events'])],first['events'])
        self.assertEqual(new['equity']['2026-12-09'],first['equity']['2026-12-09'])
        self.assertEqual(new['kernel']['orders'],10)
        self.assertEqual(proof['new_approximate_orders'],0)
        self.assertEqual(proof['approximate_orders'],10)
        self.assertEqual(proof['held_anchor_count'],10)
        # Exact kernel at the same numerical marks: identical accounting.
        earlier=dt.datetime(2026,12,9,23,tzinfo=UTC)
        p=f.x.plan(first,second_signal,{},earlier)
        close={s:dict(m,session='2026-12-10') for s,m in current.items()}
        strict=f.x.transition(first,p,second_signal,close,{},earlier,dt.datetime(2026,12,10,22,tzinfo=UTC))
        self.assertEqual(strict['kernel'],new['kernel'])
        self.assertEqual(strict['nav_net_eur'],new['nav_net_eur'])
        self.assertEqual(proof['state_sha256'],f.fingerprint(new))
        # A corrupt/revised denomination, missing receipt or held quote may not trade.
        with self.assertRaisesRegex(ValueError,'MISSING_PRIOR_RECEIPT'):
            f.estimate(first,second_signal,current,now,{})
        bad=dict(anchors);bad[next(iter(bad))]*=1.1
        with self.assertRaisesRegex(ValueError,'HELD_ANCHOR_REVISED'):
            f.estimate(first,second_signal,current,now,{},prior_receipt=receipt,prior_anchors=bad)
        symbol=next(iter(anchors))
        paused,r=f.estimate(first,second_signal,current,now,{symbol:{}},prior_receipt=receipt,prior_anchors=anchors)
        self.assertEqual(r['frozen_holdings'],{symbol:sig['session']})
        self.assertEqual(r['blocked_symbols'][symbol],'QUARANTINE')
        self.assertEqual(paused['kernel']['orders'],10)
        with self.assertRaisesRegex(ValueError,'PRIOR_RECEIPT_MISMATCH'):
            f.estimate(new,second_signal,current,now,{},prior_receipt=receipt,prior_anchors=anchors)

    def test_missing_held_quote_freezes_only_it_then_releases(self):
        _,st,sig,marks=self.fixtures()
        first,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        second=dict(sig,session='2026-12-09')
        available={s:dict(m,session=second['session']) for s,m in marks.items() if s!='A00'}
        second['ranking']=[r for r in sig['ranking'] if r['symbol']!='A01']+[{'symbol':'A19','rank':21}]
        available['A19']=dict(available['A02'])
        anchors=dict.fromkeys(marks,100.)
        nxt,r=f.estimate(first,second,available,dt.datetime(2026,12,10,12,tzinfo=UTC),{},
                         prior_receipt=receipt,prior_anchors=anchors)
        self.assertEqual(r['frozen_holdings'],{'A00':'2026-12-08'})
        trades=[(e['symbol'],e['action']) for e in nxt['events'][len(first['events']):] if e['action'] in ('BUY','SELL')]
        self.assertIn(('A01','SELL'),trades)
        j=nxt['symbols'].index('A00')
        self.assertEqual(nxt['kernel']['q'][j],first['kernel']['q'][first['symbols'].index('A00')])
        self.assertNotIn('A00',r['deferred_symbols'])
        self.assertFalse(any(s=='A00' for s,a in trades))
        third=dict(sig,session='2026-12-10')
        fresh={s:dict(m,session=third['session']) for s,m in marks.items()}
        updated,r2=f.estimate(nxt,third,fresh,dt.datetime(2026,12,11,12,tzinfo=UTC),{},
                              prior_receipt=r,prior_anchors=anchors)
        self.assertEqual(r2['frozen_holdings'],{})
        self.assertEqual(r2['held_quote_sessions']['A00'],third['session'])

    def test_missing_quote_blocks_exit_until_current_signal_and_price(self):
        _,st,sig,marks=self.fixtures()
        first,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        second=dict(sig,session='2026-12-09',ranking=[r for r in sig['ranking'] if r['symbol']!='A00'])
        current={s:dict(m,session=second['session']) for s,m in marks.items() if s!='A00'}
        anchors=dict.fromkeys(marks,100.)
        paused,r=f.estimate(first,second,current,dt.datetime(2026,12,10,12,tzinfo=UTC),{},
                             prior_receipt=receipt,prior_anchors=anchors)
        self.assertEqual(paused['kernel']['orders'],10)
        self.assertEqual(r['frozen_holdings'],{'A00':'2026-12-08'})
        for exit_now in [False,True]:
            third=dict(second if exit_now else sig,session='2026-12-10')
            fresh={s:dict(m,session=third['session']) for s,m in marks.items()}
            nxt,proof=f.estimate(paused,third,fresh,dt.datetime(2026,12,11,12,tzinfo=UTC),{},
                                 prior_receipt=r,prior_anchors=anchors)
            sales=[e['symbol'] for e in nxt['events'][len(paused['events']):] if e['action']=='SELL']
            self.assertEqual(sales,['A00'] if exit_now else [])
            self.assertFalse(proof['frozen_holdings'])

    def test_holiday_not_tradable(self):
        _,st,sig,marks=self.fixtures()
        sig=dict(sig,session='2026-12-28')
        sig['ranking'][1]['symbol']='CNQ.TO'
        marks['CNQ.TO']=marks.pop('A00')
        for s,m in marks.items():m['session']='2026-12-24' if s in ('CNQ.TO','BHP.AX') else sig['session']
        new,r=f.initial_estimate(st,sig,marks,dt.datetime(2026,12,29,12,tzinfo=UTC),{})
        self.assertEqual(r['observed_price_count'],20)
        self.assertEqual(r['same_session_price_count'],18)
        self.assertEqual(r['new_approximate_orders'],8)
        self.assertEqual(r['blocked_symbols']['CNQ.TO'],'LOCAL_HOLIDAY')

    def test_contiguous_flex_executes_original_membership_exit(self):
        _,st,sig,marks=self.fixtures()
        first,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        anchors={s:float(v) for s,v,q in zip(first['symbols'],first['kernel']['last'],first['kernel']['q']) if q>0}
        removed='BHP.AX'
        second=dict(sig,session='2026-12-09',
            cutoff_utc='2026-12-10T09:10:00+00:00',computed_at_utc='2026-12-10T09:11:00+00:00')
        second['ranking']=[dict(r,rank=i+1) for i,r in enumerate(r for r in sig['ranking'] if r['symbol']!=removed)]
        current={s:dict(m,session='2026-12-09') for s,m in marks.items()}
        new,proof=f.estimate(first,second,current,dt.datetime(2026,12,10,10,tzinfo=UTC),{},prior_receipt=receipt,prior_anchors=anchors)
        trades=[e for e in new['events'][len(first['events']):] if e['action'] in ('BUY','SELL')]
        self.assertTrue(any(e['action']=='SELL' and e['symbol']==removed for e in trades))
        self.assertEqual(proof['new_approximate_orders'],len(trades))
        self.assertEqual(new['kernel']['orders'],10+len(trades))


    def test_local_reference_does_not_use_public_api_or_mutate_observer(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'shared_inputs').mkdir()
            (p/'latest_status.json').write_text('{}')
            (p/'shared_inputs/latest.zip').write_bytes(b'archive')
            sha='a'*40
            url=f'https://api.github.com/repos/{f.observer.REPOSITORY}/git/ref/heads/{f.observer.SOURCE_BRANCH}'
            prefix=f'https://raw.githubusercontent.com/{f.observer.REPOSITORY}/{sha}/{f.observer.SOURCE_DIR}/'
            with patch.dict('os.environ',{'ATLAS_REFERENCE_FORWARD':td,'ATLAS_REFERENCE_COMMIT':sha}),patch.object(f.observer,'fetch',return_value=b'outside') as remote:
                with f.local_reference():
                    self.assertEqual(json.loads(f.observer.fetch(url,1000))['object']['sha'],sha)
                    self.assertEqual(f.observer.fetch(prefix+'shared_inputs/latest.zip',1000),b'archive')
                    self.assertEqual(f.observer.fetch(prefix+'latest_status.json',1000),b'{}')
                    remote.assert_not_called()
                    with self.assertRaisesRegex(ValueError,'TOO_LARGE'):
                        f.observer.fetch(prefix+'shared_inputs/latest.zip',2)
                    self.assertEqual(f.observer.fetch('https://example.test/other',1000),b'outside')
                self.assertIs(f.observer.fetch,remote)


    def test_quarantine_is_not_missing_quote_coverage(self):
        _,st,sig,marks=self.fixtures()
        quarantine={'A10':{},'A11':{},'A12':{},'A13':{}}
        new,proof=f.initial_estimate(st,sig,marks,NOW,quarantine)
        self.assertEqual(proof['observed_price_count'],20)
        self.assertEqual(proof['quarantined_rank_count'],4)
        self.assertEqual(proof['usable_price_count'],16)
        self.assertEqual(new['kernel']['orders'],10)
        self.assertFalse(any(e.get('symbol') in quarantine for e in new['events']))


    def test_one_missed_session_is_prospective_and_accounted_not_backfilled(self):
        _,st,sig,marks=self.fixtures()
        first,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        second=dict(sig,session='2026-12-10',cutoff_utc='2026-12-11T09:10:00+00:00',
                    computed_at_utc='2026-12-11T09:11:00+00:00')
        now=dt.datetime(2026,12,11,10,tzinfo=UTC)
        current={s:dict(m,session='2026-12-10',eur=101.,adjusted_eur=101.) for s,m in marks.items()}
        anchors={s:float(v) for s,v,q in zip(first['symbols'],first['kernel']['last'],first['kernel']['q']) if q>0}
        before=f.fingerprint(first)
        new,proof=f.estimate(first,second,current,now,{},prior_receipt=receipt,prior_anchors=anchors,allow_one_gap=True)
        self.assertEqual(f.fingerprint(first),before)
        self.assertEqual(new['session'],'2026-12-11')
        self.assertEqual(proof['missed_session'],'2026-12-10')
        self.assertEqual(new['events'][:len(first['events'])],first['events'])
        self.assertNotIn('2026-12-10',new['equity'])
        self.assertEqual(new['kernel']['last_index'],first['kernel']['last_index']+2)
        self.assertEqual(new['kernel']['orders'],10)
        self.assertEqual(proof['new_approximate_orders'],0)
        self.assertTrue(all(e['session']=='2026-12-11' for e in new['events'][len(first['events']):]))
        gap=new['events'][len(first['events'])]
        self.assertEqual(gap['action'],'FLEX_MISSED_SESSION_ACCOUNTING')
        self.assertAlmostEqual(gap['stamp_eur'],sum(first['kernel']['q'])*101*.002/252)
        self.assertAlmostEqual(first['kernel']['cash']-new['kernel']['cash'],gap['stamp_eur']*2)
        with self.assertRaisesRegex(ValueError,'PRIOR_RECEIPT_MISMATCH'):
            f.estimate(first,second,current,now,{},prior_receipt=receipt,prior_anchors=anchors)
        with self.assertRaisesRegex(ValueError,'PRIOR_RECEIPT_MISMATCH'):
            f.estimate(first,dict(second,session='2026-12-11'),current,now,{},prior_receipt=receipt,prior_anchors=anchors,allow_one_gap=True)

class ResumeGuard(unittest.TestCase):
    def test_pinned_window_and_conflicts(self):
        st={'session':'2026-12-11'}
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)
            self.assertEqual(f.resume_days(out,st,'2026-12-24'),[])
            with patch.object(f,'RESUME_HASH',f.fingerprint(st)):
                self.assertEqual(len(f.resume_days(out,st,'2026-12-24')),9)
                self.assertEqual(f.resume_days(out,st,'2026-12-31'),[])
                for folder in ('proofs','flex_receipts'):
                    (out/folder).mkdir()
                    p=out/folder/'2026-12-18.json'
                    p.touch()
                    with self.assertRaises(ValueError):f.resume_days(out,st,'2026-12-24')
                    p.unlink()

    def test_synthetic_resumption(self):
        _,st,sig,marks=PaperFlexTests().fixtures()
        sig['ranking'][1]['symbol']='CNQ.TO'
        marks['CNQ.TO']=marks.pop('A00')
        first,receipt=f.initial_estimate(st,sig,marks,NOW,{})
        second=dict(sig,session='2026-12-29')
        current={s:dict(m,session='2026-12-29') for s,m in marks.items()}
        anchors=dict.fromkeys(marks,100.)
        anchors['CNQ.TO']=current['CNQ.TO']['adjusted_eur']=99.
        before=f.fingerprint(first)
        with tempfile.TemporaryDirectory() as td, patch.object(f,'RESUME_HASH',before), patch.object(f,'cnq_factor',return_value=.99):
            new,proof=f.estimate(first,second,current,dt.datetime(2026,12,30,18,tzinfo=UTC),{},
                prior_receipt=receipt,prior_anchors=anchors,resume_out=Path(td))
        self.assertEqual(f.fingerprint(first),before)
        self.assertEqual(set(new['equity'])-set(first['equity']),{'2026-12-30'})
        self.assertEqual(proof['new_approximate_orders'],0)
        self.assertAlmostEqual(proof['missed_stamp_eur'],sum(first['kernel']['q'])*100*.002/252*13)
        self.assertEqual(first['kernel']['basis'],new['kernel']['basis'])

class DelayedNSE(unittest.TestCase):
    def test_isolate_dated_lag_only_on_flex_and_keep_original_floor(self):
        import json,os
        from types import SimpleNamespace
        from research.global_predictive_alpha_v2.recovered_audit import suspended_nse
        from research.global_predictive_alpha_v2.shared_ranking import local_sessions,check_dated_coverage
        day=dt.date(2026,12,29)
        eod=dict(calendar_unverified=['IND.NS'],observed_session_by_symbol={'IND.NS':'2026-12-28'},
                 expected_session_by_symbol={str(i):str(day) for i in range(19)})
        st=dict(local_eod_quote_audit=eod)
        row=dict(quote_currency='INR',quote_unit_scale=1,listing_exchange_vendor='NSI',observed_at_utc='2026-12-29T13:00:00Z')
        def read(name):
            return json.dumps(dict(columns=list(row),rows=[list(row.values())],index=['2026-12-28T00:00:00']))
        info=SimpleNamespace(nse_closes={'IND.NS':100})
        def suspended():
            return suspended_nse(SimpleNamespace(read=read),['IND.NS'],{'IND.NS'},info,day,
                                 dt.datetime(2026,12,30,tzinfo=UTC),eod)
        with patch.dict(os.environ,{'ATLAS_PAPER_FLEX':'1','ATLAS_NATIVE_FORWARD':''}):
            self.assertEqual(suspended(),{'IND.NS'})
            dates=local_sessions(st,day,['IND.NS'])
            self.assertEqual(dates['IND.NS'],'2026-12-28')
            self.assertFalse(f.usable_mark(dict(session=dates['IND.NS'],eur=10,adjusted_eur=10),str(day)))
            check_dated_coverage(set(dates),dates,eod,day)
            with self.assertRaisesRegex(ValueError,'18/19'):
                check_dated_coverage(set(dates)-{'1'},dates,eod,day)
            info.nse_closes={}
            self.assertFalse(suspended())
            info.nse_closes={'IND.NS':100}
            row['quote_currency']='EUR'
            self.assertFalse(suspended())
            row['quote_currency']='INR'
            eod['observed_session_by_symbol']['IND.NS']=str(day)
            self.assertFalse(suspended())
            self.assertEqual(local_sessions(st,day,['IND.NS'])['IND.NS'],str(day))
            eod['observed_session_by_symbol']['IND.NS']='2026-12-28'
            os.environ['ATLAS_NATIVE_FORWARD']='native'
            self.assertFalse(suspended())
