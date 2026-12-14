import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer

from .config import LOW_RATING
from .load import parse_price
from .quality import NULL_LIKE, RAW_DIR, SNAPSHOT_DATES, TEXT_MARKERS

FIGURES = Path("reports/figures")
SUMMARY = Path("reports/eda_summary.json")
CUTOFFS = sorted({4.0, 4.5, 4.7, LOW_RATING})
LOW_LABEL = f"Low (<{LOW_RATING})"
HIGH_LABEL = f"High (>={LOW_RATING})"
SUBSCORES = ("accuracy", "cleanliness", "checkin", "communication", "location", "value")
LOW_COLOR = "#c0392b"
HIGH_COLOR = "#2c7fb8"
GRAY = "#8c8c8c"
WORD = re.compile(r"[a-z']+")


def load_listings(snapshot):
    rows = pd.read_csv(RAW_DIR / snapshot / "listings.csv.gz", low_memory=False)
    rows["rating"] = pd.to_numeric(rows["review_scores_rating"], errors="coerce")
    rows["price_value"] = rows["price"].astype("string").map(
        lambda value: parse_price(value) if isinstance(value, str) else None
    ).astype(float)
    rows["superhost"] = rows["host_is_superhost"].map({"t": "Superhost", "f": "Not superhost"})
    rows["group"] = np.select(
        [rows["rating"].isna(), rows["rating"] < LOW_RATING],
        ["No rating", LOW_LABEL],
        HIGH_LABEL,
    )
    return rows


def load_reviews(snapshot, listing_ids):
    rows = pd.read_csv(RAW_DIR / snapshot / "reviews.csv.gz", dtype={"comments": "string"})
    rows = rows.loc[rows["id"].map(rows["id"].value_counts()) == 1]
    rows = rows.loc[rows["listing_id"].isin(listing_ids)]
    rows = rows.loc[rows["date"].notna() & (rows["date"] <= SNAPSHOT_DATES[snapshot])]
    text = rows["comments"].fillna("").str.replace(TEXT_MARKERS["HTML line break"], " ", regex=True)
    rows = rows.assign(text=text.str.strip())
    rows = rows.loc[(rows["text"] != "") & ~rows["text"].str.casefold().isin(NULL_LIKE)].copy()
    rows["words"] = rows["text"].str.count(r"\S+")
    rows["year"] = rows["date"].str[:4].astype(int)
    rows["english"] = rows["text"].map(looks_english)
    return rows


def looks_english(text):
    tokens = WORD.findall(text.lower())
    if len(tokens) < 4:
        return not re.search(r"[^\x00-\x7f]", text)
    return sum(token in ENGLISH_STOP_WORDS for token in tokens) / len(tokens) >= 0.2


def save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURES / f"{name}.png", dpi=150)
    plt.close(fig)


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5")
    ax.set_axisbelow(True)


def rating_distribution(listings, summary):
    rated = listings["rating"].dropna()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bins = np.arange(1, 5.05, 0.05)
    ax.hist(rated[rated >= LOW_RATING], bins=bins, color=HIGH_COLOR, label=HIGH_LABEL)
    ax.hist(rated[rated < LOW_RATING], bins=bins, color=LOW_COLOR, label=LOW_LABEL)
    ax.axvline(LOW_RATING, color="black", linestyle="--", linewidth=1)
    ax.set(xlabel="Overall rating", ylabel="Listings", title="Overall rating, June 2026 listings")
    ax.legend(frameon=False)
    style(ax)
    save(fig, "01_rating_distribution")
    summary["rated_listings"] = int(rated.size)
    summary["unrated_listings"] = int(listings["rating"].isna().sum())
    summary["rating_median"] = float(rated.median())
    summary["rating_mean"] = float(rated.mean())
    summary["share_rating_5"] = float((rated == 5).mean())
    summary["share_at_least_4_8"] = float((rated >= 4.8).mean())
    summary["low_listings"] = int((rated < LOW_RATING).sum())
    summary["low_share"] = float((rated < LOW_RATING).mean())


