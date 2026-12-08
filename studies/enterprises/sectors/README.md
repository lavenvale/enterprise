# Sector buyer profiles

This optional layout answers a different question from the fixed relationships map.
Its angle compares the distribution of buyers for the **sector’s** output, not a
company’s customer list, geographic position, direction of trade or size. Use the
existing layout for historical coordinates and the corresponding concentration fit.

The [BEA annual industry accounts](https://www.bea.gov/itable/input-output) provide the
2025 sector-level Use table in [SUPPLY-USE.zip](https://apps.bea.gov/industry/release/zip/SUPPLY-USE.zip),
released with the [September 30, 2026 annual update](https://apps.bea.gov/scb/issues/2026/09-september/0926-nea-annual-update.htm).
Version `bea-use-sector-2025-2026-09-30-v1` uses the 15 intermediate-industry columns,
personal consumption, and private fixed investment. It excludes total and
adjustment rows, exports, inventory change and final-government expenditure
(government intermediate purchases are included). Source values are current USD
millions. The data retain BEA’s ellipses as null; profiles normalize the numeric
values only, effectively giving omitted cells no mass rather than asserting that
all omissions are zero. Some trade categories measure trade-margin output, not the
gross retail sales of a company.

Distances are Hellinger distances between normalized buyer shares. A deterministic
nearest-neighbor tour followed by 2-opt improves adjacent similarity; agriculture
(BEA code 11) is pinned at 0° and the lexical direction breaks reflection symmetry.
Equal spacing represents **order**, not the size of differences or shares.
The fixed 2025 template is a comparative reference for every selectable frame,
**not** reconstructed historical buyer behavior. A new data vintage or algorithm
must take a new version; old figures must not be silently rotated.

The initial [company evidence register](company-sectors.csv) covers nine of the
named graph nodes. No sector is assigned before the dated filing. Assignments are
curated broad-sector mappings, not official BEA classifications of companies.
The fallback uses a dated SEC industry classification and describes the result
as an industry estimate. A reviewed multiactivity company without reliable
segment allocations remains mixed, not forced onto a sector ring.

For Amazon, the disclosed 2025 product/service sales supply the relative weights,
including an unmapped ‘Other’ slice. Its angle is the argument of the
revenue-weighted sum of unit vectors, not an arithmetic average of degrees. At least
95% of the stated categories' revenue must map, and a normalized resultant below
0.25 is too dispersed for a single angle. Known sector shares are derived only
from the revenue breakdown, not the economy-wide buyer profiles. All shares retain
the full disclosed denominator; the unmapped remainder is not spread over other
sectors. Sector or segment classification never grows a company’s radius.

To rebuild without an API key, download the versioned workbook bundle and run the
extractor; the workbook SHA-256 is verified before interpreting any row:

```sh
curl -fL 'https://apps.bea.gov/industry/release/zip/SUPPLY-USE.zip' -o /tmp/bea-supply-use.zip
python3 studies/enterprises/sectors/build_bearings.py /tmp/bea-supply-use.zip
```

Live site builds copy the source-controlled snapshot, do not request the BEA site,
and fail if a classification refers to a company missing from the graph.

In the Enterprise graph, select **Layout → Sector bearings**. The 2025
reference is shown only after the Use table was released, and company
observations must already have been disclosed on the selected date.
Distance from the center uses positive, recent, reported annual USD revenue:
`2 + 30 / (1 + log10(1 + revenue / 1,000,000))` graph units.
All other companies remain searchable in the directory; unknown and mixed
entities are not given invented bearings. Existing relationships in scope
remain clickable. A separate build-time covariance fit uses these coordinates
after placement; the site never reuses the Relationships fit or solves a
covariance matrix in the browser. Missing and degenerate fits remain absent. Enable **Revenue mix** to show spokes where we
have a comparable multi-sector revenue breakdown; their lengths are shares
of the company's own revenue, not sector market shares. The financial
rings keep their original controls and interpretation.
