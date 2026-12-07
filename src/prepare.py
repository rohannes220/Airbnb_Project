import pandas as pd

SNAPSHOTS = {"build": "2026-06-15", "test": "2026-09-19"}
LOW_RATING = 4.5
NUMERIC = ["price", "bedrooms", "accommodates"]
FAKE = {"na", "n/a", "null", "none", "nan", "unknown", "not available", "-"}


# Cleans the reviews, joins each listing's reviews into one text, drops listings with no rating or no text, and adds the low-rated label.
# Returns the listings table for the model and a report counting what was missing, which is the evidence for the missingness argument.
def build_listings(snapshot):
    folder = f"data/raw/{snapshot}"
    listings = pd.read_csv(f"{folder}/listings.csv.gz", low_memory=False, usecols=[
        "id", "review_scores_rating", "number_of_reviews", "availability_365", *NUMERIC])
    listings["price"] = pd.to_numeric(listings["price"].str.replace(r"[$,]", "", regex=True))

    reviews = pd.read_csv(f"{folder}/reviews.csv.gz", usecols=["id", "listing_id", "date", "comments"])
    reviews["comments"] = reviews["comments"].str.replace(r"<br\s*/?>", " ", regex=True).str.strip()
    reviews = reviews[
        (reviews["date"] <= SNAPSHOTS[snapshot])
        & reviews["listing_id"].isin(listings["id"])
        & reviews["comments"].notna()
        & ~reviews["comments"].str.lower().isin(FAKE | {""})
        & (reviews.groupby("id")["listing_id"].transform("nunique") == 1)
    ].drop_duplicates("id")

    text = reviews.groupby("listing_id")["comments"].apply(" ".join).rename("text")
    listings = listings.join(text, on="id")

    no_rating = listings["review_scores_rating"].isna()
    report = {
        "no rating": no_rating.sum(),
        "no rating with 0 reviews": (no_rating & (listings["number_of_reviews"] == 0)).sum(),
    }
    listings = listings[~no_rating].dropna(subset=["text"]).copy()
    listings["low"] = (listings["review_scores_rating"] < LOW_RATING).astype(int)

    no_price = listings["price"].isna()
    report["price missing"] = no_price.sum()
    report["bedrooms missing"] = listings["bedrooms"].isna().sum()
    report["no price and not bookable"] = (no_price & (listings["availability_365"] == 0)).sum()
    report["kept"] = len(listings)
    return listings, report


# Runs only when you type `python -m src.prepare`, not when another file imports build_listings.
# Prints the missingness report for the June and September snapshots, one count per line.
if __name__ == "__main__":
    for snapshot in SNAPSHOTS:
        print(f"== {snapshot} ==")
        for name, value in build_listings(snapshot)[1].items():
            print(f"  {name}: {value}")