def cutoff_sensitivity(build, test, summary):
    table = []
    for cutoff in CUTOFFS:
        row = {"cutoff": cutoff}
        for name, listings in (("june", build), ("september", test)):
            rated = listings["rating"].dropna()
            row[f"{name}_low"] = int((rated < cutoff).sum())
            row[f"{name}_share"] = float((rated < cutoff).mean())
        table.append(row)
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(CUTOFFS))
    ax.bar(x - 0.2, [row["june_share"] * 100 for row in table], 0.4, color=HIGH_COLOR, label="June")
    ax.bar(x + 0.2, [row["september_share"] * 100 for row in table], 0.4, color=GRAY, label="September")
    ax.set_xticks(x, [f"< {cutoff}" for cutoff in CUTOFFS])
    ax.set(xlabel="Low-rating cutoff", ylabel="% of rated listings labelled low",
           title="How many listings count as low at each cutoff")
    ax.legend(frameon=False)
    style(ax)
    save(fig, "02_cutoff_sensitivity")
    summary["cutoffs"] = table


def review_volume(listings, reviews, summary):
    per_listing = reviews.groupby("listing_id").agg(reviews=("id", "size"), words=("words", "median"))
    rated = listings.loc[listings["rating"].notna()].set_index("id")
    joined = rated.join(per_listing, how="inner")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    groups = [LOW_LABEL, HIGH_LABEL]
    colors = [LOW_COLOR, HIGH_COLOR]
    data = [np.log10(joined.loc[joined["group"] == group, "reviews"]) for group in groups]
    parts = axes[0].boxplot(data, tick_labels=groups, patch_artist=True, showfliers=False)
    for patch, color in zip(parts["boxes"], colors):
        patch.set(facecolor=color, alpha=0.7)
    axes[0].set_yticks([0, 1, 2, 3], ["1", "10", "100", "1,000"])
    axes[0].set(ylabel="Reviews per listing (log scale)", title="Number of reviews")
    data = [joined.loc[joined["group"] == group, "words"] for group in groups]
    parts = axes[1].boxplot(data, tick_labels=groups, patch_artist=True, showfliers=False)
    for patch, color in zip(parts["boxes"], colors):
        patch.set(facecolor=color, alpha=0.7)
    axes[1].set(ylabel="Median words per review", title="Review length")
    for ax in axes:
        style(ax)
    save(fig, "03_review_volume_length")
    summary["reviews_kept"] = int(len(reviews))
    summary["reviews_per_listing_median"] = float(per_listing["reviews"].median())
    summary["reviews_per_listing_max"] = int(per_listing["reviews"].max())
    summary["words_per_review_median"] = float(reviews["words"].median())
    for group in groups:
        subset = joined.loc[joined["group"] == group]
        key = "low" if group.startswith("Low") else "high"
        summary[f"{key}_reviews_median"] = float(subset["reviews"].median())
        summary[f"{key}_words_median"] = float(subset["words"].median())
        summary[f"{key}_share_under_5_reviews"] = float((subset["reviews"] < 5).mean())
    summary["low_share_by_review_count"] = {
        label: float(part["rating"].lt(LOW_RATING).mean())
        for label, part in joined.groupby(
            pd.cut(joined["reviews"], [0, 4, 19, 99, np.inf], labels=["1-4", "5-19", "20-99", "100+"]),
            observed=True,
        )
    }
    summary["listings_by_review_count"] = {
        label: int(size)
        for label, size in joined.groupby(
            pd.cut(joined["reviews"], [0, 4, 19, 99, np.inf], labels=["1-4", "5-19", "20-99", "100+"]),
            observed=True,
        ).size().items()
    }
    return joined


