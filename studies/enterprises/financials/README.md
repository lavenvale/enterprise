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
