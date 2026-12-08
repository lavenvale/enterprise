# Florida Sunbiz corporate snapshot intake

The official guest Data Access Portal publishes two different quarterly corporate archives at `doc/Quarterly/Cor`: `cordata.zip` (corporate records) and `corevent.zip` (events). The October 2026 corporate archive observed in the portal contains ten members, named `cordata0.txt` through `cordata9.txt`, keyed by the final digit of the corporation document number. Do not use the interactive name lookup as a bulk interface. The [published quarterly instructions](https://dos.fl.gov/sunbiz/other-services/data-downloads/quarterly-data/) explain how to use the guest account; the credentials do not belong in the code.

The master actually contains both active and inactive records, as its status column shows. That does not make it a complete historical ledger or establish when an entity became inactive. Daily workday files reflect entries added on the named day and must remain distinct from a quarterly snapshot. The date field is the reported date of the formation filing; it is not necessarily the legal effective date or the original formation date of a foreign registrant.

## Import private captures

Use a standard guest browser download or the documented secure transfer client. Keep raw downloads private. Acquire the October master once and stream it in place. The observed 1.79 GB ZIP expands to 18.73 GB and uses Deflate64, requiring an `unzip` build that supports it. The Python converter checks the exact archive member set and streams each member via `unzip -p`, validates its return/CRC, and never expands raw files to disk. The [state file definitions](https://dos.sunbiz.org/data-definitions/cor.html) specify 1,440 characters per corporate row; width is verified before slicing. An independent daily file, named `YYYYMMDDc.txt`, uses the same layout.

```sh
poetry run python -m gvmt_registry.states.florida_corporate /secure/cordata.zip \
  --work /secure/fl-october-2026 --workers 3
poetry run python -m gvmt_registry.states.florida_corporate /secure/20261207c.txt \
  --work /secure/fl-daily --workers 1
```

Per-member compressed projections create a receipt only after the source stream is validated. Restarting the same command verifies the source and completed output digests, then resumes unfinished members. The projector stops when less than 4 GiB of filesystem space remains. Keep the generated files private: they contain corporate document numbers, legal names, status, filing-type code, filing date, and source line only. Street/mail addresses, agents, officers and federal tax IDs are neither retained nor logged. Unknown dates remain blank. Rejects are counts, not silently altered rows. The workflow does not write to the source portal or publish private projections to the site.

This converter does not ingest the event archive, separate nonprofit or other filing families, or automatically merge daily filings with the master. A compressed projected shard is a private ingestion artifact, not a merged corporate identity. Registry-scoped company matching and relationship decisions are separate.

## Executed capture

See [Florida aggregate receipts](receipts/florida-2026-12-07.json). The quarterly run visited 12,987,601 source rows and projected 12,987,594 after seven record ID/name exceptions. Its projected status counts were 3,818,699 active and 9,168,895 inactive. A separate three-day pass projected 7,915 rows with no rejects; do not add those to the quarterly count as distinct entities. No raw files or row-level projections are published, and these receipts do not imply a combined nationwide SQL import.
