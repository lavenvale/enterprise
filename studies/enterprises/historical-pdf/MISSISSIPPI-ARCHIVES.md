# Mississippi organization books and charters

The Mississippi Department of Archives & History lists 13 digital volumes of
[Series 0069, Records of Organization of Corporations](https://da.mdah.ms.gov/series/sos/s0069)
(1906–1987) and 197 digital items of
[Series 1099, Charters of Incorporation](https://da.mdah.ms.gov/series/sos/s1099)
(1857–1991). The [0069 finding aid](https://finding.mdah.ms.gov/government-records/series-69)
lists 14 books. The [1099 finding aid](https://finding.mdah.ms.gov/government-records/109-4)
describes material through 2017. These inventories list physical volumes or
catalog files, not entity totals, and may overlap.

## Collect one volume

    python studies/enterprises/historical-pdf/fetch_mdah_volume.py s1099/P_Book_184 /path/to/private/workspace

Use the exact series and basename from the publisher's public listing. The collector
accepts only named MDAH volume paths, does not follow redirects, and retains a
publisher cooldown and exclusive workspace lock. Restart at the volume boundary;
it does not redownload a complete volume. The linked page index is SHA-256 checked.
The existing PDF-to-text extractor compares page counts, records PDF-page links,
and flags pages that may need local OCR. Review named facts against the rendered
page. PDF page numbers and printed book/page stamps can differ.
Do not publish scans, full text, individual names or addresses. See [MDAH
reproduction requirements](https://mdah.ms.gov/sites/default/files/2024-03/PubPerm-Standard-2024_0.pdf).

## First pass: December 8, 2026

The [archival receipt](../state-registry/python/receipts/supplemental/MS-historical-incorporation-2026-12-08.json)
records one downloaded and hashed volume, 600 PDF pages reconciled to extraction,
and twelve page-verified factual observations (ten charter approvals, two charter
amendment approvals). The 323 review-hit pages are neither records nor businesses.
Other first-pass catalog and book URLs returned HTTP 525; the failed
Series 0069 volume is not counted, and the publisher cooldown is honored. A
downloaded federal catalog PDF separately confirms the historical Natchez and
Southern Railway name, not the execution date from the undownloaded MDAH volume.
There is no modern Mississippi registry coverage or graph promotion in this pass.
