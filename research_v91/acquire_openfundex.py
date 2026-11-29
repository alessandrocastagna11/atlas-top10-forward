"""OpenFundex fallback, public CC-BY-4.0 dataset, pinned revision.
Only raw accounting fields plus identifiers are read, never forward targets or QA-filtered cohorts.
Normalized accounting concepts do not preserve original XBRL tag identity: exploratory only.
"""
import argparse,csv,gzip,hashlib,json,math
from pathlib import Path
import pandas as pd
from huggingface_hub import hf_hub_download
from surprise import signals,day
REV="a12f20990b4540ecc3db0e0294e985b7c81f58e9"
DATASET="ttchopper/openfundex"
FILES=("train.parquet","validation.parquet","test.parquet","recent.parquet")
COLS=["cik","ticker","adsh","fiscal_year","fiscal_quarter","filing_date","period_end_date","net_income","revenue"]
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(2**20),b''):h.update(chunk)
    return h.hexdigest()
def first_rows(df):
    df=df.copy()
    for c in ("filing_date","period_end_date"):df[c]=pd.to_datetime(df[c],errors="coerce")
    df=df[df.fiscal_quarter.isin(["Q1","Q2","Q3","FY"])]
    df=df[(df.filing_date>=df.period_end_date)&((df.filing_date-df.period_end_date).dt.days<=150)&(df.filing_date<="2025-12-10")]
    df=df.sort_values(["cik","fiscal_year","fiscal_quarter","filing_date","adsh"])
    # Do not silently combine different fiscal year-end dates or later restatements.
    return df.drop_duplicates(["cik","fiscal_year","fiscal_quarter"],keep="first")
def check_anchor(df):
    # Discrete vs year-to-date sanity check, using published Apple FY2023 values.
    a=df[(df.cik==320193)&(df.fiscal_year==2023)].set_index("fiscal_quarter")
    anchors={"Q1":117154e6,"Q2":94836e6,"Q3":81797e6,"FY":383285e6}
    observed={}
    for k,v in anchors.items():
        if k not in a.index:raise SystemExit("OpenFundex Apple quarter anchor missing "+k)
        x=float(a.loc[k,"revenue"]);observed[k]=x
        if not math.isclose(x,v,rel_tol=.005):raise SystemExit(f"Quarter duration/amount anchor failed {k}: {x} != {v}")
    return observed
def convert(df):
    result=[]
    for year,g in df.groupby("fiscal_year"):
        q={r.fiscal_quarter:r for r in g.itertuples()}
        for metric,col,tag in [("income","net_income","NetIncomeLoss"),("revenue","revenue","Revenues")]:
            for quarter in ("Q1","Q2","Q3"):
                if quarter not in q:continue
                r=q[quarter];v=float(getattr(r,col))
                if not math.isfinite(v):continue
                result.append(dict(metric=metric,tag=tag,end=r.period_end_date.date().isoformat(),filed=r.filing_date.date().isoformat(),value=v,accession=str(r.adsh),source="OPENFUNDEX_NORMALIZED_"+quarter))
            if not all(k in q for k in ("Q1","Q2","Q3","FY")):continue
            a,b,c,d=[q[k] for k in ("Q1","Q2","Q3","FY")]
            chain=[a,b,c,d]
            if any(not 70<=(y.period_end_date-x.period_end_date).days<=112 for x,y in zip(chain,chain[1:])):continue
            if any(r.filing_date>=d.filing_date for r in chain[:3]):continue
            vals=[float(getattr(r,col)) for r in chain]
            if not all(math.isfinite(x) for x in vals):continue
            result.append(dict(metric=metric,tag=tag,end=d.period_end_date.date().isoformat(),filed=d.filing_date.date().isoformat(),value=vals[3]-sum(vals[:3]),accession=str(d.adsh),source="OPENFUNDEX_FY_MINUS_Q1_Q2_Q3",components=[str(r.adsh) for r in chain[:3]]))
    return result
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--annual",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    src=args.annual.read_bytes()
    entities=json.loads(gzip.decompress(src))["entities"]
    identities={s:int(x["cik"]) for s,x in entities.items() if x.get("cik")}
    parts=[];hashes={}
    for f in FILES:
        path=hf_hub_download(repo_id=DATASET,repo_type="dataset",filename=f,revision=REV)
        hashes[f]=sha(path)
        data=pd.read_parquet(path,columns=COLS)
        parts.append(data[data.cik.isin(set(identities.values())|{320193})])
        print(f,len(data),hashes[f],flush=True)
    df=first_rows(pd.concat(parts,ignore_index=True))
    anchors=check_anchor(df)
    rows=[];events=[];audit={}
    for t,cik in sorted(identities.items()):
        r=convert(df[df.cik==cik])
        s=signals(r)
        rows.extend(dict(ticker=t,cik=cik,**x) for x in r)
        events.extend(dict(ticker=t,cik=cik,**x) for x in s)
        audit[t]={"cik":cik,"rows":len(r),"signals":len(s)}
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"quarterly_first_facts.json.gz").write_bytes(gzip.compress(json.dumps(rows,sort_keys=True,separators=(",",":")).encode(),mtime=0))
    with (args.out/"surprises.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["ticker","cik","metric","end","filed","tag","accession","source","surprise","forecast","actual","history_n"])
        writer.writeheader();writer.writerows(events)
    manifest={"provider":DATASET,"revision":REV,"license":"CC-BY-4.0","attribution":"Luke Danielson, OpenFundex, https://huggingface.co/datasets/ttchopper/openfundex","source_file_sha256":hashes,"annual_identity_sha256":hashlib.sha256(src).hexdigest(),"issuer_count":len(identities),"rows":len(rows),"signals":len(events),"by_issuer":audit,"apple_fy2023_discrete_revenue_anchor":anchors,"limitations":["Normalized financial concepts, not verified original tags or point-in-time restatement vintages.","First available filing date in this retrospective dataset, not actual earnings release.","CIK mapping inherited from archived annual mapping, not independently PIT verified.","Apple anchor checks quarterly values, not all issuers; fiscal year and quarter labels assumed correct for other issuers.","No forward-looking target or QA-filtered columns used."]}
    for name in ("quarterly_first_facts.json.gz","surprises.csv"):manifest[name+"_sha256"]=sha(args.out/name)
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("OPENFUNDEX_SUMMARY",len(rows),len(events),sum(x["signals"]>0 for x in audit.values()),flush=True)
    if not events:raise SystemExit("No usable quarterly signals")
if __name__=="__main__":main()
