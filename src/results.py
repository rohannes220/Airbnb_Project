"""Compute every number and figure used in reports/final_report.md.

Writes results/metrics.json and reports/figures/13_precision_recall.png and
14_top_terms.png. The models, features and 4.5 cutoff are the locked
configuration from src/baseline.py; nothing here is tuned on September.

Build-only diagnostics (review-count shortcut, host-grouped folds) use June
data alone. The September evaluation recomputes the single locked run, which
is deterministic for a fixed scikit-learn version.
"""

import json
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from . import baseline, quality

RESULTS = Path("results/metrics.json")
FIGURES = Path("reports/figures")
SEED = 5110
BOOTSTRAP_REPS = 2000
LOCKED_COMMIT = "aa08bd095098cb4463d25770574b6e2f371b3e73"
METRICS = ("average_precision", "balanced_accuracy", "low_rating_recall", "precision", "f1")


def review_count_classifier():
    """Shortcut baseline: log review count only, same classifier as the text model."""
    return make_pipeline(
        FunctionTransformer(lambda frame: np.log1p(frame[["number_of_reviews"]].to_numpy(float))),
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=1000),
    )


MODELS = {
    "majority": lambda: DummyClassifier(strategy="most_frequent"),
    "review_count": review_count_classifier,
    "text": baseline.review_classifier,
    "text_price": lambda: baseline.review_classifier(include_price=True),
}


def cross_validate(rows, labels, splits, factory):
    folds, out_of_fold = [], np.zeros(len(rows))
    for train, valid in splits:
        model = factory()
        folds.append(baseline.evaluate(model, rows.iloc[train], rows.iloc[valid],
                                       labels.iloc[train], labels.iloc[valid]))
        out_of_fold[valid] = model.predict_proba(rows.iloc[valid])[:, 1]
    summary = {key: float(np.mean([fold[key] for fold in folds])) for key in METRICS}
    summary["fold_sd"] = {key: float(np.std([fold[key] for fold in folds], ddof=1)) for key in METRICS}
    return summary, out_of_fold


def bootstrap(labels, probabilities, predictions):
    """Percentile intervals from resampling September listings with replacement."""
    rng = np.random.default_rng(SEED)
    y = labels.to_numpy()
    draws = {"text_ap": [], "text_recall": [], "text_precision": [], "price_minus_text_ap": []}
    for _ in range(BOOTSTRAP_REPS):
        index = rng.integers(0, len(y), len(y))
        sample = y[index]
        if sample.sum() == 0:
            continue
        ap_text = average_precision_score(sample, probabilities["text"][index])
        ap_price = average_precision_score(sample, probabilities["text_price"][index])
        flagged = predictions["text"][index]
        draws["text_ap"].append(ap_text)
        draws["text_recall"].append(flagged[sample].mean())
        draws["text_precision"].append(sample[flagged].mean() if flagged.any() else 0.0)
        draws["price_minus_text_ap"].append(ap_price - ap_text)
    return {key: [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]
            for key, values in draws.items()}


def top_terms(rows, labels, count=15):
    model = baseline.review_classifier().fit(rows, labels)
    vectorizer = model[0].named_transformers_["text"]
    coefficients = model[-1].coef_[0]
    terms = vectorizer.get_feature_names_out()
    order = np.argsort(coefficients)
    pick = lambda idx: [{"term": str(terms[i]), "coefficient": float(coefficients[i])} for i in idx]
    return {"low": pick(order[::-1][:count]), "high": pick(order[:count]),
            "vocabulary": int(len(terms))}


