# Published registry SQLite shards

`catalog.sqlite` records scopes, revisions, files, row counts and SHA-256 digests. Keep catalog-relative paths intact.

## Alaska corporations download

- 103,982 normalized rows from the [official Alaska corporation download](https://www.commerce.alaska.gov/cbp/main/DbDownload/CorporationsDownload), captured December 7, 2026.
- 11 chunks, catalog schema v1. The 97,313 Good Standing, 3,382 Non-Compliant and 3,287 Active Name rows exhaust the supplied download, not the complete registry or history.
- No addresses, agents, tax IDs, raw ledgers or unreviewed relationships are included. This is repository research data, not a GitHub Pages site asset. Missing states and scopes are not zero.

The provenance receipt lists each artifact checksum. Future snapshots append durably rather than replacing a prior source revision. The writer and federated reader are tracked separately.