def distinctive_words(listings, reviews, summary):
    rated = listings.loc[listings["rating"].notna()].set_index("id")
    text = reviews.groupby("listing_id")["text"].apply(" ".join)
    documents = rated.join(text.rename("pooled"), how="inner")
    vectorizer = CountVectorizer(stop_words="english", binary=True, min_df=25,
                                 token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b")
    matrix = vectorizer.fit_transform(documents["pooled"])
    low = (documents["rating"] < LOW_RATING).to_numpy()
    low_rate = (np.asarray(matrix[low].sum(axis=0)).ravel() + 1) / (low.sum() + 2)
    high_rate = (np.asarray(matrix[~low].sum(axis=0)).ravel() + 1) / ((~low).sum() + 2)
    ratio = np.log2(low_rate / high_rate)
    words = vectorizer.get_feature_names_out()
    order = np.argsort(ratio)
    top_low = order[::-1][:15]
    top_high = order[:15]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.5))
    for ax, index, color, title in (
        (axes[0], top_low, LOW_COLOR, "More common in low-rated listings"),
        (axes[1], top_high, HIGH_COLOR, "More common in high-rated listings"),
    ):
        ax.barh(words[index][::-1], np.abs(ratio[index])[::-1], color=color)
        ax.set(xlabel="How many times more likely (log2)", title=title)
        ax.spines[["top", "right"]].set_visible(False)
    save(fig, "04_distinctive_words")
    summary["distinctive_low"] = [
        {"word": words[i], "low_pct": float(low_rate[i]), "high_pct": float(high_rate[i])} for i in top_low
    ]
    summary["distinctive_high"] = [
        {"word": words[i], "low_pct": float(low_rate[i]), "high_pct": float(high_rate[i])} for i in top_high
    ]


def low_share_bar(ax, table, title, overall):
    ax.barh(table.index[::-1], table["low_share"][::-1] * 100, color=LOW_COLOR)
    for y, (count, share) in enumerate(zip(table["listings"][::-1], table["low_share"][::-1] * 100)):
        ax.text(share + 0.5, y, f"n={count}", va="center", fontsize=8, color="#555555")
    ax.axvline(overall * 100, color="black", linestyle="--", linewidth=1)
    ax.set(xlabel=f"% of rated listings below {LOW_RATING}", title=title)
    ax.spines[["top", "right"]].set_visible(False)


def group_table(rated, column, minimum=1):
    table = rated.groupby(column).agg(listings=("rating", "size"),
                                      low_share=("rating", lambda s: (s < LOW_RATING).mean()))
    return table.loc[table["listings"] >= minimum].sort_values("low_share", ascending=False)


def listing_context(listings, summary):
    rated = listings.loc[listings["rating"].notna()].copy()
    overall = (rated["rating"] < LOW_RATING).mean()
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
    room = group_table(rated, "room_type")
    low_share_bar(axes[0], room, "Room type", overall)
    superhost = group_table(rated, "superhost")
    low_share_bar(axes[1], superhost, "Superhost status", overall)
    save(fig, "05_room_type_superhost")
    neighbourhood = group_table(rated, "neighbourhood_cleansed", minimum=30)
    fig, ax = plt.subplots(figsize=(8, 7))
    low_share_bar(ax, neighbourhood, "Neighbourhoods with at least 30 rated listings", overall)
    save(fig, "06_neighbourhood")
    priced = rated.loc[rated["price_value"].notna()].copy()
    priced["price_band"] = pd.qcut(priced["price_value"], 5)
    price = group_table(priced, "price_band")
    price = price.sort_index()
    price.index = [f"\\${band.left:,.0f}-\\${band.right:,.0f}" for band in price.index]
    fig, ax = plt.subplots(figsize=(8, 4))
    low_share_bar(ax, price.iloc[::-1], "Nightly price (fifths of priced listings)", overall)
    save(fig, "07_price")
    summary["overall_low_share"] = float(overall)
    summary["room_type"] = room.reset_index().to_dict("records")
    summary["superhost"] = superhost.reset_index().to_dict("records")
    summary["neighbourhood"] = neighbourhood.reset_index().to_dict("records")
    summary["price_band"] = price.reset_index().rename(columns={"index": "band"}).to_dict("records")
    summary["rated_missing_price"] = int(rated["price_value"].isna().sum())
    summary["price_median_low"] = float(priced.loc[priced["rating"] < LOW_RATING, "price_value"].median())
    summary["price_median_high"] = float(priced.loc[priced["rating"] >= LOW_RATING, "price_value"].median())