def plot_precision_recall(june_labels, june_scores, sept_labels, sept_scores):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    panels = ((axes[0], "June build (out-of-fold)", june_labels, june_scores),
              (axes[1], "September test (new listings)", sept_labels, sept_scores))
    for ax, title, labels, scores in panels:
        for key, label, color in (("text", "Review text", "#1f5f8b"),
                                  ("text_price", "Review text + price", "#d9822b")):
            precision, recall, _ = precision_recall_curve(labels, scores[key])
            ap = average_precision_score(labels, scores[key])
            kind = "pooled AP" if title.startswith("June") else "AP"
            ax.step(recall, precision, where="post", color=color, label=f"{label} ({kind} {ap:.3f})")
        ax.axhline(labels.mean(), color="grey", linestyle="--", linewidth=1,
                   label=f"Share of low-rated listings ({labels.mean():.1%})")
        ax.set_title(title)
        ax.set_xlabel("Share of low-rated listings caught (recall)")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.02)
        ax.legend(loc="lower left", fontsize=8, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Share of flags that are low-rated (precision)")
    fig.tight_layout()
    fig.savefig(FIGURES / "13_precision_recall.png", dpi=150)
    plt.close(fig)


def plot_top_terms(terms):
    fig, ax = plt.subplots(figsize=(8, 6))
    entries = terms["low"][::-1] + terms["high"]
    entries = sorted(entries, key=lambda item: item["coefficient"])
    colors = ["#b03a2e" if item["coefficient"] > 0 else "#1f5f8b" for item in entries]
    ax.barh([item["term"] for item in entries], [item["coefficient"] for item in entries], color=colors)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("Model weight (right: pushes toward a low rating; left: toward a high rating)")
    ax.set_title("Strongest review words in the locked text model (fit on all June listings)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURES / "14_top_terms.png", dpi=150)
    plt.close(fig)


def errors_by_review_count(test, labels, flags):
    """Where the locked text model's September mistakes fall, by listing review count."""
    bands = {"1-4": (1, 4), "5-19": (5, 19), "20+": (20, float("inf"))}
    reviews = test["number_of_reviews"]
    out = {}
    for band, (low, high) in bands.items():
        mask = reviews.between(low, high).to_numpy()
        y, f = labels.to_numpy()[mask], flags[mask]
        out[band] = {"listings": int(mask.sum()), "low_rated": int(y.sum()),
                     "flags": int(f.sum()), "false_alarms": int((f & ~y).sum()),
                     "missed": int((~f & y).sum())}
    return out


def audit_counts():
    counts = {}
    for snapshot in ("build", "test"):
        profile = quality.profile(snapshot)[0]
        counts[snapshot] = {key: int(value) for key, value in profile.items()}
    return counts


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main():
    if baseline.LOW_RATING != 4.5:
        raise ValueError("The report uses the locked cutoff LOW_RATING=4.5")
    FIGURES.mkdir(parents=True, exist_ok=True)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    build_raw, test_raw = baseline.load_cohorts()
    build, test = map(baseline.eligible, (build_raw, test_raw))
    for frame in (build, test):
        frame["number_of_reviews"] = frame["number_of_reviews"].astype(float)
    labels, test_labels = build["low_rating"], test["low_rating"]

    print("June cross-validation (stratified, seed 5110)...")
    splits = list(StratifiedKFold(5, shuffle=True, random_state=SEED).split(build, labels))
    june, june_scores = {}, {}
    for name, factory in MODELS.items():
        june[name], june_scores[name] = cross_validate(build, labels, splits, factory)

    print("June cross-validation grouped by host...")
    grouped_splits = list(StratifiedGroupKFold(5, shuffle=True, random_state=SEED)
                          .split(build, labels, groups=build["host_id"]))
    host_grouped = {name: cross_validate(build, labels, grouped_splits, MODELS[name])[0]
                    for name in ("majority", "text")}

    print("September evaluation of the locked models...")
    september, sept_scores, sept_flags = {}, {}, {}
    for name in ("majority", "text", "text_price"):
        model = MODELS[name]()
        september[name] = baseline.evaluate(model, build, test, labels, test_labels)
        sept_scores[name] = model.predict_proba(test)[:, 1]
        sept_flags[name] = model.predict(test).astype(bool)

    print("Bootstrap intervals and top terms...")
    intervals = bootstrap(test_labels, sept_scores, sept_flags)
    terms = top_terms(build, labels)
    plot_precision_recall(labels, june_scores, test_labels, sept_scores)
    plot_top_terms(terms)

    metrics = {
        "run": {"commit": git_head(), "locked_model_commit": LOCKED_COMMIT,
                "scikit_learn": sklearn.__version__, "seed": SEED,
                "bootstrap_reps": BOOTSTRAP_REPS, "low_rating_cutoff": baseline.LOW_RATING},
        "cohorts": {"build": baseline.describe_cohort(build_raw, build),
                    "test": baseline.describe_cohort(test_raw, test)},
        "price_median": float(build["price"].median()),
        "hosts": {"build_eligible": int(build["host_id"].nunique())},
        "june_cv": june,
        "june_cv_host_grouped": host_grouped,
        "september": september,
        "september_intervals": intervals,
        "september_errors_by_reviews": errors_by_review_count(test, test_labels, sept_flags["text"]),
        "top_terms": terms,
        "audit": audit_counts(),
    }
    RESULTS.write_text(json.dumps(metrics, indent=2))
    print(f"Wrote {RESULTS}")


if __name__ == "__main__":
    main()
