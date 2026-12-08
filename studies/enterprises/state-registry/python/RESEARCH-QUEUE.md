# Running the company research queue

Run after a blocking `gvmt-enterprise-audit audit` pass writes its private work database.
The 18 company questions are distinct from the two dataset-wide completeness gates.
Start with one completed **source import** for a small state (Alaska); a completed
import does not certify completeness of the registry or of the company's history.

From the state-registry Python package (after `poetry install`), initialize a new
queue on a local disk, under a private directory:

```sh
umask 077
poetry run python -m gvmt_registry.compiler.research_queue \
  --work "$PRIVATE/audit.sqlite" --queue "$PRIVATE/ak.sqlite" init --state AK --shards 2
```

For a deliberately bounded test only, add `--limit N`. Without it, initialization
includes all unresolved entities tied to this state's receipts, after the audit's
reviewed identity joins. Workers on the same host can independently claim in
parallel; run one command in each of two terminals:

```sh
poetry run python -m gvmt_registry.compiler.research_queue \
  --work "$PRIVATE/audit.sqlite" --queue "$PRIVATE/ak.sqlite" claim --shard 0 --worker first
poetry run python -m gvmt_registry.compiler.research_queue \
  --work "$PRIVATE/audit.sqlite" --queue "$PRIVATE/ak.sqlite" claim --shard 1 --worker second
```

Each lease includes a deterministic task ID, audited subject ID, a sample of the
state's record IDs for lookup, and all unresolved prompts together. A null
claim means no work is currently claimable on that shard; use `status` to
distinguish active leases from a finished pass. After expiry another worker can
reclaim the same task. If temporarily blocked, `release --worker ID --task-id ID
--lease TOKEN` makes it claimable now; respect provider cooldowns before retrying.
To revisit an exact subject, pass `--subject SUBJECT` on its assigned shard.
The shard is the first 16 hex digits of SHA-256 of
`enterprise-research-v1:STATE:SUBJECT`, modulo the shard count.
These commands never contact external providers. Use the approved source adapters
or manual lookups, enforce provider concurrency/terms across workers, and stop on
access denials or throttling rather than trying alternate routes. Do not hold a
lease while waiting for a source cooldown unless it will finish within that lease.

For independently reviewed evidence intake, prepare a private JSON manifest:
`task_id`, `lease`, and an `evidence` array. Each item has `gate` (a gate from
the claim), provenance `reference` (stable HTTPS URL without credentials or query
parameters), `locator` (record ID, page or section), `artifact` (the captured
source file, relative to the manifest's directory), and its hexadecimal `sha256`.
Then run `submit --worker ID --result "$PRIVATE/result.json"` with the same global
arguments. Keep artifacts with the manifest for review; they are not copied into
SQLite or published. A successful submission marks that bundle visited for this
pass, **not** resolved; a partial submission is valid and unanswered questions
must be revisited. No evidence means do not submit a result; let the lease expire
or release it, and report any persistent blocker privately. No browse failure,
absence of a search hit, or digest check certifies a fact.

Run `export` with the same global arguments and redirect its NDJSON to a private
file for independent review. This outputs provenance proposals, not the audit's
approved reviews. A reviewer must inspect the cited artifact, independently
validate facts and identity before adding joins and eligible review receipts, and
send any new corporate nodes or relationships through graph admission. Do not
feed raw proposals into a site build. Rerun the audit on reviewed inputs, using
a new work database and queue for the next pass. Existing audits and queues are
not overwritten. No CI scheduling is changed. Commit only reviewed public-safe
facts and aggregate coverage, never claim files, raw queue contents, or private
ledgers.
