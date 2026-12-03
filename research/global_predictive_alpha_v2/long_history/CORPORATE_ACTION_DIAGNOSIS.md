# Corporate-action diagnosis — 2026-12-03
Source: completed run 47120456417 (commit ad07be38ac5debc3a1f02e79ade57511ab91cfd9), artifact 15731671204 SHA256 3951a481bf00fa3655042a20f5b0cd9849884beee2135c8f46cd025f3b62c841. Inspected results_diagnostic.csv and suspension_ledger.csv; compared legacy counts with run 47117151520. Side-pocket stale episodes: Top100 17, Top200 25, Full 41; 58 distinct historical labels in union; zero delayed observed sales and all claims unresolved at end. Counts and order counts match legacy full runs; legacy did not log event identities, so exact event-by-event parity not independently established. Old kernel writes q=0 and basis=0 after stale>20 without sale/cash/tax-loss credit. Corporate-action settlements are absent.
## Top100 case review
Public sources confirm corporate acquisition for the following labels, with date proximity to last observed quote. These facts do not authorize computing cash from adjusted-unit quantities; reconstruct raw-share basis and actual receipt date, merger ratio, fractional shares, FX if any and settlement rules first. Do not equate transaction announcement with consummation, or index removal with an executable sale.
| Label | Last observed | Event / evidence | Source |
|---|---|---|---|
| AGN-201503 | 2015-03-16 | Actavis acquired Allergan 2015-03-17; $129.22 + 0.3683 ordinary share | https://www.sec.gov/Archives/edgar/data/850693/000119312515096184/d894643d8k.htm |
| ATI-199906 | 1999-06-29 | AirTouch/Vodafone 1999-06-30; $9 + 0.5 then-current ADR | https://www.sec.gov/Archives/edgar/data/5907/000095012301002737/y46947ex99-1.txt ; https://www.sec.gov/Archives/edgar/data/839923/000102123102000133/vodafone.htm |
| AWE-200410 | 2004-10-26 | AT&T Wireless/Cingular, $15 cash | https://www.sec.gov/Archives/edgar/data/1130452/000095014404011004/g91620e10vq.htm |
| BLS-200612 | 2006-12-29 | BellSouth/AT&T, 1.325 AT&T shares | https://www.sec.gov/Archives/edgar/data/732717/000095012306015733/y28428e8vk.txt |
| BR-200603 | 2006-03-31 | Burlington Resources/ConocoPhillips, $46.50 + 0.7214 shares | https://www.sec.gov/Archives/edgar/data/1163165/000110465906031262/a06-9807_110q.htm |
| BRY-198604 | 1986-04-17 | Beatrice/KKR acquisition on 1986-04-17; final consideration not reconciled | https://www.beatriceco.com/history/historical_financial/index.html |
| FBF-200403 | 2004-03-31 | FleetBoston/Bank of America 2004-04-01; 0.5553 then-current BAC shares | https://investor.bankofamerica.com/regulatory-and-other-filings/select-sec-filings/content/0000895527-04-000033/bacfleetpress1.htm |
| GF-198511 | 1985-11-01 | General Foods/Philip Morris 1985; historical label mapped to Postum Cereal predecessor; $120 reported deal terms, exact settlement to verify | https://www.sec.gov/Archives/edgar/data/1103982/000095013001501478/ds1a.txt ; https://www.washingtonpost.com/archive/politics/1985/09/28/philip-morris-to-buy-general-foods/501ef46e-43d0-43d2-a665-d56939b3cea0/ |
| GO-198406 | 1984-06-15 | Gulf/Chevron 1984 acquisition; corporate history confirms, precise settlement not reconstructed | https://www.chevron.com/who-we-are/history |
| I-199603 | 1996-03-29 | UNRESOLVED identity and event | none |
| KRA-198812 | 1988-12-07 | Kraft/Philip Morris 1988, $106 cash reported deal terms; final settlement date not reconciled | https://www.sec.gov/Archives/edgar/data/1103982/000095013001501478/ds1a.txt ; https://www.latimes.com/archives/la-xpm-1988-12-06-fi-843-story.html |
| NB-198509 | 1985-09-09 | Nabisco Brands/RJ Reynolds merger 1985-09-10; final package not reconciled | https://www.mondelezinternational.com/about-us/who-we-are/our-history/ |
| RAI-201707 | 2017-07-24 | Reynolds American/BAT 2017-07-25; $29.44 + 0.5260 BAT ordinary share represented by ADS | https://www.bat.com/media/press-releases/_2017/july/Jul_25-BAT_Completes_Acquisition_of_Reynolds |
| SGP-200911 | 2009-11-03 | Schering-Plough/Merck; $10.50 + 0.5767 new Merck shares | https://www.sec.gov/Archives/edgar/data/310158/000119312509223917/d8k.htm |
| SRD-198706 | 1987-06-29 | Sohio/BP 1987, remaining stake acquired; exact per-share proceeds not reconciled | https://www.bp.com/en-US/about-us/who-we-are/our-history |
| TG-198109 | 1981-09-25 | Texasgulf/Elf Aquitaine takeover 1981; final receipt terms/date not reconciled | https://fraser.stlouisfed.org/title/direct-investment-united-states-foreign-government-owned-companies-1974-1981-335/fulltext |
| WYE-200910 | 2009-10-15 | Wyeth/Pfizer; $33 + 0.985 Pfizer shares | https://www.sec.gov/Archives/edgar/data/78003/000115752309007071/a6076404.htm |

Historical name matching from https://github.com/Johnbrick123/sp500-data/blob/main/pre1996/departed_labels.csv ; retrospective label cross-check, not certified issuer/transaction ledger. 16/17 Top100 labels have documented acquisition matches, one unresolved identity. Nine modern cases have documented merger terms; seven older have transaction evidence but incomplete terms/settlement. Remaining 41 distinct labels outside Top100 not individually researched in this audit.
## Re-run results (full 1972-2024)
| Universe | Legacy CAGR | Strict pending CAGR (last mark / zero mark) | Side pocket CAGR (last mark / zero mark) | Side pocket unresolved claims |
|---|---:|---:|---:|---:|
| Full | 3.7623% | 3.6870% / 2.8146% | 5.2423% / 3.5912% | 41 |
| Top100 | 7.3257% | 6.1778% / 4.5962% | 8.1020% / 7.2864% | 17 |
| Top200 | 5.5248% | 7.1693% / 6.4270% | 6.9263% / 5.4518% | 25 |
Passive 10.1704%. Mark-based results are diagnostics only: terminal claims are not liquid cash. Strict retention severely blocks slots, side-pocket zero-mark not exact recovery. No complete corporate actions ledger or corrected realized-performance claim. Next: event-level verified settlement in raw/adjusted basis with tests and common accounting across all universes. No PAPER modification.