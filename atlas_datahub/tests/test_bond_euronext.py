import unittest
from datetime import datetime,timezone
from atlas_datahub.bond_euronext import parse,HEADER
class EuronextTests(unittest.TestCase):
    def row(self,**changes):
        r={k:"-" for k in HEADER}
        r.update(TradingDateTime="2026-12-04T15:00:00Z",PublicationDateTime="2026-12-04T15:00:01Z",
                 MifidInstrumentID="IT0005416570",MifidPrice="98.489",MifidQuantity="1000",MifidPriceNotation="PERC",
                 MifidCurrency="EUR",NotionalCurrency="EUR",Venue="MOTX",TradeUniqueIdentifier="x",NumberOfTransactions="1")
        r.update(changes)
        return ",".join(r[k] for k in HEADER)
    def parse(self,*rows):
        b=("Euronext Terms\n"+",".join(HEADER)+"\n"+"\n".join(rows)).encode()
        return parse(b,[{"isin":"IT0005416570","kind":"BTP"}],datetime(2026,12,6,tzinfo=timezone.utc),"2026-12-04")
    def test_valid(self):
        rows,_=self.parse(self.row())
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["basis"],"DELAYED_LAST_TRADE_UNQUALIFIED")
    def test_cancel(self):
        rows,_=self.parse(self.row(),self.row(MmtModificationIndicator="CANC"))
        self.assertEqual(rows,[])
    def test_venue_and_date(self):
        rows,_=self.parse(self.row(Venue="XPAR"),self.row(TradingDateTime="2026-12-03T15:00:00Z"))
        self.assertEqual(rows,[])

    def test_notional_quantity(self):
        rows,_=self.parse(self.row(MifidQuantity="",MifidNotionalAmount="10000"))
        self.assertEqual(len(rows),1)
    def test_compact_timestamp(self):
        rows,_=self.parse(self.row(TradingDateTime="20261204-15:00:00.123456789Z"))
        self.assertEqual(len(rows),1)

    def test_earlier_simultaneous_trades_do_not_block_later_price(self):
        rows,_=self.parse(self.row(),self.row(TradeUniqueIdentifier="y",MifidPrice="99"),self.row(TradeUniqueIdentifier="z",TradingDateTime="2026-12-04T15:00:01Z",PublicationDateTime="2026-12-04T15:00:02Z",MifidPrice="98"))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["price"],"98")
    def test_latest_simultaneous_price_ambiguity(self):
        rows,_=self.parse(self.row(),self.row(TradeUniqueIdentifier="y",MifidPrice="99"))
        self.assertEqual(rows,[])
    def test_conflicting_id_stays_quarantined(self):
        rows,_=self.parse(self.row(),self.row(MifidPrice="99"),self.row(TradeUniqueIdentifier="z",TradingDateTime="2026-12-04T15:00:01Z",PublicationDateTime="2026-12-04T15:00:02Z"))
        self.assertEqual(rows,[])
