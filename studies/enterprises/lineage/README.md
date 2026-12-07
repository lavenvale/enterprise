# Backward company lineage research

The [December 7 exchange and SEC seed](../seed/README.md) is the starting list, not a census of firms. It contains 9,413 CIKs after a corroborated national-exchange listing or a qualifying original periodic SEC report. The two inputs overlap. Funds, issuers, securities, public companies, private operating firms, and government entities are different units. Unlinked listings and unresolved venues stay in the seed's receipts; they are not guessed company identities.

The [20 official NAICS sectors](../seed/naics-2022-sectors.csv) define the expansion scope, including where listed or SEC-reporting companies are a poor proxy. For example public administration does not become a public-company cohort, and most working farms will not appear in a securities roster. SEC SIC is retained separately; [classification coverage](../seed/sic-coverage.csv) records actually observed classifications rather than mapping sector names by resemblance.

## One gate for every entity

1. **Identity and presence:** validate legal name, dated registration, jurisdiction where observed, and the security or issuer identifiers in force on each date. A filing or ticker hit is not a formation or continued listing claim.
2. **Formation and earlier operation:** separate a charter from first observed operation, predecessor businesses, brand names, and relisting. A year-only source stays a year.
3. **Predecessor and transaction:** follow documented formation, merger, equity acquisition, spin-off and transferred operations backward; distinguish asset purchases and control from full-entity succession. Do not turn a lawsuit, licensing arrangement or abandoned deal into a transfer. Expand each discovered identity using the same questions.
4. **Closure or continuity:** verify dissolution, charter expiry, continued ownership or a separate successor. An acquired company does not automatically cease to exist.
5. **Sector and dated financial evidence:** keep the historical activity scope, disclosed revenue/profit, earnings period, currency, and compatible dated price and EPS. Never fill unknown P/E or add predecessor ratios.

An edge points from the older organization or documented asset/transferor to the recipient. The index can walk backward from either a roster issuer or a named historical node; repeated and cyclical references terminate, and documented parallel relationships retain their independently sourced types. Capturing an edge is not enough to satisfy the other questions, and a source can establish one historical date without establishing a full history. The public directory displays a bounded recent evidence selection; the full transaction and source files remain available here.

The machine-readable statuses distinguish **verified**, **source reported**, **conflicting**, **lead**, **no record in a documented search**, **not applicable** and **not checked**. Most issuer histories still have open gates. A missing value or no examined source never means zero or nonexistent.

## Initial sector investigations

- [Oil evidence](evidence-oil.csv): 11 current SEC-verified issuers, 31 dated markers, and 21 completed events across predecessor, acquisition, divestiture and successor branches. They do not all descend from Standard Oil.
- [Steel, meatpacking and agriculture](INDUSTRY.md) and [evidence ledger](evidence-industry.csv): legal deals, antitrust outcomes, verified current producers or related businesses, and USDA concentration measures; the Big Five defendants are not recorded as a merged company.
- [Research receipt](sources.json): totals, input fingerprints, and which questions the reviewed sources actually address.

## Rebuild

From the repository root:

    python studies/enterprises/lineage/build_index.py --out /tmp/government-lineage-index
    python -m pytest studies/enterprises/lineage/test_lineage_index.py

The website exporter builds a searchable roster and small on-demand detail shards from these same tracked inputs. It does not make external browser requests to gather data. Raw datasets stay with their licensed or official sources where redistribution is not established. Prices and earnings remain distinct from legal identity.

