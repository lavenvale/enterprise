# Published registry SQLite shards

`catalog.sqlite` records scopes, revisions, files, row counts and SHA-256 digests. Keep catalog-relative paths intact.

## Alaska corporations download

- 103,982 normalized rows from the [official Alaska corporation download](https://www.commerce.alaska.gov/cbp/main/DbDownload/CorporationsDownload), captured December 7, 2026.
- 11 chunks, catalog schema v1. The 97,313 Good Standing, 3,382 Non-Compliant and 3,287 Active Name rows exhaust the supplied download, not the complete registry or history.
- No addresses, agents, tax IDs, raw ledgers or unreviewed relationships are included. This is repository research data, not a GitHub Pages site asset. Missing states and scopes are not zero.

The provenance receipt lists each artifact checksum. Future snapshots append durably rather than replacing a prior source revision. The writer and federated reader are tracked separately.

## Pennsylvania active registration index

- **2,395,094 distinct filing identifiers** from the [Pennsylvania Department of State active registration index](https://data.pa.gov/d/3urc-uaba), captured December 8, 2026, for the publisher revision dated December 3, 2026.
- **95 SQLite chunks:** the three unchanged chunks from the 111,000-row prefix, plus 92 continuation chunks. The captured publisher index is exhausted for this revision. This is not the complete Pennsylvania registry or its inactive history.
- Only filing identifiers and published legal business names are projected. No addresses, officers, agents, ownership claims, or original filings are included. Unprovided business types, dates, and statuses remain null.
- [Full-capture receipt](pennsylvania-active-index-20261203-receipt.json) records exact continuation offsets, source hashes and shard checksums. The [original prefix receipt](pennsylvania-receipt.json), [original catalog](catalog-pennsylvania-prefix-111000.sqlite), and all original chunks are preserved unchanged.
- The main catalog indexes a single Pennsylvania snapshot so the federated reader does not enumerate the overlapping prefix twice. Use the preserved prefix catalog when reproducing a query against the older publication.

Use `gvmt-registry-query --catalog catalog.sqlite search --state PA` or `--state AK` to read either state from the same catalog. Continue using the returned cursor with the same catalog and filters.
