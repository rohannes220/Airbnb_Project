import sqlite3
from contextlib import closing

from src import load, validate


def test_loader_rejects_bad_listings_and_keeps_loading(monkeypatch):
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(load.SCHEMA_PATH.read_text(encoding="utf-8"))
        good = {
            "id": "1", "host_id": "1", "name": "Listing",
            "neighbourhood_cleansed": "Downtown", "room_type": "Private room",
            "price": "$1,200.00", "accommodates": "1", "review_scores_rating": "4.5",
            "number_of_reviews": "0", "host_name": "Host", "host_since": "",
            "host_location": "", "host_is_superhost": "", "host_identity_verified": "",
        }
        listings = [
            dict(good, id="bad"),
            dict(good, id="2", host_id="2", review_scores_rating="6"),
            good,
        ]
        def read_rows(filename):
            return listings if filename == "listings.csv.gz" else []

        monkeypatch.setattr(load, "read_csv", read_rows)
        with connection:
            load.load_tables(connection)
        assert connection.execute("SELECT id, price FROM listings").fetchall() == [(1, 1200.0)]
        assert connection.execute("SELECT host_id FROM hosts").fetchall() == [(1,)]


def test_validation_flags_wrong_counts_orphans_and_invalid_dates(monkeypatch):
    monkeypatch.setattr(validate, "EXPECTED_ROWS", {"hosts": 1, "listings": 1, "reviews": 1})
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(load.SCHEMA_PATH.read_text(encoding="utf-8"))
        connection.execute("INSERT INTO hosts (host_id) VALUES (1)")
        connection.execute("INSERT INTO listings (id, host_id) VALUES (1, 1)")
        connection.execute("INSERT INTO reviews (id, listing_id, date) VALUES (1, 1, '2026-02-28')")
        assert validate.validate(connection) == []
        connection.commit()
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("INSERT INTO reviews (id, listing_id, date) VALUES (2, 99, '2026-02-30')")
        assert validate.validate(connection) == [
            "reviews: expected 1 rows, found 2",
            "reviews → listings many-to-one join: 1 unmatched rows",
            "review IDs must be positive and dates must be valid ISO dates: 1 violations",
        ]


def test_loader_creates_missing_database_directory(tmp_path, monkeypatch):
    database = tmp_path / "derived" / "airbnb.db"
    monkeypatch.setattr(load, "DB_PATH", database)
    monkeypatch.setattr(load, "read_csv", lambda filename: [])
    load.load_data()
    assert database.is_file()
