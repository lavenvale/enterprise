# Alaska: corporate-question pilot

This pilot starts with the completed **published snapshot**, not an assertion that Alaska's historical registry is complete. All 103,982 rows reconciled at the exact [published receipt](../receipts/alaska-2026-12-07.json) SHA-256. The feed contains only the observed Good Standing, Non-Compliant and Active Name cohorts; it excludes historical coverage and filing images.

The offline blocking audit opened 18 questions per candidate. The manual research queue assigned 52,025 candidates to shard 0 and 51,957 to shard 1. Two workers claimed a deliberately selected three-entity seed concurrently and returned eight source-keyed observations. The seed tests two regulated industries and several identity pitfalls; it is not representative of Alaska or evidence that the other 103,979 candidates have been reviewed.

| Registry candidate | Initial evidence |
| --- | --- |
| Alaska Airlines, Inc. (1127D) | Exact Alaska identifier and formation date corroborated by GLEIF; Alaska Air Group's filing documents the subsidiary relationship. Parent finances and pricing are not the subsidiary's own. |
| Chugach Electric Association, Inc. (1768D) | EDGAR exhibit repeats the Alaska ID. Its acquisition of substantially all Municipal Light & Power assets on October 30, 2020 is an asset transaction, not ownership of Anchorage. |
| GCI Holdings, LLC (61068D) | SEC prospectus reports an indirect ownership chain through GCI, LLC. Exact name and jurisdiction agree with Alaska, but no external stable identifier has been joined; do not substitute GCI Communication Corp. or the parent's CIK. |

The two joined legal identities and one formation finding passed the offline re-audit. Five additional observations remain partial / source-reported rather than closing their full questions. Both dataset-wide conditions remain unmet, and the blocking command correctly exits 1. Nothing in this pilot creates public graph edges automatically.

- [Source observations](source-observations.ndjson): exact primary citation, locator and observed file digest; no underlying files or personal addresses.
- [Reviewed joins](pilot-joins.ndjson) and [gate dispositions](pilot-reviews.ndjson): optional inputs to `gvmt-enterprise-audit audit` **only** with the matching Alaska ledger and independently reviewed stable subject identifiers. Use a new private work database per audit. These files are not graph-wide approval and are not inputs to the site build.
