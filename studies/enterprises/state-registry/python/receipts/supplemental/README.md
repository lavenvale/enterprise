# Supplemental public records

These source-specific receipts are not legal-entity counts. They are not included in the statewide registry total, promoted into the browser dataset, or joined to company identities.

| Source | Verified coverage | What the receipt does not show |
| --- | --- | --- |
| [Texas Comptroller: Active Franchise Taxpayers](https://data.texas.gov/dataset/Active-Franchise-Taxpayers/9cir-efmm) | [Resumable partial checkpoint](TX-franchise-active-sos.json): 200,000 source rows examined at the recorded revision; 182,973 accepted and 17,027 excluded without a required corporate file identifier. | A tax account is not a Secretary of State charter or a statement of legal status. The state registry remains a separate acquisition. |
| [Connecticut State Library: Articles of Incorporation, 1837–1945](https://data.ct.gov/d/d6nh-4hia) | [Complete index receipt](CT-historical-incorporation-index.json): all 65,507 rows reconciled at one publisher revision, with zero duplicate source IDs and SQLite integrity check passing. | Index entries are not original instruments, dated events, or distinct companies. Archive references are not linked to the modern registry. |

Texas capture uses the existing public API adapter and supervisor. Run `python -m gvmt_registry.supervise WORKSPACE TX:franchise-active-sos --pages 10` in the installed registry package. Respect the provider's cooldown and reuse the checkpoint for the same mapping. The namespace is `comptroller-franchise`; the projection retains only publisher row ID, SOS/COA file number, entity name, and organizational type. Taxpayer numbers and addresses are excluded.

The Connecticut index was read through the [publisher API](https://data.ct.gov/resource/d6nh-4hia.json), with source-ID ordering, revision checks, and reconciliation to the publisher's row count. The receipt hashes the ordered projection of source ID, name, and archive locator fields. No row data or database is committed.
