"""Train on June review text and evaluate on listings first seen in September."""

from collections import Counter, defaultdict
import json

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, balanced_accuracy_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .load import parse_price
from .quality import NULL_LIKE, SNAPSHOT_DATES, TEXT_MARKERS, read_rows

LOW_RATING = 4.5


def load_listings(snapshot):
    rows = pd.DataFrame(read_rows(snapshot, "listings")).set_index("id", verify_integrity=True)
    rows["rating"] = pd.to_numeric(rows["review_scores_rating"], errors="coerce")
    rows["price"] = rows["price"].map(parse_price).astype(float)
    rows["price"] = rows["price"].where(rows["price"].between(0, float("inf"), inclusive="neither"))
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


def review_classifier(include_price=False):
    transformers = [
        ("text", TfidfVectorizer(min_df=2, max_features=30_000, sublinear_tf=True), "text"),
    ]
    if include_price:
        price = make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
            StandardScaler(),
        )
        transformers.append(("price", price, ["price"]))
    features = ColumnTransformer(transformers, sparse_threshold=1.0)
    return make_pipeline(features, LogisticRegression(class_weight="balanced", max_iter=1000))


def describe_cohort(raw, rows):
    valid_rating = raw["rating"].between(1, 5)
    return {
        "candidate_listings": len(raw),
        "missing_or_invalid_rating": int((~valid_rating).sum()),
        "rated_without_usable_text": int((valid_rating & raw["text"].isna()).sum()),
        "listings": len(rows),
        "low_ratings": int(rows["low_rating"].sum()),
        "price_missing": int(rows["price"].isna().sum()),
        "low_ratings_with_missing_price": int(rows.loc[rows["price"].isna(), "low_rating"].sum()),
    }


def main():
    build_raw, test_raw = load_cohorts()
    build, test = map(eligible, (build_raw, test_raw))
    results = {
        "low_rating_threshold": LOW_RATING,
        "cohorts": {
            "build": describe_cohort(build_raw, build),
            "test": describe_cohort(test_raw, test),
        },
        "training_price_median": build["price"].median(),
        "models": {
            name: evaluate(model, build, test, build["low_rating"], test["low_rating"])
            for name, model in (
                ("majority", DummyClassifier(strategy="most_frequent")),
                ("review_text", review_classifier()),
                ("review_text_and_price", review_classifier(include_price=True)),
            )
        },
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
