from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from atlas_datahub.crypto import CryptoStore,parse_market,parse_bars,identity,ProbeError,compare_bars,DAY

NOW=datetime(2026,12,6,12,tzinfo=timezone.utc)
def rows(now=NOW):
    return [{"id":f"coin-{i}","symbol":f"C{i}","name":f"Coin {i}","rank":i,
             "last_updated":now.isoformat(),"quotes":{"EUR":{"price":i,"market_cap":10000-i,"percent_change_24h":-1}}}
            for i in range(1,31)]
class CryptoTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=CryptoStore(Path(self.tmp.name)/"db")
    def test_top30_and_negative_change(self):
        r=parse_market(rows(),"CoinPaprika",NOW)
        self.assertEqual(len(r),30);self.assertEqual(r[0]["change"],-1)
        self.assertEqual(r[0]["asset_id"],"crypto:coinpaprika:coin-1")
    def test_missing_rank_not_backfilled(self):
        r=rows();r[0]["rank"]=31
        with self.assertRaises(ProbeError):parse_market(r,"CoinPaprika",NOW)
    def test_stale_and_future(self):
        for t in (NOW-timedelta(hours=1),NOW+timedelta(minutes=5)):
            with self.assertRaises(ProbeError):parse_market(rows(t),"CoinPaprika",NOW)
    def test_identity_not_symbol_only(self):
        self.assertIsNone(identity("CoinPaprika","fake-btc","BTC"))
        self.assertEqual(identity("CoinPaprika","btc-bitcoin","BTC"),"bitcoin")
        self.assertIsNone(identity("CoinGecko","bitcoin","ETH"))
    def test_persist_reopen_and_no_refresh_of_old_timestamp(self):
        r=parse_market(rows(),"CoinPaprika",NOW)
        a=self.store.save("MARKET_TOP30","CoinPaprika",r,NOW)
        b=self.store.save("MARKET_TOP30","CoinPaprika",r,NOW+timedelta(minutes=5))
        self.assertEqual(a,b)
        s=CryptoStore(self.store.store.path)
        self.assertEqual(s.latest_market(NOW+timedelta(minutes=10))["state"],"SHADOW_FRESH")
        self.assertEqual(s.latest_market(NOW+timedelta(hours=1))["state"],"STALE_OR_MISSING")
    def test_quota_and_circuit(self):
        self.store.reserve("CoinPaprika",NOW)
        with self.assertRaisesRegex(ProbeError,"RATE_WAIT"):CryptoStore(self.store.store.path).reserve("CoinPaprika",NOW+timedelta(seconds=1))
        def rate(*a):raise ProbeError("HTTP_429")
        with self.assertRaisesRegex(ProbeError,"HTTP_429"):
            self.store.request("CoinPaprika","https://api.coinpaprika.com/v1/tickers",{},get=rate,now=lambda:NOW+timedelta(seconds=6))
        with self.assertRaisesRegex(ProbeError,"CIRCUIT_OPEN"):self.store.reserve("CoinPaprika",NOW+timedelta(minutes=1))
    def test_utc_daily_excludes_current_bar(self):
        midnight=int(NOW.replace(hour=0).timestamp())
        r=[[midnight-i*DAY,"10","12","9","11","10","2",3] for i in range(7,-1,-1)]
        out=parse_bars({"error":[],"result":{"XXBTZEUR":r,"last":midnight}},"Kraken","bitcoin",NOW)
        self.assertEqual(len(out),7);self.assertEqual(out[-1]["session"],"2026-12-05")
        self.assertEqual(compare_bars(out,out)["within_1_percent"],7)
        with self.assertRaises(ProbeError):parse_bars({"error":[],"result":{"XXBTZEUR":r[1:],"last":midnight}},"Kraken","bitcoin",NOW)
    def test_binance_exact_close_time(self):
        midnight=int(NOW.replace(hour=0).timestamp())*1000
        r=[[midnight-i*DAY*1000,"10","12","9","11","2",midnight-i*DAY*1000+DAY*1000-1,"0",1,"0","0","0"] for i in range(7,-1,-1)]
        self.assertEqual(len(parse_bars(r,"Binance","bitcoin",NOW)),7)
        r[0][6]+=1
        with self.assertRaises(ProbeError):parse_bars(r,"Binance","bitcoin",NOW)
