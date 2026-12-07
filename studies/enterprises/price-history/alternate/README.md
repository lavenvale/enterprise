# Alternate historical price receipts

These receipts describe independent datasets, not one continuous or directly comparable time series. No vendor or academic price records are committed here.

## New York Stock Exchange, 1815–1925 (monthly)

The [Old NYSE Project, Yale SOM](https://som.yale.edu/centers/international-center-for-finance/data/historical-financial-research-data/new-york-exchange) posts its revised [2021 security-level CSV](https://som.yale.edu/sites/default/files/2022-02/nyse-monthly-price-1815-1925-updated-2021-09-04-with-labels.csv). Data made available through the International Center for Finance at Yale University. The [research paper](https://repec.som.yale.edu/icfpub/publications/2488.pdf#page=6) explains contemporaneous newspaper and exchange sources. The [2021 revision notes](https://som.yale.edu/sites/default/files/2022-01/UpdateNotes-2021-09-04.pdf) record 940 observations recovered from Commercial and Financial Chronicle plus four corrections. Yale's separate *Government Security Prices* sheets can include interpolations and are not included.

Verified 68,850 positive prices, 671 security columns, January 1815–December 1925 inclusive. Only 25,159 prices are marked Equity and 3 Debt in the source's Class row; the rest are blank/NA class. Prices are not converted into daily observations. The white coverage plot displays counts, not prices. Yale asks for attribution; no explicit grant to republish the entire matrix was located. The source stays local/on demand.

![Monthly counts of source-observed prices, labeled by Yale source class](yale-monthly-coverage.png)

```sh
curl -fL 'https://som.yale.edu/sites/default/files/2022-02/nyse-monthly-price-1815-1925-updated-2021-09-04-with-labels.csv' -o /tmp/yale-old-nyse.csv
python yale_receipt.py /tmp/yale-old-nyse.csv
python plot_yale_coverage.py /tmp/yale-old-nyse.csv
```

## Official NYSE samples (four recent days)

[NYSE TAQ Closing Prices](https://www.nyse.com/data-products/catalog/taq-nyse-closing-prices/) has full history as a proprietary product. The public [TAQ sample directory](https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/) displayed four session dates with ten files once duplicates across TXT, XLS and XML presentations were excluded. All ten TXT files were downloaded and checked. [nyse-taq-receipt.json](nyse-taq-receipt.json) identifies each URL, hash, date and counted rows. To reproduce, download each receipt URL into one local directory and pass that directory to `python taq_receipt.py DIRECTORY`.

The sample has 65,565 distinct venue/security/session observations with positive last and volume and a matching last-trade date, or 28,559 distinct security/session observations after cross-venue deduplication. This is a **coverage count**, not a unified national last-price measure: retain the venue in price analyses because the same security can have different closes on different venues. A quote-only/stale record does not count. The sample contains multiple instrument classes including ETFs; the count is not unique companies. The full paid feed was not acquired; public raw redistribution terms were not verified for the sample.

## Other avenues assessed

- [CRSP via WRDS](https://libguides.princeton.edu/econ-finance/StocksUSA) has the broad 1925/26-forward historical exchange bridge, including 1962 AMEX and 1972 Nasdaq. It needs an institution or licensed access and a compatible public-deliverable policy. No raw data acquired here.
- [Cboe DataShop](https://datashop.cboe.com/equity-eod-summary) has national-exchange equities and ETFs excluding OTC, January 2010 onward as a paid delivery product; acquisition without first approving product rights and terms was not pursued.
- [Stooq](https://stooq.com/db/h/) returned a browser verification page to a direct request. No bypass was attempted and no raw data was obtained. Free access would not by itself establish redistribution permission.
- Third-party Yahoo-derived mirrors and current-index-constituent samples were not substituted for authoritative market-history archives. Available licenses on a mirror do not settle the upstream rights, and current constituents omit failed and delisted businesses.

Keep dated prices, corporate actions, and point-in-time issuer financials in separately keyed records. None of these price receipts by itself provides EPS or P/E.
