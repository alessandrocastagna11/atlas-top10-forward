import unittest
from datetime import date,timedelta
from surprise import extract,signals
class Tests(unittest.TestCase):
    def make(self):
        rows=[]
        for i in range(23):
            a=date(2013+i//4,1+3*(i%4),1)
            b=date(2013+(i+1)//4,1+3*((i+1)%4),1)-timedelta(days=1)
            f=b+timedelta(days=35)
            rows.append(dict(start=str(a),end=str(b),filed=str(f),val=100+i*i,accn=str(i),form="10-Q"))
        return {"facts":{"us-gaap":{"NetIncomeLoss":{"units":{"USD":rows}}}}}
    def test_causal(self):
        j=self.make();r=extract(j);s=signals(r);self.assertGreater(len(s),0)
        cutoff="2017-12-31"
        self.assertEqual([x for x in s if x["filed"]<=cutoff],signals([x for x in r if x["filed"]<=cutoff]))
    def test_restated_later(self):
        j=self.make();r=extract(j)
        x=dict(j["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"][0])
        x["filed"]="2013-06-15";x["val"]=99999
        j["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"].append(x)
        self.assertEqual(r,extract(j))
    def test_no_ytd(self):
        j={"facts":{"us-gaap":{"NetIncomeLoss":{"units":{"USD":[dict(start="2019-01-01",end="2019-06-30",filed="2019-08-01",val=400,form="10-Q")]}}}}}
        self.assertEqual(extract(j),[])
    def test_q4(self):
        items=[dict(start="2020-01-01",end="2020-03-31",filed="2020-05-01",val=10,form="10-Q"),dict(start="2020-04-01",end="2020-06-30",filed="2020-08-01",val=20,form="10-Q"),dict(start="2020-07-01",end="2020-09-30",filed="2020-11-01",val=30,form="10-Q"),dict(start="2020-01-01",end="2020-12-31",filed="2021-02-01",val=100,form="10-K")]
        j={"facts":{"us-gaap":{"NetIncomeLoss":{"units":{"USD":items}}}}}
        q=[x for x in extract(j) if x["source"]!="DIRECT"]
        self.assertEqual(len(q),1);self.assertEqual(q[0]["value"],40);self.assertEqual(q[0]["filed"],"2021-02-01")
if __name__=="__main__":unittest.main()
