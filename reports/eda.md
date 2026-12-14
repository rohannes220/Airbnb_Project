# Exploratory data analysis: Boston ratings and review text

This EDA looks at the June 15, 2026 build snapshot (`data/raw/build/`) and compares it with the
September 19, 2026 test snapshot (`data/raw/test/`). The goal is to understand the outcome we
predict (an overall rating below 4.5), the review text we predict it from, and anything that
could mislead the model.

To reproduce, run `make data`, then `python -m src.eda`. The script writes the charts to
`reports/figures/` and every number quoted below to `reports/eda_summary.json`.

Review cleaning follows the baseline pipeline: we drop review IDs that appear more than once,
reviews of listings missing from the listings file, reviews dated after the snapshot, and blank or
sentinel comments, and we replace HTML line breaks with spaces. That leaves 252,178 June reviews.

## 1. The outcome: overall rating

![Rating distribution](figures/01_rating_distribution.png)

Of 4,378 June listings, 3,477 have an overall rating and 901 do not. Ratings are packed near the
top: the median is 4.85, 23% of rated listings score exactly 5.0, and 59% score 4.8 or higher.
Only **431 listings (12.4%) fall below 4.5**, so the low-rated class is about one in eight.

**What it means for the model:** a model that always predicts "high" would be about 88% accurate
and useless. We should report recall on the low class, balanced accuracy and average precision
rather than plain accuracy, and keep class weighting in the model.

## 2. Does the 4.5 cutoff matter?

![Cutoff sensitivity](figures/02_cutoff_sensitivity.png)

| Cutoff | June low listings | June share | September share |
| --- | ---: | ---: | ---: |
| < 4.0 | 81 | 2.3% | 2.2% |
| < 4.5 | 431 | 12.4% | 12.1% |
| < 4.7 | 940 | 27.0% | 26.8% |

The cutoff changes the problem a lot. At 4.0 only 81 listings are positive, which is too few to
learn from. At 4.7, more than a quarter of listings count as "low", even though 4.6 is not a bad
rating. 4.5 is a reasonable middle ground, and the share is almost identical in both snapshots.
We should check that the main result holds at 4.7 as a robustness test.

## 3. How many reviews, and how long?

![Review volume and length](figures/03_review_volume_length.png)

A typical listing has 28 usable reviews (the maximum is 996), and a typical review is 29 words
long. Low-rated listings have far fewer reviews: a median of 10 compared with 33 for high-rated
listings, and 33% of low-rated listings have fewer than five reviews (20% of high-rated ones).
Review length is about the same in both groups (median 28 words).

| Reviews per listing | Rated listings | Share below 4.5 |
| --- | ---: | ---: |
| 1-4 | 739 | 19.1% |
| 5-19 | 760 | 18.0% |
| 20-99 | 1,150 | 10.3% |
| 100+ | 822 | 4.0% |

**What it means for the model:** the number of reviews alone predicts low ratings, and a listing
with few reviews has a noisy rating (one bad stay can pull a 3-review listing below 4.5). Pooling
reviews per listing gives very different amounts of text per listing. The model could learn
"short pooled text = low rating" without reading any content, so we should compare it against a
review-count-only baseline.

## 4. Which words separate low- and high-rated listings?

![Distinctive words](figures/04_distinctive_words.png)

For each word, we compared the share of low-rated listings whose reviews use it with the share of
high-rated listings that do (counting each listing once, keeping words used by at least 25
listings). The bars show how many times more likely a word is in one group, on a log2 scale
(1 = twice as likely, 2 = four times).

- **Complaints show up as expected.** "Disgusting" appears in reviews of 7.4% of low-rated
  listings versus 1.8% of high-rated ones, "peeling" 6.9% versus 1.7%, and "disrepair",
  "dripping", "duct" and "traps" follow the same pattern. Spanish words ("compartido",
  "limpias", "ventana") also appear.
- **Praise is even more distinctive.** "Immaculate" appears for 18.5% of high-rated listings and
  1.2% of low-rated ones, and "spotlessly" and "memorable" show similar gaps.
- **Some words are names, not opinions.** "Thatch" appears in reviews of 24 low-rated listings,
  all run by one host (a property company), and "lance" in 13, also all from one host (a host's
  first name). "Arlington" is a street and T stop. These words identify who runs the listing or
  where it is, not how good the stay was.

**What it means for the model:** the text does carry a quality signal, but the model can also
score well by memorising host and place names. Removing host names, or splitting train and test
by host, would show how much of the accuracy comes from real content.

## 5. Room type, superhost status, neighbourhood and price

![Room type and superhost](figures/05_room_type_superhost.png)

The dashed line marks the overall low-rated share (12.4%). Private rooms (18.1% low, n = 1,044)
and hotel rooms (37.8%, n = 37) are rated low much more often than entire homes (9.5%,
n = 2,392). Superhost status is the sharpest split: 3.4% of superhost listings are low-rated,
compared with 18.7% of the rest. This is expected, because superhost status partly depends on
ratings.

![Neighbourhood](figures/06_neighbourhood.png)

Among neighbourhoods with at least 30 rated listings, Bay Village (48.8% low, n = 84), Chinatown
(28.2%) and South Boston (24.2%) stand out, while West Roxbury (1.3%) and Roslindale (2.2%) have
almost no low-rated listings. Some of these gaps likely reflect a few large hosts concentrated in
one area (see section 9) rather than the neighbourhood itself.

