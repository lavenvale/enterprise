# Annual disclosures and dated share closes

The frozen pilot uses [SEC EDGAR Companyfacts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) for US-GAAP facts behind filed 10-K and 10-K/A annual reports. Fiscal periods are dated explicitly, not assumed calendar years. USD figures are nominal; net income is signed. Prioritize reported parent net income and use consolidated profit/loss only where parent net income is unavailable. JPMorgan Chase's revenue means reported total **net** revenue, not gross interest receipts; it is not directly comparable to non-bank sales. Browse the exact XBRL concept and source accession columns for each number. Missing values are blank, never zero.

`period_start` and `period_end` are the reporting window. `as_of` on an annual row is the SEC filing date at which its included revenue/profit observations were available (a disclosure may have occurred earlier elsewhere). Choose the earliest eligible SEC filing we observed per concept/window and preserve its provenance. Later restatements do not silently overwrite earlier observations. A legacy Disney and Google predecessor keep their own CIKs and stop at the transition dates. ExxonMobil Holdings' July 2026 transition creates a separate registrant but it has no eligible full-year report in the snapshot. We do not backfill successors or sum predecessor economic histories.

## Valuation ring

**Historical annual-EPS multiple = dated unadjusted close ÷ last available audited annual diluted EPS.** It is not intrayear trailing-twelve-month P/E or a quote current on a later frame. Quotes are selected point observations, not a daily feed. The stock/class, date, price and filed source are retained in [quoted-closes.csv](quoted-closes.csv); source documents are the issuer's 10-K or third-party financing prospectus supplements filed on EDGAR that report actual market closes. No hypothetical threshold or chart digitization is used. The matching annual earnings disclosure must predate the quote day; no positive multiple is emitted for missing/zero/negative EPS. These late pilot quote observations avoid stock-split basis mismatch with their selected annual EPS; review the share-class and split basis before adding other dates.

A quote row includes the associated fiscal financials for convenience, not a second annual report. Its `as_of` equals `market_date` (the trading observation date, even if archived later). A chart can show the last observed quote with its date, or omit stale dots/rings. Do not interpolate up to a frame date or infer market cap from a stale or float-only share count. `market_cap` is blank in this pilot. An issuer-level combined P/E is not a sum of P/E ratios.

## Reproduction

No third-party Python packages required. The [source manifest](sources.json) records SEC URL and raw input SHA-256; cached JSON can be used offline. SEC can update the payload over time, so `--download` against a fresh cache can produce a different vintage. Use the SEC's [fair-access practices](https://www.sec.gov/about/developer-resources); set your own descriptive contact in `SEC_USER_AGENT`.

From this directory:

```sh
python build_financials.py --facts-dir /path/to/pinned/facts --output /tmp/rebuilt.csv --manifest /tmp/rebuilt.json
# Or fetch public live facts if you already have an appropriate SEC contact:
SEC_USER_AGENT='Your Research Project your-contact@example.com' python build_financials.py --facts-dir /tmp/gvmt-facts --download
```

EDGAR facts cover only issuers, periods, concepts and forms available in this pilot, not the history of private U.S. companies or a historical equity price universe. The earliest covered financial period does not imply that the issuer did not exist earlier.

## SEC Companyfacts expansion

The financial evidence includes three CIKs already attached to named graph entities:

