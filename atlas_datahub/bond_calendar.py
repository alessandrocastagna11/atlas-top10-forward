"""Scheduled sovereign auctions, not confirmed individual offers."""
from .bonds import PAGES, get, discover, iso, BondStore
import argparse,json
from pathlib import Path
SOURCE="https://www.imprebanca.it/documents/20117/47593/Calendario-Emissioni-Titoli-di-Stato-2026.pdf/16ecc16f-2ed5-d669-40d8-f80cbd88592c"
DECEMBER=[("2026-12-07","COMMUNICATION","BOT"),("2026-12-07","COMMUNICATION","MEDIUM_LONG"),
          ("2026-12-10","AUCTION","BOT"),("2026-12-11","AUCTION","MEDIUM_LONG"),
          ("2026-12-14","SETTLEMENT","BOT"),("2026-12-15","SETTLEMENT","MEDIUM_LONG")]
def calendar_view(asof,notices):
    return {"state":"SCHEDULE_ONLY_NOT_CONFIRMED","asof":asof.isoformat(),
            "scheduled":[{"date":d,"kind":k,"segment":s,"source":SOURCE,"source_page":15}
                         for d,k,s in DECEMBER if d>=asof.isoformat()],
            "official_notices":[x for x in notices if x["publication_date"]<=asof.isoformat()],
            "notice_state":"LINKS_ONLY_NOT_PARSED",
            "coverage":"DECEMBER_2026_REVIEWED_ONLY","execution_state":"EXECUTION_BLOCKED"}
def main():
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--asof",required=True,type=iso)
    a=p.parse_args()
    notices=discover(get(PAGES["announcements"],3000000).decode("utf-8"),"announcements")
    r=calendar_view(a.asof,notices);key=BondStore(a.db).save("AUCTION_CALENDAR",r)
    print(json.dumps({"state":r["state"],"events":len(r["scheduled"]),"notices":len(r["official_notices"]),"snapshot_sha256":key},indent=2))
if __name__=="__main__":main()
