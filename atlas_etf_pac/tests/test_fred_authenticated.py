import datetime as dt, json, os, sys, unittest
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import engine as pac

class TestFredAuthenticated(unittest.TestCase):
    def test_api_uses_exact_monthly_series(self):
        for series in ('AAA','BAA','GS10'):
            payload={'count':2,'observations':[{'date':'2026-10-01','value':'5.12'},{'date':'2026-11-01','value':'5.23'}]}
            with mock.patch.dict(os.environ,{'FRED_API_KEY':'unit_test_only'}), mock.patch.object(pac.v23,'fetch_bytes',return_value=json.dumps(payload).encode()) as fetch:
                result=pac.fred_monthly_authenticated(series)
                self.assertEqual(result,{'2026-10':5.12,'2026-11':5.23})
                self.assertEqual(result.acquisition,'FRED_AUTHENTICATED_API')
                self.assertIn('series_id='+series,fetch.call_args.args[0])
    def test_fallback_does_not_expose_key(self):
        with mock.patch.dict(os.environ,{'FRED_API_KEY':'unit_test_only'}), mock.patch.object(pac.v23,'fetch_bytes',side_effect=RuntimeError('unit_test_only')), mock.patch.object(pac.v23,'fred_monthly',return_value={'2026-09':5.0}):
            x=pac.fred_monthly_authenticated('AAA')
            self.assertEqual(x.acquisition,'FRED_CSV_FALLBACK')
            self.assertEqual(x.api_error,'RuntimeError')
    def test_both_fail_does_not_expose_key(self):
        with mock.patch.dict(os.environ,{'FRED_API_KEY':'unit_test_only'}), mock.patch.object(pac.v23,'fetch_bytes',side_effect=RuntimeError('unit_test_only')), mock.patch.object(pac.v23,'fred_monthly',side_effect=TimeoutError('unit_test_only')):
            with self.assertRaises(RuntimeError) as e:
                pac.fred_monthly_authenticated('AAA')
            self.assertNotIn('unit_test_only',str(e.exception))
    def test_no_key_preserves_csv(self):
        with mock.patch.dict(os.environ,{'FRED_API_KEY':''}), mock.patch.object(pac.v23,'fred_monthly',return_value={'2026-09':5.0}):
            self.assertEqual(pac.fred_monthly_authenticated('AAA').acquisition,'FRED_CSV_NO_KEY')
    def test_non_monthly_response_rejected(self):
        payload={'observations':[{'date':'2026-10-02','value':'5.12'}]}
        with mock.patch.dict(os.environ,{'FRED_API_KEY':'unit_test_only'}), mock.patch.object(pac.v23,'fetch_bytes',return_value=json.dumps(payload).encode()), mock.patch.object(pac.v23,'fred_monthly',return_value={'2026-09':5.0}):
            self.assertEqual(pac.fred_monthly_authenticated('AAA').acquisition,'FRED_CSV_FALLBACK')
