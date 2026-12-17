---
title: "Can Guest Reviews Flag Low-Rated Boston Airbnb Listings?"
subtitle: "DS 5110 Final Project, Track 4: Reviews"
author: "Rohan, Smith and Hritvik"
date: "December 2026"
---

<!-- Generated file. Edit reports/final_report.template.md and run `make report`. -->

## 1. Motivation

Hosts and platform staff cannot read thousands of reviews to find listings that guests
are unhappy with. We asked whether the words in a listing's public reviews identify
listings with an overall rating below 4.5 out of 5. The population is Boston listings
in Inside Airbnb's June 15, 2026 snapshot that have an overall rating and at least one
usable review; the model is tested on listings that first appeared in the September 19,
2026 snapshot. The outcome is binary: rating strictly below 4.5. The question is
unchanged from the proposal. After exploratory analysis we fixed the cutoff at 4.5
because it gives a minority class large enough to learn from ({{ d.build_low_share | pct }}
of eligible June listings) without labelling ratings such as 4.6 as poor.

## 2. Data

| Snapshot | Date | Role | Listings | Review rows |
| ------ | ---------- | ------------------------------ | ------- | ---------- |
| Build | 2026-06-15 | Training and cross-validation | {{ d.build_listing_rows }} | {{ d.build_review_rows }} |
| Test | 2026-09-19 | Single locked evaluation | {{ d.test_listing_rows }} | {{ d.test_review_rows }} |

*Table 1. Inside Airbnb Boston snapshots, licensed CC BY 4.0. Files are verified against
SHA-256 checksums by `make verify`.*

The [full audit](data-audit.md) found five problems that affect this question.
September contains {{ d.test_dup_review_rows }} extra review rows sharing an ID, and
{{ d.test_dup_review_ids_multi }} of those IDs point to more than one listing; we drop every
occurrence rather than guess the owner. June has {{ d.build_orphan_reviews }} reviews whose
listing is absent and {{ d.build_late_reviews }} dated after the snapshot; both are excluded.
{{ d.build_sentinel_comments }} June comments are placeholders such as "n/a" and are
dropped, and {{ d.build_html_breaks }} contain HTML line breaks, which we replace with
spaces. Finally, {{ d.build_blank_rating }} June listings have no rating and
{{ d.build_blank_price }} have no price.

**What the data cannot answer.** (1) *Unreviewed listings.* Every unrated listing in June
has zero reviews ({{ eda.unrated_listings }} listings), so the model has neither input nor
outcome for new or inactive listings and says nothing about them. (2) *Future ratings.*
A review can describe the same stay that set the rating, so the model recognises
dissatisfaction already recorded; it does not forecast a listing's next rating.
(3) *Silent guests.* Only guests who chose to write a review are observed, and they may
differ from those who did not. (4) *Hosts, not listings.* The ten hosts with the most
low-rated listings account for {{ eda.low_share_top10_hosts | pct }} of them, so June is
less varied than its listing count suggests.

## 3. Methods

**Pipeline.** Raw CSV files → checksum verification → audit and SQLite load → review
cleaning (rules above) → one document per listing, joining all of its usable comments →
TF-IDF (sublinear term frequency, minimum document frequency 2, at most 30,000 terms) →
class-balanced logistic regression. A listing is flagged when its predicted probability
of a low rating exceeds 0.5. The improved model adds price, with median imputation
({{ price_median | money }}, learned from June), a missing-price indicator and scaling.
Ratings and review text are never imputed: listings without them leave the cohort, which
yields {{ cohorts.build.listings }} eligible June listings ({{ cohorts.build.low_ratings }}
low-rated) and {{ cohorts.test.listings }} eligible new September listings
({{ cohorts.test.low_ratings }} low-rated). Sub-scores such as cleanliness are excluded
because they come from the same guest ratings as the outcome.

**Validation and the Track 4 pitfall.** Because each row is a listing, all of a listing's
reviews sit on the same side of every split; no review can appear in training and testing.
On June we use five stratified folds (seed {{ run.seed | raw }}) and fit the vocabulary,
imputation, scaling and coefficients inside each training fold. Two build-only checks
probe shortcuts the EDA identified. A *review-count* baseline uses only the log number of
reviews, because low-rated listings have fewer reviews. A *host-grouped* split keeps each
host's listings in a single fold, because large hosts can be recognised by name. The
September test uses only listings absent from June, and removes any September review whose
ID appeared in June, so neither listings nor text overlap with training.

