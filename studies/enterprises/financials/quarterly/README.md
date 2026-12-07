# Quarterly EPS and P/E at documented closes

This companion study changes the P/E ring only on a **documented market close** with a comparable earnings window known by that close. It does not convert a new earnings report into a new market price. Every source and date is retained. This is a selected historical research sample, not a market feed, total-return series, valuation forecast or trade recommendation.

## Measure

- [Quarterly EPS](quarterly-eps.csv) records direct GAAP diluted earnings per share in USD from contemporaneous SEC **10-Q** standalone three-month facts and individually verified [issuer releases](direct-releases.csv), including standalone fiscal third and fourth quarters. A quarter is a dated 77–105-day period. Annual EPS, year-to-date EPS, estimates, adjusted earnings and annual-minus-three-quarters are not used as quarterly inputs. [Annual filings](annual-filing-events.csv) are ledger events, not a replacement quarter.
- [P/E at dated closes](pe-at-dated-closes.csv) divides the same class's sourced close by the **sum of four disclosed quarterly diluted EPS values**. This rolling-quarter measure can differ by rounding, share weighting and dilution from formally reported annual or TTM EPS. Exactly adjacent periods must span 350–380 days and be on a reviewed comparable share basis. Nonpositive EPS, conflicting facts, stale windows, gaps and unverified share class or split basis leave the P/E blank. The eight sampled anchors use exact shared input [documented closes](../quoted-closes.csv), not an interpolated close or quote rollover.
- Each component must be available **before** the close. Most facts have a publication/filing date only, so they cannot qualify on their publication day. A same-day direct release is allowed only with keyed [SEC timing evidence](same-day-evidence.csv) of premarket availability. For example, the SEC accepted JPMorgan's Oct 13, 2026 results 8-K at 06:30:38 Eastern; the sampled regular close was $331.43 and the four-quarter diluted EPS sum was $23.84. That dated ratio is 13.902265×. A later filing does not retroactively alter a market-date row.
- Companyfacts pulls the undimensioned consolidated fact: **Alphabet GOOGL** Class A can differ from the aggregate line, so no TTM ring is produced. [Alphabet's 2025 filing](https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/goog-20251231.htm) describes the two-class computation. [Meta's 2025 filing](https://www.sec.gov/Archives/edgar/data/1326801/000162828026025534/meta-12312025x10kars.htm) documents the combined-per-share Class A/B basis. Amazon's eligible periods are on the post-2022 split basis. Exxon Mobil's legacy and successor CIKs are separated rather than automatically stitching filings across the [July 2026 reorganization](https://www.sec.gov/Archives/edgar/data/2115436/000211543626000020/xom-20260930.htm).
- Release coverage is a curated selection, not all public release dates. For example, a 10-Q-derived disclosure appears on that filing date unless an earlier direct release is separately evidenced. No live/watch feed is implied. Sample cutoff: **December 7, 2026**.

## Graph contract

[Events](events.csv) contains release, 10-Q, annual 10-K and close records. Non-price events never populate `market_date`, `market_close` or `pe_ratio`. Plot a ratio only when `status == 'ttm_known_at_dated_close'` and the frame date exactly equals `market_date`. Preserve published earnings events independently, including when no close is available. Do not carry any previous market close through a new release or make a later P/E look current. Separate the annual comparator from this four-quarter measure.

The checked input has 26 close observations and 21 qualifying ratios. Four observations lack contiguous documented quarterly data; the remaining one fails direct class verification. Blank is not zero. [Input provenance](sources.json) records SEC cache URLs and digests; the traced market closes are historical dates later attested by the cited SEC documents, not timestamps of the prospectus publication itself.

## Reproduce

From this directory, with Python 3.10+:

```sh
python build.py
python -m unittest -v
```

The source-normalizing form takes cached SEC inputs and replays the same date gates:

```sh
python build.py --facts-dir /path/to/cik-json-cache --quotes ../quoted-closes.csv
```
