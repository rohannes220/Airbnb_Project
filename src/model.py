import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline

from .imputation import fill_missing
from .prepare import build_listings

COLUMNS = ["text", "price", "bedrooms", "accommodates"]
NUMBERS = ["price", "bedrooms", "accommodates"]


# Builds the model: TF-IDF turns the review text into word scores and fill_missing imputes price, bedrooms and accommodates.
# Logistic regression then uses all of them to predict low-rated, with class_weight="balanced" so the rare low listings count more.
def make_model():
    features = ColumnTransformer([
        ("words", TfidfVectorizer(stop_words="english", min_df=10, max_df=0.9,
                                  sublinear_tf=True), "text"),
        ("numbers", fill_missing(), NUMBERS),
    ])
    return Pipeline([
        ("features", features),
        ("model", LogisticRegression(class_weight="balanced", max_iter=2000)),
    ])


# Compares the predictions with the real answers and returns the six metrics.
# Precision, recall and F1 are measured on the low-rated class, because finding low listings is the goal.
def scores(y, predicted, probability):
    return {
        "accuracy": accuracy_score(y, predicted),
        "precision (low)": precision_score(y, predicted, zero_division=0),
        "recall (low)": recall_score(y, predicted, zero_division=0),
        "F1 (low)": f1_score(y, predicted, zero_division=0),
        "PR-AUC": average_precision_score(y, probability),
        "ROC-AUC": roc_auc_score(y, probability),
    }


# Trains the baseline and the model on June, then tests both on September listings that were not in June.
# Prints the results table, how many low-rated listings the model found, and the words that push most toward low and fine.
def main():
    train, _ = build_listings("build")
    september, _ = build_listings("test")
    test = september[~september["id"].isin(train["id"])]
    print(f"Train: {len(train)} June listings ({train['low'].sum()} low-rated)")
    print(f"Test:  {len(test)} September listings not in June ({test['low'].sum()} low-rated)")

    dummy = DummyClassifier(strategy="most_frequent").fit(train[COLUMNS], train["low"])
    model = make_model().fit(train[COLUMNS], train["low"])

    results = {}
    for name, fitted in (("Baseline (always 'not low')", dummy),
                         ("TF-IDF + logistic regression", model)):
        probability = fitted.predict_proba(test[COLUMNS])[:, 1]
        results[name] = scores(test["low"], fitted.predict(test[COLUMNS]), probability)
    print("\n== Test results (September, unseen listings) ==")
    print(pd.DataFrame(results).T.round(3).to_string())

    _, false_alarms, missed, found = confusion_matrix(
        test["low"], model.predict(test[COLUMNS])).ravel()
    print(f"\nModel found {found} of {found + missed} low-rated listings; "
          f"{false_alarms} fine listings were flagged as low.")

    words = model.named_steps["features"].named_transformers_["words"].get_feature_names_out()
    weights = pd.Series(model.named_steps["model"].coef_[0][:len(words)], index=words)
    print("\nWords pushing toward LOW: ", ", ".join(weights.nlargest(15).index))
    print("Words pushing toward FINE:", ", ".join(weights.nsmallest(15).index))


if __name__ == "__main__":
    main()