## 4. Results

| Model (June, 5-fold) | Avg. precision | Balanced acc. | Recall | Precision | F1 |
| -------------------------------- | -------: | -------: | -----: | -------: | ----: |
| Majority class | {{ june_cv.majority.average_precision | f3 }} | {{ june_cv.majority.balanced_accuracy | f3 }} | {{ june_cv.majority.low_rating_recall | f3 }} | {{ june_cv.majority.precision | f3 }} | {{ june_cv.majority.f1 | f3 }} |
| Review count only | {{ june_cv.review_count.average_precision | f3 }} | {{ june_cv.review_count.balanced_accuracy | f3 }} | {{ june_cv.review_count.low_rating_recall | f3 }} | {{ june_cv.review_count.precision | f3 }} | {{ june_cv.review_count.f1 | f3 }} |
| Review text | {{ june_cv.text.average_precision | f3 }} | {{ june_cv.text.balanced_accuracy | f3 }} | {{ june_cv.text.low_rating_recall | f3 }} | {{ june_cv.text.precision | f3 }} | {{ june_cv.text.f1 | f3 }} |
| Review text + price | {{ june_cv.text_price.average_precision | f3 }} | {{ june_cv.text_price.balanced_accuracy | f3 }} | {{ june_cv.text_price.low_rating_recall | f3 }} | {{ june_cv.text_price.precision | f3 }} | {{ june_cv.text_price.f1 | f3 }} |
| Review text, host-grouped folds | {{ june_cv_host_grouped.text.average_precision | f3 }} | {{ june_cv_host_grouped.text.balanced_accuracy | f3 }} | {{ june_cv_host_grouped.text.low_rating_recall | f3 }} | {{ june_cv_host_grouped.text.precision | f3 }} | {{ june_cv_host_grouped.text.f1 | f3 }} |

*Table 2. Mean of five folds on {{ cohorts.build.listings }} June listings. Fold-to-fold
standard deviation of average precision: text {{ june_cv.text.fold_sd.average_precision | f3 }},
text + price {{ june_cv.text_price.fold_sd.average_precision | f3 }}, host-grouped text
{{ june_cv_host_grouped.text.fold_sd.average_precision | f3 }}.*

Review text is far better than both baselines. Its average precision of
{{ june_cv.text.average_precision | f3 }} compares with {{ june_cv.majority.average_precision | f3 }}
for the majority class, which equals the share of low-rated listings, and
{{ june_cv.review_count.average_precision | f3 }} for review count alone. The words, not the
amount of text, carry the signal. Adding price did not help on June
({{ june_cv.text_price.average_precision | f3 }}). With host-grouped folds, average precision fell by
{{ d.host_grouped_ap_drop | f3 }}, to {{ june_cv_host_grouped.text.average_precision | f3 }}.
That is smaller than the fold-to-fold variation, so recognising hosts explains little of the
performance, although folds became more uneven because a few hosts dominate some of them.

![Precision–recall curves for the locked models. Left: June out-of-fold predictions. Right: new September listings. The dashed line is the share of low-rated listings, which is what a random ranking achieves. June AP in the legend pools all out-of-fold predictions, so it differs slightly from the fold average in Table 2.](figures/13_precision_recall.png)

The precision–recall curve shows the cost of the chosen threshold. At 0.5, class weighting
favours catching low-rated listings over avoiding false alarms: on June the text model finds
{{ june_cv.text.low_rating_recall | pct0 }} of low-rated listings, and about half of its flags
are correct. A user who can review fewer flags should move left along the curve and accept
lower recall for higher precision.

![The fifteen review words with the largest weights in each direction, from the text model fit on all June listings.](figures/14_top_terms.png)

**What the words say.** Words pushing toward a low rating are {{ d.low_terms_list }}. Words
pushing toward a high rating are {{ d.high_terms_list }}. Three patterns stand out. First,
complaints concern condition and cleanliness (*{{ d.low_term_1 }}*, *stained*, *bathroom*)
and disputes (*told*, *said*, *refund*), which matches the sub-scores most correlated with the
overall rating in our EDA. Second, the strongest single word is *{{ d.low_term_0 }}*, with *but*
also near the top. Low-rated listings attract qualified, mixed reviews ("nice location but…")
more than outright attacks. Third, a few terms describe *who* rather than *how good*:
*hermina* appears to be a personal name and *tenants* suggests shared, long-stay housing. These terms are a reminder
that some of the signal identifies a type of operator.

