# U.S. business populations

![National and state firm counts, shown as three separate historical series](firm-counts.png)

[Normalized CSV](firm-counts.csv) · [Source manifest](sources.json) · [Historical table transcription](historical-transcription.json)

The same word *firm* does not measure the same population over the whole chart. Use the gaps and series labels, not a single continuous growth rate.

| Series in CSV | Coverage | Unit and treatment |
| --- | --- | --- |
| `bds_employer_firms` | 1978–2023, all 50 present-day states, D.C., and U.S. | Census Business Dynamics Statistics, `firms` column. Employer firms in in-scope sectors; not independent counts of business registrations or establishments. A firm operating in several states appears once in each of those states; the published national count is a separate tabulation. |
| `obe_1954_state_headquarters` | 1944–1954, continental U.S., its 48 then-states, and D.C. as of January 1 | Historical estimates in thousands, with one decimal place, mapped to reporting headquarters, not state-level operating presence. The estimate includes some self-employed firms with an established place of business. The two present-day states outside the historical state coverage are recorded as `not_a_state` with a blank value, not a zero. |
| `obe_historical_national` | 1929–1963, published U.S. aggregate only | Historical Statistics series V13, published to the nearest thousand. The source uses annual averages for 1929–1939, then January 1. The historical national series is a later published vintage, so it does not always equal the 1954 publication’s independent continental U.S. total in the same year. |

The 2023 published U.S. BDS count is **5,593,727**, compared with **3,560,318** in 1978. Summing just the 50 state cells in 2023 would give 5,788,870, not the national total; that difference is not itself a count of multi-state firms because the state subtotal excludes D.C. and a firm can appear in more than two jurisdictions.

The coverage strip frames the study from 1776 through December 7, 2026; pale stretches mean this study has no observations from that series, not zero firms. The plot uses a common logarithmic color scale for **magnitudes**, not equivalence between scopes; the exact modern state counts appear on the right and every normalized number is in the CSV. The pre-1978 series are distinct sources, not backcasts. No annual state total is imputed for 1955–1977, and no annual national total is imputed for 1964–1977. Earlier corporation tax filings, charters, establishment censuses, and nonemployer files measure other units; none is used as a replacement or added to the BDS count. No firm identifiers can be recovered from these published counts, so the separate company-history graph is not the graph of firms counted here.

## Reproduce

From the repository root (Python 3.11+, Matplotlib and NumPy):

```sh
python studies/enterprises/counts/build.py --plot-only
python studies/enterprises/counts/build.py
```

The first command re-renders the committed CSV offline. The second downloads the two pinned Census CSVs from the URLs in [sources.json](sources.json), checks their SHA-256 values, normalizes them and the published historical table values, then renders the figure. Pass `--source-dir /path/to/cache` for local copies of the two official downloads. Pass `--font /path/to/EBGaramond.ttf` only when not using the project font. The build checks completeness and uniqueness of all reported BDS geography-years, and reconciles historical state groups to printed regional totals within the precision of the table.

- [Census BDS methodology](https://www.census.gov/programs-surveys/bds/documentation/methodology.html) and [BDS firm-count FAQ](https://www.census.gov/programs-surveys/bds/about/faq.html)
- [Commerce Office of Business Economics, Survey of Current Business, November 1954, printed p. 16, table 1](https://apps.bea.gov/scb/issues/1954/scb-1954-november.pdf#page=18)
- [Historical Statistics, series V13, printed p. 911](https://fraser.stlouisfed.org/files/docs/publications/histstatus/hstat1970_cen_1975_v2.pdf#page=319) and [series notes](https://www2.census.gov/library/publications/1975/compendia/hist_stats_colonial-1970/hist_stats_colonial-1970p2-chV.pdf#page=2)
