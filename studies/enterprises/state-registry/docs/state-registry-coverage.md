# State business registry coverage

Snapshot: **December 13, 2026**. This is the operational companion to the [registry source catalog](../python/pkg/gvmt_registry/catalog.json), not a claim of statewide or historical completeness. [Machine-readable coverage](state-registry-coverage.json) is the work queue; [the schema](state-registry-coverage.schema.json) defines its fields.

Each state has separate **access** and **capture** statuses. A business registration dataset is not interchangeable with filing events, business licenses, annual reports, or tax records. An observed row count is not necessarily the number of distinct entities, and a distinct count inside a file is not necessarily net-new across files. Unspecified checkpoint values are unknown, not zero.

| Access | Meaning |
| --- | --- |
| `collectible` | An ordinary official bulk path is established for at least one scope; not necessarily a full master. |
| `manual_only` | Official search documented; eligible bulk file not verified. |
| `account_required` | Account required; no autonomous sign-in. |
| `request_required` | Request or agreement required. |
| `environment_blocked` | Access denial or blocked endpoint; no alternate access. |
| `paid` | Paid purchase or subscription; not authorized. |
| `unverified` | Current public bulk source not verified. |
| `manual_handoff` | Official file requires owner-provided handoff. |
| `discontinued` | Bulk extract retired. |
| `held` | Explicit owner hold. |

## Collection policy

Queue documented public bulk routes first. Confirm current revision and exact scope before retrieval; use independent lanes for different hosts and one active worker per host. Do not replay completed revisions. Keep paid, account-gated and denied routes dormant unless access is separately authorized or the publisher documents a materially different eligible route. Keep the row for Mississippi but do not access any source for it. Preserve records, receipts and past revisions. Do not publish raw files, personal/address fields or unsupported relationships.

## State-by-state queue

