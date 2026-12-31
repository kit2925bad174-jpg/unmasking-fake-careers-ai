"""Data loading and text preprocessing for the EMSCAD fake job postings dataset."""

from __future__ import annotations

import html
import math
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET_PATH = PROJECT_ROOT / "dataset" / "raw" / "fake_job_postings.csv"

EMSCAD_TEXT_COLUMNS: tuple[str, ...] = (
    "title",
    "location",
    "department",
    "company_profile",
    "description",
    "requirements",
    "benefits",
    "employment_type",
    "required_experience",
    "required_education",
    "industry",
    "function",
)

TARGET_COLUMN = "fraudulent"

# Key fraud indicator phrases preserved intact during cleaning (no destructive stemming
# or stopword stripping that would break multi-word signals).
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


def print_dataset_instructions(csv_path: Path | str = DEFAULT_DATASET_PATH) -> None:
    """Print clear instructions when the EMSCAD CSV dataset is not present locally."""
    resolved = Path(csv_path).resolve()
    print(
        "\n[DATASET MISSING] Employment Scam Aegean Dataset (EMSCAD) was not found.\n"
        f"Expected path: {resolved}\n\n"
        "How to download:\n"
        "  1. Kaggle (recommended CSV mirror):\n"
        "     https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction\n"
        "     Download 'fake_job_postings.csv' from the dataset page.\n"
        "  2. Official EMSCAD project page (University of the Aegean):\n"
        "     http://emscad.samos.aegean.gr/\n\n"
        "Setup:\n"
        f"  Place the CSV file at: {resolved}\n"
        "  (Or pass a custom path with: --dataset <path/to/fake_job_postings.csv>)\n\n"
        "Then re-run:\n"
        "  python -m training.compare_models\n"
        "  python -m training.train_model\n\n"
        "No synthetic data, dataset statistics, or fabricated accuracy numbers were generated.\n"
    )


def clean_text(text: object) -> str:
    """Clean job posting text while preserving key multi-word fraud phrases.

    Steps:
    - Handles None / NaN / non-string values safely.
    - Removes script/style blocks and strips HTML tags; unescapes HTML entities.
    - Lowercases text.
    - Removes raw URLs and email addresses (normalizing them to spaces so nearby
      phrases stay intact without high-cardinality noise tokens).
    - Removes punctuation/special characters while keeping alphanumeric words and
      word boundaries so phrases such as "registration fee", "guaranteed job",
      "immediate joining", and "bank details" remain intact for TF-IDF bigrams.
    - Collapses repeated whitespace.
    """
    if text is None or (isinstance(text, float) and math.isnan(text)):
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


def extract_fraud_phrases(text: str) -> list[str]:
    """Return preserved key fraud phrases found in cleaned or raw text."""
    cleaned = clean_text(text)
    if not cleaned:
        return []
    padded = f" {cleaned} "
    return [phrase for phrase in KEY_FRAUD_PHRASES if f" {phrase} " in padded]