![Price](figures/07_price.png)

Cheaper listings are rated low more often. In the two most expensive fifths ($319 and up) only
about 5% are low-rated, compared with 15-20% below $319. The median price is $207 for low-rated
listings and $285 for high-rated ones. 400 rated listings have no price, which is why the
baseline imputes it.

## 6. Which sub-scores move with the overall rating?

![Sub-scores](figures/08_subscores.png)

Accuracy (Spearman 0.78), value (0.73) and cleanliness (0.69) track the overall rating most
closely. Location tracks it least (0.45). The largest gap between groups is in value (3.96 for
low-rated listings, 4.72 for high-rated ones), followed by accuracy and cleanliness.

**What it means for the model:** low ratings seem to come from cleanliness, the listing not
matching its description, and poor value, not from location. That fits the complaint words in
section 4 ("peeling", "disrepair", "disgusting"). Sub-scores must not be used as model inputs,
because they come from the same guest ratings as the outcome.

## 7. When were the reviews written?

![Review years](figures/09_review_years.png)

The June reviews span 2009 to 2026. 45% were written in 2024 or later, and 22% before 2020.
Reviews dropped in 2020 during the pandemic and have grown every year since.

**What it means for the model:** the overall rating summarises a listing's whole history, while
older reviews may describe an earlier host or a different condition of the property. Comparing a
model trained on recent reviews only (for example, the last two years) would test whether the
older text adds noise.

## 8. Reviews not in English

We marked a review as likely non-English when fewer than 20% of its words are common English
words (with a fallback for very short reviews). This is a rough rule, not a language detector.
By this rule, 7.6% of reviews (19,103) are likely not in English. The share is slightly higher
for low-rated listings (9.6%) than for high-rated ones (7.5%), and 53 listings have mostly
non-English reviews.

**What it means for the model:** an English-trained word model will mostly ignore these
reviews. The effect is small, but Spanish words already appear among the low-rated signals.

## 9. Do a few hosts dominate the low-rated group?

![Hosts](figures/10_hosts.png)

Yes. The single host with the most low-rated listings accounts for 28 of the 431 (6.5%), the top
five hosts account for 24.8%, and the top ten for 36.7%. Several of these hosts have nearly all
of their listings rated low (for example 21 of 21, and 17 of 18). Hosts with ten or more rated
listings run 38% of all rated listings.

**What it means for the model:** this is the most important risk found in this EDA. A host who
runs many listings with similar reviews (often mentioning the host's or company's name) appears
in both training and test data, so the model can recognise the host instead of judging the text.
We should report results with a host-grouped split as well as the current split.

## 10. Listings without a rating

![Missing ratings](figures/11_missing_ratings.png)

| | Rated | No rating |
| --- | ---: | ---: |
| Listings | 3,477 | 901 |
| Listings with zero reviews | 0% | 100% |
| Price missing | 11.5% | 31.6% |
| Superhost | 41.7% | 19.8% |
| Entire home | 68.8% | 67.8% |
| Median price | $276 | $295 |

Every unrated listing has zero reviews, so a missing rating simply means nobody has reviewed the
listing yet. These listings also miss a price almost three times as often and are half as likely to be
superhosts, which suggests they are newer or less active listings. Our model has neither text
nor an outcome for them, so its results only apply to listings that have been reviewed.

## 11. June versus September

![June vs September](figures/12_june_vs_september.png)

The two snapshots look very similar: the median rating is 4.85 in both, the low-rated share is
12.4% in June and 12.1% in September, and the median review is 29 words in both. Of the 3,182
listings rated in both snapshots, only 62 (1.9%) switched between low and high.

The baseline tests on listings that first appear in September. There are only 408 such
listings, 276 of them rated, and 15.2% of those are low-rated (about 42). After dropping the 23
rated listings without usable review text, 253 remain and 36 of them are low-rated, so the test
set has 36 positive cases (see reports/baseline.md). The test set is small, so results will
vary a lot and should come with confidence intervals.

## Takeaways

1. **The low-rated class is rare (12.4%)**, so accuracy is misleading. Use low-class recall,
   balanced accuracy and average precision, and keep class weighting.
2. **The 4.5 cutoff is reasonable** and stable across snapshots, but the result should be checked
   at 4.7.
3. **Review count is a strong shortcut.** Low-rated listings have about a third as many reviews.
   Compare the text model against a review-count-only baseline to show that the words add
   something.
4. **The text has real signal.** Complaints about condition and cleanliness ("disgusting",
   "peeling", "disrepair") and praise ("immaculate", "spotlessly") separate the groups, which
   matches the sub-scores most tied to the overall rating (accuracy, value, cleanliness).
5. **Host leakage is the biggest risk.** Ten hosts account for 37% of low-rated listings, and some
   of the strongest "low" words are host or company names. Evaluate with a host-grouped split
   and consider removing host names from the text.
6. **The September test set of new listings is small** (36 low-rated listings once those without
   usable review text are dropped), so report uncertainty along with the scores.
7. **The findings apply only to reviewed listings.** The 901 unrated listings have no reviews at
   all and look different (newer, fewer superhosts, more missing prices).
