# Observed populations in the enterprise animation

Both time cadences use the same figure: the named, documented lineage graph and the three dated population layers. Bulk observations are **not** required to have a merger or financial ring to be visible. One filled dot equals one distinct source ID observed by the frame date, within its calendar year. Dot positions encode count only, not geography, persistent identity, assets, or industry. These populations can overlap and must not be added. No later record is shown as an earlier observation. A blank is an archive gap, not an estimate that there were zero businesses.

- **Old NYSE:** one distinct historical security column with an observed positive price by that month. A price is stored in the Yale source at month granularity and becomes available at the end of its source month. Some instruments are debt or unclassified. [Yale 2021 revision and reuse notes](../price-history/alternate/README.md#new-york-stock-exchange-18151925-monthly).
- **WIKI/PRICES:** one distinct ticker label with a positive unadjusted close by date. A label is not an issuer or a consistently identified share class. The frozen feed ends March 27, 2018. [Original publisher, acquired snapshot, and reuse notes](../price-history/wiki/README.md).
- **SEC EDGAR:** one distinct CIK with an original periodic report in the documented set of annual or quarterly forms, filed by the frame date. Excludes amendments, 8-K, fund-only forms and form types unrelated to the supported periodic reports; includes foreign issuers that file a selected form. Some filers are not operating companies. Does not mean active incorporation or continuous listing. The partial final 2026 EDGAR index runs through Dec. 4. [Index acquisition, scope and validation](../sec-filings/README.md).

[Year-to-date data](year-to-date.json) records the number of source identifiers whose first qualifying observation **in the calendar year** falls on each date, plus exact input fingerprints and selected SEC forms. It does not redistribute raw price values. For a named trade or lineage, use the original archive, the dated transaction ledger and a verified historical issuer crosswalk. Historical private companies are not represented by these sources, and 1926–1961 remains outside the bulk price lanes.

From the enterprise study directory, with the three exact source downloads available locally, run:

    python population/build_observations.py --wiki PATH_TO_WIKI_ZIP --yale PATH_TO_YALE_CSV --edgar DIR_OF_QUARTERLY_GZ_INDEXES
    python build.py
    python build_monthly.py
