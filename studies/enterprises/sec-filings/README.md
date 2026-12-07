# Electronic SEC filing inventory

The [SEC was created in 1934](https://www.sec.gov/about/annual_report/1944.pdf#page=12). This study inventories its public **electronic master indexes**, not every original filing document since its creation. The SEC’s [EDGAR access guide](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) identifies 1994 Q3 as the beginning of broad public full-index coverage. The live directory also contains sparse legacy rows indexed in 1993–1994; they are included and visibly flagged, not treated as complete history. Earlier paper, nonpublic, unavailable or undigitized records are not zero filings. See the separate archive coverage study for alternate pre-EDGAR routes.

- [Quarterly index receipts](quarters.csv): archive URL, optional HTTP dates, compressed byte counts, SHA-256, first/last filing dates, rows, unique CIKs and unique accession strings within each quarterly archive. Archived snapshots can change when the SEC reprocesses the indexes.
- [Totals by filing year](annual.csv), [totals by year and form](annual-by-form.csv), [inventory summary](inventory.json), and [annual visualization](edgar-annual.png).
- [Cross-check against independent SEC form counts](official-count-comparison.csv), with [source and SHA-256](official-count-source.json). That source records public electronic disseminations, has a different coverage cutoff (September 2026), and is independently revised. The figures need not equal counts of current master-index associations.

The source had two valid associations with blank company names; their identifiers are retained rather than filled from another date. The unit of analysis is an indexed `(CIK, form, date, archive path)` association, deduplicated **within each quarterly index**, then grouped by filing date. One accession can be associated with more than one filer, and multiple accessions may concern the same transaction. Neither count is a count of unique U.S. enterprises or independent market events. CIK is a filer identifier, not a company registry or domicile. The quarter's `scope_spill_rows` is the number of observed records dated outside their source quarter; reported annual totals retain the reported filing date and disclose that any cross-index duplicates are not globally deduplicated. The final quarter is a partial SEC snapshot; the latest exact filing date in the frozen index is reported in the manifest.

## Rebuild and drill down

The cache contains official gzip master indexes, not the individual filings; do not commit the cache or treat its URLs as cached documents. The optional commands below **separate** public accession retrieval from index inventory. Use a contact you are authorized to share as your own SEC user agent, follow [SEC fair-access rules](https://www.sec.gov/about/developer-resources), and do not run several downloader processes in parallel. The built-in scheduler keeps request starts in one process more than 0.4 seconds apart and uses resumable cached archives. Full submission payloads vary substantially and the document command has an explicit single-accession size budget. SEC path conventions and access can vary for archived legacy records; an index link does not certify retrievability. No individual submission content is downloaded by the inventory run.

```sh
export SEC_USER_AGENT='Your research project your-contact@example.com'
python edgar_inventory.py --cache /tmp/edgar-indexes fetch-indexes
python edgar_inventory.py --cache /tmp/edgar-indexes audit --output .
python edgar_inventory.py --cache /tmp/edgar-indexes find --quarter 1993-Q1 --accession 9999999997-04-035713
# An explicit, separately bounded fetch of the SEC's public complete-submission text:
python edgar_inventory.py --cache /tmp/edgar-indexes fetch-one-submission \
  --quarter 1993-Q1 --accession 9999999997-04-035713 --output /tmp/example-submission.txt
# With the SEC counts CSV linked in official-count-source.json already downloaded:
python summarize.py --official /tmp/filings_type_year_0926.csv --output .
```

To refresh the current-period index use `fetch-indexes --refresh-latest`. The study's fixed filing cutoff and requested start/end quarters live in `edgar_inventory.py`; a later study revision should update them explicitly. Matching local cache object hashes in `quarters.csv` are required for byte-for-byte replay, because a fresh SEC retrieval can reflect amendments or newer filings. The chart uses the shared EB Garamond font.
