import pandas as pd
import pytest

from src import baseline, build_validation


def test_validation_is_build_only_and_partitions_listings(monkeypatch):
    rows = pd.DataFrame({"rating": [4, 5] * 5}, index=range(10))

    def load_listings(snapshot):
        assert snapshot == "build"
        return rows

    def load_reviews(snapshot, ids):
        assert snapshot == "build"
        return dict.fromkeys(ids, "review"), set()

    held_out = []

    def evaluate(model, train, valid, y_train, y_valid):
        assert train.index.intersection(valid.index).empty
        assert len(train) == 8
        assert sorted(y_valid) == [False, True]
        held_out.extend(valid.index)
        return dict.fromkeys(
            ["average_precision", "balanced_accuracy", "low_rating_recall", "precision", "f1"], 0
        )

    monkeypatch.setattr(baseline, "LOW_RATING", 4.5)
    monkeypatch.setattr(baseline, "load_listings", load_listings)
    monkeypatch.setattr(baseline, "load_reviews", load_reviews)
    monkeypatch.setattr(baseline, "evaluate", evaluate)
    build_validation.main()
    assert sorted(held_out[:10]) == list(rows.index)
    assert held_out == held_out[:10] * 3


def test_validation_rejects_changed_outcome(monkeypatch):
    monkeypatch.setattr(baseline, "LOW_RATING", 4.7)
    with pytest.raises(ValueError, match="LOW_RATING"):
        build_validation.main()
