# Alaska bulk GLEIF corroboration

This is the follow-on to the Alaska state/EDGAR pass. The Golden Copy revision is **2026-12-08 00:00 UTC**, or **December 7 at 7 p.m. Eastern**. The completeness audit uses the Eastern date, **2026-12-07**. See [the pinned evidence receipt](gleif-bulk-receipt.json) for the exact file, ZIP member, size, SHA-256 digest and counts.

The matcher streamed 3,520,171 GLEIF records from the original ZIP. Of 258 records under Alaska registry authority RA000594, 215 had an exact state registration ID in the captured registry. A record qualifies for identity review only if that ID is unique, its legal name agrees after normalization, its jurisdiction is US-AK, and the LEI is fully corroborated and either issued or lapsed. A formation review additionally requires the same exact date in both sources. Existing reviewed mappings take precedence.

| Result | Count |
| --- | ---: |
| Matched Alaska registration IDs | 215 |
| Name and jurisdiction agree | 211 |
| Prior identity decisions preserved | 2 |
| New corroborated identity reviews | 208 |
| New exact formation date agreements | 85 |
| New corroborated LEIs issued / lapsed | 30 / 178 |
| Records withheld for manual review | 5 |

A lapsed LEI is historical identity evidence, not evidence of an active company or current LEI registration. Neither a registry hit nor an LEI establishes the completeness of filings, subsidiaries, antitrust history, market data, or any other gate. The five withheld matches are unresolved, not proven nonmatches. The independent blocking audit reconciled **211 company identities** and **87 formation dates** across the 103,982-record Alaska snapshot. It exited **1** with no input errors; the other company gates and both dataset gates remain open.

## Level 2 relationship screening

A separate pass streamed 494,820 relationships from the same revision's [Golden Copy relationship export](https://goldencopy.gleif.org/storage/golden-copy-files/2026/12/08/1310555/20261208-0000-gleif-goldencopy-rr-golden-copy.csv.zip) (SHA-256 `2ab45832ce957a73cc4a356bbe49906e3ba284e0f8da675b656cfc5afb431117`). Among 210 reviewed Alaska-linked LEIs, it found 33 source-reported direct or ultimate accounting-consolidation observations spanning 15 subjects. All 33 relationships were marked active by the source; 17 relationship registrations were published and 16 were lapsed. Accounting consolidation does not establish legal title, complete present ownership, or an acquisition. No graph edges or ownership gate decisions were made from this pass. The command below reproduces Level 1 only.

## Reproduce with private source files

From the state-registry Poetry project, use the Alaska pass's two frozen registry shards and the base review files that combine the original pilot with Northrim. Input byte digests are pinned; a different capture or serialization is not the same run. Shard rows contain `record_id`, `subject`, `registry_name`, and `registry_reported_date`. Keep registry exports, company-level review drafts and SQLite files off GitHub.

```sh
poetry run python -m gvmt_registry.compiler.passes.gleif_alaska \
  --snapshot "$PRIVATE/gleif-golden.csv.zip" \
  --pin alaska-question-pilot/gleif-bulk-receipt.json \
  --registry-shard "$PRIVATE/shard-0.ndjson" --registry-shard "$PRIVATE/shard-1.ndjson" \
  --joins "$PRIVATE/reviewed-joins.ndjson" --reviews "$PRIVATE/reviewed-gates.ndjson" \
  --private-out "$PRIVATE/gleif-reconciled"
```

Omit `--private-out` to emit aggregate counts only. With it, the two reconciled NDJSON files are written to a new private directory. After reviewing their scope, pass them to the blocking audit with the same Alaska ledger, an empty GraphML file for the state-only run, `--as-of 2026-12-07`, and a fresh private work database. The matcher is offline and manual; it neither downloads nor publishes any file.
