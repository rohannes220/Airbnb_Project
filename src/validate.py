"""Check the SQLite database built from the frozen Boston build snapshot."""

import sqlite3
import sys
from contextlib import closing

from .load import DB_PATH

# Baseline for the SHA-256-verified June snapshot. Its 493 orphan reviews
# are rejected by the foreign key, leaving 252,417 reviews.
EXPECTED_ROWS = {"hosts": 1406, "listings": 4378, "reviews": 252417}

RULES = {
    "host IDs must be positive": "SELECT count(*) FROM hosts WHERE host_id <= 0",
    "listing IDs and numeric fields must be in range": """
        SELECT count(*) FROM listings
        WHERE id <= 0 OR price < 0 OR accommodates < 0
           OR review_scores_rating NOT BETWEEN 0 AND 5 OR number_of_reviews < 0
           OR typeof(price) NOT IN ('real', 'null')
           OR typeof(review_scores_rating) NOT IN ('real', 'null')
           OR typeof(accommodates) NOT IN ('integer', 'null')
           OR typeof(number_of_reviews) NOT IN ('integer', 'null')
    """,
    "review IDs must be positive and dates must be valid ISO dates": """
        SELECT count(*) FROM reviews
        WHERE id <= 0 OR date IS NULL OR date(date, '+0 days') IS NOT date
           OR length(date) <> 10
    """,
    "each host must have at least one listing": """
        SELECT count(*) FROM hosts
        WHERE NOT EXISTS (SELECT 1 FROM listings WHERE listings.host_id = hosts.host_id)
    """,
}

FOREIGN_KEYS = {
    "listings": ("hosts", "host_id", "host_id"),
    "reviews": ("listings", "listing_id", "id"),
}


def validate(connection):
    errors = []
    integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
    if integrity != ["ok"]:
        errors.extend(f"SQLite integrity check: {message}" for message in integrity)

    for table, expected in EXPECTED_ROWS.items():
        count = connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        if count != expected:
            errors.append(f"{table}: expected {expected:,} rows, found {count:,}")
        key = "host_id" if table == "hosts" else "id"
        columns = connection.execute(f"PRAGMA table_info({table})").fetchall()
        if [column[1] for column in columns if column[5]] != [key]:
            errors.append(f"{table}: expected {key} as the sole primary key")

    for child, (parent, child_key, parent_key) in FOREIGN_KEYS.items():
        keys = connection.execute(f"PRAGMA foreign_key_list({child})")
        if (parent, child_key, parent_key) not in {tuple(row[2:5]) for row in keys}:
            errors.append(f"{child}.{child_key}: missing foreign key to {parent}.{parent_key}")
        unmatched = connection.execute(f"""
            SELECT count(*) FROM {child}
            LEFT JOIN {parent} ON {child}.{child_key} = {parent}.{parent_key}
            WHERE {parent}.{parent_key} IS NULL
        """).fetchone()[0]
        if unmatched:
            errors.append(f"{child} → {parent} many-to-one join: {unmatched:,} unmatched rows")

    for rule, query in RULES.items():
        violations = connection.execute(query).fetchone()[0]
        if violations:
            errors.append(f"{rule}: {violations:,} violations")
    return errors


def main():
    try:
        with closing(sqlite3.connect(f"{DB_PATH.resolve().as_uri()}?mode=ro", uri=True)) as connection:
            errors = validate(connection)
    except sqlite3.Error as error:
        errors = [str(error)]

    for error in errors:
        print(f"Validation failed: {error}", file=sys.stderr)
    if errors:
        return 1
    print("Validation passed: SQLite integrity, keys, counts, joins and value checks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