**What text adds beyond star ratings.** The rating says *that* guests were dissatisfied. The
text says *why*: dirt, stains, bathrooms and disputes over refunds. Because the reviews and the
rating come from the same stays, this is a means of reading and triaging reviews at scale,
not an independent measure of quality.

## 5. Performance on New Data (September 2026)

| Model | Evaluation | Avg. precision | Balanced acc. | Recall | Precision | F1 |
| ------------ | ---------- | -------: | -------: | -----: | -------: | ----: |
| Majority | June CV | {{ june_cv.majority.average_precision | f3 }} | {{ june_cv.majority.balanced_accuracy | f3 }} | {{ june_cv.majority.low_rating_recall | f3 }} | {{ june_cv.majority.precision | f3 }} | {{ june_cv.majority.f1 | f3 }} |
| Majority | September | {{ september.majority.average_precision | f3 }} | {{ september.majority.balanced_accuracy | f3 }} | {{ september.majority.low_rating_recall | f3 }} | {{ september.majority.precision | f3 }} | {{ september.majority.f1 | f3 }} |
| Text | June CV | {{ june_cv.text.average_precision | f3 }} | {{ june_cv.text.balanced_accuracy | f3 }} | {{ june_cv.text.low_rating_recall | f3 }} | {{ june_cv.text.precision | f3 }} | {{ june_cv.text.f1 | f3 }} |
| Text | September | {{ september.text.average_precision | f3 }} | {{ september.text.balanced_accuracy | f3 }} | {{ september.text.low_rating_recall | f3 }} | {{ september.text.precision | f3 }} | {{ september.text.f1 | f3 }} |
| Text + price | June CV | {{ june_cv.text_price.average_precision | f3 }} | {{ june_cv.text_price.balanced_accuracy | f3 }} | {{ june_cv.text_price.low_rating_recall | f3 }} | {{ june_cv.text_price.precision | f3 }} | {{ june_cv.text_price.f1 | f3 }} |
| Text + price | September | {{ september.text_price.average_precision | f3 }} | {{ september.text_price.balanced_accuracy | f3 }} | {{ september.text_price.low_rating_recall | f3 }} | {{ september.text_price.precision | f3 }} | {{ september.text_price.f1 | f3 }} |

*Table 3. Locked models trained on all {{ cohorts.build.listings }} June listings and scored once
on {{ cohorts.test.listings }} new September listings ({{ cohorts.test.low_ratings }} low-rated).*

| September counts | Caught | Missed | False alarms | Correctly unflagged |
| ---------------- | -----: | -----: | -----------: | ------------------: |
| Text | {{ september.text.confusion_matrix.true_positive }} | {{ september.text.confusion_matrix.false_negative }} | {{ september.text.confusion_matrix.false_positive }} | {{ september.text.confusion_matrix.true_negative }} |
| Text + price | {{ september.text_price.confusion_matrix.true_positive }} | {{ september.text_price.confusion_matrix.false_negative }} | {{ september.text_price.confusion_matrix.false_positive }} | {{ september.text_price.confusion_matrix.true_negative }} |

*Table 4. September classification counts at the locked 0.5 threshold.*

**The finding held.** Review text again separated low-rated listings: September average
precision was {{ september.text.average_precision | f3 }} (95% bootstrap interval
{{ september_intervals.text_ap.0 | f3 }}–{{ september_intervals.text_ap.1 | f3 }}, from
{{ run.bootstrap_reps }} resamples of the September listings), against
{{ september.majority.average_precision | f3 }} for the majority class. The text model caught
{{ september.text.confusion_matrix.true_positive }} of {{ cohorts.test.low_ratings }} low-rated
listings (recall {{ september.text.low_rating_recall | pct }}, interval
{{ september_intervals.text_recall.0 | pct }}–{{ september_intervals.text_recall.1 | pct }}).

