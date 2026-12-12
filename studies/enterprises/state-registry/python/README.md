# State registry Python package

`gvmt_registry` is a uniform Python API, CLI and ledger for collecting U.S. company registrations, filing metadata and **separately sourced** corporate relationships. It imports one adapter per state; a module without a machine-readable source returns an access status and verified follow-up rather than pretending to fetch data.

Run these commands from this directory with Python 3.12 and Poetry 2.3.4. The installable package lives under `pkg/gvmt_registry/`, with state adapters in `states/`; `tools/` holds source recipes and `tests/` holds offline fixtures.

```sh
poetry sync --extras postgres
eval "$(poetry env activate)"
gvmt-registry catalog
gvmt-registry catalog VA
gvmt-registry pull NY active enterprise.sqlite --page-size 10000 --max-pages 1
gvmt-registry import-csv OR active enterprise.sqlite oregon-projected.csv
gvmt-registry import-shards CT entities enterprise.sqlite CT-master/receipt.json
gvmt-registry import-claims enterprise.sqlite ../ownership.json
gvmt-registry import-events enterprise.sqlite /path/to/generated/archive.json
gvmt-registry counts enterprise.sqlite
```

Every API page is bounded, projected on the source, checksummed and written atomically with a checkpoint. To continue a bounded pull, rerun it against the same database and provider revision. Omit `--max-pages` to drain a supported feed, with at least a one-second delay between API calls. For high-volume indices use agency bulk files or a documented version-checked export; don't replace these with interactive scraping.

For projected SODA2 shards, `python tools/projected_socrata.py <source> --output <dir> --max-pages 0` uses a version/count-checked public endpoint, persists only the curated fields and exports a manifest compatible with `import-shards`. Count equality applies to that source view, not the state's entire history. For Illinois, download the four official corporate/LLC master/name ZIPs in a scratch directory, run `python /path/to/tools/illinois_to_csv.py` there, and decompress the two projected CSVs before importing `IL corporation` and `IL llc`. File trailer and ID counts must reconcile first. A source's access and definition are available through `catalog`; the registry does not handle accounts, paid orders, document fees or credentials for state services.

### Louisiana: public New Corporation newsletters

