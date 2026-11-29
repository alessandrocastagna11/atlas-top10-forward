"""Download using SEC public API, with archived issuer identities and audit."""
import argparse, csv, gzip, hashlib, json, os, time, urllib.request, urllib.error
from pathlib import Path
from surprise import extract,signals

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--annual",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--max-issuers",type=int,default=0)
    args=p.parse_args()
    agent=os.environ.get("SEC_USER_AGENT","").strip()
    if not agent:agent="Atlas V9.1 Research/1.0 (project contact: https://github.com/alessandrocastagna11/atlas-top10-forward/issues)"
    if "@" not in agent and "https://" not in agent:raise SystemExit("Set an identifiable project and contact.")
    src=args.annual.read_bytes()
    entities=json.loads(gzip.decompress(src))["entities"]
    tickers=sorted((s,int(x["cik"])) for s,x in entities.items() if x.get("cik"))
    if args.max_issuers:tickers=tickers[:args.max_issuers]
    args.out.mkdir(parents=True,exist_ok=True)
    allrows=[]; events=[]; audit={}
    for i,(ticker,cik) in enumerate(tickers):
        url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
        try:
            for n in range(3):
                try:
                    time.sleep(.25)
                    req=urllib.request.Request(url,headers={"User-Agent":agent,"Accept":"application/json","Accept-Encoding":"gzip"})
                    with urllib.request.urlopen(req,timeout=25) as f:raw=f.read()
                    if raw[:2]==b"\x1f\x8b":raw=gzip.decompress(raw)
                    j=json.loads(raw);break
                except urllib.error.HTTPError as e:
                    if e.code in (403,429):raise SystemExit(f"SEC refused access ({e.code}); stopped to respect fair-access policy.")
                    if n==2:raise
                    time.sleep(2**n)
                except (urllib.error.URLError,TimeoutError,ValueError):
                    if n==2:raise
                    time.sleep(2**n)
            rows=extract(j); sig=signals(rows)
            allrows.extend(dict(ticker=ticker,cik=cik,**x) for x in rows)
            events.extend(dict(ticker=ticker,cik=cik,**x) for x in sig)
            audit[ticker]={"cik":cik,"status":"OK" if rows else "NO_QUARTERS","rows":len(rows),"signals":len(sig),"raw_sha256":hashlib.sha256(raw).hexdigest()}
        except Exception as e:
            audit[ticker]={"cik":cik,"status":"ERROR","error":str(e)[:160]}
        print(f"{i+1}/{len(tickers)} {ticker}: {audit[ticker]['status']}",flush=True)
    (args.out/"quarterly_first_facts.json.gz").write_bytes(gzip.compress(json.dumps(allrows,separators=(",",":"),sort_keys=True).encode(),mtime=0))
    with (args.out/"surprises.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["ticker","cik","metric","end","filed","tag","accession","source","surprise","forecast","actual","history_n"])
        writer.writeheader();writer.writerows(events)
    manifest={"annual_identity_sha256":hashlib.sha256(src).hexdigest(),"issuer_count":len(tickers),
          "rows":len(allrows),"signals":len(events),"by_issuer":audit,
          "limitations":["Historical CIK/ticker matches inherited from prior archive; not certified point-in-time mapping.","SEC filing date, not necessarily earnings announcement date.","Net income dollars, not EPS or analyst consensus.","No quarterly release timestamp; use strictly later trading session.","Only filtered first-filed facts persisted, not complete filings."]}
    for name in ("quarterly_first_facts.json.gz","surprises.csv"):
        manifest[name+"_sha256"]=hashlib.sha256((args.out/name).read_bytes()).hexdigest()
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    if not events:raise SystemExit("No usable surprises acquired; cannot report a backtest.")
if __name__=="__main__":main()
