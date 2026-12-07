# October 1929: contemporaneous exchange price tables

The **Bank and Quotation Record**, vol. 2 no. 11, published November 8, 1929 by the Commercial and Financial Chronicle, prints the NYSE stock table for October 1929 from [PDF page 30](https://fraser.stlouisfed.org/docs/publications/cfc/bankquotation/cfc_19291108_bq.pdf#page=30). The Federal Reserve Bank of St. Louis digitized the [complete FRASER issue](https://fraser.stlouisfed.org/title/bank-quotation-record-5571/november-8-1929-553189). The exact checked PDF is 190,474,864 bytes (122 pages), SHA-256 e393c8beb57ea4a6b44635c54cd20ad089fefa2da103dd737c2f817f7c11ddf5. This folder redistributes extracted historical price facts and links to the scans; it does not republish the PDF.

The [transcribed railroad sample](nyse-october-1929.csv) is from columns headed Oct. 1 and Oct. 31. Both columns explicitly mark each selected cell as a **sale**, not an indicative bid or ask. Values are nominal unadjusted USD per share; fractions are represented exactly as decimals. This particular table labels entries as sale prices, not the exchange's official last trade, so the observations are not put in the closing-price or P/E datasets. Keep preferred classes distinct and do not back-map to current tickers. This is a small image-verified sample, not a complete extraction.

For scale, the issue contains New York and other exchange tables, not merely a market-average headline. Begin new extraction with [the monthly publication archive](https://fraser.stlouisfed.org/title/bank-quotation-record-5571), distinguish each table's sale, bid, ask and high/low columns, and validate fractions on scans rather than trusting raw OCR. The [Library of Congress historical stock-exchange print sources](https://guides.loc.gov/wall-street-history/stock-exchanges/print-resources) identify additional daily quote resources. Neither an archive holding nor a neighboring issue is counted as an ingested observation.

![Paired October 1929 quoted sales for 22 railroad securities](nyse-october-1929.png)

Rebuild the plot with the local Matplotlib environment: `python plot_sales.py`.
