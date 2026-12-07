# Historical market prices: sources before observations

Source | Publisher / acquired copy | Observations and dates | What is included in Git
--- | --- | --- | ---
[Old NYSE monthly](alternate/README.md#new-york-stock-exchange-18151925-monthly) | Yale International Center for Finance, 2021 revision | 68,850 positive security-month values, 1815–1925; only 25,159 prices expressly marked Equity | Source receipt, coverage plot and rebuild. Raw matrix stays with Yale; attribution required, raw redistribution not verified.
[WIKI/PRICES](wiki/README.md) | Quandl original; frozen Kaggle copy | 15,389,314 unique ticker-days, 1962-01-02 to 2018-03-27; 15,389,313 positive unadjusted closes | Source receipt, annual coverage, scripts and bounded sample. [Archived original publisher notice](https://web.archive.org/web/20150411011214/https://www.quandl.com/data/WIKI) describes WIKI as public domain; the mirror reports an unknown license. Its exact acquisition is hash-pinned; vendor equivalence is not independently authenticated.
[NYSE TAQ public samples](alternate/README.md#official-nyse-samples-four-recent-days) | NYSE, official sample directory | 28,559 distinct security-days across four sessions in 2025 and 2026; includes ETFs and other instruments | Receipt and validator. Never treated as a continuous national feed; full history is proprietary. Raw samples are not republished.
[Historical print checks](../sec-archives/NEWSPAPERS.md) | Contemporary US newspaper stock tables, archived scans | Ten date-checked quoted prices across three sessions; not a continuous series | Transcribed facts and citations to scans.
[October 1929 exchange tables](newspapers/README.md) | Bank and Quotation Record, preserved by FRASER | 44 printed sale observations across 22 securities on two dates; not an official daily close series | Image-verified sample, exact scan fingerprint and references.

The sources do not use the same universe or sampling cadence. Do not add their counts, bridge gaps by interpolation, join a historical ticker to an issuer by symbol alone, or treat quote dates as company formation or closure. A stock price alone is not P/E: the denominator needs already disclosed, share-basis-matched earnings. The coverage plot below counts archive observations, not national company totals.

![Annual WIKI price archive coverage](wiki/coverage.png)
