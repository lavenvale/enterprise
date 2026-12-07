# Enterprises and business lineages in the United States

[1776–2026 replay](enterprises.gif) · [1776–present monthly replay](enterprises-monthly.gif) · [Monthly observation dates](monthly-coverage.csv) · [Latest overview](enterprises.png) · [NetworkX GraphML](enterprises.graphml) · [Firm counts by state and nationally](counts/README.md)

This is a **sourced pilot, not a census of mergers or a complete corporate registry**. The timeline starts in 1776 and ends at the December 7, 2026 research cutoff; unobserved years are not zeros. The firm count series and named corporate graph measure different things and must not be summed or joined as if they described the same population.

![U.S. business lineage graph, with neutral colors and Garamond labels](enterprises.png)

[Internet Archive manufacturing table supplement](counts/manufactures/README.md) · [SEC exchange associations](listings/README.md) · [Year-by-year frame coverage](frame-coverage.csv) · [SEC company and industry K-means](clusters/README.md)

[Backward-lineage research frontier and issuer index](lineage/README.md) · [December 7 exchange/SEC seed and all-sector taxonomy](seed/README.md)

## Filing and print archives

- [Bulk historical prices and provenance](price-history/README.md): a verified 15.39 million WIKI ticker-days, distinct from the Old NYSE monthly archive and limited modern exchange samples.
- [EDGAR index census](sec-filings/README.md): all 136 publicly reachable quarterly indexes from 1993 Q1 through partial 2026 Q4, 26,823,878 valid index associations. This is an index inventory, not a download of every filing package; the code also supports bounded document retrieval.
- [Before EDGAR](sec-archives/README.md): SEC creation in 1934, archival paper and microform collections, earlier electronic holdings, and 12 individually labeled examples. Catalog or digest entries are not counted as original filings downloaded.
- [Newspaper price tables](sec-archives/NEWSPAPERS.md): ten vetted prices from three print-table sessions, linked to the scanned source. Prices alone cannot establish P/E.

## What is covered

| Data | Verified scope |
| --- | --- |
| Employer-firm counts | Census totals for 1978–2023 for all 50 states and DC, plus separately published U.S. totals. An employer operating in several states can appear in several state counts. National is not the sum of state values; nonemployers are not included. |
| Earlier firm counts | Separate Office of Business Economics estimates: national 1929–1963 and 48 states plus DC 1944–1954. Headquarters-based geography and scope differ from BDS; they are not spliced into it. |
| Corporate lineages | Named enterprises and relationships are sourced individually, with business-presence evidence from 1776 and deal / divestiture evidence from 1892 through July 2026. See [exact totals and checks](graph-audit.json). Includes some legal predecessors, asset transfers and spin-offs. County/state records may help extend particular lineages, but incorporation, headquarters and operations are not interchangeable. |
| Reported financials | 150 annual SEC-backed observations across 10 issuers, fiscal closes 2007–2026. Public SEC closing-price evidence yields 26 dated P/E points across eight anchor companies. Private-entity or unverified figures remain missing. |

The [historical business register](transactions/HISTORICAL.md) includes Library of Congress newspaper and printing evidence from 1776, the inspected 1835 almanac, early charters, and the 1892 GE merger. An imprint or almanac entry is evidence the business appears in that record, not its formation date, incorporation, longevity, or a missing merger.

