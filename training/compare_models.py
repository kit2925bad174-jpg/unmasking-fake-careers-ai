"""Train and compare LightGBM, Random Forest, and XGBoost on EMSCAD using TF-IDF."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

from training.data_preprocessing import (
    DEFAULT_DATASET_PATH,
    TARGET_COLUMN,
    load_emscad_dataset,
)

TFIDF_CONFIG: dict[str, Any] = {
    "ngram_range": (1, 2),
    "max_features": 30000,
    "min_df": 2,
    "max_df": 0.95,
    "sublinear_tf": True,
    "lowercase": False,  # Already lowercased & cleaned by data_preprocessing.clean_text
}


def build_models(scale_pos_weight: float, random_state: int = 42) -> dict[str, Any]:
    """Instantiate the three classifiers with class imbalance weighting."""
    try:
        from lightgbm import LGBMClassifier
    except ImportError as exc:
        raise ImportError(
            "lightgbm is required. Install training dependencies with: "
            "pip install -r training/requirements.txt"
        ) from exc

    try:
        from xgboost import XGBClassifier
    except ImportError as exc:
        raise ImportError(
            "xgboost is required. Install training dependencies with: "
            "pip install -r training/requirements.txt"
        ) from exc

    return {
        "lightgbm": LGBMClassifier(
            n_estimators=400,
            learning_rate=0.05,
            num_leaves=31,
            subsample=0.8,
            colsample_bytree=0.8,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
            verbose=-1,
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300,
            max_depth=None,
            min_samples_split=2,
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=-1,
        ),
        "xgboost": XGBClassifier(
            n_estimators=400,
            learning_rate=0.05,
            max_depth=6,
            subsample=0.8,
            colsample_bytree=0.8,
            scale_pos_weight=scale_pos_weight,
            eval_metric="logloss",
            tree_method="hist",
            random_state=random_state,
            n_jobs=-1,
        ),
    }


def evaluate_model(
    name: str,
    model: Any,
    x_train: Any,
    y_train: np.ndarray,
    x_test: Any,
    y_test: np.ndarray,
) -> dict[str, Any]:
    """Fit a classifier, time training and prediction, and compute real test metrics."""
    train_start = time.perf_counter()
    model.fit(x_train, y_train)
    train_time = time.perf_counter() - train_start

    pred_start = time.perf_counter()
    y_pred = model.predict(x_test)
    predict_time = time.perf_counter() - pred_start

    y_prob: np.ndarray | None = None
    if hasattr(model, "predict_proba"):
        y_prob = model.predict_proba(x_test)[:, 1]

    tn, fp, fn, tp = confusion_matrix(y_test, y_pred, labels=[0, 1]).ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    fnr = float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0

    roc_auc: float | None = None
    if y_prob is not None and len(np.unique(y_test)) == 2:
        roc_auc = float(roc_auc_score(y_test, y_prob))

    return {
        "model_name": name,
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "precision": float(precision_score(y_test, y_pred, zero_division=0)),
        "recall": float(recall_score(y_test, y_pred, zero_division=0)),
        "f1_score": float(f1_score(y_test, y_pred, zero_division=0)),
        "roc_auc": roc_auc,
        "fpr": fpr,
        "fnr": fnr,
        "confusion_matrix": {
            "matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
        "train_time_seconds": round(float(train_time), 4),
        "predict_time_seconds": round(float(predict_time), 4),
    }


def print_comparison_report(results: dict[str, dict[str, Any]]) -> None:
    """Print real evaluation metrics, timing, and confusion matrices for each model."""
    header = (
        f"{'Model':<16} {'Acc':>8} {'Prec':>8} {'Recall':>8} {'F1':>8} "
        f"{'FPR':>8} {'FNR':>8} {'Train(s)':>9} {'Pred(s)':>9}"
    )
    print("\n=== Model Comparison Report (Held-Out Test Set) ===")
    print(header)
    print("-" * len(header))
    for name, metrics in results.items():
        print(
            f"{name:<16} "
            f"{metrics['accuracy']:>8.4f} "
            f"{metrics['precision']:>8.4f} "
            f"{metrics['recall']:>8.4f} "
            f"{metrics['f1_score']:>8.4f} "
            f"{metrics['fpr']:>8.4f} "
            f"{metrics['fnr']:>8.4f} "
            f"{metrics['train_time_seconds']:>9.4f} "
            f"{metrics['predict_time_seconds']:>9.4f}"
        )

    for name, metrics in results.items():
        cm = metrics["confusion_matrix"]
        auc_str = f"{metrics['roc_auc']:.4f}" if metrics["roc_auc"] is not None else "n/a"
        print(f"\n[{name}] ROC-AUC: {auc_str}")
        print("  Confusion Matrix (rows=actual [0,1], cols=pred [0,1]):")
        print(f"    [[TN={cm['tn']}, FP={cm['fp']}],")
        print(f"     [FN={cm['fn']}, TP={cm['tp']}]]")
    print("===================================================\n")


def run_comparison(
    csv_path: Path | str = DEFAULT_DATASET_PATH,
    *,
    test_size: float = 0.2,
    random_state: int = 42,
) -> dict[str, Any]:
    """Load EMSCAD, split without leakage, fit TF-IDF on train only, and compare models."""
    df = load_emscad_dataset(csv_path, drop_duplicates=True, verbose=True)

    texts = df["cleaned_text"].to_numpy()
    labels = df[TARGET_COLUMN].to_numpy(dtype=int)

    # Stratified split BEFORE fitting TF-IDF to prevent any data leakage
    x_train_text, x_test_text, y_train, y_test = train_test_split(
        texts,
        labels,
        test_size=test_size,
        random_state=random_state,
        stratify=labels,
    )

    vectorizer = TfidfVectorizer(**TFIDF_CONFIG)
    x_train_vec = vectorizer.fit_transform(x_train_text)
    x_test_vec = vectorizer.transform(x_test_text)

    neg_count = int(np.sum(y_train == 0))
    pos_count = int(np.sum(y_train == 1))
    if pos_count == 0:
        raise ValueError("Training split contains zero fraudulent samples.")
    scale_pos_weight = neg_count / pos_count

    print(
        f"Train samples: {len(y_train)} (legit={neg_count}, fraud={pos_count}) | "
        f"Test samples: {len(y_test)} (legit={int(np.sum(y_test == 0))}, fraud={int(np.sum(y_test == 1))})"
    )
    print(f"TF-IDF vocabulary size (fit on train only): {len(vectorizer.vocabulary_)}")
    print(f"Computed scale_pos_weight (XGBoost): {scale_pos_weight:.4f}")

    models = build_models(scale_pos_weight=scale_pos_weight, random_state=random_state)
    results: dict[str, dict[str, Any]] = {}

    for name, model in models.items():
        print(f"Training and evaluating '{name}'...")
        results[name] = evaluate_model(
            name=name,
            model=model,
            x_train=x_train_vec,
            y_train=y_train,
            x_test=x_test_vec,
            y_test=y_test,
        )

    print_comparison_report(results)

    dataset_stats = {
        "source_csv": str(Path(csv_path).resolve()),
        "total_usable_rows": int(len(df)),
        "train_rows": int(len(y_train)),
        "test_rows": int(len(y_test)),
        "test_size": float(test_size),
        "random_state": int(random_state),
        "train_class_distribution": {"legitimate": neg_count, "fraudulent": pos_count},
        "test_class_distribution": {
            "legitimate": int(np.sum(y_test == 0)),
            "fraudulent": int(np.sum(y_test == 1)),
        },
        "scale_pos_weight": round(float(scale_pos_weight), 4),
        "vocabulary_size": int(len(vectorizer.vocabulary_)),
    }

    return {
        "vectorizer": vectorizer,
        "models": models,
        "results": results,
        "dataset_stats": dataset_stats,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare LightGBM, Random Forest, and XGBoost on the EMSCAD dataset."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to fake_job_postings.csv",
    )
    parser.add_argument("--test-size", type=float, default=0.2, help="Test split fraction")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    try:
        run_comparison(
            csv_path=args.dataset,
            test_size=args.test_size,
            random_state=args.random_state,
        )
    except FileNotFoundError:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
