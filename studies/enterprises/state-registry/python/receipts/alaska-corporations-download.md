# Alaska corporations download

[Official download](https://www.commerce.alaska.gov/cbp/main/DbDownload/CorporationsDownload) serves CSV. This published snapshot contained Good Standing, Non-Compliant, and Active Name observations only; it is not a full historical registry. The formation date is the publisher's Alaska-formed field, not the filing date. The projection retains six business fields and does not retain addresses, officer or agent fields. The publisher file, projected CSV, and database are not committed. The signed-off count and input hashes are in [the capture receipt](alaska-2026-12-07.json).

```sh
python studies/enterprises/state-registry/python/tools/alaska_capture.py /path/to/official-corporations.csv /path/to/private-workspace
```
