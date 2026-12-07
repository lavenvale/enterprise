# SEC exchange associations

This is a December 7, 2026 point-in-time ingestion of the SEC’s [EDGAR conformed name, CIK, ticker, and exchange file](https://www.sec.gov/files/company_tickers_exchange.json). The source response reported a December 4, 2026 last modification. That header is a file date, **not** a last-trading date, issuer-list completeness guarantee, or listing date for any row. [SEC documentation](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) notes the file supports EDGAR search, is periodically updated, and is not guaranteed accurate or comprehensive.

[Compressed associations](exchange-associations.csv.gz) · [Counts, anchor crosswalk and source hashes](sources.json)

- 10,341 distinct exchange-symbol-CIK associations; 7,952 distinct SEC filer CIKs across the file. Per-exchange **association rows**: Nasdaq 4,336; NYSE 3,249; OTC 2,545; CBOE 44; TXSE 14; no exchange field 153. The manifest gives distinct CIKs by group; a filer across groups is counted once in the union, not once per security.
- Use the ten-digit **CIK** for an exact EDGAR registrant match, not issuer name or a ticker alone. Keep the source exchange label verbatim (OTC is not a national securities exchange; a blank is unspecified). A single filer can have multiple tickers, including several classes or other securities, and more than one legal filer can relate to one enterprise. No stock class, ADR status, domicile, private-firm count, or common-equity-only universe is inferred.
- Only explicit CIKs of enterprise graph anchors get a crosswalk value. XOM maps to current SEC registrant 2115436 in this file; predecessor 34088 not appearing is not itself evidence of a transaction. The filing/transaction dataset supplies separate dated evidence. Null crosswalk means no exact curated match, not necessarily no company. Do not apply this present-day snapshot to backfill historical listed status, infer acquisitions, or assign a company to a U.S. state.

## Rebuild

Standard-library Python. The normalized gzip is deterministic with the same inputs. An exact offline reconstruction needs the raw bytes with the SHA-256 in the manifest; a fresh download can reflect a newer snapshot.

```sh
python build_listings.py --input /path/to/original.json \
  --retrieved-utc 2026-12-07T16:47:05+00:00 \
  --http-last-modified 'Fri, 04 Dec 2026 21:03:27 GMT' --output /tmp/exchanges
# To fetch a new snapshot, using your own descriptive contact:
SEC_USER_AGENT='Your Research Project your-contact@example.com' \
  python build_listings.py --download --output /tmp/current-exchanges
```
