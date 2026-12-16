## 5. Performance on New Data (September 2026)

Guest reviews still helped identify low-rated Boston listings. In September,
the text model caught 31 of 36 low-rated listings. Section 6 compares the
locked models with June validation and explains the cost of those flags.

## 6. Limits and failure modes

### September 2026 test of the locked models

Both models ranked listings better by average precision and caught a
larger share of low-rated listings in September. **A smaller share of
their flags was correct.** For text alone, recall rose from 81.2% to
86.1%, but precision fell from 52.8% to 44.3%. F1 fell for both models.

| Model | Evaluation | Average precision | Balanced accuracy | Recall | Precision | F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Majority | June validation | 0.124 | 0.500 | 0.000 | 0.000 | 0.000 |
| Majority | September | 0.142 | 0.500 | 0.000 | 0.000 | 0.000 |
| Text | June validation | 0.716 | 0.854 | 0.812 | 0.528 | 0.639 |
| Text | September | 0.842 | 0.841 | 0.861 | 0.443 | 0.585 |
| Text + price | June validation | 0.710 | 0.848 | 0.800 | 0.525 | 0.633 |
| Text + price | September | 0.829 | 0.859 | 0.889 | 0.464 | 0.610 |

September classification counts by model

| Model | Correct flags | Missed low ratings | False alarms | Correctly unflagged |
| --- | ---: | ---: | ---: | ---: |
| Majority | 0 | 36 | 0 | 217 |
| Text | 31 | 5 | 39 | 178 |
| Text + price | 32 | 4 | 37 | 180 |

The text model missed five low-rated listings and raised 39 false alarms
among 70 flags. Adding price reduced misses to four and false alarms to
37, but lowered average precision slightly. A host should read the
reviews behind a flag before acting on it.

June 15 validation used five stratified folds across 3,471 listings
(430 below 4.5). Each listing was scored by a model trained on the other
four folds. We then compared those fold averages with results from models
trained on all of June and tested on 253 eligible September 19 listings
absent in June. We excluded June review IDs and kept the default rating
cutoff strictly below 4.5.

Only 36 September listings fell below the cutoff, so one case changes
recall by 2.8 percentage points. Differences in listing mix, the higher
share of low ratings (14.2% versus 12.4%) and the larger training set
could affect the comparison. Both cohorts required ratings and usable
comments. Reviews may describe the same stays behind the ratings, so
the results cannot establish future performance on individual listings.
On a new snapshot, check whether false alarms concentrate among listings
with few reviews.

### Locked model and reproduction

We set the model configuration and rating cutoff using Team 4’s June
snapshot. September was our sole holdout. Its results did not influence
model selection, preprocessing or thresholds. A separate sensitivity
check at 4.7 left the primary definition unchanged.

Both classifiers used class-balanced logistic regression and flagged a
listing when its estimated probability of a low rating exceeded 0.5.
We pooled reviews by listing and used TF-IDF with sublinear term frequency,
a minimum document frequency of two and up to 30,000 terms. The price
model added median imputation, a missingness indicator and scaling.
We calculated the June benchmark retrospectively, shuffling with seed
5110 and fitting all preprocessing and model parameters within each
training fold.

The September run used the model at commit
`aa08bd095098cb4463d25770574b6e2f371b3e73` with scikit-learn 1.10.0.
To reproduce both tables, run these commands from the repository root
on the project branch containing the validation script and loader fix.

```bash
make data
make audit
LOW_RATING=4.5 OPENBLAS_NUM_THREADS=1 python -m src.build_validation
LOW_RATING=4.5 OPENBLAS_NUM_THREADS=1 python -m src.baseline
```

### Clean rebuild and verification

All eight files passed checksum verification after a fresh download.
The audit then failed before scoring because SQLite could not open the
database in the missing `data/derived/` directory. The loader now creates
that directory before opening SQLite. This fix was local during the run
and subsequently committed as `6017141`. The audit passed on the same
files, and all 12 tests passed, including the regression test for the
missing directory. The repeat run reproduced every score and classification
count from the preceding run at 4.5.

The three metrics recorded at `21defce` agree with this run. An earlier
[baseline report](baseline.md) at `efb8802` reported average precision
of 0.844 for text and 0.831 for text plus price, with 40 text false alarms.
The reason for that small discrepancy remains unresolved.
