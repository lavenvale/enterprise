# State registries and disclosed corporate ownership

This pilot adds a [source inventory for all 50 states](states.json), four tested public-data adapters, and a separate dated ownership layer. It does **not** yet crawl every filing or establish every company’s ownership. The [National Association of Secretaries of State](https://www.nass.org/business-services/corporate-registration) directory seeds access discovery. Its links are leads, not a guarantee of bulk access or an audit of each destination.

| State | Tested input | What we can establish |
| --- | --- | --- |
| New York | [Active corporations](ny-pilot.json) | State identifier, current registered name and New York filing date. No dissolved-company coverage in this snapshot. |
| Oregon | [Active registry](or-pilot.json) | Entity and registration date. Group by company fields so registered-agent or representative rows do not inflate counts. |
| Colorado | [Transaction history](co-pilot.json) | Filing type, receipt/effective dates and state IDs. Event index only; a merger filing header is not a completed ownership transfer. |
| Connecticut | [Filing history](ct-pilot.json) | Filing number, type, dates, and internal entity key. The internal key is not the registration number; join to the master by that key. |
| California | [Secretary of State records access](https://www.sos.ca.gov/administration/public-records-act-requests/business-entity-records) | Public lookup plus a separate bulk order mechanism. No purchase or automatic retrieval attempted. |
| Remaining 45 | [Directory leads](states.json) | Machines must not guess access tiers, automate interactive forms, or bypass access controls. Verify one public export/API or manual document route per state. |

The sampler uses only documented government APIs, selects company fields directly at the source, retains provenance and response hashes, and excludes raw agent, organizer, and address data. The committed results are bounded observations, not a random sample or a universe count. Missing names are kept unknown. Absence from an active-only snapshot is not evidence of dissolution, and authorization to operate in a state is not proof of incorporation there.

## Minnesota: research export and historical holdings

- **Modern state bulk files: request-gated; redistribution restricted; not collected.** The [Secretary of State bulk program](https://sos.mn.gov/business-liens/business-liens-data/business-data-available/) offers a no-fee research copy after a signed request. Its [research agreement](https://sos.mn.gov/media/5123/bulkrequestcorp_non-paying.pdf#page=1) prohibits sale or publication of the whole database or any substantial portion. Do not use that copy for the public atlas, public SQLite shards, or evidence of statewide public coverage. No request has been submitted.
- **CSV adapter contract: published specification only.** Use the [official record layouts](https://www.sos.mn.gov/media/5126/business-bulk-order-implementation-guide-and-record-layout.pdf#page=3) to develop synthetic fixtures. Keep entity records, filing history, and current names and addresses separate. Retain the stable Master ID as the join key, and reconcile reissued histories for changed businesses rather than appending duplicate filings. Do not expose address or agent fields in projections.
- **Historical corporations: archival holdings, not ingested.** The [Minnesota Historical Society finding aid](https://libguides.mnhs.org/businessresearch/filings) lists corporate index microfilm SAM 117/118 and articles of incorporation dating from 1858 to 1946, concentrated through 1936. Verify scan access, page coverage, and reuse before collecting; the finding aid alone establishes no record count.

## Ownership is a separate evidence layer

![Dated Diamond Green Diesel corporate hierarchy, with two disclosed 50% members](ownership.svg)

The pilot traces one real holding company across two publicly traded groups. The [reviewed ledger](ownership.json) includes two 50% ownership observations from the operating agreement's Schedule A and separately records a subsidiary of the holding company. The filings disclose Valero's indirect ownership of its member entity but do not identify the missing intermediate entity in that passage. The figure deliberately combines **labeled dates**, not a reconstructed point-in-time chart.

A signed agreement, amended filing, financial statement note or other primary exhibit can explicitly document ownership, membership or control. Keep these different. Record jurisdiction, exact source page or section, date and percentage where stated. Do not equate an organizer, registered agent, officer, mailing address, same-name match, or joint-venture financier with an owner. SEC Exhibit 21 may omit subsidiaries considered insignificant in aggregate and does not by itself determine their immediate parent. No shell designation is inferred from an entity’s name. Do not use nonpublic beneficial ownership records. Mark undisclosed or unreviewed edges unknown.

The graph recursively follows evidence in either direction, preserves directed edges and multiple owners, and terminates even when ownership cycles exist. In exact-date mode it excludes other dates instead of inventing start/end events. A historical view retains all dated observations without implying they were contemporaneous. Resolve a disclosure placeholder to a registry ID only with primary corroboration: positive identifiers or a reviewed crosswalk. Add name changes, mergers, conversions, sales, and dissolutions as distinct dated evidence, not cleanup by disappearance.

## Reproduce

From this directory:

```sh
python state_registry.py --catalog
python state_registry.py NY --entity 4424185
python state_registry.py CO --entity 20171040568
python state_registry.py CT --limit 4
python state_registry.py OR --limit 4
python corporate_ownership_graph.py
python corporate_ownership_graph.py --root DISCLOSED:DE:dgd-holdings --on 2025-01-01
python -m unittest -v
python render_ownership.py
```

A state without an adapter prints its official directory lead and returns exit 3. The ownership fixture is manually reviewed; registry adapters do not automatically accept OCR or filing text as ownership evidence.

## Expansion gates

1. Verify publication terms, access and archive depths state by state, including pre-digital records. Keep interactive, paid, offline, and unreviewed sources separate.
2. Collect supported index partitions by immutable state ID, checkpoint on source date, and track completed partitions rather than extrapolating from sample results. Keep distinct registration IDs until proven linked.
3. Retrieve authorized document copies or cited extracts separately. Stage candidate claims, with hashes and locators, for review. Use paired disclosures or documents to corroborate dates and immediate versus indirect roles.
4. Continue recursively from each newly resolved company. Publish only reviewed edges and make unresolved companies and historical gaps visible in the site. Both active and dissolved populations require additional evidence. No site deployment is included in this pilot.
