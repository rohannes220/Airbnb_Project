# Airbnb_Project


## Question

Can Airbnb guest reviews help us identify which listings in Boston have low ratings, even when most listings have high ratings? Our project will look at Airbnb listings in Boston using data from two different times in 2026, including September 19, 2026. We want to see whether the words guests use in their reviews can help us tell the difference between highly rated and lower-rated listings. We will use reviews.csv.gz to see what guests wrote and listings.csv.gz to find each listing's overall rating. Our goal is to build a model that uses these reviews to predict whether a listing has a low rating. One limitation is that not every guest leaves a review, so the comments may not reflect everyone's experience. We will focus on listings that have both reviews and ratings available.

## Team

| Role | Name | GitHub |
| --- | --- | --- |
| Data lead | Rohan | [@rohannes220]|
| ML Lead | Smith | [@smithelie] |
| Git Lead | Hritvik | [@Hritvikk23] |

### Actual contributions

List what each person actually did, with links to the pull requests or commits.

| Hritvik | Reviewed PR #4 (data card), verifying it against the downloaded data, and reviewed and updated PR #5 (Team section and Question) | [#4](https://github.com/rohannes220/Airbnb_Project/pull/4) [#5](https://github.com/rohannes220/Airbnb_Project/pull/5) |
| Rohan | I helped set up the GitHub repository for our Airbnb project and contributed to adding and organizing the data needed for the project. 
| Smith | Reviewed and tested PRS 1-3; implemented environment validation and cached data recovery enhancements|[#6](https://github.com/rohannes220/Airbnb_Project/pull/6)

## Repository layout

```text
data/README.md   data source, snapshots, license, files, known limits, checksums
data/raw/        downloaded frozen snapshots (not tracked by git)
data/derived/    files built from data/raw/ (not tracked by git)
sql/             SQL queries and schema
src/             Python source code
tests/           automated tests
reports/         figures and milestone reports
docs/            project documents
Makefile         data download and verification (make data)
requirements.txt pinned Python dependencies
MANIFEST.sha256  SHA-256 checksums of the raw data files
```

## Getting started

### Python environment

Python **3.13.x** is the supported and tested version for this project. The pinned dependencies were successfully installed using Python 3.13 on Linux.

Dependency installation failed under Python 3.10. Other Python versions have not been validated.

### Setup

```bash
python3.13 -m venv .venv
source .venv/bin/activate
make install
make data      # download the frozen snapshots into data/raw/ and verify SHA-256 checksums
```

The `make install` target validates the Python version before installing dependencies.

See [data/README.md](data/README.md) (the data card) for the snapshots, files and checksums.

### Data audit

After `make data`, run `make audit` to verify the frozen files, reload the June build snapshot
into `data/derived/airbnb.db`, validate the SQLite tables, and print quality counts for the
June and September listings and reviews. Run `python -m pytest` for the audit regression tests.

### Build model validation (June 2026)

After `make audit`, run this command from the repository root to estimate
performance on unseen listings using only June data. It requires the default
low-rating cutoff of 4.5 and never loads September data.

```bash
python -m src.build_validation
```

The script uses stratified five-fold cross-validation with a fixed seed (5110).
It keeps each listing's reviews together and preserves approximately the same
share of low-rated listings in each fold. In each round, the pipeline learns
the TF-IDF vocabulary and weights, price imputation and scaling (when used),
and model parameters from four folds. It scores the remaining fold, so each
listing is evaluated exactly once per model.

The command prints the mean scores across folds for the majority baseline,
review text, and review text plus price. Use these June scores as the benchmark
for the separate September evaluation below.

### Review rating baseline

With the frozen snapshots in place, run `make verify` and then
`python -m src.baseline`. The pipeline pools usable comments by listing,
fits TF-IDF and class-weighted logistic regression on June, and evaluates
on listings first seen in September. It also reports a majority-class
reference and compares the text baseline with a model that adds June-median
price imputation and a missing-price indicator. The positive class is an
overall rating strictly below 4.5 out of 5 by default. See the [preliminary report](reports/baseline.md)
for cohort exclusions, the missingness argument, and evaluation results.

### Final report

`make report` writes `results/metrics.json` and figures 13–14 (via `make results`), then
fills `reports/final_report.template.md` with those numbers to produce
`reports/final_report.md` and `reports/final_report.pdf`. Edit the template, never the
generated Markdown. `make all` runs data, audit, tests, EDA, results and report in order.

### Rating sensitivity analysis

Set `LOW_RATING` for each run to change which listings count as low.
A rating equal to the cutoff stays in the high group. Choose a cutoff
above 1 and at most 5 that leaves both classes in each eligible cohort.

```bash
for cutoff in 4.0 4.5 4.7; do
    LOW_RATING="$cutoff" python -m src.baseline
done
```

Compare low-rating counts, precision, recall and F1 across runs. Each run
relabels both cohorts and retrains the models with the same data split.
This tests how conclusions depend on the definition of a low rating.
The model's probability threshold stays fixed.

Run `LOW_RATING=4.7 python -m src.eda` to regenerate figures and the JSON
summary at the same cutoff. This overwrites the previous EDA outputs.
The Markdown reports describe the original 4.5 run.

## Data attribution

Data from [Inside Airbnb](https://insideairbnb.com), Boston snapshots of 2026-06-15 and 2026-09-19,
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Workflow

All changes to the default branch go through reviewed pull requests.
