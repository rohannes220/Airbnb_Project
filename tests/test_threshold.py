import pandas as pd
import pytest

from src import baseline, config


def test_default_threshold(monkeypatch):
    monkeypatch.delenv("LOW_RATING", raising=False)
    assert config.low_rating_threshold() == 4.5


@pytest.mark.parametrize("value", ["bad", "", "nan", "1", "5.1"])
def test_invalid_threshold(monkeypatch, value):
    monkeypatch.setenv("LOW_RATING", value)
    with pytest.raises(ValueError, match="LOW_RATING"):
        config.low_rating_threshold()


def test_custom_threshold_is_exclusive(monkeypatch):
    monkeypatch.setenv("LOW_RATING", "4.7")
    monkeypatch.setattr(baseline, "LOW_RATING", config.low_rating_threshold())
    rows = pd.DataFrame({"rating": [4.6, 4.7, 4.8], "text": "review"})
    assert baseline.eligible(rows)["low_rating"].tolist() == [True, False, False]