**What changed.** Recall rose by {{ d.text_recall_change | pts }} percentage points relative to June,
but precision fell by {{ d.text_precision_change | pts }} percentage points: only
{{ september.text.confusion_matrix.true_positive }} of {{ d.text_flags }} flags were correct
(precision interval {{ september_intervals.text_precision.0 | pct }}–{{ september_intervals.text_precision.1 | pct }}).
Adding price changed average precision by between {{ september_intervals.price_minus_text_ap.0 | f3 }}
and {{ september_intervals.price_minus_text_ap.1 | f3 }} (paired bootstrap), an interval that
includes zero, so we cannot say that price helps. Higher September average precision should
not be read as improvement. The cohort is small, has a higher share of low ratings
({{ d.test_low_share | pct }} versus {{ d.build_low_share | pct }}), and one listing moves
recall by {{ d.one_case_recall | pts }} percentage points.

**Run record.** The model configuration and cutoff were locked at commit
`{{ run.locked_model_commit | short }}` before September was scored, and no setting was changed
afterwards. The numbers in this report were regenerated by `make report` at commit
`{{ run.commit | short }}` with scikit-learn {{ run.scikit_learn }}; the pipeline is
deterministic, so regenerating it repeats the same single evaluation rather than a new one.

**Bug correction and a discrepancy.** During the clean rebuild, `make audit` failed before
scoring because SQLite could not create its database in a missing `data/derived/` folder.
The loader now creates the folder (commit `6017141`, with a regression test). The fix
affects only setup, so scores before and after it are identical. One discrepancy remains.
A teammate's run recorded 39 text-model false alarms and average precision 0.842. Our
pipeline produces {{ september.text.confusion_matrix.false_positive }} and
{{ september.text.average_precision | f3 }}, as did the first [baseline report](baseline.md), under both
scikit-learn 1.9.1 and 1.10.0. We report the reproducible figures. The difference is one
listing and does not change the finding.

## 6. Limits and failure modes

**Where the model fails.** Most of its errors are false alarms, and they are concentrated
among listings with few reviews:

| Reviews per listing | Listings | Low-rated | Flags | False alarms | Missed |
| ------------------- | -------: | --------: | ----: | -----------: | -----: |
| 1–4 | {{ september_errors_by_reviews.1-4.listings }} | {{ september_errors_by_reviews.1-4.low_rated }} | {{ september_errors_by_reviews.1-4.flags }} | {{ september_errors_by_reviews.1-4.false_alarms }} | {{ september_errors_by_reviews.1-4.missed }} |
| 5–19 | {{ september_errors_by_reviews.5-19.listings }} | {{ september_errors_by_reviews.5-19.low_rated }} | {{ september_errors_by_reviews.5-19.flags }} | {{ september_errors_by_reviews.5-19.false_alarms }} | {{ september_errors_by_reviews.5-19.missed }} |
| 20+ | {{ september_errors_by_reviews.20+.listings }} | {{ september_errors_by_reviews.20+.low_rated }} | {{ september_errors_by_reviews.20+.flags }} | {{ september_errors_by_reviews.20+.false_alarms }} | {{ september_errors_by_reviews.20+.missed }} |

*Table 5. Locked text model on new September listings, by number of reviews.*

New listings have little text, so a single critical comment can dominate the document, and a
few-review listing's rating is itself noisy. A host or analyst should read the reviews behind
any flag, especially for listings with fewer than five reviews, before acting on it.

**Who is outside the model.** Listings without reviews or ratings, listings missing from the
scrape and guests who do not write reviews are not represented (section 2). The results apply
to reviewed Boston listings in mid-2026, not to other cities, platforms or years.

**Shortcuts.** Some influential words are names or describe the type of operator. Grouping folds
by host lowered average precision only slightly, but the large spread across those folds means
performance depends on which hosts happen to be present. Mostly non-English reviews are largely
ignored by an English vocabulary ({{ eda.non_english_share | pct }} of June reviews by our rough
rule).

**What we do not conclude.** The model is associational. It does not show that, for example,
cleaning a bathroom would raise a rating, or that the words cause ratings; both reflect the same
stays. It does not predict future ratings, because the reviews it reads already contributed to
the rating it predicts. September results come from {{ cohorts.test.low_ratings }} low-rated
listings, so the intervals above, not the point estimates, describe what to expect. The next
checks are a time-respecting test (reviews before a cutoff, ratings after it) and a repeat on
the next snapshot to see whether false alarms remain concentrated among few-review listings.

## 7. Contributions and AI use