| Graph entity | Identity evidence | Earliest allowed standalone fiscal start |
| --- | --- | --- |
| Diamondback Energy (1539838) | [SEC registration statement](https://www.sec.gov/Archives/edgar/data/1539838/000119312513251756/d548155ds1.htm) | 2013-01-01 |
| Marathon Petroleum (1510295) | [SEC annual filing](https://www.sec.gov/Archives/edgar/data/1510295/000151029525000012/mpc-20241231.htm) | 2012-01-01 |
| Phillips 66 (1534701) | [SEC annual filing](https://www.sec.gov/Archives/edgar/data/1534701/000153470113000006/psx_20121231-10k.htm) | 2013-01-01 |

The expansion adds 40 annual observation rows through FY2025: 34 revenue values and
40 signed USD net-income values. The six missing eligible revenue observations
stay blank; segment sales, pro-forma revenue and predecessor comparatives are not
substituted. These are filing-based annual observations only, not new as-of monthly
disclosures, market capitalization observations or price/earnings ratios. The
source manifest lists the three Companyfacts URLs and frozen payload digests.

## Precomputed Gaussian fit and coverage questions

The maximum-standard-deviation slider defaults to 3σ and ranges from 1σ to 4σ.
It only changes the drawn shading and contour extent, not the fit, weights, or
count. The Pages build regenerates the dated fits from the exported evidence on
each build. When new evidence lands, rerun the archive export and fit build before
comparing changed monthly or yearly fits; missing evidence remains missing.

Every build emits documented/as-of and reconstructed month-end and year-end
records, including the partial final period. Each metric/frame stores the
eligible and named-graph counts, explicitly null results and reasons when
unsupported, and fitted center, two principal standard deviations, and angle
when supported. The precomputed `companyCoverage` index tracks eligible,
documented, and interpolated periods for each graph company and metric; it
does not imply that every registry row is a named issuer with financials.

Before a value can enter a fit, the evidence must answer:

1. Which reviewed legal entity and, for prices, security/share class does it describe?
2. What fiscal period or market date does it measure, and when was it made public?
3. Are the accounting basis, currency, units, and period length comparable?
4. For market cap and P/E, is the dated market observation compatible with the
   reported shares or four-quarter earnings? Market cap cannot use non-affiliate
   float as a substitute, and P/E is not defined for nonpositive earnings.
5. Is there enough comparable evidence across both graph dimensions to fit this date?
6. If a gap is reconstructed, do valid same-company anchors surround it within
   18 months for revenue/profit or six months for market metrics? No value is
   extrapolated, and no P/E estimate crosses a known earnings change. Estimates
   may use later evidence and are never labeled as known on the earlier date.

Figures are layout statistics, not geography or a census of economic wealth.
Only positive profits are fit weights; losses stay in the financial evidence.
The as-of series may use the last annual filing inside its allowed freshness
window; a monthly frame is not a monthly financial statement. The reconstruction
is a separately selectable layer, not a substitute when no anchors exist.

## Pre-acquisition U.S. Steel and Marathon Oil disclosures

This cohort pins two SEC Companyfacts captures and adds 31 annual disclosures for reviewed graph IDs, each with a reported revenue and signed parent net-income amount in nominal USD. Figures are historical and do not populate post-acquisition financials.

- **United States Steel Corporation**, CIK 1163302: [2001 USX separation](https://www.sec.gov/Archives/edgar/data/1163302/000095017202000012/s273249.txt), [FY 2024 Form 10-K](https://www.sec.gov/Archives/edgar/data/1163302/000116330225000018/x-20241231.htm), and [June 18, 2025 merger completion filing](https://www.sec.gov/Archives/edgar/data/1163302/000110465925060674/tm2517314d1_8k.htm). This bounded series starts no earlier than the first full post-separation fiscal year and ends before the Nippon Steel North America closing. It does not transfer accounting observations to the parent or to the historical 1901 constituent entities. The [issuer’s statements](https://www.ussteel.com/investors) are a discovery link; the SEC filing is the primary metric source.
- **Marathon Oil Corporation**, CIK 101778: [Marathon Petroleum separation](https://www.sec.gov/Archives/edgar/data/101778/000010177811000040/exhibit99-1.htm), [FY 2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/101778/000010177824000023/mro-20231231.htm), and [November 22, 2024 acquirer closing announcement](https://www.conocophillips.com/news-media/story/conocophillips-completes-acquisition-of-marathon-oil-corporation/). First full post-spin fiscal year is 2012; the acquirer’s statements and Marathon Petroleum’s statements are not Marathon Oil’s. Its legacy issuer IR is not substituted with acquirer disclosures.

The new observations have no verified dated share-price or compatible TTM P/E inputs and add no market capitalization or P/E rows; no non-affiliate float or merger consideration is treated as current market cap. U.S. Steel FY2024 net earnings of $384m and Marathon Oil FY2023 net income of $1,554m were cross-checked against their 10-K statements. The previous 216 observation rows are unchanged, taking the source ledger to 247.
