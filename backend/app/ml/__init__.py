"""ML inference package for fake job posting detection."""

from app.ml.predictor import is_model_loaded, predict_job_fraud, reload_model

__all__ = ["predict_job_fraud", "is_model_loaded", "reload_model"]
