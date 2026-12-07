# WIKI/PRICES historical equity prices: acquisition and coverage audit

This lane inventories a frozen price archive; it does not republish prices
or imply that a present-day ticker or CIK identifies a historical security.

## Provenance and handling

1. **Original:** Quandl WIKI/PRICES, a community-maintained US end-of-day
   prices/corporate-actions product; Quandl was subsequently acquired by
   Nasdaq. [Original product listing](https://data.nasdaq.com/data/WIKI-wiki-eod-stock-prices)
   and [original WIKIP documentation route](https://data.nasdaq.com/databases/WIKIP/documentation).
   [An archived community issue reproducing the provider notice](https://github.com/quantopian/zipline/issues/2145)
   dates discontinuation of active support to April 2018. The official
   [small data endpoint](https://data.nasdaq.com/api/v3/datatables/WIKI/PRICES.json?date=2018-03-27&ticker=AAPL)
   returned HTTP 403 from the study environment; the mirror's bytes were
   not authenticated against a Nasdaq-published checksum.
2. **Acquired:** The [public Kaggle mirror](https://www.kaggle.com/datasets/marketneutral/quandl-wiki-prices-us-equites),
   uploader `marketneutral`, dataset ID 1907403, returned its signed public
   storage redirect from the [download API](https://www.kaggle.com/api/v1/datasets/download/marketneutral/quandl-wiki-prices-us-equites)
   without an account, CAPTCHA or user credentials on 2026-12-07. The ZIP
   contains a single member, `WIKI_PRICES.csv` (1,797,003,576 uncompressed
   bytes; member timestamp 2022-02-02 15:05, time zone unspecified).
3. **Reuse:** The [mirror metadata API](https://www.kaggle.com/api/v1/datasets/metadata/marketneutral/quandl-wiki-prices-us-equites)
   reports license `unknown`. Quandl's [archived original dataset page
   (2015)](https://web.archive.org/web/20150411011214/https://www.quandl.com/data/WIKI)
   describes WIKI as public domain, with commercial and noncommercial
   reuse and redistribution. That notice is for the original 2015
   product, not a later Kaggle-specific license or proof that every byte
   of the 2018 snapshot matches the original. Noncommercial intent alone
   grants no right to republish. The full raw archive stays in local cache
   rather than Git regardless of licensing.

## Reproduction

```bash
python studies/enterprises/price-history/wiki/audit_wiki.py \
  /tmp/gvmt-wiki/archive.zip --download
```

Omit `--download` for a repeat audit. Python 3.11+, standard library only.
The script verifies the pinned SHA-256 by default, reads the ZIP member
without extracting it, reads every CSV record, and counts repeated
(ticker label, date) keys independently of row order. A downloaded file is
not needed for ordinary repository builds.

## Semantics and limitations

The source provides separate unadjusted OHLC/volume and adjusted
OHLC/volume columns, plus reported ex-dividend and split-ratio columns.
The unadjusted close is the source's as-traded price convention; the
adjusted close is a vendor-transformed historical series reflecting
corporate actions, not the contemporaneous paid price. Do not mix these
bases in price/EPS calculations. This audit does not independently
validate the original adjustment methodology. Positive-close counts do
not vouch for accuracy. Some tickers can change, be recycled, or
represent multiple security/share classes across time. Counts are of
observed source labels and dates, not coverage of every US firm or
exchange. The archive stops in 2018, and must not be extrapolated.
No state, issuer, merger or listing identities were inferred from ticker
strings. Issuer valuation requires separately sourced dated identity,
earnings, share class and price-basis matching.

## Verified coverage and small price sample

The archive contains **15,389,314** distinct (ticker label, trading date)
records: **3,199** labels and **14,277** dates, **1962-01-02 through
2018-03-27** inclusive. There are no duplicate keys and one blank
unadjusted close. See `manifest.json` and `annual-coverage.csv` for
checksum, byte sizes and counts. The counts are independent of the
uploader's advertised coverage.

`selected-year-end.csv` is a small observed-value sample, reproducible
using `python selected.py /tmp/gvmt-wiki/archive.zip`. Each row is the
last available unadjusted un-imputed close in an individual ticker's
calendar year. The last day need not be the same for every ticker; 2018
is explicitly partial. These series should not be plotted as unadjusted
return or valuation proxies, or joined to current exchange data by ticker
alone. No price or revenue is backfilled from this sample.
