"""Job fraud inference loader for the trained LightGBM + TF-IDF pipeline."""

from __future__ import annotations

import html
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Resolve backend/trained_models relative to this file (backend/app/ml/predictor.py)
DEFAULT_MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "trained_models"
MODEL_FILENAME = "lightgbm_model.pkl"
VECTORIZER_FILENAME = "tfidf_vectorizer.pkl"
METRICS_FILENAME = "model_metrics.json"

# Kept aligned with training/data_preprocessing.py so backend/ remains self-contained
KEY_FRAUD_PHRASES: tuple[str, ...] = (
    "registration fee",
    "processing fee",
    "application fee",
    "training fee",
    "security deposit",
    "refundable deposit",
    "guaranteed job",
    "guaranteed placement",
    "guaranteed income",
    "immediate joining",
    "urgent hiring",
    "immediate start",
    "bank details",
    "bank account",
    "account number",
    "routing number",
    "credit card",
    "wire transfer",
    "western union",
    "moneygram",
    "gift card",
    "cryptocurrency",
    "bitcoin",
    "work from home",
    "easy money",
    "no experience required",
    "no interview",
    "whatsapp",
    "telegram",
    "personal email",
    "cashier check",
    "fake check",
    "upfront payment",
    "pay to apply",
)

_SCRIPT_STYLE_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", flags=re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", flags=re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_NON_ALPHA_KEEP_SPACE_RE = re.compile(r"[^a-z0-9\s]+")
_MULTI_SPACE_RE = re.compile(r"\s+")

# Module-level cached artifacts
_model: Any | None = None
_vectorizer: Any | None = None
_metadata: dict[str, Any] | None = None
_loaded_from_dir: Path | None = None


def _get_model_dir(model_dir: Path | str | None = None) -> Path:
    if model_dir is not None:
        return Path(model_dir)
    env_dir = os.getenv("TRAINED_MODELS_DIR")
    if env_dir:
        return Path(env_dir)
    return DEFAULT_MODEL_DIR


def clean_text(text: str | None) -> str:
    """Clean incoming job posting text identically to the training pipeline."""
    if not text:
        return ""
    value = str(text)
    if not value.strip():
        return ""
    value = _SCRIPT_STYLE_RE.sub(" ", value)
    value = _HTML_TAG_RE.sub(" ", value)
    value = html.unescape(value)
    value = value.lower()
    value = _URL_RE.sub(" ", value)
    value = _EMAIL_RE.sub(" ", value)
    value = _NON_ALPHA_KEEP_SPACE_RE.sub(" ", value)
    value = _MULTI_SPACE_RE.sub(" ", value).strip()
    return value


def extract_fraud_phrases(cleaned_text: str) -> list[str]:
    """Identify preserved fraud indicator phrases inside cleaned text."""
    if not cleaned_text:
        return []
    padded = f" {cleaned_text} "
    return [phrase for phrase in KEY_FRAUD_PHRASES if f" {phrase} " in padded]


def _classify_risk_level(fraud_probability: float) -> str:
    """Map predicted fraud probability to a human-readable risk tier."""
    if fraud_probability >= 0.85:
        return "critical"
    if fraud_probability >= 0.65:
        return "high"
    if fraud_probability >= 0.35:
        return "medium"
    return "low"


