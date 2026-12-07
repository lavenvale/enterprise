# National manufacturing establishments: archival benchmarks

![Manufacturing-establishment benchmarks and archival coverage](national-manufacturing-establishments.png)

[Download the benchmark CSV](national-manufacturing-establishments.csv). These are **national manufacturing establishment counts**, not company counts, counts for each state, corporate registrations, or the Business Dynamics Statistics employer-firm series in the parent directory. The timeline is framed 1776–2026 and marks only recorded benchmark years. No counts are interpolated or treated as zero.

**Source:** U.S. Census Bureau, *Historical Statistics of the United States, 1789–1945: A Supplement to the Statistical Abstract of the United States* (1949), series J 1, count column of the first table on the page: [Internet Archive volume](https://archive.org/details/historicalstatis00unit_2) · [Census Bureau scan, PDF page 189](https://www2.census.gov/prod2/statcomp/documents/HistoricalStatisticsoftheUnitedStates1789-1945.pdf#page=189). The CSV transcribes 22 individual estimates at 20 distinct years from the table’s two panels. The year in the CSV is the reporting year printed in the table (e.g. 1849), not the decennial census's release or collection year (1850).

- **Six broader benchmarks, 1849–1899**: factories and hand/neighborhood industries, with reported output of at least $500 in contemporaneous dollars. The 1925 Census [General Summary](https://www2.census.gov/prod2/decennial/documents/25312658ch02.pdf#page=3) corroborates the early counts.
- **Sixteen narrower benchmarks, 1899–1939**: factories only, below neither the $500 minimum for early years nor the $5,000 minimum for later years. Both thresholds are tabulated for 1914. The 1899 overlap compares different scopes; the 1914 overlap compares different thresholds. They are separately plotted, not averaged, and should not be read as overnight industry changes. The printed notes also document industry-exclusion adjustments within the series; even marks with the same color need not be perfectly comparable.
- **Earlier records exist but are not spliced in.** The [1926 Congressional Record, p. 5113](https://www.govinfo.gov/content/pkg/GPO-CRECB-1926-pt5-v67/pdf/GPO-CRECB-1926-pt5-v67-7-2.pdf#page=30) distinguishes the 1810, 1820 and 1840 manufacturing canvasses from the later inquiry. See the [Library of Congress guide to pre-1900 economic records](https://guides.loc.gov/census-connections/economic-census/pre-1900) for those earlier volumes and the [Historical Census of Manufactures coverage](https://cmfdata.org/coverage) for surviving state/county manufacturing schedules. Counts of surviving manuscripts would not be equivalent to total establishments.

## Rebuild

From the repository root, with Matplotlib installed:

```bash
python studies/enterprises/counts/manufactures/build.py
```

The chart uses the repository’s EB Garamond font; use `--font /path/to/EBGaramond.ttf` if running from a detached copy.
