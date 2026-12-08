# Florida quarterly corporate events

The [Florida Department of State quarterly downloads](https://dos.fl.gov/sunbiz/other-services/data-downloads/quarterly-data/) offer a separate `corevent.zip` in the public guest portal at `doc/Quarterly/Cor`. This is not the corporate master or the complete history of every filing: Florida excludes some filings from its event feeds. The Department describes the downloads as free for informational purposes and provided as-is. The project publishes aggregate receipts and code only, not the Florida data.

The [corporate file definitions](https://dos.sunbiz.org/data-definitions/cor.html) describe 662-character event rows. The importer preserves the corporation document number, source event sequence and code, reported filed and effective dates, the publisher's conversion/merger reference when syntactically valid, and the original source line. Note/description text, name fields, addresses and email/contact fields are not retained. A conversion/merger reference or event code is a lead: it is not proof that two legal entities merged or that an event took effect on a particular date. The projected row count is not a count of distinct companies or independently adjudicated events.

Use a normal public guest download; do not script the interactive login or request guessing. Keep the archive and the minimized projection in private storage. From the state-registry Poetry package:

```sh
poetry run python -m gvmt_registry.states.florida_events "$PRIVATE/corevent.zip" \
  --sha256 395c5240b2eddabf5300b09c658c93320a1e9a311a4897983526d8dc1152280d \
  --work "$PRIVATE/fl-corporate-events-2026-10"
```

The output path must be new. The reader streams the ZIP member without expanding the approximately 10 GB raw member to disk, verifies the ZIP member CRC on completion, and stops building if local free space falls below 4 GiB. A completed receipt is written only after a full successful read. A failed run's partial projection is not verified; preserve it for diagnosis and restart in a different directory. Event rows stay separate from the corporate master in the ledger, website coverage and national entity counts.

## Executed capture

See the [aggregate source receipt](receipts/florida-events-2026-12-07.json). The full ZIP member was read and CRC-verified: 15,083,889 source rows read, 15,083,085 projected, 804 withheld for missing or invalid source keys. Effective dates were blank or defaulted for 14,483,435 projected rows; no effective dates were invented. Selected state event codes are counters, not reconciled transactions or edges. The separate corporate master remains the only source counted toward Florida registry coverage.
