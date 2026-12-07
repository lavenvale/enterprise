# Official issuer website evidence

This is a source-discovery and evidence-receipt queue for the Enterprises study.
It does not yet represent nationwide company coverage or complete financial
history. It can resume without revisiting endpoints already attempted.

## Start from the repository's existing records

From the repository root, using Python 3.11 or newer:

```sh
S=studies/enterprises/issuer-web
python "$S/inventory.py" /tmp/issuer-web.sqlite
python "$S/inventory.py" /tmp/issuer-web.sqlite --print 15
python -m unittest discover -s "$S" -v
```

The queue reads the checked-in SEC CIK roster and named historical company
records. At initial build those were 9,413 CIK identifiers and 154 graph names,
with 32 sourced original formations and 9,535 undated records. These are source
identities, **not** counts of distinct companies. An exact reviewed crosswalk is
necessary to unite a named graph entity with its CIK, and additional official
state shards require separate ingestion. An unknown earliest date is not a zero
or the issuer's first SEC appearance.

Newest documentary formation comes first. Year/month-only claims retain their
precision; the ordering key does not assert a specific day. Existing filings,
press reports about mergers, present-day registrations, state changes and name
changes are not original formation. Within an identity, incompatible source
dates go to review rather than being silently resolved. The current archive
places Diamondback's incorporation on 2011-12-30; some later filings give
2011-12-31. See its [early filing](https://www.diamondbackenergy.com/node/8741/html)
and [later company-hosted filing](https://ir.diamondbackenergy.com/static-files/4d5dd8c4-9f24-46c9-8878-8c0cddf862b0#page=65).
This conflict belongs in the original graph's evidence review; the queue does
not amend that archive.

## Register and verify endpoints

`reviewed-pilot.json` lists the five latest dated identities in the original
formation cohort, with first-party homepage, investor, earnings, news and history
links. A first-party landing page is a pointer, not an independently extracted
financial result. Only register checked public endpoints after reviewing
publisher terms, the entity relationship and whether the company actually
publishes that class of record. Don't substitute a parent, successor, similarly
named firm or legacy brand for the legal entity; label those separately in the
research evidence. Don't guess domains, declare a company has no site from a
failed search, or submit forms, paid orders or credentials.

```sh
python "$S/capture.py" /tmp/issuer-web.sqlite --reviewed "$S/reviewed-pilot.json" --limit 5
```

The collector checks `robots.txt` independently on each reviewed host, errs on
the side of holding ambiguous wildcard restrictions, honors explicit no-archive,
no-index and AI-use exclusions, and uses bounded HTTPS requests and intervals.
Access restrictions, redirects, publisher backoff, malformed or unavailable
robots files and oversized documents produce non-capture statuses. No redirects
are followed automatically; do not retry an access block or imitate another
browser. For later intentional retries on publisher approval or a transient
failure use `--refresh`. Avoid overlapping runs; the per-host cooldown is
process-local. The command never calls a search engine, crawls a new domain,
or follows links found on a page.

Receipts in SQLite and emitted JSON include provenance such as exact reviewed
URL, UTC time, content fingerprint, page title and up to 30 same-host candidate
source links when available. A candidate link is not an audited result. No full
body is retained. Extracting and validating fiscal period, currency, reporting
basis and amounts against these evidence links, or capturing deeper archives,
is a distinct review step. Verify re-use permission before index publication.
