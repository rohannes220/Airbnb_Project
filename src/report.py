"""Render reports/final_report.md from its template and build reports/final_report.pdf.

Every number in the report is a {{ placeholder }} filled from results/metrics.json
(written by src.results) or reports/eda_summary.json (written by src.eda), so the
text cannot drift from the pipeline. Usage: python -m src.report
"""

import json
import re
from pathlib import Path

TEMPLATE = Path("reports/final_report.template.md")
MARKDOWN = Path("reports/final_report.md")
TYPST = Path("reports/final_report.typ")
PDF = Path("reports/final_report.pdf")
WORD_LIMIT = 2500
PLACEHOLDER = re.compile(r"\{\{\s*([\w.+-]+)\s*(?:\|\s*(\w+)\s*)?\}\}")

FORMATS = {
    None: lambda v: f"{v:,}" if isinstance(v, int) else str(v),
    "int": lambda v: f"{int(round(v)):,}",
    "f3": lambda v: f"{v:.3f}",
    "pct": lambda v: f"{100 * v:.1f}%",
    "pct0": lambda v: f"{100 * v:.0f}%",
    "raw": str,
    "pts": lambda v: f"{abs(100 * v):.1f}",
    "money": lambda v: f"${v:,.2f}",
    "short": lambda v: str(v)[:7],
}


def derived(metrics, eda):
    """Small arithmetic the prose needs, kept here so the template stays readable."""
    out = {}
    for name in ("text", "text_price"):
        cm = metrics["september"][name]["confusion_matrix"]
        out[f"{name}_flags"] = cm["true_positive"] + cm["false_positive"]
    sept, june = metrics["september"]["text"], metrics["june_cv"]["text"]
    out["text_recall_change"] = sept["low_rating_recall"] - june["low_rating_recall"]
    out["text_precision_change"] = sept["precision"] - june["precision"]
    low = metrics["cohorts"]["test"]["low_ratings"]
    out["one_case_recall"] = 1 / low
    out["test_low_share"] = low / metrics["cohorts"]["test"]["listings"]
    out["build_low_share"] = (metrics["cohorts"]["build"]["low_ratings"]
                              / metrics["cohorts"]["build"]["listings"])
    grouped = metrics["june_cv_host_grouped"]["text"]["average_precision"]
    out["host_grouped_ap_drop"] = june["average_precision"] - grouped
    out["text_minus_count_ap"] = (june["average_precision"]
                                  - metrics["june_cv"]["review_count"]["average_precision"])
    aliases = {
        "review_rows": "Review rows",
        "dup_review_rows": "Extra review rows sharing an ID",
        "dup_review_ids_multi": "Repeated review IDs tied to multiple listings",
        "orphan_reviews": "Reviews with missing listing",
        "late_reviews": "Reviews dated after snapshot",
        "sentinel_comments": "Sentinel-like review comments",
        "html_breaks": "Review comments with HTML line break",
        "blank_price": "Blank price",
        "blank_rating": "Blank review_scores_rating",
        "listing_rows": "Listing rows",
    }
    for snapshot in ("build", "test"):
        for alias, key in aliases.items():
            out[f"{snapshot}_{alias}"] = metrics["audit"][snapshot][key]
    for i, item in enumerate(metrics["top_terms"]["low"]):
        out[f"low_term_{i}"] = item["term"]
    for i, item in enumerate(metrics["top_terms"]["high"]):
        out[f"high_term_{i}"] = item["term"]
    out["low_terms_list"] = ", ".join(f"*{t['term']}*" for t in metrics["top_terms"]["low"][:10])
    out["high_terms_list"] = ", ".join(f"*{t['term']}*" for t in metrics["top_terms"]["high"][:10])
    return out


def lookup(context, path):
    value = context
    for part in path.split("."):
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def render(text, context):
    def substitute(match):
        path, fmt = match.groups()
        try:
            value = lookup(context, path)
        except (KeyError, IndexError, ValueError) as error:
            raise KeyError(f"Template placeholder {{{{ {path} }}}} has no value") from error
        return FORMATS[fmt](value)
    return PLACEHOLDER.sub(substitute, text)


def body_words(markdown):
    """Approximate the course's count: drop tables, code, figures, captions and headings."""
    kept, in_code = [], False
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            continue
        if (in_code or stripped.startswith(("|", "![", "#", "*Table", "*Figure", "<"))
                or stripped.startswith("[^")):
            continue
        kept.append(line)
    return len(re.findall(r"[A-Za-z0-9][\w'.,%$-]*", "\n".join(kept)))


def build_pdf():
    import pypandoc
    import typst

    pypandoc.convert_file(str(MARKDOWN), "typst", outputfile=str(TYPST),
                          extra_args=["--standalone", "-V", "papersize=us-letter",
                                      "-V", "fontsize=10.5pt"])
    typst.compile(str(TYPST), output=str(PDF), root=str(Path.cwd()))
    TYPST.unlink()


def main():
    metrics = json.loads(Path("results/metrics.json").read_text())
    eda = json.loads(Path("reports/eda_summary.json").read_text())
    context = {**metrics, "eda": eda, "d": derived(metrics, eda)}
    MARKDOWN.write_text(render(TEMPLATE.read_text(encoding="utf-8"), context), encoding="utf-8")
    words = body_words(MARKDOWN.read_text(encoding="utf-8"))
    print(f"Wrote {MARKDOWN}: about {words:,} body words (limit {WORD_LIMIT:,})")
    if words > WORD_LIMIT:
        raise SystemExit(f"Report body exceeds {WORD_LIMIT} words")
    build_pdf()
    print(f"Wrote {PDF}")


if __name__ == "__main__":
    main()
