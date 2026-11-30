"""Profile the original listings and review CSVs before SQLite can drop rows."""

import csv
import gzip
import math
import re
from collections import Counter
from pathlib import Path

from .load import parse_price

RAW_DIR = Path("data/raw")
SNAPSHOT_DATES = {"build": "2026-06-15", "test": "2026-09-19"}
NULL_LIKE = {"na", "n/a", "null", "none", "nan", "unknown", "not available", "-"}
LISTING_FIELDS = ("price", "review_scores_rating", "room_type", "neighbourhood_cleansed")
TEXT_MARKERS = {
    "Unicode replacement character": re.compile("\\ufffd"),
    "possible mojibake": re.compile(r"Ã[\u0080-\u00bf]|Â[\u0080-\u00bf]|â€|ðŸ|ï»¿"),
    "HTML line break": re.compile(r"<br\s*/?>", re.IGNORECASE),
}
PRICE_FORMAT = re.compile(r"\$(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\.[0-9]{2}")


def read_rows(snapshot, table):
    path = RAW_DIR / snapshot / f"{table}.csv.gz"
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


def profile_listing(row, counts):
    for field in LISTING_FIELDS:
        value = row[field].strip()
        if not value:
            counts[f"Blank {field}"] += 1
        elif value.casefold() in NULL_LIKE:
            counts[f"Sentinel {field}"] += 1

    price = row["price"].strip()
    if price:
        if not PRICE_FORMAT.fullmatch(price):
            counts["Nonblank price outside dollar format"] += 1
        if "," in price:
            counts["Prices with commas"] += 1
        try:
            number = parse_price(row["price"])
            if number is None:
                counts["Nonblank price parsed as NULL"] += 1
            elif not math.isfinite(number) or number < 0:
                counts["Negative or nonfinite parsed price"] += 1
            elif number == 0:
                counts["Zero parsed price"] += 1
        except ValueError:
            counts["Price parse failures"] += 1


def profile(snapshot):
    counts = Counter()
    counts.update(dict.fromkeys([
        *(f"{kind} {field}" for kind in ("Blank", "Sentinel") for field in LISTING_FIELDS),
        *(f"Review comments with {label}" for label in TEXT_MARKERS),
        "Nonblank price outside dollar format",
        "Nonblank price parsed as NULL",
        "Prices with commas",
        "Negative or nonfinite parsed price",
        "Zero parsed price",
        "Price parse failures",
        "Reviews with missing listing",
        "Reviews dated after snapshot",
        "Reviews dated after snapshot with a matching listing",
        "Blank review comments",
        "Sentinel-like review comments",
    ], 0))
    listings = {}
    hosts = set()
    for row in read_rows(snapshot, "listings"):
        counts["Listing rows"] += 1
        profile_listing(row, counts)
        listings.setdefault(row["id"], row["review_scores_rating"].strip())
        hosts.add(row["host_id"])
    counts["Distinct listing IDs"] = len(listings)
    counts["Extra listing rows sharing an ID"] = counts["Listing rows"] - len(listings)
    counts["Distinct host IDs"] = len(hosts)

    review_parents = {}
    text_listings = set()
    repeated_ids = set()
    conflicting_ids = set()
    for row in read_rows(snapshot, "reviews"):
        counts["Review rows"] += 1
        review_id, listing_id = row["id"], row["listing_id"]
        if review_id in review_parents:
            repeated_ids.add(review_id)
            if review_parents[review_id] != listing_id:
                conflicting_ids.add(review_id)
        else:
            review_parents[review_id] = listing_id

        if listing_id not in listings:
            counts["Reviews with missing listing"] += 1
        if row["date"] > SNAPSHOT_DATES[snapshot]:
            counts["Reviews dated after snapshot"] += 1
            if listing_id in listings:
                counts["Reviews dated after snapshot with a matching listing"] += 1
        comments = row["comments"].strip()
        if not comments:
            counts["Blank review comments"] += 1
        elif comments.casefold() in NULL_LIKE:
            counts["Sentinel-like review comments"] += 1
        elif listing_id in listings:
            text_listings.add(listing_id)

        if not comments.isascii():
            counts["Review comments containing non-ASCII text"] += 1
        for label, pattern in TEXT_MARKERS.items():
            if pattern.search(comments):
                counts[f"Review comments with {label}"] += 1

    counts["Distinct review IDs"] = len(review_parents)
    counts["Extra review rows sharing an ID"] = counts["Review rows"] - len(review_parents)
    counts["Review IDs repeated"] = len(repeated_ids)
    counts["Repeated review IDs tied to multiple listings"] = len(conflicting_ids)
    counts["Listings with rating and usable review text"] = sum(
        bool(listings[listing_id]) and listings[listing_id].casefold() not in NULL_LIKE
        for listing_id in text_listings
    )
    return counts, listings.keys(), review_parents.keys()


def main():
    build, build_listings, build_reviews = profile("build")
    test, test_listings, test_reviews = profile("test")
    print("| Raw-data check | Build | Test |")
    print("| --- | ---: | ---: |")
    for label in sorted(build.keys() | test.keys()):
        print(f"| {label} | {build[label]:,} | {test[label]:,} |")
    print(f"\nShared listing IDs: {len(build_listings & test_listings):,}")
    print(f"Shared review IDs: {len(build_reviews & test_reviews):,}")


if __name__ == "__main__":
    main()
