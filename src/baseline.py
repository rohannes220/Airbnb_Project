"""Train on June review text and evaluate on listings first seen in September."""

from collections import Counter, defaultdict
import json

import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, balanced_accuracy_score, recall_score
from sklearn.pipeline import make_pipeline

from .quality import NULL_LIKE, SNAPSHOT_DATES, TEXT_MARKERS, read_rows

LOW_RATING = 4.5


def load_listings(snapshot):
    rows = pd.DataFrame(read_rows(snapshot, "listings")).set_index("id", verify_integrity=True)
    rows["rating"] = pd.to_numeric(rows["review_scores_rating"], errors="coerce")
    return rows


def load_reviews(snapshot, listing_ids, excluded_review_ids=()):
    rows = list(read_rows(snapshot, "reviews"))
    counts = Counter(row["id"] for row in rows)
    excluded = set(excluded_review_ids)
    documents = defaultdict(list)
    for row in rows:
        review_id = row["id"]
        listing_id = row["listing_id"]
        date = row["date"]
        if (listing_id not in listing_ids or counts[review_id] != 1
                or review_id in excluded or not date or date > SNAPSHOT_DATES[snapshot]):
            continue
        comment = TEXT_MARKERS["HTML line break"].sub(" ", row["comments"]).strip()
        if comment and comment.casefold() not in NULL_LIKE:
            documents[listing_id].append(comment)
    return {key: "\n".join(comments) for key, comments in documents.items()}, counts.keys()


def load_cohorts():
    build = load_listings("build")
    test = load_listings("test")
    test = test.loc[~test.index.isin(build.index)].copy()
    build_text, build_review_ids = load_reviews("build", set(build.index))
    test_text, _ = load_reviews("test", set(test.index), build_review_ids)
    return build.assign(text=build.index.map(build_text)), test.assign(text=test.index.map(test_text))


def eligible(rows):
    cohort = rows.loc[rows["rating"].between(1, 5) & rows["text"].notna()].copy()
    cohort["low_rating"] = cohort["rating"] < LOW_RATING
    if cohort["low_rating"].nunique() != 2:
        raise ValueError("Each eligible cohort must contain both rating classes.")
    return cohort


def evaluate(model, build_features, test_features, build_labels, test_labels):
    model.fit(build_features, build_labels)
    predicted = model.predict(test_features)
    probability = model.predict_proba(test_features)[:, 1]
    return {
        "average_precision": average_precision_score(test_labels, probability),
        "balanced_accuracy": balanced_accuracy_score(test_labels, predicted),
        "low_rating_recall": recall_score(test_labels, predicted),
    }


def main():
    build, test = map(eligible, load_cohorts())
    baseline = make_pipeline(
        TfidfVectorizer(min_df=2, max_features=30_000, sublinear_tf=True),
        LogisticRegression(class_weight="balanced", max_iter=1000),
    )
    results = {
        "low_rating_threshold": LOW_RATING,
        "cohorts": {
            name: {"listings": len(rows), "low_ratings": int(rows["low_rating"].sum())}
            for name, rows in (("build", build), ("test", test))
        },
        "models": {
            name: evaluate(model, build["text"], test["text"], build["low_rating"], test["low_rating"])
            for name, model in (
                ("majority", DummyClassifier(strategy="most_frequent")),
                ("review_text", baseline),
            )
        },
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
