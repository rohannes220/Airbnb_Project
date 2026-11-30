# Boston Airbnb data audit

`make audit` verifies SHA-256 checksums for all eight frozen files, builds SQLite from the
June listings and reviews, checks the database and profiles the original listings and reviews
from both snapshots. The counts below refer to raw rows unless specified. The analysis uses
the June 15, 2026 build snapshot and the September 19, 2026 test snapshot.

## Database validation

The June load produced 1,406 hosts, 4,378 listings and 252,417 reviews. All 4,378
listing rows loaded. The review foreign key rejected 493 of 252,910 review rows because
their listing IDs were absent from the June listing extract. No June review IDs were
repeated. Each loaded listing has one host and each loaded review has one listing.
The validator checks the frozen June counts, primary keys, declared foreign keys, join
coverage, SQLite integrity and value rules. Failed checks exit with a nonzero status.

## Data quality

| Check | June build | September test |
| --- | ---: | ---: |
| Listing rows / distinct listing IDs | 4,378 / 4,378 | 4,368 / 4,368 |
| Review rows / distinct review IDs | 252,910 / 252,910 | 267,731 / 266,845 |
| Extra rows sharing a review ID | 0 | 886 |
| Repeated review IDs linked to multiple listings | 0 | 300 |
| Review rows with an absent listing ID | 493 | 0 |
| Review rows dated after the stated snapshot | 126 | 0 |
| Review comments with non-ASCII text | 57,923 | 62,131 |
| Review comments with HTML line breaks | 31,158 | 33,310 |
| Review comments matching common mojibake patterns or containing U+FFFD | 0 | 0 |
| Empty or whitespace-only review comments | 0 | 0 |
| Sentinel-like review comments | 160 | 176 |
| Blank price fields | 685 | 882 |
| Comma-formatted prices | 154 | 88 |
| Nonblank prices with parsing or dollar-format errors | 0 | 0 |
| Blank overall ratings | 901 | 789 |
| Listings with a rating and at least one matched, nonblank, non-sentinel comment | 3,475 | 3,577 |

- **Duplicates.** Every repeated September review ID is linked to multiple listings.
  Keeping the first occurrence would assign ambiguous reviews by file order. Resolve
  the listing attribution or exclude all rows bearing those IDs before evaluating the
  model. The September eligibility count in the table precedes this step.
- **Encoding and markup.** Both listings and review files decoded as UTF-8 in both
  snapshots. Non-ASCII text includes legitimate guest writing and should be retained.
  Normalize HTML line breaks before tokenizing. The encoding check covers the listed
  markers and strict decoding.
- **Sentinels.** The profile strips surrounding whitespace and compares whole values
  case-insensitively against `na`, `n/a`, `null`, `none`, `nan`, `unknown`,
  `not available` and `-`. The 160 and 176 matching comments are candidates for
  review because some tokens may be intentional. Price, rating, room type and
  neighbourhood had zero matches in both snapshots.
- **Prices.** All nonblank prices matched the dollar format and parsed as positive,
  finite numbers. The loader removes dollar signs and thousands separators and
  stores blank values as SQL NULL. The missing prices limit any price-based comparison.
- **Dates.** Of the 126 June review rows dated after June 15, 81 matched a listing and
  entered SQLite. Those 81 are dated June 16 through July 4. Verify the snapshot
  chronology and apply an explicit review cutoff before making a time-respecting claim.

## What this data cannot answer

The Track 4 question applies to Boston listings visible in the extracts with a recorded
overall rating and usable review text. Guests who write public reviews may differ from
guests who do not. A listing without a rating has no observed outcome, so the model
cannot establish how well it predicts quality for unrated listings. Listings absent
from the scrape are also outside the observed population. The audit does not establish
why ratings, prices or usable review text are missing.

A review can describe the same stay that helped determine the listing's aggregate
rating. These snapshots can support evaluating whether review wording distinguishes
observed ratings after leakage checks.

The snapshots share 3,960 listing IDs and 243,121 review IDs. If a review appears
in both training and testing, the test score can be inflated because the model
has already seen that text. To measure performance on unseen listings, keep each
listing entirely in training or testing and check that no review ID appears in
both. To predict future ratings for the same listings, those listings can appear
in both snapshots. Use only reviews available by a defined cutoff as inputs and
evaluate against ratings observed after that cutoff.
