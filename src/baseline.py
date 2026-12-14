"""Train on June review text and evaluate on listings first seen in September."""

from collections import Counter, defaultdict


import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, balanced_accuracy_score, recall_score, confusion_matrix, f1_score, precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from .config import LOW_RATING
from .load import parse_price
from .quality import NULL_LIKE, SNAPSHOT_DATES, TEXT_MARKERS, read_rows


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
    tn,fp,fn,tp = confusion_matrix(test_labels,predicted,labels=[False,True]).ravel()
    return {
        "average_precision": average_precision_score(test_labels, probability),
        "balanced_accuracy": balanced_accuracy_score(test_labels, predicted),
        "precision": precision_score(test_labels,predicted,zero_division=0),
        "low_rating_recall": recall_score(test_labels, predicted),
        "f1": f1_score(test_labels,predicted,zero_division=0),
        "confusion_matrix":{
            "true_positive": int(tp),
            "false_negative": int(fn),
            "false_positive": int(fp),
            "true_negative": int(tn),
        },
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
    cohorts = {"build": describe_cohort(build_raw, build), "test": describe_cohort(test_raw, test)}
    models = {
        name: evaluate(model, build, test, build["low_rating"], test["low_rating"])
        for name, model in (
            ("majority", DummyClassifier(strategy="most_frequent")),
            ("review_text", review_classifier()),
            ("review_text_and_price", review_classifier(include_price=True)),
        )
    }
    print(f"Low-rating threshold: {LOW_RATING}")
    print(f"Training price median: ${build['price'].median():,.2f}")

    print("\nCohorts (build / test)")
    for key in cohorts["build"]:
        print(f"  {key.replace('_', ' ')}: {cohorts['build'][key]:,} / {cohorts['test'][key]:,}")

    for name, scores in models.items():
        cm = scores["confusion_matrix"]
        print(f"\n{name}")
        print(f"  average precision: {scores['average_precision']:.3f}")
        print(f"  balanced accuracy: {scores['balanced_accuracy']:.3f}")
        print(f"  precision:         {scores['precision']:.3f}")
        print(f"  recall:            {scores['low_rating_recall']:.3f}")
        print(f"  F1:                {scores['f1']:.3f}")
        print(f"  confusion matrix:  caught(true_positive) {cm['true_positive']}, missed(false_negative) {cm['false_negative']}, "
              f"false alarms(false_positive) {cm['false_positive']}, correctly fine(true_negative) {cm['true_negative']}")

if __name__ == "__main__":
    main()
