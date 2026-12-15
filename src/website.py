"""The website figure, how often key words appear in reviews of low- vs high-rated listings."""
import json
from pathlib import Path

import matplotlib.pyplot as plt

WORDS = ["disgusting", "peeling", "disrepair", "dripping", "memorable", "spotlessly", "immaculate"]
SUMMARY = Path("reports/eda_summary.json")
OUTPUT = Path("docs/figures/review_words.png")


def main() -> None:
    summary = json.loads(SUMMARY.read_text())
    rows = {row["word"]: row for row in summary["distinctive_low"] + summary["distinctive_high"]}

    missing = [w for w in WORDS if w not in rows]
    if missing:
        raise SystemExit(f"Not in {SUMMARY}: {', '.join(missing)}. Edit WORDS to use words that are.")

    low = [rows[w]["low_pct"] * 100 for w in WORDS]
    high = [rows[w]["high_pct"] * 100 for w in WORDS]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    y = range(len(WORDS))
    ax.barh([i + 0.2 for i in y], low, height=0.4, label="Rated below 4.5 stars", color="#c0392b")
    ax.barh([i - 0.2 for i in y], high, height=0.4, label="Rated 4.5 stars or higher", color="#2e86c1")
    ax.set_yticks(list(y), [f'"{w}"' for w in WORDS])
    ax.invert_yaxis()
    ax.set_xlabel("Share of listings whose guest reviews use the word (%)")
    ax.set_title("Words in guest reviews that separate low- and high-rated listings")
    ax.legend(loc="lower right")
    fig.tight_layout()

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT, dpi=150)
    print(f"saved {OUTPUT}")


if __name__ == "__main__":
    main()