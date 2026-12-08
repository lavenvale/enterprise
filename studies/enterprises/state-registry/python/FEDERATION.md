# Query the local registry shard set

The independent query interface reads a prepared `catalog.sqlite` and its checksummed
SQLite shards. It does not collect registry data, contact publishers, change the
catalog, upgrade old schemas, or combine publisher identifiers into a global
company identity. The indexed directories can be copied as a unit.

```sh
gvmt-registry-query --catalog ./snapshot/catalog.sqlite search --state OH --limit 25
gvmt-registry-query --catalog ./snapshot/catalog.sqlite search --state OH \
  --source example-register --identifier EX-001 --revision example-snapshot
gvmt-registry-query --catalog ./snapshot/catalog.sqlite traverse --state OH \
  --source example-register --identifier EX-001 --max-hops 2 --max-edges 100
```

The same commands work with `python -m gvmt_registry.federation_cli` after
installing the package. Search supports exact state, source, snapshot revision,
record kind, case-sensitive literal name prefix and publisher identifier. Pass
`next_cursor` back with the same filters to continue. The order is state, source,
revision, kind, shard ordinal, row key. A cursor is bound to the selected
manifest and filters, not to a filesystem path. If the selected manifest changed,
start from the first page. If a source has multiple snapshot revisions, select
one explicitly rather than guessing which non-time revision is latest.

Each record has catalog state, source, revision, kind, shard path, shard digest
and stable **snapshot-local** source key. A state/source/identifier triple is a
publisher reference, not a claim of uniqueness within a publisher, identity,
ownership or continuing status. Matching text or identifiers across sources
never causes a merge. Filing and merger-index event rows stay distinct from
registration rows and do not alone establish corporate relationships.

`coverage` is `unindexed` when no selected scope exists, `indexed_partial`
when any selected scope is not exhausted, or `indexed_complete` when all selected
scope receipts indicate exhaustion. "Complete" applies only to the indexed,
selected publisher/snapshot scopes; it is not a nationwide coverage claim.
An indexed complete scope with no results is not equivalent to an unindexed scope.
Missing, corrupt or unsupported SQLite files fail on access. A short page can
verify the needed shards only; it does not audit every untouched shard. Use
`scopes` for published row counts, exhaustion evidence and exact snapshot name.

The reader validates normalized in-root shard paths, rejects symlink escapes and
active SQLite journals, checks schema versions and file SHA-256, and confirms the
first/last keys and row count as each shard is accessed. SHA-256 binds files to the
local catalog; it does not authenticate a publisher. Keep snapshot files immutable
while readers are active. SQLite files are opened read-only and never attached.
The query visits disjoint sorted ranges lazily, retaining only the requested
page and one lookahead record. An exact publisher identifier uses the writer's
per-shard index, but may still need to query each selected shard if no earlier
match exists.

Relationship traversal is available only when the catalog explicitly inventories
reviewed `relationship` shards. These use the same source keys and may hold
`from_state`, `from_source`, `from_identifier`, `to_state`, `to_source`,
`to_identifier`, `relation_type`, `evidence_ref` (required), and `observed_on`.
The reader follows both directions of a published edge without changing its
direction in the output. It emits each publisher observation once per traversal,
uses a bounded breadth-first walk, and signals when the edge limit truncates the
walk. The current registration writer does not manufacture or publish these
relations; until a reviewed relationship set is provided, the result is explicitly
`unindexed`, not a claim that a company has no relationships.

Python API:

```python
from gvmt_registry.federation import Entity, Federation, Filters

db = Federation("snapshot/catalog.sqlite")
page = db.page(Filters(state="OH", identifier="EX-001"), limit=25)
edges = db.traverse(Entity("OH", "example-register", "EX-001"), max_hops=2)
```

Normal exit prints JSON to stdout. Invalid filters, ambiguous snapshot revisions,
unsafe paths and unavailable evidence files produce a JSON error on stderr with
exit status 2. The command does not fall back to a live registry.
