import copy,unittest
from test_engine import pac,CFG
class ContributionParity(unittest.TestCase):
    def test_underweight_and_defensive_cash(self):
        for core,sat,in_core,want in [(600,400,True,'SATELLITE'),(400,600,True,'CORE'),(500,500,False,'BOND')]:
            st=pac.seed(CFG)
            st['balances']['CORE']['cash_eur']=core
            st['balances']['SATELLITE']['cash_eur']=sat
            before=copy.deepcopy(st)
            self.assertEqual(pac.accrue_deposit(st,CFG,'2026-12-01',{'EQUITY':100.,'BOND':100.},{'core_in':in_core}),250)
            self.assertEqual(st['contributions'][-1]['allocated_sleeve'],want)
            self.assertEqual(st['balances'][want]['cash_eur'],before['balances'][want]['cash_eur']+250)
            self.assertEqual(st['orders'],before['orders'])
            self.assertEqual(pac.accrue_deposit(st,CFG,'2026-12-01',{'EQUITY':100.,'BOND':100.},{'core_in':in_core}),0)
