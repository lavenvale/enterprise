# National exchange and SEC issuer seed

**Observation date: December 7, 2026.** This is a starting graph population,
not a count of the country's operating companies. It deliberately keeps
registered exchanges, traded securities, SEC registrants, and economic sectors
as distinct units.

| Measure | Observations |
|---|---:|
| SEC Section 6(a) registered venues checked | 29 |
| Non-test directory securities | 13,269 |
| Of those, exactly and uniquely linked to a compatible SEC CIK | 7,080 |
| Unlinked non-test securities retained | 6,189 |
| Distinct directory-linked CIKs | 6,001 |
| Distinct CIKs with a qualifying recent periodic SEC filing | 8,994 |
| CIK intersection | 5,582 |
| CIK union | 9,413 |
| NAICS target sectors | 20 |

## Evidence and cutoffs

- **Security directories:** [Nasdaq Trader's listing files and definitions](https://www.nasdaqtrader.com/trader.aspx?id=symboldirdefs), both stamped December 7 at 12:11 Eastern (HTTP Last-Modified 17:11 UTC). Their listing labels cover Nasdaq, NYSE, NYSE American, NYSE Arca, Cboe BZX, TXSE, and test rows for IEX and NYSE Texas. A venue hosting trades is not necessarily the security's listing exchange. An unobserved venue or dual listing is not a negative finding.
- **Registry:** [SEC National Securities Exchanges](https://www.sec.gov/about/divisions-offices/division-trading-markets/national-securities-exchanges). Each registered Section 6(a) venue is audited; Section 6(g) futures notice filings are out of scope. Options-only registration or an exchange still launching does not imply it has an equity issuer roster.
- **Newer venues:** Code F in the observed Nasdaq Trader directory is independently corroborated by [TXSE's primary-listing announcement](https://www.txse.com/press/texas-stock-exchange-celebrates-move-of-energy-transfer-partnership-s-primary-listings): ET, SUN, SUNC and USAC are all present as F and uniquely link to SEC CIKs with exchange TXSE. TXSE had 27 non-test securities in the file (13 ETF, 14 non-ETF of unresolved overall security type), not 27 companies. Its [independent full listing page](https://www.txse.com/listings/all-listings) is dynamic and was not used to assert total parity. [Nasdaq Texas](https://ir.nasdaq.com/node/110101) and [NYSE Texas](https://www.nyse.com/markets/nyse-texas) support dual listings; observed evidence, missing dual coverage and other venues are in `venue-evidence.csv`. No 24X, GIX, LTSE, MX2 or other missing primary-directory rows are manufactured.
- **Exact CIK link:** Match a Nasdaq/ACT, CQS or Nasdaq alternate symbol to the fresh [SEC ticker/exchange snapshot](https://www.sec.gov/files/company_tickers_exchange.json) with compatible exchange labels, then require exactly one compatible CIK. SEC populated broader labels such as NYSE (not necessarily tape-specific) and Nasdaq; ticker matches for another exchange remain unresolved. No fuzzy join, punctuation stripping, namesake inference, or historical ticker carryback. Source revision for the SEC ticker file was December 4, 2026 21:03 UTC.
- **Periodic activity:** SEC quarterly EDGAR master indexes for July 1, 2025
  through December 7, 2026; most recent actual dated record **December 4** and
  current-quarter source header **December 5**. Original or amended 10-K,
  10-Q, 20-F, 40-F and 1-K qualify. Normalization strips the `/A` suffix
  while retaining exact source path. Filers are keyed by CIK, not title.
  A recent filing is evidence of reporting activity, not proof of a
  currently active Exchange Act registration, domestic incorporation,
  listing or operating company. Forms 15 and 15F are context (not an
  automatic legal status decision). BDC and fund form observations are
  positive signals when present, not an exhaustive status taxonomy.
  See [SEC BDC definitions](https://www.sec.gov/open/datasets-bdc.html).
- **Non-ETF is not an operating firm:** preferred issues, debt, rights,
  warrants, depositary receipts, closed-end funds and other classes can
  appear. Investment-firm, ETF, funds, foreign registrants and
  private-securities issuers may appear in the data but are not counted
  as verified domestic operating firms. Multiple share classes can share
  one CIK, and affiliates can have different CIKs. Missing or unknown is
  preserved, not classified as false.

## Sector targeting and measured coverage

The [official Census release workbook](https://www.census.gov/naics/2022NAICS/2-6%20digit_2022_Codes.xlsx)
provides the complete 2022 NAICS US 2–6 digit target tree (20 sectors,
2,125 hierarchy lines). Economy-wide coverage **includes sector 92**
as a research target; it does not imply public-administration agencies
are traded companies. To recurse, start at each sector and use the
catalogued hierarchy: three-digit codes descend from two-digit
sectors (respect 31–33, 44–45, 48–49 ranges), then use code prefixes
3→4→5→6. Source-backed issuer and establishment classifications should
remain separate; a diversified registrant can have multiple establishments.

The separately published [SEC SIC list](https://www.sec.gov/search-filings/standard-industrial-classification-sic-code-list)
has 444 definitions. An exact CIK join to the existing frozen SEC
fiscal-window study yields 4,267 CIKs across 355 recognized SEC SIC
codes, 157 CIKs with an observed code absent from the SEC dictionary,
and 4,989 without an observation in that particular study. Neither SIC
groups nor the observed-sector labels in other datasets establish a
2022 NAICS sector. **No NAICS issuer denominator is currently measured**;
every sector has an explicit `not_established` marker.

## Build and check

Generated CSVs and exact input SHA-256/byte/header receipts are included.
Raw bulk downloads stay outside the repository. Reproduction on the
frozen inputs needs Python 3.11+, `lxml`, and `openpyxl`:

```sh
python build_seed.py /path/to/frozen-inputs
python sic_coverage.py
python -m unittest -v test_seed
```

`fetch_inputs.py /path/to/inputs --user-agent 'Project (you@example.org)'`
retrieves publicly reachable inputs sequentially and obeys SEC fair
access guidance. The stable endpoints are live, not immutable; a future
fetch is not an exact historical replay. Do not substitute a future
directory or annual-filing cohort while retaining this snapshot date.
Update and disclose the observation and quarter windows when refreshing.