**Rohan (Data lead).** Set up the repository, folder layout and pinned environment
([#1](https://github.com/rohannes220/Airbnb_Project/pull/1),
[#2](https://github.com/rohannes220/Airbnb_Project/pull/2)), wrote the checksum-verified data
download with release fallback ([#3](https://github.com/rohannes220/Airbnb_Project/pull/3)), the
data card and README ([#4](https://github.com/rohannes220/Airbnb_Project/pull/4),
[#5](https://github.com/rohannes220/Airbnb_Project/pull/5)), the SQLite schema and loader
([#7](https://github.com/rohannes220/Airbnb_Project/pull/7)) and the exploratory analysis
([#10](https://github.com/rohannes220/Airbnb_Project/pull/10)). Reviewed
[#6](https://github.com/rohannes220/Airbnb_Project/pull/6) and
[#8](https://github.com/rohannes220/Airbnb_Project/pull/8), tested and merged
[#14](https://github.com/rohannes220/Airbnb_Project/pull/14), and assembled this report's results
pipeline and template.

**Smith (ML lead).** Added environment validation and cached-data recovery
([#6](https://github.com/rohannes220/Airbnb_Project/pull/6)), the SQLite validation and data-quality
audit ([#8](https://github.com/rohannes220/Airbnb_Project/pull/8)), the end-to-end review-rating
baseline with price imputation ([#9](https://github.com/rohannes220/Airbnb_Project/pull/9)), the
configurable low-rating cutoff ([#12](https://github.com/rohannes220/Airbnb_Project/pull/12)) and
the June cross-validation, September comparison and loader fix
([#14](https://github.com/rohannes220/Airbnb_Project/pull/14)). Reviewed and merged
[#1](https://github.com/rohannes220/Airbnb_Project/pull/1)–[#3](https://github.com/rohannes220/Airbnb_Project/pull/3),
[#7](https://github.com/rohannes220/Airbnb_Project/pull/7) and
[#10](https://github.com/rohannes220/Airbnb_Project/pull/10).

**Hritvik (Git lead).** Added the precision, F1 and confusion-matrix evaluation
([#11](https://github.com/rohannes220/Airbnb_Project/pull/11)) and the project website
([#13](https://github.com/rohannes220/Airbnb_Project/pull/13)). Reviewed the data card and README
([#4](https://github.com/rohannes220/Airbnb_Project/pull/4),
[#5](https://github.com/rohannes220/Airbnb_Project/pull/5)), the baseline
([#9](https://github.com/rohannes220/Airbnb_Project/pull/9)) and the cutoff change
([#12](https://github.com/rohannes220/Airbnb_Project/pull/12)).

**AI use.** Rohan used Claude Code (Claude Opus 5.5) to review and test
[#14](https://github.com/rohannes220/Airbnb_Project/pull/14), to write the results pipeline
(`src/results.py`), the report renderer (`src/report.py`) and the `make report` target, and to
draft this report. Outputs were checked by running the test suite, rerunning the September
evaluation under two scikit-learn versions, and confirming that every number in the report is
filled from `results/metrics.json` or `reports/eda_summary.json` rather than typed by hand.
Rohan also used Claude to help write the SQL schema and loading code
([#7](https://github.com/rohannes220/Airbnb_Project/pull/7)) and the plotting code for the
exploratory analysis ([#10](https://github.com/rohannes220/Airbnb_Project/pull/10)). The SQL is
checked by `make audit`, which validates keys, row counts and joins, and every EDA figure and number
is regenerated from the raw data by `src/eda.py`. GitHub Copilot reviewed [#8](https://github.com/rohannes220/Airbnb_Project/pull/8).

Smith used OpenAI Codex to help with Python syntax and to write unit tests for the
SQLite loader and data audit, the configurable low-rating threshold, and stratified
five-fold cross-validation. Smith manually ran each step of the pipeline and checked the outputs
for accuracy and consistency with the data.

Hritvik used Claude Code (Claude Opus 5.5) for guidance on GitHub Workflows, to help write the 
output in ([#11](https://github.com/rohannes220/Airbnb_Project/pull/11)) and the website page and 
the figure script in ([#13](https://github.com/rohannes220/Airbnb_Project/pull/13)), to help review 
([#9](https://github.com/rohannes220/Airbnb_Project/pull/9)) and ([#12](https://github.com/rohannes220/Airbnb_Project/pull/12)) and to draft the presentation. Hritvik checkeed the output by running the code and confirming
that the confusion matrix added up to the 253 listings, comparing every reported number against the
pipeline's printed results, and recomputing figures from the raw data.