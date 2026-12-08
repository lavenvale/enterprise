# Historical PDF review and evidence protocol

Use this manual, local workflow for historical corporate PDFs. Separate the page text used for discovery from the source-level evidence suitable for the public research ledger. A keyword match is a review lead, not a transaction, an observation count, an ownership relationship, or an admission decision.

## Reproduce an extraction

Requires Python 3 and Poppler (`pdfinfo` and `pdftotext`). Obtain a copy you are authorized to use. Keep the input and intermediate outputs outside the repository:

```sh
python studies/enterprises/historical-pdf/pdf_to_text.py \
  /path/to/local/source.pdf \
  --text /path/to/work/source-pages.txt \
  --index /path/to/work/source-review.json \
  --source 'https://example.org/source.pdf'
```

The extractor preserves the original page sequence, including pages with no extractable text, in page-marked UTF-8. The optional index contains the source URL, SHA-256, PDF page numbers, candidate-page links, keyword-hit counts and OCR flags, but no PDF prose. Use new output paths on repeated runs so prior evidence stays intact. Use `--terms` to narrow a review pass. If a scan has missing or unusable text, OCR the affected pages locally, preserve the original page mapping, and rerun extraction on the OCR copy; low character count is only a heuristic for review, and a blank page may be intentional.

## Process a candidate

1. Use a keyword pass or an LLM to identify candidate facts in the page text. Record the original document, edition, original PDF hash, PDF page, and printed page where present. Keep extraction inputs and prose local; commit only sourced facts, bibliographic references and short original summaries where permitted. Do not add a proprietary PDF, extracted text, raw OCR, or review artifacts to the public repo.
2. Read the original page image before accepting a table value. Check row and column alignment, units, period, transaction disposition, and footnotes. In particular, a financial series may use different columns for value, announcements, closed transactions, or fiscal-year reports.
3. Record a deduplicated candidate with exact legal parties, event type and date, date semantics, provenance, and unresolved fields. Verify the event and scope against a primary filing, charter, issuer record, or agency document. Cite the primary locator separately from the discovery source.
4. Send only supported facts to the existing graph-admission process. A merger proposal can be abandoned or superseded; a separation differs from an acquisition, and one transaction can project to multiple edges. Keep confirmed information out of the graph until it passes admission. This is a manual workflow; it does not enqueue downloads or extraction in CI.

## Worked review: Gaughan, fourth edition

Patrick A. Gaughan, *Mergers, Acquisitions, and Corporate Restructurings*, fourth edition. The local run extracted 639 PDF pages; 513 pages matched at least one review term. This is the scope of the extraction, not the count of events, verified pages, or graph edits. [The three structured examples](gaughan-verified-leads.csv) carry PDF and printed-page locators, the original file hash, and separate primary sources:

- Exxon/Mobil took effect on November 30, 1999, according to ExxonMobil’s SEC report.
- First Data’s September 29, 2006 Western Union distribution was a completed spin-off, not a purchase.
- The WorldCom/Sprint proposal was abandoned, as documented by DOJ on July 13, 2000; it supplies no completed ownership edge.

Table 2.1 (PDF p. 49; printed p. 31) reports 2,943 for its 1897–1904 historical cohort. Although Gaughan labels these merger counts, all eight yearly values match [Nelson’s NBER Table 14](https://www.nber.org/system/files/chapters/c2526/c2526.pdf), which counts firm disappearances by merger (net reductions in firm count), not distinct transactions. This concordance does not establish Gaughan’s data lineage; keep the series out of transaction counts and do not import it from this review. Table 2.6 (PDF p. 74) is a venue for sourcing named large-deal candidates, not automatic ownership evidence. No amounts were admitted from the book and no graph data changed.

The extractor was tested on the 639-page source and on a three-page fixture for page count, blank-page flags, citations and non-overwriting output. The worked example ledger was checked for unique candidate IDs and separate discovery and primary locators.
