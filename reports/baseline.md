# Boston Airbnb review rating baseline

Run `make verify` followed by `python -m src.baseline` from the repository
root. The pipeline learns from the June 15 snapshot and scores listings
first seen in the September 19 snapshot. An overall rating below 4.5 out
of 5 defines the positive class. One listing is one observation. The
pipeline pools usable comments through each snapshot date, drops all
occurrences of repeated review IDs within a snapshot, and excludes
September reviews whose IDs appeared anywhere in June. Both models fit
their feature transformations and class-weighted logistic regression on June.

## Missingness and imputation

| Listings | June build | September, first seen |
| --- | ---: | ---: |
| Candidates | 4,378 | 408 |
| Missing or invalid outcome | 901 | 132 |
| Rated but without usable text after filtering | 6 | 23 |
| Eligible for model comparison | 3,471 | 253 |
| Low ratings among eligible | 430 | 36 |
| Missing price among eligible | 396 (11.4%) | 16 (6.3%) |

Missing outcomes and absent review text restrict the study to listings with
an observed rating and usable comments. Public reviews reflect guests who
chose to post. These exclusions can select for more active listings, so
the evaluation does not establish performance on listings without reviews
or ratings. The pipeline leaves the outcome and text unimputed.

Among eligible June listings, 61 of 396 with missing price (15.4%) had a
low rating, versus 369 of 3,075 with observed price (12.0%). The difference
is descriptive. Price missingness also fell from 11.4% in the June
training cohort to 6.3% in the newly observed September cohort. These
comparisons give a reason to question missing completely at random (MCAR).
The cohort change can itself affect the rates, and the observed data cannot
distinguish missing at random (MAR) from missing not at random (MNAR).
Median imputation retains those listings and is resistant to extreme prices. An
indicator gives the classifier a way to learn a different effect for
missing prices. The price pipeline learns the median ($275.94) and
scaling parameters from eligible June listings and applies them to
September. Price is the advertised listing price in each snapshot.

## Preliminary finding

| Model | Average precision | Balanced accuracy | Low-rating recall | Precision | F1 |
| --- | ---: | ---: | ---: | ---: | ---:|
| Majority class | 0.142 | 0.500 | 0.000 | 0.000 | 0.000 |
| Review text | 0.844 | 0.838 | 0.861 | 0.437 | 0.579 |
| Review text and imputed price with indicator | 0.831 | 0.859 | 0.889 | 0.464 | 0.610 |


## Confusion Matrices 

Rows are actual class and columns are prediction class. Low means ratings rated below 4.5. 


**Review text**
| | Predicted low | Predicted not low |
| --- | ---: | ---: |
| Actually low | 31 | 5 |
| Actually not low|  40 | 177 |

**Review text and imputed price**
| | Predicted low| Predicted not low |
| --- | ---: | ---: |
| Actually low | 32 | 4 |
| Actually not low| 37 | 180 |

The majority model is left out.

Review text distinguished low-rated listings in the September cohort: 
average precision rose from 0.142 for the majority class to 0.844. The review text 
model caught 31 of 36 low-rated listings but 40 of its 71 flags were listings 
rated 4.5 or higher because class weighting favours catching rare low ratings
over avoiding false alarms.

The price model caught 32 of 36 low ratings with three fewer false alarms, raising F1 from 
0.579 to 0.610 while average precision fell by 0.013. This small cohort and the mixed metric 
changes leave the incremental value of price uncertain.

Because the reviews and the rating come from the same stays, this shows we
can spot low-rated listings from their reviews, not predict future ratings.