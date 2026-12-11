# Dated market-capitalization disclosures

These figures are explicitly disclosed market capitalizations in public SEC filing documents. They are not estimates derived from non-affiliate float, offering sizes, later share counts, or inferred company ownership. USD values retain the precision of the cited sources; trailing zeroes do not add precision.

| Named graph company | Valuation date | Citation first available in this collection | Reported cap |
| --- | --- | --- | --- |
| Diamondback Energy, Inc. (FANG, CIK 1539838) | 2018-09-30 | [Rattler S-1/A, Oct. 5, 2018](https://www.sec.gov/Archives/edgar/data/1748773/000119312518294849/d596284ds1a.htm) | approximately $13B |
| Diamondback Energy, Inc. | 2019-01-15 | [Rattler S-1/A, Feb. 19, 2019](https://www.sec.gov/Archives/edgar/data/1748773/000119312519044486/d596284ds1a.htm) | approximately $17B |
| Diamondback Energy, Inc. | 2019-03-31 | [Rattler S-1/A, Apr. 4, 2019](https://www.sec.gov/Archives/edgar/data/1748773/000119312519097512/d596284ds1a.htm) | approximately $17B |
| Exxon Mobil Corporation (XOM, CIK 34088) | 2007-11-28 | [Merrill Lynch Form 424B3, TS-7–8](https://www.sec.gov/Archives/edgar/data/65100/000119312507259319/d424b3.htm) | $480,362M |
| JPMorgan Chase & Co. (JPM, CIK 19617) | 2007-11-28 | [Same constituent table](https://www.sec.gov/Archives/edgar/data/65100/000119312507259319/d424b3.htm) | $147,664M |
| Microsoft Corporation (MSFT, CIK 789019) | 2007-11-28 | [Same constituent table](https://www.sec.gov/Archives/edgar/data/65100/000119312507259319/d424b3.htm) | $315,278M |

Diamondback identity is established by [its own SEC registration statement](https://www.sec.gov/Archives/edgar/data/1539838/000119312513251756/d548155ds1.htm); the accessions above disclose values for Diamondback, not for the filing registrant Rattler. The Merrill Lynch term sheet expressly dates its constituent rows to the pricing date and attributes the underlying fields to Bloomberg Financial Markets. This is a small set of reported observations, not redistribution of a market database. The [EDGAR archive listing](https://www.sec.gov/Archives/edgar/data/65100/) dates accession 000119312507259319 to December 5, 2007; use that as the conservative availability date for these rows.

The [machine-readable table](market-cap-disclosures.csv) is separate from the Companyfacts annual and price-close build. `market_date` is the observation date; `as_of` is the date of the cited disclosure, not a claim that the value had not appeared elsewhere. Do not use the row in a documented frame before disclosure. The documented view may show a snapshot in its disclosure month only and no later than 60 days after measurement; the optional reconstructed series can use the original measurement date only with its separate retrospective labeling. None of the six records extends to the current cutoff. No new price/earnings ratios are claimed.

## Legacy Disney and E.I. du Pont de Nemours (November 2007)

The existing [Merrill Lynch EDGAR term sheet](https://www.sec.gov/Archives/edgar/data/65100/000119312507259319/d424b3.htm) lists reported market capitalizations on its November 28 pricing date, in rounded USD millions, sourced there to Bloomberg. Two additional identities are corroborated by contemporaneous annual filings: [legacy Disney, CIK 1001039](https://www.sec.gov/Archives/edgar/data/1001039/000119312507252227/d10k.htm) and [E.I. du Pont de Nemours and Company, CIK 30554](https://www.sec.gov/Archives/edgar/data/30554/000089322008000422/w48305e10vk.htm). The measurements apply only to these historic legal issuers, not their successor companies. The December 5 SEC filing availability convention matches the existing rows from the same term sheet. No P/E, new annual earnings, or current valuations are supplied.
