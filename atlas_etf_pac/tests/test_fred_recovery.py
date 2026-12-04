import unittest
from fred_recovery import parse_table,table_monthly

def fixture(series='AAA',frequency='Monthly',units='Percent'):
    rows=[('Series ID',series),('Frequency',frequency),('Units',units)]
    rows += [(f'{y}-{m:02d}-01','4.25') for y in range(2016,2027) for m in range(1,13)]
    return ('<html><table>'+''.join('<tr><td>'+a+'</td><td>'+b+'</td></tr>' for a,b in rows)+'</table></html>').encode()

class FredRecoveryTests(unittest.TestCase):
    def test_identity_and_monthly_data(self):
        data=table_monthly('AAA',lambda url:fixture())
        self.assertEqual(data['2026-10'],4.25)
        self.assertEqual(len(data),132)
    def test_wrong_series_rejected(self):
        with self.assertRaises(ValueError):parse_table(fixture('BAA'),'AAA')
    def test_wrong_frequency_rejected(self):
        with self.assertRaises(ValueError):parse_table(fixture(frequency='Daily'),'AAA')
    def test_wrong_units_rejected(self):
        with self.assertRaises(ValueError):parse_table(fixture(units='Index'),'AAA')
    def test_truncated_or_non_data_rejected(self):
        with self.assertRaises(ValueError):parse_table(b'<html>Access denied</html>','AAA')