def subscores(listings, summary):
    rated = listings.loc[listings["rating"].notna()]
    columns = [f"review_scores_{name}" for name in SUBSCORES]
    values = rated[columns].apply(pd.to_numeric, errors="coerce")
    correlation = values.corrwith(rated["rating"], method="spearman").sort_values()
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh([name.replace("review_scores_", "") for name in correlation.index], correlation, color=HIGH_COLOR)
    ax.set(xlabel="Spearman correlation with overall rating", xlim=(0, 1),
           title="Which sub-score moves with the overall rating")
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "08_subscores")
    low = rated["rating"] < LOW_RATING
    summary["subscore_correlation"] = {
        name.replace("review_scores_", ""): float(value) for name, value in correlation.items()
    }
    summary["subscore_means"] = {
        name.replace("review_scores_", ""): {
            "low": float(values.loc[low, name].mean()), "high": float(values.loc[~low, name].mean())
        }
        for name in columns
    }


def review_dates(reviews, summary):
    counts = reviews["year"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(counts.index.astype(str), counts.values, color=HIGH_COLOR)
    ax.set(xlabel="Year of review", ylabel="Reviews", title="When June-snapshot reviews were written")
    ax.tick_params(axis="x", rotation=45)
    style(ax)
    save(fig, "09_review_years")
    summary["reviews_by_year"] = {str(year): int(count) for year, count in counts.items()}
    summary["share_reviews_since_2024"] = float((reviews["year"] >= 2024).mean())
    summary["share_reviews_before_2020"] = float((reviews["year"] < 2020).mean())


def language(listings, reviews, summary):
    rated = listings.loc[listings["rating"].notna(), ["id", "group"]]
    joined = reviews.merge(rated, left_on="listing_id", right_on="id", how="inner")
    shares = 1 - joined.groupby("group")["english"].mean()
    per_listing = joined.groupby("listing_id")["english"].mean()
    summary["non_english_share"] = float(1 - reviews["english"].mean())
    summary["non_english_reviews"] = int((~reviews["english"]).sum())
    summary["non_english_share_by_group"] = {group: float(value) for group, value in shares.items()}
    summary["listings_mostly_non_english"] = int((per_listing < 0.5).sum())


def hosts(listings, summary):
    rated = listings.loc[listings["rating"].notna()]
    low = rated.loc[rated["rating"] < LOW_RATING]
    top = low.groupby("host_id").agg(low_listings=("id", "size"), name=("host_name", "first"))
    top = top.sort_values("low_listings", ascending=False).head(10)
    totals = rated.groupby("host_id").size()
    top["rated_listings"] = totals.reindex(top.index)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    labels = [f"Host {rank}" for rank in range(1, len(top) + 1)]
    ax.barh(labels[::-1], top["rated_listings"][::-1], color="#d9d9d9", label="All rated listings")
    ax.barh(labels[::-1], top["low_listings"][::-1], color=LOW_COLOR, label="Low-rated listings")
    ax.set(xlabel="Listings", title="Hosts with the most low-rated listings")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "10_hosts")
    summary["low_listings_top_host"] = int(top["low_listings"].iloc[0])
    summary["low_share_top_host"] = float(top["low_listings"].iloc[0] / len(low))
    summary["low_share_top5_hosts"] = float(top["low_listings"].head(5).sum() / len(low))
    summary["low_share_top10_hosts"] = float(top["low_listings"].sum() / len(low))
    summary["top_hosts"] = top.reset_index()[["low_listings", "rated_listings"]].to_dict("records")
    summary["hosts_with_10plus_listings_share"] = float(
        (rated["host_id"].map(totals) >= 10).mean()
    )