| State | Access | Capture | Basis | Next step |
| --- | --- | --- | --- | --- |
| [Alaska](https://www.commerce.alaska.gov/cbp/main/DbDownload/CorporationsDownload) | `collectible` | `verified_snapshot` | Selected-status official export complete (103,982 accepted); other statuses not implied. | Check official revision; collect only changed export. |
| [Alabama](https://www.sos.alabama.gov/government-records/business-entity-records) | `manual_only` | `not_collected` | Official entity lookup and forms; no verified bulk extraction. | Look for a documented state entity file. |
| [Arkansas](https://bcs.sos.arkansas.gov/data-requests) | `account_required` | `not_collected` | Official corporation bulk product is listed in the subscription manager; no public file verified. | Verify public terms and current entity scope without signing in. |
| [Arizona](https://webprod.azcc.gov/faqs/BusinessServicesFAQs) | `paid` | `not_collected` | ACC documents a $1,000 full and $75 partial extract by request. | No purchase or request; validate an authorized supplied file only. |
| [California](https://www.sos.ca.gov/administration/public-records-act-requests/business-entity-records) | `account_required` | `not_collected` | Official manual documents free weekly entity data after sign-in; full master is a separate paid product. | Do not sign in; validate any user-provided official file. |
| [Colorado](https://www.sos.state.co.us/pubs/info_center/COinfoMarket.html) | `environment_blocked` | `partial_other_scope` | Official entity master is public at publisher; current environment disallows access. Previously retained filing revisions are separate. | Do not retry blocked host. Preserve prior receipts. |
| [Connecticut](https://portal.ct.gov/SOTS/Business-Services/Bulk-Data-and-Images) | `environment_blocked` | `partial_other_scope` | Official business master is public at publisher; current environment disallows access. Retained filing/index scopes do not substitute. | Do not retry blocked host. Preserve prior receipts. |
| [Delaware](https://icis.corp.delaware.gov/ecorp/EntitySearch/NameSearch.aspx) | `manual_only` | `partial_other_scope` | Official individual lookup prohibits data mining; retained business-license coverage is separate. | Do not scrape; look for documented official corporate bulk distribution. |
| [Florida](https://dos.fl.gov/sunbiz/other-services/data-downloads/quarterly-data) | `collectible` | `verified_snapshot` | Quarterly snapshot retained (12,987,594 distinct IDs); selected registration observations held separately. | Check new quarterly revision; import qualifying entity observations only. |
| [Georgia](https://sos.ga.gov/page/georgia-open-records) | `paid` | `not_collected` | Secretary of State lists purchase of corporate bulk records. | Hold purchases; keep open only for a documented free entity source. |
| [Hawaii](https://www.cca.hawaii.gov/breg/online/) | `paid` | `not_collected` | DCCA charges per record for custom lists; legacy secure download status after portal migration is unverified. | Monitor official portal documentation; no subscription. |
| [Iowa](https://data.iowa.gov/catalog/dataset/554) | `collectible` | `verified_snapshot` | Retained verified 354,368-row catalog revision; commercial API is distinct. | Check permitted catalog metadata for a newer revision; no replay. |
| [Idaho](https://sos.idaho.gov/public-records-requests/) | `unverified` | `not_collected` | Business lists page did not expose a confirmed bulk entity file. UCC and liens do not qualify. SOS directs corporate record requests to SOSBiz, not generic records intake. | Check official business-list documentation. |
| [Illinois](https://www.ilsos.gov/data/bus-serv-home.html) | `manual_handoff` | `not_collected` | State Corporation and LLC exports exist; official restrictions prevent automated acquisition. | Validate the two files only if provided through authorized manual acquisition. |
| [Indiana](https://inbiz.in.gov/inbiz/bulkdataservices/index) | `paid` | `not_collected` | INBiz sells the entity master and prior-month entity lists. | Hold purchase; verify freely accessible official alternative if documented. |
| [Kansas](https://www.sos.ks.gov/forms/Elections/RAR.pdf) | `request_required` | `not_collected` | Full database routed to the state's service provider; no free automated extract verified. | No outreach; check publisher documentation for change. |
| [Kentucky](https://www.sos.ky.gov/bus/Pages/Bulk-Data-Service.aspx) | `paid` | `not_collected` | All Companies / Company Changes subscription; historical receipts not modern entity data. | Hold purchases; keep modern and historical coverage separate. |
| [Louisiana](https://www.sos.la.gov/business-services/start-a-business) | `paid` | `partial_other_scope` | Official live registry API is paid; newsletters and synthetic samples are outside scope. | Do not import filing-only material or buy access. |
| [Massachusetts](https://www.sec.state.ma.us/divisions/corporations/download/950113.pdf#page=7) | `paid` | `not_collected` | Regulation documents paid corporate extract; no freely downloadable revision verified. | Check documented publisher download; do not purchase. |
| [Maryland](https://dat.maryland.gov/pages/services.aspx) | `paid` | `not_collected` | SDAT sells corporate charter bulk through SpecPrint; public state totals are aggregates. | Hold order; no interactive enumeration. |
| [Maine](https://www.maine.gov/sos/corporations-commissions/incorporating-resources/corporations-commissions/miscellaneous-service-lists-and-bulk-data) | `paid` | `not_collected` | InforME provides paid corporate weekly updates and combined corporate/UCC data. | Hold purchase; historical directory is outside scope. |
| [Michigan](https://www.michigan.gov/en/lara/bureau-list/cscl/corps) | `manual_only` | `not_collected` | MiBusiness Registry lookup verified, no modern bulk master found. | Look for official bulk terms or a downloadable register. |
| [Minnesota](https://sos.mn.gov/business-liens/business-liens-data/business-data-available/) | `request_required` | `not_collected` | Monthly master distinguishes type 01 entities from filing/addresses; free qualifying use requires application and signed agreement. | No submission. Validate authorized supplied archive and disk budget. |
| [Missouri](https://www.sos.mo.gov/business/corporations) | `manual_only` | `not_collected` | Secretary of State documents entity lookup; no modern public bulk source verified. | Look for official bulk publication without scraping. |
| Mississippi | `held` | `held` | Explicit user hold. No sources queried in this work. | Do not access until Emma expressly reopens. |
| [Montana](https://sosmt.gov/business/fees/) | `paid` | `not_collected` | Secretary of State lists corporate data at $0.02 per record. | Hold purchases. |
| [North Carolina](https://www.sosnc.gov/online_services/data_subscriptions) | `paid` | `not_collected` | Paid master subscription; free reports not yet verified as entity deltas. | Review documented free report scope, only if unattended access is allowed. |
| [North Dakota](https://www.sos.nd.gov/services/data-list-requests) | `paid` | `not_collected` | Official paid active or new records by type; complete list is bundled with trademarks. | No outreach or payment. |
| [Nebraska](https://sos.nebraska.gov/business-services/corporate-and-business) | `paid` | `not_collected` | Secretary of State sells complete extract and delta options; historical filings separate. | Hold purchases. |
| [New Hampshire](https://www.sos.nh.gov/corporations-0) | `manual_only` | `not_collected` | QuickStart individual lookup, no verified public entity master. | Find publisher bulk documentation. |
| [New Jersey](https://www.nj.gov/treasury/revenue/fees.shtml) | `paid` | `not_collected` | Treasury lists paid bulk reports and downloadable list products; no open master verified. | Hold paid products; check scope if a public export is documented. |
| [New Mexico](https://www.sos.nm.gov/legislation-and-lobbying/legal-resources/ipra-request-information/) | `manual_only` | `not_collected` | Search portal is per entity; advertised data download is campaign finance. | Respect access restrictions and find an official register file, not a filing report. |
| [Nevada](https://nvsos.gov/index.aspx?page=1307) | `paid` | `not_collected` | SOS lists fee-based bulk reporting; exact ORION products not reverified. Automated search extraction is prohibited. | Review published ORION terms; no automated search, account or order. |
| [New York](https://dos.ny.gov/corporation-and-business-entity-search) | `collectible` | `partial_snapshot` | State catalog includes active entity API; exact current retained ranges need reconciliation. Filing index is separate. | Check official active register metadata and exact saved checkpoint before downloading. |
| [Ohio](https://www.ohiosos.gov/business) | `environment_blocked` | `blocked` | Prior exact batch returned 403; paid FTP does not guarantee the missing revision. | Do not retry denied access or substitute a different dated batch. |
| [Oklahoma](https://oklahoma.gov/sos/businesses/business-services/bulk-orders.html) | `paid` | `not_collected` | Monthly full 19-table extract costs $500; $150 weekly update is filings only. | Hold purchase; do not treat weekly filings as entity data. |
| [Oregon](https://sos.oregon.gov/business/public-information-data/Pages/default.aspx) | `environment_blocked` | `partial_snapshot` | Public active register exists; previously retained 30,000 rows, then explicit environment denial. | Do not retry blocked host. Preserve exact checkpoint. |
| [Pennsylvania](https://file.dos.pa.gov/) | `collectible` | `verified_snapshot` | Retained complete captured active snapshot of 2,395,094 rows; publisher revision last checked older. | Check official metadata only; acquire only a verified newer revision. |
| [Rhode Island](https://business.sos.ri.gov/corp/WeeklyCorpExport/WeeklyCorpExportList.asp) | `collectible` | `verified_increment` | Dec 13 weekly entity file normalized: 344 observations, 225 distinct IDs, 0 rejected. Full master remains separate/paid. | Check weekly inventory for the next unseen revision. |
| [South Carolina](https://www.scstatehouse.gov/CommitteeInfo/HouseLegislativeOversightCommittee/AgencyWebpages/SecretaryofState/Business%20Filings%20IT%20and%20Administration%20presentation%20%2812.5.19%29.pdf#page=50) | `request_required` | `not_collected` | Official older legislative materials describe by-request corp bulk; current free file not verified. | Check current publisher documentation; no requests. |
| [South Dakota](https://sdsos.gov/Business-Services/database-downloads.aspx) | `paid` | `not_collected` | Official paid business entity full, weekly and monthly options. | Hold purchases. |
| [Tennessee](https://sos.tn.gov/businesses) | `unverified` | `not_collected` | Older entity search mentions bulk; no current official release or terms verified. | Confirm current Secretary of State route; exclude DMV bulk product. |
| [Texas](https://www.sos.texas.gov/business/start-a-texas-business/begin) | `paid` | `partial_other_scope` | SOS Master Unload is paid; narrower public franchise dataset is supplemental and not a corporate register. | Do not retry blocked endpoint, buy access, or substitute tax data. |
| [Utah](https://secure.utah.gov/datarequest/index.html) | `paid` | `not_collected` | Subscriber corporate full download is paid; list builder distinct. | No login or purchase; historical records separate. |
| [Virginia](https://www.scc.virginia.gov/businesses/) | `environment_blocked` | `partial_snapshot` | Retained official December 2024 capped LLC extract; recent bulk access denied; merger files not entities. | Preserve known LLC revision, do not retry denial. |
| [Vermont](https://legislature.vermont.gov/Documents/2026/Workgroups/House%20Energy%20and%20Digital/Data/W~Lauren%20Hibbert~Transparency%20and%20Accessibility%20of%20SOS%20Data~4-29-2025.pdf#page=2) | `environment_blocked` | `blocked` | Agency describes weekly bulk; earlier file route/guidance access did not yield a current revision. | Do not bypass blocked route; revisit only with materially new official access information. |
| [Washington](https://data.wa.gov/Consumer-Protection/Corporations-Search-Washington-state-/f9jk-mm39) | `discontinued` | `blocked` | Agency discontinued the bulk extract; CCFS offers filtered interactive exports. | Do not enumerate the interactive search. |
| [Wisconsin](https://dfi.wi.gov/Pages/BusinessServices/BusinessEntities/CorpDataServices.aspx) | `paid` | `not_collected` | DFI sells corporate master and previous-month entity lists. | Hold purchases. |
| [West Virginia](https://apps.wv.gov/SOS/BulkData/Forms/FileDescriptions.aspx) | `paid` | `not_collected` | Business organizations master and monthly updates are paid; CSV schema verifies scope. | Hold purchase; no subscriber setup. |
| [Wyoming](https://sos.wyo.gov/Forms/Business/General/WYSOS-BusinessDatabaseDownload.pdf) | `paid` | `not_collected` | Official bulk business database requires a paid subscription. | Hold purchases; separate archived material. |