def _load_artifacts(
    model_dir: Path | str | None = None,
    *,
    force_reload: bool = False,
) -> tuple[Any | None, Any | None, dict[str, Any] | None, str | None]:
    """Lazy-load LightGBM model, TF-IDF vectorizer, and metrics metadata."""
    global _model, _vectorizer, _metadata, _loaded_from_dir

    target_dir = _get_model_dir(model_dir)

    if (
        not force_reload
        and _model is not None
        and _vectorizer is not None
        and _loaded_from_dir == target_dir
    ):
        return _model, _vectorizer, _metadata, None

    model_path = target_dir / MODEL_FILENAME
    vectorizer_path = target_dir / VECTORIZER_FILENAME
    metrics_path = target_dir / METRICS_FILENAME

    if not model_path.is_file() or not vectorizer_path.is_file():
        missing = [
            p.name for p in (model_path, vectorizer_path) if not p.is_file()
        ]
        reason = (
            "ML model artifacts are not available yet "
            f"(missing: {', '.join(missing)} in '{target_dir}'). "
            "Download the EMSCAD CSV to 'dataset/raw/fake_job_postings.csv' and run "
            "'python -m training.train_model' to train and save the model."
        )
        return None, None, None, reason

    try:
        import joblib
    except ImportError:
        reason = (
            "joblib is not installed in this environment. "
            "Install it to load the trained model artifacts."
        )
        return None, None, None, reason

    try:
        loaded_model = joblib.load(model_path)
        loaded_vectorizer = joblib.load(vectorizer_path)
    except Exception as exc:  # pragma: no cover - defensive runtime guard
        logger.exception("Failed to load ML artifacts from %s", target_dir)
        return None, None, None, f"Failed to load trained ML model artifacts: {exc}"

    loaded_metadata: dict[str, Any] | None = None
    if metrics_path.is_file():
        try:
            loaded_metadata = json.loads(metrics_path.read_text(encoding="utf-8"))
        except Exception:
            logger.warning("Could not parse %s; continuing without metadata.", metrics_path)

    _model = loaded_model
    _vectorizer = loaded_vectorizer
    _metadata = loaded_metadata
    _loaded_from_dir = target_dir

    return _model, _vectorizer, _metadata, None


def is_model_loaded(model_dir: Path | str | None = None) -> bool:
    """Return True if trained model and vectorizer artifacts are loaded/loadable."""
    model, vectorizer, _meta, _err = _load_artifacts(model_dir=model_dir)
    return model is not None and vectorizer is not None


def reload_model(model_dir: Path | str | None = None) -> bool:
    """Force reload of model artifacts from disk."""
    model, vectorizer, _meta, _err = _load_artifacts(model_dir=model_dir, force_reload=True)
    return model is not None and vectorizer is not None


def predict_job_fraud(
    text: str,
    *,
    threshold: float = 0.5,
    model_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Predict whether a job posting text is fraudulent.

    Gracefully returns a fallback payload with ``status="model_not_trained"`` if
    ``lightgbm_model.pkl`` or ``tfidf_vectorizer.pkl`` has not been generated yet.
    """
    cleaned = clean_text(text)
    if not cleaned:
        return {
            "status": "invalid_input",
            "is_fraud": None,
            "fraud_probability": None,
            "legitimate_probability": None,
            "risk_level": "unknown",
            "matched_fraud_phrases": [],
            "model_name": None,
            "trained_at_utc": None,
            "message": "Job posting text is empty after cleaning. Please provide valid text.",
        }

    matched_phrases = extract_fraud_phrases(cleaned)

    model, vectorizer, metadata, error_message = _load_artifacts(model_dir=model_dir)
    if model is None or vectorizer is None:
        return {
            "status": "model_not_trained",
            "is_fraud": None,
            "fraud_probability": None,
            "legitimate_probability": None,
            "risk_level": "unknown",
            "matched_fraud_phrases": matched_phrases,
            "model_name": None,
            "trained_at_utc": None,
            "message": error_message
            or (
                "ML model has not been trained yet. Place 'fake_job_postings.csv' in "
                "'dataset/raw/' and run 'python -m training.train_model'."
            ),
        }

    features = vectorizer.transform([cleaned])

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(features)[0]
        legit_prob = float(probs[0])
        fraud_prob = float(probs[1])
    else:
        pred = int(model.predict(features)[0])
        fraud_prob = 1.0 if pred == 1 else 0.0
        legit_prob = 1.0 - fraud_prob

    is_fraud = bool(fraud_prob >= threshold)
    risk_level = _classify_risk_level(fraud_prob)

    return {
        "status": "ok",
        "is_fraud": is_fraud,
        "fraud_probability": round(fraud_prob, 4),
        "legitimate_probability": round(legit_prob, 4),
        "risk_level": risk_level,
        "matched_fraud_phrases": matched_phrases,
        "model_name": (metadata or {}).get("primary_model", "lightgbm"),
        "trained_at_utc": (metadata or {}).get("trained_at_utc"),
        "message": (
            "Potential job scam detected by the trained model."
            if is_fraud
            else "Job posting appears legitimate according to the trained model."
        ),
    }
