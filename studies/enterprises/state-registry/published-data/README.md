# Published registry SQLite shards

`catalog.sqlite` records scopes, revisions, files, row counts and SHA-256 digests. Keep catalog-relative paths intact.

## Alaska corporations download

- 103,982 normalized rows from the [official Alaska corporation download](https://www.commerce.alaska.gov/cbp/main/DbDownload/CorporationsDownload), captured December 7, 2026.
- 11 chunks, catalog schema v1. The 97,313 Good Standing, 3,382 Non-Compliant and 3,287 Active Name rows exhaust the supplied download, not the complete registry or history.
- No addresses, agents, tax IDs, raw ledgers or unreviewed relationships are included. This is repository research data, not a GitHub Pages site asset. Missing states and scopes are not zero.

The provenance receipt lists each artifact checksum. Future snapshots append durably rather than replacing a prior source revision. The writer and federated reader are tracked separately.

## Pennsylvania active registration index

- 111,000 distinct filing IDs and business names from six contiguous pages of the [Pennsylvania Department of State active registration index](https://data.pa.gov/d/3urc-uaba), captured December 8, 2026.
- Three chunks (50,000, 50,000 and 11,000 rows). This is an immutable captured prefix, not an exhaustive or historical registry. Business type, dates and status were not supplied in this projection; null values do not imply a negative.
- [Pennsylvania provenance receipt](pennsylvania-receipt.json) records the actual source publication revision, queries, offsets and per-page hashes. The catalog revision also identifies the projection and prefix. Later versions should be published as distinct scopes without overwriting this one.

Use `gvmt-registry-query --catalog catalog.sqlite search --state PA` or `--state AK` to read either state from the same catalog.
