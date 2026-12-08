# Portable registry SQLite packs

A pack projects an already downloaded, reviewed public source from the local
normalized registry ledger. It makes no network calls and does not commit or
upload files. Make a pack only after reviewing the publisher's access and reuse
conditions, the exact source revision and fields, and the intended audience.
The confirmation flag records the operator's decision, not permission from the
publisher. Do not point this tool at a paid/private source or put the input
ledger inside the publication tree. Mississippi remains excluded.

```sh
# After installing this package from the Python study directory:
python -m gvmt_registry.shards.writer /private/registry.sqlite /private/staging-pack \
  --state AK --source corporations-download --revision '<exact source revision from the checkpoint>' \
  --rows-per-shard 50000 --approved-public-source
```

The input is opened read-only in one SQLite snapshot. Its version, catalog
mapping, record scope and checkpoint revision must match. The pack contains
`catalog.sqlite` and `shards/STATE/source/revision-fingerprint/*.sqlite`.
No ledger rows, original CSVs or supplier receipts are copied as-is. Stage
only the catalog and its referenced files after an independent review.
Generated paths and SHA-256 digests validate consistency, not publisher
authenticity. Files are written in a staging directory on the same filesystem;
promotion uses immutable content paths and one catalog transaction. Failed
promotion can leave unreferenced projected files but no committed scope.

## Version 1 contract

Both databases have SQLite `user_version=1`. The catalog has two tables:

- `scope(state,source,revision,kind,row_count,shard_count,exhausted)`, with
  unique scope keys. A zero-row observed scope is distinct from absent coverage.
- `shard(schema_version,state,source,revision,kind,ordinal,path,sha256,row_count,first_key,last_key,exhausted)`.
  Ordinals are contiguous and zero-based within a scope. Paths are relative
  to the catalog directory. The first and last record keys are exact shard
  bounds. The fixed limit is at most 50,000 rows and 32 MiB per shard.

Each shard exposes only
`registration(source_key,registry_identifier,legal_name,entity_type,status,reported_formation_on)`.
The table name is a read interface; scope `kind` identifies a registration,
filing-index event, or merger-index event. They are different observations.
`source_key` is a zero-padded 20-character per-snapshot row ordinal, not a
canonical entity ID. Preserve duplicates and scope-relative registry IDs;
same IDs or names in different scopes do not establish identity or ownership.
IDs are still indexed for lookup inside a shard. A reported formation date is
nullable, not independently verified, and not an effective or filing date.
Layout tabs/newlines in a business name are folded to a space; other unexpected
control characters in projected business values fail the export. Addresses,
agents, people, private evidence, invalid date strings and original row keys
are not copied. Tax-account and issuer indexes are not corporate registrations.

Exhausted means that the configured publisher capture finished, not that
all records for the state were acquired. A partial pack must stay labeled
partial. Distinct revisions coexist; no lexical order denotes a latest
revision. Rebuilding an unchanged scope with the same row limit and SQLite
implementation is idempotent. If a partial capture grows without changing
its publisher revision, create a new pack set rather than replacing the
earlier scope in place.

There are no relationship records in these packs. The underlying ledger
can contain heterogeneous relationship evidence with different access and
publication permissions. An index entry cannot establish a successor,
parent or ownership edge. Relationship traversal must report unindexed
unless a separately reviewed public relationship stream has been supplied.
