# Alaska registry and EDGAR enrichment pass

This pass processed every record in the **December 7, 2026 Alaska publisher snapshot**, not every Alaska company ever formed. Two concurrent workers visited 52,025 and 51,957 records respectively. All 103,982 had a registry ID and reported status; 103,979 had a registry-reported date. None of those fields proves historical coverage. A foreign registration date does not establish the company's original formation date.

The U.S. Securities and Exchange Commission exchange index yielded 263 exact normalized-name candidate records. All 263 corresponding CIK submission files were captured: 258 initially and five after retry. These are **screening leads, not verified links**. Of the seven candidate records marked Alaska-domiciled, six were withheld after reviewing filings showing conflicting jurisdictions, formation dates, or legal forms. Northrim Bancorp, Inc. was linked through a matching Alaska entity ID in an independent disclosure, plus its federal issuer filing. The remaining non-domestic name candidates are not identity joins.

- [Aggregate coverage and source digests](executed-pass-coverage.json)
- [Northrim identity join](northrim-joins.ndjson) and [reviewed gate decisions](northrim-reviews.ndjson)
- [Dated source observations and locators](northrim-observations.ndjson)

## Reproduce and validate

1. Acquire the Alaska corporations data through the official download page in the coverage receipt. Match the publisher digest to identify the observed snapshot; the same URL may now serve a newer snapshot. Load with the state registry package using its Alaska adapter; keep the SQLite ledger and all raw input files private.
2. Run the blocking audit with the snapshot ledger and an empty GraphML graph for this state-only run; its private work database is the input for `research_queue init --state AK --shards 2`. For this pass, each worker selected its shard's tasks and matched state record references back to the ledger's original payloads. Count a date or status only when the publisher supplied a nonempty value.
3. For each shard, uppercase legal names and drop characters outside `A-Z0-9`. Match that key exactly against the captured SEC index. Deduplicate corresponding CIKs, fetch their published submission files with SEC fair-access limits, and retry only transient failures. A match, no match, failed download, or available docket is not proof of any corporate fact. Verify identity against authority-issued identifiers or another independent link, and keep the inputs in private storage.
4. Concatenate `pilot-joins.ndjson` with `northrim-joins.ndjson` and `pilot-reviews.ndjson` with `northrim-reviews.ndjson`, respectively. Re-run `gvmt-enterprise-audit audit` with those files and `--as-of 2026-12-07` into a fresh private work path. Verified independently: 103,982 candidates, three canonical identities, two resolved formation gates, no audit input issues, and exit **1** because company questions and both dataset gates remain open. The Northrim observations are intentionally separate from audit reviews; selected filings, transactions and market observations do not complete any of those histories.

Only public corporate facts and summary counts are published here. Raw snapshots, individual candidate exports, receipts containing private content, and SQLite files are not included. No site publication behavior changes.
