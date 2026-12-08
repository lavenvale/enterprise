# Florida quarterly SQLite ledger

The official October 2026 Sunbiz quarterly master yielded **12,987,594 unique Florida registry IDs** across ten suffix partitions. The loader streams the normalized projections without extracting or copying the raw archive. SQLite stores the few approved fields in one primary-key table per shard, with a read-only `registry_record` view for existing audit tooling. The ten private databases totaled about 0.94 GB; there were no off-partition identifiers and all integrity checks passed.

The filing date is exposed as `registry_reported_filing_on`. Do not treat it as the entity's original formation, legal effective date or dissolution date. The result is the quarterly corporate master, not a full historical Florida registry. The daily and event file families are not added to this coverage count. These Florida IDs are registry records, not nationwide entity joins or graph admissions.

## Reproduce the import

First run the private fixed-width projection from [Florida corporate intake](FLORIDA-CORPORATE-INTAKE.md). Keep the ten gzip files and their upstream receipts together, then invoke this command from the state-registry Poetry project:

```sh
poetry run python -m gvmt_registry.states.florida_sqlite \
  --projections "$PRIVATE/fl-october-2026" \
  --manifest receipts/florida-sqlite-2026-12-07.json \
  --work "$PRIVATE/fl-sqlite" --workers 3
```

Use the repository's trusted, pinned manifest rather than a copy supplied alongside the data. The command checks the publisher archive revision in the projection receipt, the individual gzip checksum, and the trusted uncompressed CSV checksum; this allows identical CSV content to be recompressed independently. Each destination shard is accepted only if its primary-key insertions, exact row count, suffix bounds, and SQLite integrity checks pass. Individual `--part N` values provide bounded replay when checking one member. The worker pool honors a 4 GiB free-space reserve for new imports.

A rerun revalidates existing shards without rewriting them. An interrupted, unpublished `.sqlite.part` remains private for diagnosis; preserve it and use a fresh output directory for a restart of that part. The directory must not be shared with another writer. The command prints only aggregate JSON and writes no IDs to stdout. Do not commit the SQLite databases or normalized CSVs. The site coverage promotion publishes the verified aggregate only.
