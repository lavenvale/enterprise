# Company and industry clusters

[Fitting plot, PDF](kmeans-sec-issuers.pdf) · [PNG](kmeans-sec-issuers.png) · [Full issuer observations, gzip](sec-issuer-observations.csv.gz) · [Issuer assignments](issuer-clusters.csv) · [Industry assignments and sample sizes](industry-clusters.csv) · [Diagnostics](diagnostics.json)

## Sample and safeguards

This is a cross-sectional study, **not** a classification of all U.S. companies. The SEC's [2026 Q1–Q3 Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) supply 4,424 distinct registrants with original Form 10-Ks entered for fiscal December 2025. The original financial-statement rows are filed in calendar 2026; the December 7 exchange snapshot is used for an exact-CIK cohort overlap, not to infer FY2025 listed status. These are filers, not necessarily U.S.-domiciled businesses, and companies may have multiple registrants. One CIK is not a compound economic business group. This cohort also excludes many purely private firms, foreign-form filers, non-calendar fiscal years, post-exit entities and firms with unusable tags. Selection and survivorship matter.

One row per CIK comes from its earliest accepted eligible original 10-K; amendments and standalone comparative periods are not added. The numerator and denominator are USD facts tagged for four quarters and the filing's SEC December fiscal period, presented on the income statement, with no dimensions or co-registrant. No subsidiary subtotal, quarterly result, delta inference, or duplicated tag value is summed. Supported total-revenue tag choices and `NetIncomeLoss` are explicit. The source month-end may be rounded by the SEC data schema; no exact annual start date is inferred here. Business and incorporation regions are separate as-filed fields, not exact state domicile of establishments.

The frozen extract retains **all 4,424** rows, including exclusion reasons:

| Fit status | Registrants |
|---|---:|
| Fits: eligible nonfinancial and ≥$1M annual revenue | 1,643 |
| Financial / insurance / real estate SIC 60xx–67xx | 1,026 |
| No exact current national-exchange CIK match | 982 |
| Missing or ambiguous USD financial tags | 628 |
| Reported revenue below $1M | 107 |
| Missing or unrecognized SIC | 38 |

Exclusion reasons are mutually exclusive in precedence order, not independent totals. Finance is excluded because bank net revenue, insurance and real-estate accounting are not interchangeable with ordinary operating company turnover. Blank fields are missing, not zero. The $1M floor is an explicit stability decision for dividing by revenue; valid margins below −100% and above +100% remain visible. Exact filing links, SEC [SIC descriptions](https://www.sec.gov/search-filings/standard-industrial-classification-sic-code-list), and source hashes are included.

## Fit

Scale each row into two features: `log10(annual revenue in USD)` and `asinh((annual net income / annual revenue) / 0.10)`. Standardize each feature to unit variance in its own fit. Fit Euclidean K-means with 40 initializations and seed 42, evaluate candidate cluster counts (issuer: 2–7; industry: 2–6), and select highest silhouette among solutions with all groups at least two observations and at least 1.5% of their fit sample. Industry points are independently fitted medians for the 19 two-digit SIC prefixes with at least 15 issuers; a prefix's most frequent full SIC title is disclosed as context, not as its group label. Circle size on the industry plot represents sample count, capped to preserve legibility. The two fits each picked `k=2` (silhouette 0.559 and 0.685); color does not imply correspondence between panels.

The two-company-cluster medians are approximately **$28.2M revenue and −136.9% margin** (423 registrants), versus **$1.90B and +4.9%** (1,220). These are mixed groups, not good/bad business categories. The industry split separates SIC 28xx and 38xx in this sample, but a 2-group minority and a single fiscal-year snapshot are especially sensitive to industry cutoffs, feature scaling, reporting conventions and sample selection. The plot uses actual axes (log revenue and symmetric-log margin) for interpretability, not the embedding coordinates. This is exploratory clustering, not a test of natural industries, causal inference, an investment screen, or a comparable valuation model. P/E is excluded because the separately verified closes do not cover this cohort consistently; no P/E was imputed.

## Rebuild

Run from this directory. The pinned [source hashes](sources.json) identify the SEC ZIP files and SIC HTML used for extraction; get the exact inputs to reproduce the gzip byte for byte.

```sh
python extract.py --bulk-dir /path/to/sec-zips --sic-html /path/to/sec-sic.html \
  --listings ../listings/exchange-associations.csv.gz
python cluster.py
```

Use Python 3.12, scikit-learn 1.8.0, Matplotlib 3.10.8 and NumPy 2.3.5. EB Garamond is provided by the shared study font directory under the SIL Open Font License.
