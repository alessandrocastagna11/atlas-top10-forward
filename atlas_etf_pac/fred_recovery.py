"""Read the same official FRED monthly series through its public table endpoint.
No proxy data, interpolation, or modification of the frozen V2.3 model.
"""
import csv, io, math, re, datetime as dt
from html.parser import HTMLParser
from urllib.request import Request, urlopen

SERIES={'AAA','BAA','GS10'}

class Table(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        if tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None and self.row is not None:
            self.row.append(''.join(self.cell).strip());self.cell=None
        if tag=='tr' and self.row is not None:
            self.rows.append(self.row);self.row=None;self.cell=None

def parse_table(raw,series):
    if series not in SERIES:raise ValueError('unsupported FRED series')
    parser=Table();parser.feed(raw.decode('utf-8-sig','replace'))
    metadata={r[0].strip().rstrip(':'):r[1].strip() for r in parser.rows if len(r)==2}
    if metadata.get('Series ID')!=series or metadata.get('Frequency')!='Monthly' or metadata.get('Units')!='Percent':
        raise ValueError('FRED table identity/frequency/units not verified')
    out={}
    for r in parser.rows:
        if len(r)!=2 or not re.fullmatch(r'\d{4}-\d{2}-01',r[0]):continue
        try:
            d=dt.date.fromisoformat(r[0]);v=float(r[1])
            if not math.isfinite(v):continue
        except ValueError:continue
        key=d.isoformat()[:7]
        if key in out and out[key]!=v:raise ValueError('conflicting duplicate FRED observations')
        out[key]=v
    if len(out)<120:raise ValueError('FRED table insufficient history')
    return out

def table_monthly(series,request_get=None):
    if series not in SERIES:raise ValueError('unsupported FRED series')
    url='https://fred.stlouisfed.org/data/'+series
    if request_get is None:
        def request_get(url):
            req=Request(url,headers={'User-Agent':'Mozilla/5.0 Atlas','Accept':'text/html','Cache-Control':'no-cache'})
            with urlopen(req,timeout=20) as res:return res.read(4_000_001)
    raw=request_get(url)
    if len(raw)>4_000_000:raise ValueError('oversized FRED response')
    return parse_table(raw,series)
