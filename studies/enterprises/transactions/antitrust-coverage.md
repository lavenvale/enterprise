# Antitrust outcome coverage

The enterprise animation spans 1776 to the present. The federal Sherman Act dates to [July 2, 1890](https://www.archives.gov/milestone-documents/sherman-anti-trust-act). The timeline is not a claim that all antitrust or earlier state proceedings have been digitized or reviewed. Unmarked means no linked verified outcome in this ledger, not no case.

## Inclusion and review

- Follow federal, state, and private antitrust cases across industries and all available years. A plotted marker requires a primary-source adjudicated win, binding court-approved settlement, or entered injunction or divestiture. An agency-only order, proposed decree, complaint, immunity ruling, or plaintiff loss is not a court win.
- Preserve case docket or reporter citation, decision date, direct evidence, actual relief, procedural posture, and the exact party receiving the adverse outcome. No propagation through names, CIKs, parentage, acquisitions, or successor edges. Keep unresolved parties in this separate coverage queue.
- The event date is the qualifying decision, not filing, closing, appeal, expiration, or press-release date. Verify supersession, reversals, stays and vacatur separately; do not infer a decree is currently in force from a historical marker.
- Report separate counts for cases, matched defendants, and reviewed but unlinked evidence; document source coverage by jurisdiction, year and review progress. No single archive guarantees complete coverage.

| Source lane | Review status / next pass |
| --- | --- |
| [DOJ Antitrust Case Filings](https://www.justice.gov/atr/antitrust-case-filings-alpha) | Selected judgments linked; enumerate pages and record dispositions. Distinguish final and proposed judgments, criminal matters, and amicus filings. |
| [DOJ Judgment Termination Initiative](https://www.justice.gov/atr/JudgmentTermination) | Selected legacy judgments by federal district; links separate original judgments, termination motions and entered termination orders. This is not a census of antitrust cases. Next cursor: Northern District of Illinois, docket 3337, then 43 C 1295 and remaining listed dockets. |
| [FTC competition enforcement downloads](https://www.ftc.gov/policy-notices/open-government/data-sets) | Public merger and nonmerger CSVs and dictionaries cover FY1996–2026 and link to individual matters. Use as a discovery index; reconcile with court records before marking any node. [FTC decision volumes](https://www.ftc.gov/legal-library/browse/cases-proceedings/commission-decision-volumes) begin in 1915 and also include non-competition matters. |
| [FTC Cases and Proceedings](https://www.ftc.gov/legal-library/browse/cases-proceedings) | Enumerate antitrust matters; distinguish court outcomes from final administrative orders; never imply a liability ruling from either a settlement or an allegation. |
| [U.S. Reports](https://www.govinfo.gov/app/collection/USREPORTS) and [DOJ historical records, RG 60.6](https://www.archives.gov/research/guide-fed-records/groups/060.html) | Selected historical decisions sourced. Enumerate reporter and archival holdings for pre-web coverage, including name variants. |
| [U.S. Courts Opinions](https://www.govinfo.gov/app/collection/USCOURTS) and [RECAP archive](https://www.courtlistener.com/recap/) | Selected private litigation sourced; district and appellate coverage varies. Verify docket entries and deduplicate across levels. |
| State court and attorney-general archives | Not comprehensively indexed. Review state-by-state; verify court order and follow-ups rather than relying on a press release alone. |

## Sourced outcomes awaiting graph work

| Outcome | Primary record | Why no marker yet |
| --- | --- | --- |
| Northern Securities, 1904 | [193 U.S. 197](https://www.govinfo.gov/app/details/USREPORTS-193/USREPORTS-193-197) | Requires the exact holding-company node; not its railroads or investors. |
| Swift and Company, 1905 meatpacking injunction | [196 U.S. 375](https://www.govinfo.gov/app/details/USREPORTS-196/USREPORTS-196-375) | Requires dated nodes for the original enjoined entities; modern names do not establish identity. |
| American Tobacco, 1911 | [221 U.S. 106](https://www.govinfo.gov/app/details/USREPORTS-221/USREPORTS-221-106) | Requires the original trust and named respondent IDs, not their independent successors. |
| Union Pacific, 1912 | [226 U.S. 61](https://www.govinfo.gov/content/pkg/USREPORTS-226/pdf/USREPORTS-226-61.pdf) | Verify the post-reorganization legal entity before linking to the graph's 1862 charter node. |
| Paramount Pictures and other studios, 1948 | [334 U.S. 131](https://www.govinfo.gov/app/details/USREPORTS-334/USREPORTS-334-131) | Resolve each defendant and disposition. Do not tag present-day studio brands. |
| Brown Shoe, 1962 | [370 U.S. 294](https://www.govinfo.gov/app/details/USREPORTS-370/USREPORTS-370-294) | Resolve the historical named entities. |
| Philadelphia National Bank, 1963 | [374 U.S. 321](https://www.govinfo.gov/app/details/USREPORTS-374/USREPORTS-374-321) | Resolve the named banks rather than applying a successor-bank marker. |
| Grinnell and co-defendants, 1966 | [384 U.S. 563](https://www.govinfo.gov/app/details/USREPORTS-384/USREPORTS-384-563) | Resolve the historical respondents and the outcome against each. |
| Visa and Mastercard, 2011 | [Entered final judgment](https://www.justice.gov/atr/case-document/final-judgment-defendants-mastercard-international-incorporated-and-visa-inc) | Add exact respondent nodes; Mastercard International Incorporated is not a blanket marker for all Mastercard entities. |
| Ticketmaster and Live Nation, 2010 | [Entered final judgment and subsequent docket](https://www.justice.gov/atr/case/us-et-al-v-ticketmaster-entertainment-inc-et-al) | Add exact respondent nodes and track decree amendments separately. |
| Apple e-books, 2013 | [DOJ case docket](https://www.justice.gov/atr/case/us-v-apple-inc-et-al) | Add Apple and the publishers as exact entities; the litigated Apple judgment and publisher settlements are distinct. |
| Adobe recruiting agreements, 2011 | [Entered final judgment](https://www.justice.gov/atr/case/us-v-adobe-systems-inc-et-al) | Google and Pixar are linked; Adobe, Apple, Intel, and Intuit need reviewed respondent nodes. |
| Google ad tech, 2026 | [DOJ remedies announcement](https://www.justice.gov/opa/pr/department-justice-again-wins-substantial-relief-against-google) | Retrieve the entered EDVA order and confirm entry date and appellate posture before marking this separate case. |
| Bigelow v. RKO Radio Pictures, 1946 | [327 U.S. 251](https://www.govinfo.gov/content/pkg/USREPORTS-327/pdf/USREPORTS-327-251.pdf) | Private damages action. The Supreme Court reversed the intermediate appellate judgment on February 25, 1946, holding the damages evidence sufficient. The trial court had trebled the $120,000 jury award to $360,000 for the case, not per defendant. Original respondent IDs still require admission. |

The plotted records live in [antitrust-outcomes.csv](antitrust-outcomes.csv). Public docket holdings and the graph identity backlog are incomplete; these are working leads, not coverage endpoints.


## Verified remedy history: Swift (N.D. Ill., Equity No. 26291)

| Date | Event | Primary evidence |
| --- | --- | --- |
| 1902-05-10 | Case opened. Not a plot outcome. | [DOJ legacy docket](https://www.justice.gov/atr/legacy-antitrust-judgment-swift-and-company-et-al) |
| 1903-05-26 | District court entered final judgment. | [DOJ legacy docket, Final Judgment](https://www.justice.gov/atr/legacy-antitrust-judgment-swift-and-company-et-al) |
| 1905-01-30 | Supreme Court decision, 196 U.S. 375. | [U.S. Reports](https://www.govinfo.gov/app/details/USREPORTS-196/USREPORTS-196-375) |
| 1905-04-10 | District court modified the judgment. This is distinct from the Supreme Court decision date. | [DOJ legacy docket, Modification](https://www.justice.gov/atr/legacy-antitrust-judgment-swift-and-company-et-al) |
| 2019-06-12 | General Order 19-0021 terminated the final judgment. Page 1 identifies this docket; page 15 contains the termination order. | [Named docket](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=1), [entered order](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=15) |

The 2019 entry is a remedy termination, not a new enforcement win and not an erasure of the original historical outcome. This case remains in the evidence queue: the original defendants have not yet cleared legal-identity matching. Do not attribute the outcome to a present-day Swift brand or owner.

### Swift legal-entity match

- The [1902 petition, p. 1](https://appliedantitrust.com/02_early_foundations/4_early_pf_cases/06_swift1905/swift_ccndill_petition5_10_1902printed.pdf#page=1) identifies the defendant Swift and Company as an Illinois corporation. A [federal Railroad Retirement Board memorandum, p. 1](https://www.govinfo.gov/content/pkg/GOVPUB-RR-5cf8b3b7c221de59098c07d71d00832b/pdf/GOVPUB-RR-5cf8b3b7c221de59098c07d71d00832b.pdf#page=1) dates the Illinois meatpacker's incorporation to April 1, 1885. Use the name, jurisdiction and date together when reviewing the historical graph node.
- The [Swift & Company Form S-4, Prospectus Summary and The Transaction](https://www.sec.gov/Archives/edgar/data/1199125/000095013403014217/d08717sv4.htm) identifies a different legal entity: a Delaware corporation formed in May 2002 to acquire ConAgra meat businesses. Brand continuity is not evidence that it was a defendant in Equity No. 26291.
- The [entered 1903 decree](https://www.justice.gov/atr/page/file/1148746/dl?inline=) was entered after default and made the injunction permanent. Do not classify it as a trial verdict. Keep the marker pending until a canonical graph ID for the historical entity is verified; review each co-defendant independently.

## Northern District of Illinois legacy dockets: first source tranche

Reviewed the first nine docket links in the [DOJ district index](https://www.justice.gov/atr/judgment-termination-initiative-illinois-northern-district), comprising Swift above plus eight distinct docket records below. Each row links to the original entered decree; the consolidated order identifies the cases on [page 1](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=1) and [page 2](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=2) and separately terminates those judgments on [pages 15–16](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=15) on June 12, 2019. The order is not a second enforcement outcome.

| Docket | Historic caption | Original entry | Disposition and scope |
| --- | --- | --- | --- |
| 28604 | American Seating Company, et al. (church pews) | [1907-08-05](https://www.justice.gov/atr/page/file/1147516/dl?inline=#page=1) | Permanent injunction after default; do not label it a trial verdict. |
| 28605 | American Seating Company, et al. (school desks) | [1907-08-05](https://www.justice.gov/atr/page/file/1147521/dl?inline=#page=1) | Separate permanent injunction after default. Same named lead defendant and date are not duplicate docket evidence. |
| 30042 | Chicago Butter and Egg Board, et al. | [1914-10-12](https://www.justice.gov/atr/page/file/1147211/dl?inline=#page=2) | Permanent injunction after review of a special examiner's report and exceptions. |
| 30888 | Central-West Publishing Company, et al. | [1912-08-03](https://www.justice.gov/atr/page/file/1150251/dl?inline=#page=1) | Entered consent decree. The [1940 modification](https://www.justice.gov/atr/page/file/1150236/dl?inline=#page=2) narrows the surviving obligations to American Press Association (New York) and Western Newspaper Union (Delaware); do not backfill these identities to every original party. |
| 30887 | Associated Billposters and Distributors of the United States and Canada, et al. | [1916-07-06](https://www.justice.gov/atr/page/file/1148751/dl?inline=#page=2) | Permanent injunction; the decree dismissed some defendants and stayed its operation to September 1, 1916. Entry and operative dates are distinct. |
| 31051 | Elgin Board of Trade, et al. | [1914-04-27](https://www.justice.gov/atr/page/file/1148781/dl?inline=#page=2) | Entered injunction with defendants' consent on file. A [June 11 modification](https://www.justice.gov/atr/page/file/1148776/dl?inline=#page=1) struck a defendant's name. |
| 14 | International Brotherhood of Electrical Workers, Local Unions Nos. 9 and 134, et al. | [1914-02-27](https://www.justice.gov/atr/page/file/1148756/dl?inline=#page=2) | Final decree entered by consent and made injunctive relief permanent. Local unions are not presumed to be corporate graph nodes. |
| 5460 | Western Cantaloupe Exchange, et al. | [1918-11-09](https://www.justice.gov/atr/page/file/1148766/dl?inline=#page=1) | Entered consent decree enjoining trade restraints; the decree states that no testimony was taken. |

**Receipt:** 8 additional original judgments inspected; 8 confirmed in the consolidated termination order; 0 proposed, open or duplicate dockets in this tranche; 0 matching graph identities admitted and 0 plot markers added. This does not classify every party within each case: a caption is not proof that each defendant was subject to the operative decree. Review the original remedy text and independently link exact legal entities before admitting any marker. Next unreviewed original in district index order: American Linseed Oil Company, Equity No. 1490. This tranche is not complete district coverage.

## Northern District of Illinois legacy dockets: second source tranche

Reviewed seven more original judgments in the [DOJ district index](https://www.justice.gov/atr/judgment-termination-initiative-illinois-northern-district), continuing after docket 5460. The [June 12, 2019 termination order](https://www.justice.gov/atr/page/file/1176921/dl?inline=) lists six of these dockets on pages 2–3 and terminates the listed judgments on pages 15–16. The original 8854 decree was verified separately; this pass did not verify its later termination.

| Docket | Historic caption | Original entry | Disposition and scope |
| --- | --- | --- | --- |
| 1490 | American Linseed Oil Company, et al. | [1923-12-27](https://www.justice.gov/atr/page/file/1148771/dl?inline=#page=2) | Final decree following appeal, finding restraints in linseed-oil trade and entering permanent injunctive relief. |
| 2943 | Railway Employees’ Department of the American Federation of Labor, et al. | [1923-07-12](https://www.justice.gov/atr/page/file/1148761/dl?inline=#page=8) | Final decree with permanent restraints on conduct obstructing interstate rail commerce. Do not equate the named labor organizations with railroad companies. |
| 4913 | Tanners Products Company, et al. | [1927-10-03](https://www.justice.gov/atr/page/file/1147216/dl?inline=#page=2) | Entered injunctions involving wool felt; the petition was dismissed as to the remaining requested relief. |
| 8556 | Painters District Council No. 14, et al. | [1931-02-03](https://www.justice.gov/atr/page/file/1147221/dl?inline=#page=2) | Final decree enjoining the covered union and individual defendants from interfering with interstate trade described in the decree. |
| 8854 | Balaban & Katz Corporation, et al. | [1932-04-06](https://www.justice.gov/atr/page/file/1149441/dl?inline=#page=1) | Entered consent decree imposing permanent restraints concerning motion-picture distribution. The DOJ district table lists the decree for proposed termination; that is not evidence of an entered termination. |
| 8958 | Glaziers Local No. 27, et al. | [1930-01-08](https://www.justice.gov/atr/page/file/1147226/dl?inline=#page=2) | Final decree imposing permanent injunctions against the covered interference with interstate trade. |
| 11634 | Corn Derivatives Institute, et al. | [1932-04-06](https://www.justice.gov/atr/page/file/1147246/dl?inline=#page=1) | Entered consent decree directing dissolution of the Institute and enjoining covered restraints. |

**Receipt:** Seven distinct original judgments inspected; six paired with the later termination order; one termination unverified. No graph identities admitted and no plot markers added. Check each operative party clause and match exact legal entities before admitting markers. Next unreviewed original: Tile Contractors’ Association of America, No. 1761.

### Separate Balaban & Katz evidence: Bigelow (1946)

The [Supreme Court opinion, printed p. 255](https://www.govinfo.gov/content/pkg/USREPORTS-327/pdf/USREPORTS-327-251.pdf#page=5) identifies Balaban & Katz Corporation as a motion-picture exhibitor and a subsidiary of Paramount Pictures, Inc. in the circumstances described by the case. That supports historical identity and control, but does not supply a date on which control began, a formation date, or a marker for any modern successor. This private damages appeal is separate from the 1932 consent decree in Equity No. 8854; it neither proves that decree was violated nor establishes its later termination. The existing named transaction entities do not contain an exact Balaban & Katz Corporation entry. Do not assign the outcome to a similarly named studio or use the decision date as a parentage effective date.

## Northern District of Illinois legacy dockets: third source tranche

Three separate court-entered consent decrees, each without a merits finding. The [termination index in General Order 19-0021](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=4) identifies all three dockets; the [operative order](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=15) terminated these judgments on June 12, 2019. The termination is not a new antitrust outcome.

| Docket | Historic caption | Original entry | Disposition and scope |
| --- | --- | --- | --- |
| 1761 | The Tile Contractors’ Association of America, Inc., et al. | [1940-06-10](https://www.justice.gov/atr/page/file/1149151/dl?inline=#page=1) | Consent decree with permanent restraints concerning tile installation, coordinated bidding, and restrictions on access to labor. [1941 modification](https://www.justice.gov/atr/page/file/1149146/dl?inline=#page=1) is separate. |
| 1788 | The Mosaic Tile Company, et al. | [1940-06-17](https://www.justice.gov/atr/page/file/1147251/dl?inline=#page=1) | Separate consent decree enjoining the covered tile manufacturers from coordinated refusals to sell and price restraints. Do not conflate the tile manufacturers with the trade association in 1761. |
| 2088 | The Borden Company, et al. | [1940-09-16](https://www.justice.gov/atr/page/file/1147231/dl?inline=#page=2) | Consent injunction addressing coordinated price and distribution restraints on milk and cream in Chicago. Check each operative clause before linking any respondent. This is distinct from later Borden docket 51 C 947. |

**Receipt:** 3 original entered decrees inspected; 3 matched to the later termination; 0 unresolved termination matches, duplicate dockets, or proposed-only outcomes in this tranche. 0 graph identities admitted and 0 markers added pending exact entity review. Next unreviewed original: Kearney & Trecker Corporation, No. 3337.

## Northern District of Illinois legacy dockets: fourth source tranche

Three dockets in the [DOJ district index](https://www.justice.gov/atr/judgment-termination-initiative-illinois-northern-district) continue the earlier pass. [General Order 19-0021, PDF page 4](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=4) identifies each docket and [its operative text](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=15) terminates the listed judgments on June 12, 2019. This is separate from the original relief.

| Docket | Historic caption | Original entry | Disposition and scope |
| --- | --- | --- | --- |
| 3337 | Kearney & Trecker Corporation; Brown & Sharpe Manufacturing Company; The Cincinnati Milling Machine Company | [1941-08-22](https://www.justice.gov/atr/page/file/1147266/dl?inline=#page=1) | Entered consent decree, not a merits finding. The defendants were ordered to give up their rights to the milling-machine spindle and tool patent and make the rights available to the public without royalties. |
| 43 C 1295 | The Rail Joint Company, et al. | [1944-09-20](https://www.justice.gov/atr/page/file/1147526/dl?inline=#page=2) | Entered consent judgment requiring the dedication of specified patents and restraining specified pricing, licensing, and market-allocation agreements for rail-joint bar reforming. The [DOJ index](https://www.justice.gov/atr/legacy-antitrust-judgment-the-rail-joint-company-et-al) separately lists a June 25, 1946 judgment for McKenna Process Company and George Langford in the same docket; the linked original could not be retrieved in this pass, so no separate remedy or entity marker is asserted. |
| 45 C 620 | U. S. Machine Corporation | [1945-05-03](https://www.justice.gov/atr/page/file/1147271/dl?inline=#page=2) | Entered consent judgment restraining coordinated pricing and bid practices for stoker installation and requiring destruction of protected-inquiry files. No findings of fact entered. |

**Receipt:** Three original entered judgments inspected across three dockets; each docket matched the termination order. A fourth original in the Rail Joint docket is indexed but not inspected. Zero graph identities admitted or plot markers added pending exact entity review. Next new district-table docket: White Cap Company, 46 C 861; retain the June 1946 Rail Joint original as an unresolved document.

## Northern District of Illinois legacy dockets: fifth source tranche

Four entered instruments across three dockets, in [DOJ district-table order](https://www.justice.gov/atr/judgment-termination-initiative-illinois-northern-district). The [docket list](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=5) and [operative termination](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=15) provide separate June 12, 2019 termination evidence. None of these consents is a factual merits finding.

| Docket | Historic caption or covered party group | Original entry | Disposition and scope |
| --- | --- | --- | --- |
| 46 C 861 | White Cap Company | [1948-06-17](https://www.justice.gov/atr/page/file/1147276/dl?inline=#page=1) | Consent injunction against tying sealing machinery to closures and an order to offer nonexclusive patent licenses. The decree identifies the defendant as a Delaware corporation with its principal office in Chicago. |
| 46 C 1332 | Bausch & Lomb Optical Company, et al. | [1951-05-16](https://www.justice.gov/atr/page/file/1150286/dl?inline=#page=8) | Final consent judgment covering corporate defendants, covered doctors, and defendant buyers with different operative terms. Addresses ophthalmic dispensing and rebates. Do not attach the decree to every name without matching the applicable clause. |
| 46 C 1332 | Named doctors, same caption | [1948-07-26](https://www.justice.gov/atr/page/file/1150281/dl?inline=#page=2) | Separate consent injunction directed at the doctors and prescription-related rebates. Do not mark a corporate defendant with this earlier instrument. |
| 46 C 1289 | Automatic Sprinkler Company of America, et al. | [1948-02-20, district index](https://www.justice.gov/atr/judgment-termination-initiative-illinois-northern-district) | [Entered consent text](https://www.justice.gov/atr/page/file/1149016/dl?inline=#page=3) cancels specified agreements, restrains covered exclusive dealing, and imposes nonexclusive patent-licensing obligations. Exact entry date is from the DOJ district index. |

**Receipt:** Four original instruments inspected, three dockets located in the termination order, zero graph identities admitted and zero markers added. Next district-table docket: American Optical Company, 46 C 1333. The separate June 1946 Rail Joint document remains an open evidence lead.


### Northern District of Illinois: American Optical Company

- **46 C 1333, U.S. v. American Optical Company, et al.** The district court entered a [final consent judgment on May 16, 1951](https://www.justice.gov/atr/page/file/1150206/dl?inline=#page=9). Its [caption and consent recitals](https://www.justice.gov/atr/page/file/1150206/dl?inline=#page=1) distinguish the corporate defendants, doctors and transferees; the signature page lists American Optical Company as both an association and a corporation. The entered order restricted rebates connected with ophthalmic dispensing, imposed specified sales-term and price restraints, and barred corporate defendants from dispensing or acquiring an interest in such a business for ten years. It was not an adjudication of past conduct.
- The docket appears in the [separate 2019 termination order](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=5); the [operative termination](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=15) was entered June 12, 2019. The 1951 consent and the 2019 termination are distinct events. No modern successor identity or node marker is inferred for either historic party.

**Receipt:** One original instrument verified in one docket. No identity admitted and no graph marker added. Continue with Magnaflux Corporation, 51 C 859, in [district-table order](https://www.justice.gov/atr/judgment-termination-initiative-illinois-northern-district).


## Northern District of Illinois: Magnaflux and National City Lines

| Docket | Party covered by the instrument | Entry | Disposition and scope |
| --- | --- | --- | --- |
| 51 C 859 | Magnaflux Corporation | [1957-05-06](https://www.justice.gov/atr/page/file/1147281/dl?inline=#page=1) | Final consent judgment, not a merits adjudication or admission. The court required the defendant to dedicate specified patents to public use and relinquish or convey specified patent rights. |
| 49 C 1364 | National City Lines, Inc.; Pacific City Lines, Inc. | [1954-12-14](https://www.justice.gov/atr/page/file/1149181/dl?inline=#page=10) | Distinct consent judgment signed for the two transit companies. Its operative terms include limits on equipment and financing agreements and competitive bidding for certain supplies. Match each party to the operative clauses; do not apply it to all captioned defendants. |
| 49 C 1364 | Standard Oil Company of California | [1955-10-31](https://www.justice.gov/atr/page/file/1149036/dl?inline=#page=1) | Post-trial judgment adopting findings and enjoining Standard Oil Company of California from enforcing three specified contracts. The court otherwise denied the requested relief and dismissed the action subject to the decision's stated reservation; do not tag the other parties based on the caption. |

Both dockets appear on the [2019 order's list](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=8), and its [separate operative order](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=15) terminated the covered judgments on June 12, 2019. These later dispositions do not supply an original remedy date.

**Receipt:** Three original judicial instruments in two dockets inspected; one was a limited merits judgment and two were consent judgments. Zero new plot markers pending exact legal-entity matches. Next district-table docket: Phillips Screw Company, 47 C 147. The separate June 1946 Rail Joint instrument remains unresolved.

## Northern District of Illinois: Phillips Screw and the separate Rail Joint trial judgment

| Docket | Party and instrument | Date | Disposition and scope |
| --- | --- | --- | --- |
| 47 C 147 | Phillips Screw Company et al., [final judgment](https://www.justice.gov/atr/page/file/1149431/dl?inline=) | 1949-03-28 | Entered consent without trial, adjudication, or admission. The decree restrained specified price and market restrictions affecting cross-recessed screws and drivers. Separate clauses directed Phillips Screw Company and American Screw Company to cancel or seek cancellation of specified licenses and make nonexclusive licenses available. Apply the actual party scope in each clause rather than treating the caption as a list of merits findings. |
| 43 C 1295 | McKenna Process Company and George Langford, [judgment after trial](https://www.justice.gov/atr/page/file/1147531/dl?inline=) | 1946-06-25 | The court made Sherman Act sections 1 and 2 findings as to these defendants after trial. It declared identified agreements and licenses void and enjoined them from continuing or enforcing specified licensing restrictions, with an express exception concerning a pending state case. This is not the same instrument or party scope as the September 1944 consent decree. |

The [Phillips amendment orders](https://www.justice.gov/atr/media/1010421/dl?inline=#page=153) modified paragraph V(B) in March and June 1950 and extended the compliance deadline again in September and December 1950 and March 1951 (Appendix A, printed A-152 to A-156). Appendix A also summarizes a distinct September 1954 amendment to paragraph VII(C). None is counted as a second initial merits disposition.

The [DOJ district index](https://www.justice.gov/atr/judgment-termination-initiative-illinois-northern-district) lists both Rail Joint instruments and the Phillips consent; both dockets appear in the separate [June 2019 termination order](https://www.justice.gov/atr/page/file/1176921/dl?inline=#page=4). Preserve the original date and party-specific disposition for each judgment independently of later termination.

**Receipt:** The previously open June 1946 Rail Joint instrument is verified. Two final instruments checked in two dockets, plus Phillips modification history. Zero graph nodes or markers added: exact legal-entity matches remain unverified. Next district-table docket: Uhlemann Optical Company of Illinois, 48 C 608; the FTC, other districts, state and private source frontiers remain open.