See the [firm-count source notes](counts/README.md), [transaction evidence](transactions/README.md), and [SEC extraction and prices](financials/README.md) for coverage and reproducibility. Early corporation charters, state session laws and [Library of Congress business-history collections](https://guides.loc.gov/business-history) are useful for following specific firms; they do not give a homogeneous, deduplicated roster of every U.S. company. Reporting thresholds, incomplete releases for private deals and historic changes in legal identity limit transaction coverage.

## How to read the graph

- The largest observed annual revenues set the central ranks. Known predecessor and acquisition links branch out to smaller peripheral nodes. Unranked companies are not assumed to be small. Sector anchors and legend positions are fixed. A company with newly observed higher revenue moves a small amount inward, and labels move with their nodes inside collision-checked envelopes; Garamond labels all use 10.5 pt and are placed after measuring and checking their rectangles.
- Slate is **revenue**; muted green is **net income**, dashed for a loss; muted blue is **P/E**, based on a verified dated close divided by positive diluted EPS from four consecutive, already disclosed quarters on a consistent share basis. Each radius is computed from the reported number on a fixed, independent logarithmic scale within its band; the scale maximum is the largest observed magnitude for that metric. The radius bands avoid ambiguous overlaps across metrics, not a claim that ring areas are directly comparable. No P/E is drawn with nonpositive or missing EPS. Market quotes are not current prices or continuous coverage. Dated frame P/E is shown only at a supported quote; the overview may show the last supported historical quote only when no newer dated filing superseded its earnings basis. [Quarterly event ledger and valuations](financials/quarterly/README.md) preserve filings with no usable close and the independent older annual-EPS sample. [Newspaper stock tables](sec-archives/NEWSPAPERS.md) include date-checked quotations from 1905–1932, not inferred P/E. Reported annual financials are similarly aged out; blanks are not zeros.
- Arrows run from recorded predecessor, asset or acquiree to the documented buyer or successor. A spin-off or reorganization is not automatically a merger. A verified closure or expiration of the particular legal identity removes that node from the active display while retaining its history in GraphML. A company first appears on a qualified formation date if known, otherwise on its first verified appearance; neither a directory record nor participation in a breakup proves formation. The 1901 event is the documented start of combined operations, not the exact closing date of each predecessor. Each edge has its own date and source; entity identities are not overwritten.
- Both animations use the same chart: named lineage nodes with verified edges, plus separately labeled populations from Old NYSE securities, WIKI ticker records, and SEC periodic filers. A source ID does not require a transaction or a financial ring to appear. Dot totals are year-to-date within each source; do not add them, assume they are a complete business census, or infer legal formation and dissolution. [Population definitions, provenance and rebuild](population/README.md).
- The annual replay begins in 1776, ends at the Dec. 7, 2026 cutoff, and inserts frames for documented transactions, verified quotes and other dated events. Year-end frames hold for 500 ms; intervening frames hold for 250 ms. The final frame holds for five seconds. The separately sourced Census tables measure firms or establishments as labeled, not graph nodes.

The monthly replay uses the same plot across the entire January 1776–December 2026 timeline: 3,012 frames, 250 ms each, with a five-second final hold. The Dec. 2026 frame stops on Dec. 7. Blank population lanes mark unavailable records, not zero businesses. A month can display a P/E point only with a supported price and already disclosed earnings. The monthly index retains exact price dates and all three population counts.

## Mergers and arithmetic

`attrs` models and `cattrs` loaders enforce separate entities, dated filings and transaction relationships. `ComparableTotals.__add__` can add standalone revenue and profit only for **non-overlapping entities, identical reporting windows, and the same currency**. Missing amounts propagate as missing. It neither updates reported values nor claims the total is pro forma GAAP; eliminations, partial-year consolidation, purchase accounting and a changed denominator affect actual results. P/E is **never added**. If dated market capitalizations on the same date are available for both companies, the illustrative multiple is total market capitalization ÷ positive combined earnings. [Combination audit](illustrative-combinations.json) records when the underlying pilot data were insufficient rather than inventing totals.

## Rebuild

```sh
pip install -r studies/enterprises/requirements.txt
python studies/enterprises/build.py
python -m unittest discover -s studies/enterprises -p 'test_*.py'
```

Font: open [EB Garamond](https://github.com/google/fonts/tree/4662aa00aa3cbe69de11428b65ead922c2ab9683/ofl/ebgaramond) with its [SIL Open Font License](fonts/OFL.txt). The K-means companion keeps 4,424 source registrants with reasons for inclusion or exclusion; 1,643 eligible issuer observations and 19 SIC groups have distinct fits. The groups describe the observed attributes and are not expected lineage links or the universe of private firms. The graph uses a white background and compact muted blue, slate and green encodings. The GraphML retains directed multiedges, source URLs and label coordinates for downstream exploration.
