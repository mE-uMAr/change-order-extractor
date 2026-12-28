"""Scores the pipeline on the labelled cases and checks that confidence tracks accuracy."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

from co_extract.document import load
from co_extract.evidence import squash
from co_extract.llm import Client
from co_extract.models import FIELDS
from co_extract.pipeline import extract

HERE = Path(__file__).parent
BUCKETS = [(0.0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01)]
WORKERS = 6


def is_correct(field: str, value, expected) -> bool:
    if expected is None or value is None:
        return value is expected
    if field == "description":
        return all(word in value.lower() for word in expected)
    if field == "requested_by":
        return squash(expected) in squash(value)
    if isinstance(expected, str):
        return squash(str(value)) == squash(expected)
    return abs(value - expected) < 0.01


def predict(name: str, client: Client) -> dict:
    result, issues = extract(load(str(HERE / "cases" / name)), client)
    return {**result.model_dump(mode="json"), "issues": [issue.message for issue in issues]}


def field_rows(labels: dict, predictions: dict) -> list[dict]:
    return [
        {
            "case": name,
            "field": field,
            "value": predictions[name][field]["value"],
            "expected": expected[field],
            "confidence": predictions[name][field]["confidence"],
            "correct": is_correct(field, predictions[name][field]["value"], expected[field]),
        }
        for name, expected in labels.items()
        for field in FIELDS
    ]


def reliability(rows: list[dict]) -> list[dict]:
    table = []
    for low, high in BUCKETS:
        group = [row for row in rows if low <= row["confidence"] < high]
        if group:
            table.append(
                {
                    "bucket": f"{low:.1f}-{min(high, 1):.1f}",
                    "fields": len(group),
                    "mean_confidence": mean(row["confidence"] for row in group),
                    "accuracy": mean(row["correct"] for row in group),
                }
            )
    return table


def calibration_error(table: list[dict]) -> float:
    total = sum(row["fields"] for row in table)
    gaps = (row["fields"] * abs(row["accuracy"] - row["mean_confidence"]) for row in table)
    return round(sum(gaps) / total, 3)


def mean(numbers) -> float:
    numbers = list(numbers)
    return round(sum(numbers) / len(numbers), 3)


def summarize(labels: dict, predictions: dict) -> dict:
    rows = field_rows(labels, predictions)
    wrong_cases = {row["case"] for row in rows if not row["correct"]}
    should_review = wrong_cases | {name for name, label in labels.items() if label["must_review"]}
    reviewed = {name for name, result in predictions.items() if result["needs_review"]}
    table = reliability(rows)
    return {
        "accuracy": mean(row["correct"] for row in rows),
        "accuracy_by_field": {
            field: mean(row["correct"] for row in rows if row["field"] == field) for field in FIELDS
        },
        "reliability": table,
        "calibration_error": calibration_error(table),
        "missed_reviews": sorted(should_review - reviewed),
        "unneeded_reviews": sorted(reviewed - should_review),
        "wrong_fields": [row for row in rows if not row["correct"]],
    }


def main():
    load_dotenv(".env")
    labels = json.loads((HERE / "labels.json").read_text(encoding="utf-8"))
    client = Client()
    with ThreadPoolExecutor(WORKERS) as pool:
        results = pool.map(lambda name: predict(name, client), labels)
        predictions = dict(zip(labels, results))
    report = {"model": client.model}
    for split in ("tuning", "holdout"):
        subset = {name: label for name, label in labels.items() if label["split"] == split}
        report[split] = summarize(subset, {name: predictions[name] for name in subset})
    saved = json.dumps({**report, "predictions": predictions}, indent=2, ensure_ascii=False)
    (HERE / "results.json").write_text(saved + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
