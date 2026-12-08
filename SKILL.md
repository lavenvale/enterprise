---
name: lavenvale-enterprise
description: Work on Lavenvale Enterprise's corporate evidence, state registry adapters, financial graph, or atlas deployment.
---

# Enterprise

## Scope and evidence

- Keep corporate history in [Enterprise](https://enterprise.lavenvale.com/), not Government. Target 1776 through the present across all 50 states and every sector. A registry filing, issuer, covered company, and verified graph node are different units; report their counts separately. Report coverage and gaps beside the specific plots or tables.
- Use state registries and archives, SEC filings, official company and investor records, cited historical newspapers/almanacs, and court or agency records. Verify OCR claims against the page. Record source URL, record or page identifier, source and event dates, revision or hash where available, and what was verified. A directory, filing, candidate match, allegation, and successful antitrust outcome are not interchangeable.
- Use the per-company admission questions consistently, including entity identity, formation and dissolution, relationships and supporting evidence for mergers, acquisitions, splits and ownership. Follow each newly evidenced company recursively; retain unknowns and missing answers without promoting them as facts. Deduplicate entities and relationship events without erasing provenance.

## Registry package and collection

- Use the Poetry package at [state-registry/python](studies/enterprises/state-registry/python/). Keep domain-organized implementations under `pkg/`, use the common state adapter contract and attrs/cattrs models, and keep migrations and exports compatible with the SQLite and PostgreSQL adapters.
- Hosted collection is manual only: the [sample workflow](.github/workflows/collect-state-registry.yml) runs by deliberate dispatch on a catalogued public HTTPS `STATE:SOURCE`, with 1–10 pages at up to 10,000 rows per page. Never invoke it from validation, merge, or Pages. It publishes a sanitized receipt, not registry rows or a database.
- For durable ingestion, checkpoint a successful page transaction and resume on a persistent workspace. Follow provider-specific public access and authorized caps; respect throttling, `Retry-After`, and persisted cooldowns. On an access restriction or unstable contract, stop the affected lane with a checkpoint and report it rather than bypassing it. Keep raw paid/restricted exports, sensitive fields, credentials, and private contact details out of public artifacts. Use approval for fees, access changes, or private source use.

## Plot and site conventions

- Render supported companies even when they never merge. Graph events should appear when evidenced and end when a business is dissolved; distinguish completed events from announcements. Keep names attached to stable nodes; make nodes and edges accessible and show relationship evidence in hover/click details.
- Show financial measures as separate distinguishable rings with configurable radius scales. Precompute dated fits and plot-ready data; do not solve fits in the browser. Keep market cap, revenue, P/E and profit separate. Missing values are not zero; when interpolating between supportable observations, identify estimates and never invent a structural event. Use NAICS labels and sourced buyer mix for angles, distinguishing an industry proxy from an actual company observation.
- Use a white academic background, restrained colors and fixed legends; preserve direct links, consistent icon controls, and frame updates without page reload. Keep a controlled plot frame while data zooms inside it.

## Verify and release

From the repository root with Python 3.12, Poetry and Node 24:

```sh
registry_project=studies/enterprises/state-registry/python
poetry --project "$registry_project" sync --extras public-report
poetry --project "$registry_project" run python -m unittest discover -s "$registry_project/tests" -q
```

Follow the [README build](README.md#build) and [Enterprise Pages](.github/workflows/enterprise-pages.yml) for the offline exports, npm tests, production build and browser verification. Use committed, public evidence, not a live registry pull, to exercise the normal build. Verify only the intended data is exported, check the exact approved PR head's checks, and verify the Pages publish and representative live routes after merge. Do not change permissions or bypass required checks.