The [Secretary of State's public annual listings](https://coraweb.sos.la.gov/Documents/NewCorpNewsletters.aspx) are a separate evidence source from the paid Commercial API. For example, open the [2019 listing](https://coraweb.sos.la.gov/Documents/NewCorpNewsletters.aspx?yr=2019) and save its HTML locally. Select the exact linked NewCorp text file from the listing; do not generate missing URLs, use weekly general newsletters, or automate an interactive form.

```sh
poetry run python -m gvmt_registry.states.la_newsletters \
  --catalog-year 2019 \
  --catalog-html saved-year-listing.html \
  --issue-url "$EXACT_PUBLISHER_LINK" \
  --issue-text saved-issue.txt
```

Use `--fetch` in place of `--issue-text` for a single bounded, direct HTTPS request. Run only one lane per publisher host, stop on errors, and honor any server-provided Retry-After before restarting manually. The command does not import a database, schedule collection or publish results. Keep downloaded text and projected receipts outside Git; the receipt deliberately excludes names and addresses. Receipts preserve the listing year, its URL and a hash of the supplied listing bytes. Use issue hashes and source IDs for checkpointing and reconciliation; repeated issues or IDs do not imply new registry entities. The date in an issue's filename is its publication label; row dates are source-reported filing dates, not independently verified formation or effective dates. The newsletter is not statewide or complete historical registry coverage.

## Schema and identity

`attrs` supplies the typed version-1 records; a strict `cattrs` converter handles serialization and ISO dates. Default values are omitted from new payloads, and absence is not interpreted as zero or false. Unparseable agency dates are preserved in `invalid_dates`, never converted into a guessed valid date.

| Type | Identity and purpose |
| --- | --- |
| `StateProfile`, `Source` | State, access tier, official link, table/field mapping, and known scope. |
| `Record` | State + source + record key. The canonical join key is `US-STATE:namespace:registry_identifier`. Active registers, filing indexes and merger index observations remain distinguishable. A foreign qualification is not incorporation. |
| `PageReceipt`, checkpoint | Exact endpoint, UTC retrieval, SHA-256, source revision, row count, and continuation. CSV checkpoints distinguish exhausting the supplied file from exhausting the provider. Shard imports require a version and completeness manifest. |
| `Relationship` | Reviewed dated company-to-company ownership or membership observation with parties, type, citation and exact locator, and percentage only if disclosed. Two observations do not imply the undocumented interval between them. |
| `CorporateEvent` | Separately documented merger, reorganization or asset transfer. Distinct keys and source citations; never silently transformed into ongoing ownership. |

```python
from gvmt_registry import Record, codec, get_adapter
from gvmt_registry.store import Store

adapter = get_adapter("NY")
row = adapter.project(adapter.source("active"), {"dos_id": "4424185", "initial_dos_filing_date": "2013-06-27"})
assert codec.structure(codec.unstructure(row), Record) == row

ledger = Store.sqlite("enterprise.sqlite")
records = ledger.records_for("US-NY:registry:4424185")
claims = ledger.claims_for("CIK:0001035002")
events = ledger.events_for("GVMT:edison-general-electric")
ledger.connection.close()
```

Registered agents, addresses, organizers, officer fields, similar names and shared business addresses cannot prove ownership. The adapters intentionally drop those fields. Cross-state IDs, SEC CIKs and filing aliases stay separate until a sourced crosswalk joins them. A merger survivor number from an index is a **candidate identifier**, not a verified ownership edge.

## SQLite ↔ PostgreSQL

SQLite uses portable UTF-8 payloads, typed at the API boundary, with indexes on the entity and relationship join keys. PostgreSQL stores the same logical schema and avoids engine-specific JSON transformations. Specify the PostgreSQL DSN through the environment, not in source control or on a command-line argument. The target must be a dedicated database or schema. Pause source writers and do not write to the target during a transfer.

```sh
export GVMT_REGISTRY_DSN='postgresql://user@localhost/registry'
gvmt-registry migrate enterprise.sqlite postgres-env
gvmt-registry migrate postgres-env restored.sqlite
gvmt-registry counts restored.sqlite
```

Migration copies schema version, rows, evidence, receipts and checkpoints by stable keys with bounded batches and one destination transaction. Repeating it is idempotent on unchanged records. Use an empty destination for exact snapshot comparison; existing data is not deleted. The CI integration test checks every table in both directions against a disposable PostgreSQL service. No database server needs to run for ordinary SQLite ingestion.

Run `poetry sync --extras public-report` and `poetry run python -m unittest discover -s tests -v` locally. Check the source with `poetry run ruff check pkg tests tools`. The live PostgreSQL check runs when `GVMT_TEST_POSTGRES_DSN` points to an empty test database. Large registry extracts and their SQLite stores are kept outside Git; publish minimal source receipts, code and curated evidence. Authorization to access a portal does not imply its underlying document images are open for reuse.

## Ohio monthly filing supplement

The [Ohio Secretary of State's public business reports](https://www.ohiosos.gov/business/business-reports) rotate monthly. The 15 listed new-business and amendment files for this release yielded [16,751 normalized filing observations](receipts/ohio-monthly.json), including 47 merger/consolidation rows with the reported other charter. These rows do not establish continuing ownership; retain the other charter as a lead, not a parent or successor edge. Some reported elective effective dates fall after the collection date. This feed does not replace the separately ordered registry file.

Download the 15 exact URLs listed in [the receipt](receipts/ohio-monthly.json) into a local directory, then run:

```sh
python tools/ohio_monthly.py ./raw-ohio ./ohio-monthly.sqlite ./ohio-projected
gvmt-registry migrate ./ohio-monthly.sqlite ./enterprise.sqlite
```

Run in a new snapshot database after the agency rotates the files. The projection discards filer, agent and address fields. The processor reconciles imported rows and stores raw-file hashes in its public receipt. Only the code and provenance are staged in Git.

## Website export

The PR includes the complete projected Ohio monthly reporting release under `site-snapshot/` as a hashed, compressed pack. This snapshot contains all 16,751 normalized Ohio observations, with no addresses or agent fields. The seven other states contribute exact counts and source definitions from `receipts/ingestion-summary.json`; their individual rows are not in this site release. The website does not claim complete national registry coverage or make live requests to agency portals.

```sh
# For a checked-in snapshot, from the repository root:
study=studies/enterprises/state-registry/python
poetry sync --extras postgres
eval "$(poetry env activate)"
python -m gvmt_registry.site_export site --study "$study" --output web/public/data/registry --snapshot-date 2026-12-07
```

To produce a new frozen pack, first ingest the official monthly files with `tools/ohio_monthly.py`. Then use `python -m gvmt_registry.site_export freeze --database ohio-monthly.sqlite --snapshot <new-directory>` and review the resulting receipts and checksums alongside that snapshot. Vite publishes the generated index and 200-row filing pages; individual pages are fetched on demand. Reviewed SEC ownership claims stay separate from registry filings.

## Mississippi reviewed date cohort

The [Mississippi Secretary of State's public report](https://corp.sos.ms.gov/corpreporting/Corp/BusinessSearch3)
returned 80 records for **Formation Date is equal to December 3, 2026**.
The 80 projected rows reconciled to the agency total across four rendered pages.
This is a date cohort, not the agency's statewide file. Four rows are labeled
Foreign, and the source's date is not proof that any of them formed in Mississippi.
The published Excel control was not available through the browser used here, so
the receipt fingerprints the manually verified projection, not an agency workbook.

```sh
gvmt-registry import-csv MS reviewed-day mississippi.sqlite receipts/MS-2026-12-03.csv
gvmt-registry counts mississippi.sqlite
```

See the [capture and integrity receipt](receipts/MS-2026-12-03.json). The
agency's public export limit does not authorize partitioning the full register
around that limit. Obtain the full file through its official request channel.

### Complete Mississippi file

The report UI caps Excel output at 300,000 results; Mississippi Business
Services supplies the complete export separately. Before import, obtain the
agency's exact scope, snapshot date and expected record count. For the CSV route:

```sh
python tools/mississippi_full.py /path/to/agency.csv mississippi-snapshot \
  --expected-rows "$AGENCY_ROW_COUNT" \
  --agency-reference https://corp.sos.ms.gov/corpreporting/Corp/BusinessSearch3 \
  --snapshot "$AGENCY_SNAPSHOT_DATE" --scope "$AGENCY_CONFIRMED_SCOPE"
```

The adapter recognizes documented public-report field labels and the canonical
projection headers. A new bulk layout must be reviewed before adding mappings.
The full import requires a fresh ledger, rejects capped or mismatched inputs,
drops non-business fields and reconciles unique IDs to the agency count. The
reported formation field does not assert where the entity was formed, especially
for a foreign qualification. Retain raw exports outside Git, and replace rather
than add the previously reviewed-day sample when reporting statewide coverage.

### Capped Mississippi public workbook

```sh
poetry sync --extras public-report
eval "$(poetry env activate)"
python -m playwright install chromium
python tools/mississippi_public.py /path/to/private/new-capture \
  --failure-receipt /path/to/private/ms-public-stop.json \
  --formation-start 2021-01-01 --formation-end 2025-12-31 --check-only
```

Use one fixed report cohort. The collector selects the state's visible
Formation Date bounds, then verifies the result count on the public grid. A
single-day check remains available with `--formation-date YYYY-MM-DD`.
Do not tile date ranges, use hidden endpoints, or bypass the publisher's
300,000-row limit. The unfiltered grid can report more than 300,000 and its
Excel action can attempt to submit that larger total; the collector now
refuses to click until the grid reports a positive total at or below the cap.
The date span above is a cohort, not statewide coverage or a guarantee of
any particular total. On December 8, 2026, this exact read-only cohort showed
278,330 eligible grid results; no workbook was requested during that check.

After checking the displayed count and that the saved stop receipt allows it,
omit `--check-only` for one ordinary UI export. Use the same receipt path for
all MS public runs. A lock excludes concurrent requests and a private,
atomically written one-day reservation persists **before** the workbook click,
including if the browser loses the response. HTTP 429 or transient server
errors honor the publisher's `Retry-After`, or one day when absent. A denial
stops the lane; an error is never recorded as zero. Only an ordinary page
navigation can retry in-process, up to two short additional attempts when
the server has not indicated a cooldown; the filter and workbook requests
never auto-resubmit.

For an already acquired official workbook, add `--workbook /path/to/report.xlsx`
instead; offline validation does not use the publisher gate. The adapter
accepts XLS or XLSX, reconciles every row with the live grid count when acquired
through the UI, validates the date bounds and unique business IDs, and only
publishes a private six-field SQLite projection and checksum receipt. A bounded
public report is partial; deduplicate its business IDs against the separately reviewed
one-day cohort, and keep earlier validated snapshots intact if a later run fails.

A completed public download is saved in a private sibling directory named
`OUTPUT.download` before parsing; use `--checkpoint-dir` to put it in another
private workspace. Keep that directory out of version control and site builds:
the original export may contain fields omitted from the public ledger. Re-run
the same command, output and formation dates to resume validation offline. The
checkpoint verifies the source, exact date filters, publisher count, and file
hash. A mismatched or incomplete checkpoint is an error, not a reason to request
another workbook. Formatting-only rows and exact repeated headers are skipped;
malformed business rows still prevent publication and produce a no-values
diagnostic. A saved workbook remains inspectable after parser failure even if
the publisher is unavailable.

### Resume and aggregate Mississippi intake

For an agency-supplied full file, keep a private staging directory on the
same filesystem and rerun the same command if interrupted:

```sh
python tools/mississippi_full.py /path/to/agency.csv /path/to/verified-full \
  --expected-rows "$AGENCY_ROW_COUNT" \
  --agency-reference https://corp.sos.ms.gov/corpreporting/Corp/BusinessSearch3 \
  --snapshot "$AGENCY_SNAPSHOT_DATE" --scope "$AGENCY_CONFIRMED_SCOPE" \
  --resume-dir /path/to/private/import-work
python -m gvmt_registry.site_export site --study "$PWD" \
  --snapshot-date "$BUILD_DATE" --output /path/to/review-output \
  --mississippi-full /path/to/verified-full \
  --mississippi-checkpoint /path/to/private/ms-aggregate.sqlite
```

Without `--mississippi-full`, the site uses the staged partials. Use
`--mississippi-capped` to add a validated public workbook to that union.
The aggregator journals verified batches by file checksum and uses the
published business ID to choose one observation across sources; an agency
full snapshot replaces the partial union. The ledger has no ownership
inferences. An unfinished input cannot become site evidence. If the
publisher stops during the workbook generation/download, start a new
official request; the publisher does not document byte-range continuation.
Keep raw files and checkpoint databases out of Git and the web output.

### Parallel collection and recovery

Use a durable local workspace outside the repository and web output. Each verified
API feed keeps its own SQLite page checkpoint and status; the collector never
concurrently contacts the same agency host. Set a page budget per pass rather than
a total-row cap. For example:

```sh
python -m gvmt_registry.supervise /path/to/durable/captures \
  CO:filings CT:filings --pages 10
```

Re-run the same command to continue from the committed page. Overlapping passes
in one workspace are rejected. Inspect `latest-pass.json` after a pass. Transient
responses defer the affected feed (including `Retry-After`); schema and access
failures stay blocked until reviewed. A changed adapter mapping uses a separate
database; a changed publisher revision requires a new snapshot workspace. Keep
both provenances separate. Exhaustion describes the configured public projection,
not the whole state or a publisher count reconciliation. File-based, account-gated,
and paid sources stay in their documented intake paths, not this API pass.

### Blocking company research checklist

`gvmt-enterprise-audit audit` scans the graph and every supplied stable, read-only
SQLite ledger. It has 18 company questions and two dataset questions. Distinct
source observations are not automatically distinct companies; reviewed crosswalks
and evidence decisions can be supplied separately. The audit exits 1 until all
required gates are resolved. It exits 2 if an input cannot be read. Use `queue`
against a private work database to resume unresolved candidates. Only the
aggregate and verified aggregate capture receipts belong in site output.

Before adding a connector, document the public source contract: publisher,
documented URL and method, source/session requirements, schema, limits,
pagination, coverage, license or restrictions, and one positive and negative
test. An ordinary web page or an HTTP 200 is not evidence of an automation API.
Unsupported forms and restricted services stay manual, rather than being
circumvented. Receipts and raw archives must remain separate.

### Admission questions for graph changes

The completeness audit and graph admission do different jobs. Use `gvmt-enterprise-graph PROPOSALS.ndjson --known REVIEWED.json [--existing EVENTS.json]` on private reviewed inputs before adding a node or edge. Seven new questions run for each proposal: identity, kind, direction, effective date, continuity, primary evidence, and conflict/frontier disposition. A new legal entity is not the same as an alias, brand or division. The typed role pairs distinguish acquisitions and ownership from statutory absorption, spin-offs and trust breakups. Historical nodes remain; accepted proposals never rewrite the published graph automatically. Holding company and subsidiary links are not inferred from a filing role. Unrecognized predecessor/successor IDs appear in the private research frontier. A date when an event was announced does not qualify as its legal effective date.

A proposal batch contains explicit `action`, reviewed parties, legal or economic kind, endpoint roles, effective date basis and evidence locators. Date, source, and role checks are not title or legal advice. Run results remain private unless reduced to reviewed, source-backed assertions.


### Worker admission

By default there is one process slot per available CPU, honoring CPU affinity and the
Linux cgroup v2 CPU quota when present. Idle process slots are not started. A lower
process ceiling can be set with `--workers N`; `--workers 0` restores automatic sizing.
Each process runs its own PID-controlled request-thread pool, with a configurable safety
ceiling (`--threads-per-worker`, default 8). The process count itself is not PID-controlled.

Every verified publisher host is assigned to exactly one process. Across all processes,
a host gets at most one active job; each feed's keyset pages still follow one durable
cursor, without speculative parallel page requests. With more independent hosts than
cores, each process adjusts request-thread admission using its accepted rows-per-second
and congestion feedback. This is an empirical control loop, not a global optimum guarantee.
Provider holds are shared per host across supervisor workers and the projected
Socrata downloader when they use the same persistent directory (give the
downloader the supervisor workspace as `--output`). A host lease prevents
overlapping requests from those commands; other publishers can proceed.
The collectors honor the longest valid `Retry-After` in seconds or as an HTTP
date, with a conservative fallback of at least 15 minutes. The supervisor
doubles its fallback on repeated failures, to a six-hour fallback ceiling
that never limits a longer publisher instruction. A valid but unrepresentable
delay requires manual review rather than allowing an early retry. The projected
downloader saves the hold and exits instead of retrying in place. Resume from
the same workspace after expiry. Existing
source checkpoints, rate limits, pagination and the exclusive workspace lock are preserved.
The private `latest-workers.json` receipt includes the chosen process count and each
process's thread feedback; it is not a registry coverage receipt.

### Virginia State Corporation Commission bulk snapshots

The Virginia open-data catalog publishes standalone corporation, partnership,
business trust, and amendment snapshots. The new sources are separate from the
LLC extract and merger index. Its corporation/partnership/trust files are
registration observations; amendment rows are dated filing-index observations,
not current relationships, ownership, or a claim that document images are present.
The event's CKAN row ID is provenance, not an invented filing number. Filing
type preserves the unique nonempty types listed on that source row. The original
files were added to the portal in November 2024; later catalog modification dates
are metadata updates, not evidence of later filings.

Only reviewed projected fields enter the canonical ledger; addresses, agent names,
officer names, and stock-detail columns are not included. Use a per-dataset capture
SQLite file with `records` and `metadata` tables and its publisher checkpoint:

```sh
poetry run python tools/virginia_scc.py amendment CAPTURE.sqlite REVIEWED_SHARDS
poetry run gvmt-registry import-shards VA scc-amendment REGISTRY.sqlite REVIEWED_SHARDS/manifest.json
```

Available names are `corporation`, `general-partnership`, `limited-partnership`,
`business-trusts`, and `amendment`. Re-export the same publisher revision as
additional pages are captured and import against the same database to resume.
Completeness is tracked per published snapshot, never for the statewide registry.

### Iowa active and Rhode Island weekly receipts

Iowa's December 8, 2026 active-only release contains 354,368 distinct registrations.
The dated receipt replaces the older 351,617-row release in the site count without
deleting the previous receipt. Neither release covers the full historical registry.

Rhode Island's rolling official inventory provided 31 weekly new-entity files
from May 10 through December 6, 2026. They include 11,699 verified observations
across 8,213 distinct registry identifiers and one rejected row. Use the individual
TSV links in the receipt, not the HTML index as a CSV endpoint. To preserve repeat
observations, supply `source_record_identifier` as the file date plus physical row
number when projecting each dated file through the Rhode Island adapter. Paper
records, inactive entities, and complete statewide coverage are not implied.

Only source-level metadata is published for these captures. No raw rows, agent
names, officer details, or addresses are included in the site build.