def missing_ratings(listings, reviews, summary):
    review_counts = reviews.groupby("listing_id").size()
    listings = listings.assign(kept_reviews=listings["id"].map(review_counts).fillna(0))
    rated = listings["rating"].notna()
    comparison = {}
    for label, mask in (("rated", rated), ("unrated", ~rated)):
        part = listings.loc[mask]
        comparison[label] = {
            "listings": int(mask.sum()),
            "number_of_reviews_median": float(part["number_of_reviews"].median()),
            "zero_reviews_share": float((part["number_of_reviews"] == 0).mean()),
            "has_review_text_share": float((part["kept_reviews"] > 0).mean()),
            "price_missing_share": float(part["price_value"].isna().mean()),
            "price_median": float(part["price_value"].median()),
            "entire_home_share": float((part["room_type"] == "Entire home/apt").mean()),
            "superhost_share": float((part["host_is_superhost"] == "t").mean()),
        }
    fig, ax = plt.subplots(figsize=(8, 4))
    metrics = ["zero_reviews_share", "price_missing_share", "entire_home_share", "superhost_share"]
    labels = ["No reviews", "Missing price", "Entire home", "Superhost"]
    x = np.arange(len(metrics))
    ax.bar(x - 0.2, [comparison["rated"][m] * 100 for m in metrics], 0.4, color=HIGH_COLOR, label="Rated")
    ax.bar(x + 0.2, [comparison["unrated"][m] * 100 for m in metrics], 0.4, color=GRAY, label="No rating")
    ax.set_xticks(x, labels)
    ax.set(ylabel="% of listings", title="Listings with and without a rating")
    ax.legend(frameon=False)
    style(ax)
    save(fig, "11_missing_ratings")
    summary["missing_rating_comparison"] = comparison


def june_vs_september(build, test, build_reviews, test_reviews, summary):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    bins = np.arange(1, 5.05, 0.05)
    for listings, color, label in ((build, HIGH_COLOR, "June"), (test, GRAY, "September")):
        rated = listings["rating"].dropna()
        axes[0].hist(rated, bins=bins, color=color, alpha=0.6, density=True, label=label)
    axes[0].axvline(LOW_RATING, color="black", linestyle="--", linewidth=1)
    axes[0].set(xlabel="Overall rating", ylabel="Density", title="Rating distribution")
    axes[0].legend(frameon=False)
    for reviews, color, label in ((build_reviews, HIGH_COLOR, "June"), (test_reviews, GRAY, "September")):
        axes[1].hist(reviews["words"].clip(upper=300), bins=60, color=color, alpha=0.6, density=True, label=label)
    axes[1].set(xlabel="Words per review (capped at 300)", ylabel="Density", title="Review length")
    axes[1].legend(frameon=False)
    for ax in axes:
        style(ax)
    save(fig, "12_june_vs_september")
    shared = set(build["id"]) & set(test["id"])
    both = build.set_index("id").loc[list(shared), "rating"].to_frame("june").join(
        test.set_index("id")["rating"].rename("september")
    ).dropna()
    new_test = test.loc[~test["id"].isin(build["id"])]
    summary["september"] = {
        "listings": int(len(test)),
        "rated": int(test["rating"].notna().sum()),
        "low_share": float((test["rating"].dropna() < LOW_RATING).mean()),
        "rating_median": float(test["rating"].median()),
        "reviews_kept": int(len(test_reviews)),
        "words_per_review_median": float(test_reviews["words"].median()),
        "listings_in_both": int(len(shared)),
        "new_listings": int(len(new_test)),
        "new_listings_rated": int(new_test["rating"].notna().sum()),
        "new_listings_low_share": float((new_test["rating"].dropna() < LOW_RATING).mean()),
        "shared_rated_both": int(len(both)),
        "shared_label_changed": int(((both["june"] < LOW_RATING) != (both["september"] < LOW_RATING)).sum()),
    }


def main():
    build = load_listings("build")
    test = load_listings("test")
    build_reviews = load_reviews("build", set(build["id"]))
    test_reviews = load_reviews("test", set(test["id"]))
    summary = {"low_rating_threshold": LOW_RATING, "listings": int(len(build))}
    rating_distribution(build, summary)
    cutoff_sensitivity(build, test, summary)
    review_volume(build, build_reviews, summary)
    distinctive_words(build, build_reviews, summary)
    listing_context(build, summary)
    subscores(build, summary)
    review_dates(build_reviews, summary)
    language(build, build_reviews, summary)
    hosts(build, summary)
    missing_ratings(build, build_reviews, summary)
    june_vs_september(build, test, build_reviews, test_reviews, summary)
    SUMMARY.write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
