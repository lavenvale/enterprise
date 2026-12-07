# Origins and transfer scope

The standalone site was split from the Government project. These upstream revisions are references to the original public source, not live dependencies of the Enterprise build.

| Scope | Origin |
| --- | --- |
| Corporate studies, graphs, animations and antitrust evidence | [Government #16, pinned source](https://github.com/lavenvale/government/tree/5f9cf5b2f89c887f056b2299bf033da1bf7324b8/studies/enterprises) |
| Latest registry package, resumable Mississippi collector, compact site evidence | [Government #18, pinned source](https://github.com/lavenvale/government/tree/16e977ffd1ffda4db115812d045f5e50caff5acd/studies/enterprises/state-registry) |
| Connecticut publisher-row ID fix and Northeast capture receipts | [Government #15, pinned source](https://github.com/lavenvale/government/tree/e0275a2f65b1735700cb412786c994cd4aaed768/studies/enterprises/state-registry) |
| Issuer website inventory and reviewed observations | [Government #17, pinned source](https://github.com/lavenvale/government/tree/f20871baf4ae165f0d9a0ff5cd8bc3e2307285a6/studies/enterprises/issuer-web) |

Large capture artifacts are not web assets, and raw registry databases and checkpoints are not part of this public repository. See the source licenses and coverage notes before reusing individual datasets. A registry adapter being listed is not evidence of ingestion, and filed rows are not necessarily unique corporate entities.

- [Connecticut complete publisher snapshot](https://github.com/lavenvale/government/actions/runs/47928743020/artifacts/16109830642): 1,311,827 source rows, from 1,311,809 distinct legal account numbers. Artifact ZIP SHA-256 recorded by the runner: `d10cec387db83b80e88fe6d8ca579e0fff05e539c324b48a83a2446f48c88ea5`.
- [New York and Pennsylvania active-only capture run](https://github.com/lavenvale/government/actions/runs/47922285713): 4,292,770 and 2,395,094 rows respectively. Neither is a complete historical registry.
- Public Mississippi workbook batches are partial. The full registry has not been imported.
- Browseable site snapshots and later research captures have distinct coverage; do not add their counts together.

The split does not change Government routes or deployments.
