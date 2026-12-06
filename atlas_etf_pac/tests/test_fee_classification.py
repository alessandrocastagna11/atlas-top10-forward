import unittest
from test_engine import pac,CFG
class FeeClassification(unittest.TestCase):
    def test_only_current_deposit_with_existing_position_is_pac(self):
        st=pac.seed(CFG)
        st['balances']['CORE']['units']=1
        st['contributions']=[{'allocated_sleeve':'CORE'}]
        action={'side':'BUY','sleeve':'CORE'}
        sig={'pending_original_actions':[]}
        self.assertTrue(pac.is_regular_pac_buy(st,action,250,sig,[]))
        self.assertFalse(pac.is_regular_pac_buy(st,action,0,sig,[]))
        self.assertFalse(pac.is_regular_pac_buy(st,{'side':'BUY','sleeve':'SATELLITE'},250,sig,[]))
        self.assertFalse(pac.is_regular_pac_buy(st,action,250,{'pending_original_actions':['BUY_CORE_NEXT_SESSION']},[]))
        self.assertFalse(pac.is_regular_pac_buy(st,action,250,sig,[{'side':'SELL'}]))
        st['balances']['CORE']['units']=0
        self.assertFalse(pac.is_regular_pac_buy(st,action,250,sig,[]))

    def test_pac_trade_uses_configured_fee_not_hardcoded_zero(self):
        st=pac.seed(CFG)
        cfg=dict(CFG,pac_fixed_fee_eur=0.25)
        order=pac.trade(st,cfg,'CORE','BUY','PAC_ORDER',100.,'2026-12-04','2026-12-03','test')
        self.assertAlmostEqual(order['fee_eur'],0.25)

    def test_defensive_momentum_only_at_core_exit(self):
        st=pac.seed(CFG)
        st['balances']['CORE'].update(units=5.,cash_eur=0.)
        st['balances']['SATELLITE'].update(units=5.,cash_eur=0.)
        sig={'core_in':True,'satellite_in':True,'pending_original_actions':['SELL_CORE_NEXT_SESSION']}
        acts=pac.plan(st,CFG,sig,{'recommendation':'BOND'})
        self.assertEqual([(a['sleeve'],a['side']) for a in acts],[('CORE','SELL'),('BOND','BUY')])
        sig={'core_in':False,'satellite_in':True,'pending_original_actions':[]}
        st['balances']['CORE'].update(units=0.,cash_eur=0.)
        st['balances']['BOND'].update(units=4.,cash_eur=250.)
        self.assertEqual(pac.plan(st,CFG,sig,{'recommendation':'CASH'}),[])
        st['balances']['BOND'].update(units=0.,cash_eur=750.)
        self.assertEqual(pac.plan(st,CFG,sig,{'recommendation':'BOND'}),[])
        sig['pending_original_actions']=['BUY_CORE_NEXT_SESSION']
        st['balances']['BOND'].update(units=4.,cash_eur=0.)
        acts=pac.plan(st,CFG,sig,{'recommendation':'CASH'})
        self.assertEqual([(a['sleeve'],a['side']) for a in acts],[('BOND','SELL'),('CORE','BUY')])

    def test_no_phantom_buy_on_empty_sleeve(self):
        st=pac.seed(CFG)
        for b in st['balances'].values():
            b.update(units=0.,cash_eur=0.)
        sig={'core_in':True,'satellite_in':True,'pending_original_actions':[]}
        self.assertEqual(pac.plan(st,CFG,sig,{'recommendation':'BOND'}),[])
