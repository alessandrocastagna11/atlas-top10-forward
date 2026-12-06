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