def load_emscad_dataset(
    csv_path: Path | str = DEFAULT_DATASET_PATH,
    *,
    drop_duplicates: bool = True,
    verbose: bool = True,
) -> pd.DataFrame:
    """Load, validate, clean, and deduplicate the EMSCAD CSV dataset.

    Returns a DataFrame containing `combined_text`, `cleaned_text`, `fraudulent`
    (int 0/1), and `matched_fraud_phrases`.
    Raises FileNotFoundError with clear download instructions if the CSV is missing.
    """
    path = Path(csv_path)
    if not path.is_file():
        print_dataset_instructions(path)
        raise FileNotFoundError(
            f"EMSCAD dataset not found at '{path.resolve()}'. "
            "Follow the printed instructions to download 'fake_job_postings.csv'."
        )

    import pandas as pd

    df = pd.read_csv(path, low_memory=False)
    raw_rows = len(df)

    if TARGET_COLUMN not in df.columns:
        raise ValueError(
            f"Expected target column '{TARGET_COLUMN}' in {path}, "
            f"found columns: {list(df.columns)}"
        )

    available_text_cols = [col for col in EMSCAD_TEXT_COLUMNS if col in df.columns]
    if not available_text_cols:
        raise ValueError(
            f"No expected EMSCAD text columns found in {path}. "
            f"Expected at least one of: {list(EMSCAD_TEXT_COLUMNS)}"
        )

    # Drop rows with missing target labels and coerce labels to binary int
    df = df.dropna(subset=[TARGET_COLUMN]).copy()
    df[TARGET_COLUMN] = df[TARGET_COLUMN].astype(int)
    invalid_labels = set(df[TARGET_COLUMN].unique()) - {0, 1}
    if invalid_labels:
        raise ValueError(
            f"Target column '{TARGET_COLUMN}' must contain only 0 and 1, found: {invalid_labels}"
        )

    # Fill missing values in text columns and join into a single modeling field
    for col in available_text_cols:
        df[col] = df[col].fillna("").astype(str)

    df["combined_text"] = df[available_text_cols].agg(" ".join, axis=1)
    df["cleaned_text"] = df["combined_text"].map(clean_text)

    # Remove blank rows after HTML stripping / cleaning
    df = df[df["cleaned_text"].str.len() > 0].copy()
    rows_after_empty = len(df)

    duplicates_removed = 0
    conflicting_removed = 0
    if drop_duplicates:
        # Remove texts that appear with conflicting labels to avoid label noise / leakage
        label_counts = df.groupby("cleaned_text")[TARGET_COLUMN].nunique()
        conflicting_texts = label_counts[label_counts > 1].index
        if len(conflicting_texts) > 0:
            before_conflict = len(df)
            df = df[~df["cleaned_text"].isin(conflicting_texts)].copy()
            conflicting_removed = before_conflict - len(df)

        before_dedup = len(df)
        df = df.drop_duplicates(subset=["cleaned_text"], keep="first").copy()
        duplicates_removed = before_dedup - len(df)

    df = df.reset_index(drop=True)
    df["matched_fraud_phrases"] = df["cleaned_text"].map(extract_fraud_phrases)

    if verbose:
        class_counts = df[TARGET_COLUMN].value_counts().sort_index().to_dict()
        legit_count = class_counts.get(0, 0)
        fraud_count = class_counts.get(1, 0)
        total = len(df)
        fraud_pct = (fraud_count / total * 100.0) if total > 0 else 0.0
        print("\n=== EMSCAD Dataset Summary (Real CSV Data) ===")
        print(f"Source file          : {path.resolve()}")
        print(f"Raw rows             : {raw_rows}")
        print(f"After dropping empty : {rows_after_empty}")
        if drop_duplicates:
            print(f"Conflicting removed  : {conflicting_removed}")
            print(f"Duplicates removed   : {duplicates_removed}")
        print(f"Final usable rows    : {total}")
        print(f"Text columns used    : {available_text_cols}")
        print(f"Class 0 (legitimate) : {legit_count}")
        print(f"Class 1 (fraudulent) : {fraud_count} ({fraud_pct:.2f}%)")
        if fraud_count > 0:
            print(f"Imbalance ratio      : {legit_count / fraud_count:.2f}:1 (legit:fraud)")
        print("==============================================\n")

    return df


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Inspect and preprocess the EMSCAD fake job postings CSV dataset."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to fake_job_postings.csv",
    )
    args = parser.parse_args()

    try:
        dataset_df = load_emscad_dataset(args.dataset, verbose=True)
        phrase_hits = dataset_df["matched_fraud_phrases"].map(lambda p: len(p) > 0).sum()
        print(f"Rows containing at least one key fraud phrase: {phrase_hits}")
    except FileNotFoundError:
        raise SystemExit(1)
