"""Reconstruct June validation for comparison with the archived September results."""

from statistics import mean

from sklearn.dummy import DummyClassifier
from sklearn.model_selection import StratifiedKFold

from . import baseline


def main():
    if baseline.LOW_RATING != 4.5:
        raise ValueError("The archived September comparison requires LOW_RATING=4.5")
    listings = baseline.load_listings("build")
    text, _ = baseline.load_reviews("build", set(listings.index))
    rows = baseline.eligible(listings.assign(text=listings.index.map(text)))
    labels = rows["low_rating"]
    print(f"June listings: {len(rows)}, low: {labels.sum()}")
    folds = list(StratifiedKFold(5, shuffle=True, random_state=5110).split(rows, labels))
    metrics = ("average_precision", "balanced_accuracy", "low_rating_recall", "precision", "f1")
    print("Model | " + " | ".join(metrics))
    for name, factory in (
        ("Majority", lambda: DummyClassifier(strategy="most_frequent")),
        ("Text", baseline.review_classifier),
        ("Text + price", lambda: baseline.review_classifier(include_price=True)),
    ):
        scores = [
            baseline.evaluate(factory(), rows.iloc[train], rows.iloc[valid],
                              labels.iloc[train], labels.iloc[valid])
            for train, valid in folds
        ]
        print(name + " | " + " | ".join(
            f"{mean(score[key] for score in scores):.3f}" for key in metrics
        ))


if __name__ == "__main__":
    main()
