"""Train the primary LightGBM fraud detection model and save deployment artifacts."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib

from training.compare_models import TFIDF_CONFIG, run_comparison
from training.data_preprocessing import (
    DEFAULT_DATASET_PATH,
    KEY_FRAUD_PHRASES,
    PROJECT_ROOT,
)

DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "backend" / "trained_models"
PRIMARY_MODEL_NAME = "lightgbm"


def train_and_save(
    csv_path: Path | str = DEFAULT_DATASET_PATH,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    *,
    test_size: float = 0.2,
    random_state: int = 42,
) -> dict[str, Any]:
    """Run full comparison (LightGBM, RF, XGBoost) and persist the LightGBM artifacts."""
    comparison = run_comparison(
        csv_path=csv_path,
        test_size=test_size,
        random_state=random_state,
    )

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    model_path = out_path / "lightgbm_model.pkl"
    vectorizer_path = out_path / "tfidf_vectorizer.pkl"
    metrics_path = out_path / "model_metrics.json"

    primary_model = comparison["models"][PRIMARY_MODEL_NAME]
    vectorizer = comparison["vectorizer"]

    joblib.dump(primary_model, model_path)
    joblib.dump(vectorizer, vectorizer_path)

    metrics_payload: dict[str, Any] = {
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "primary_model": PRIMARY_MODEL_NAME,
        "dataset": comparison["dataset_stats"],
        "tfidf_config": {
            **TFIDF_CONFIG,
            "ngram_range": list(TFIDF_CONFIG["ngram_range"]),
        },
        "preserved_fraud_phrases": list(KEY_FRAUD_PHRASES),
        "models": comparison["results"],
        "artifacts": {
            "model_file": model_path.name,
            "vectorizer_file": vectorizer_path.name,
            "metrics_file": metrics_path.name,
        },
    }

    metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    print("Saved trained artifacts:")
    print(f"  - Model      : {model_path.resolve()}")
    print(f"  - Vectorizer : {vectorizer_path.resolve()}")
    print(f"  - Metrics    : {metrics_path.resolve()}")

    return metrics_payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train LightGBM (and compare RF & XGBoost) on EMSCAD and save artifacts."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to fake_job_postings.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory where model artifacts will be saved (default: backend/trained_models).",
    )
    parser.add_argument("--test-size", type=float, default=0.2, help="Test split fraction")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    try:
        train_and_save(
            csv_path=args.dataset,
            output_dir=args.output_dir,
            test_size=args.test_size,
            random_state=args.random_state,
        )
    except FileNotFoundError:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
