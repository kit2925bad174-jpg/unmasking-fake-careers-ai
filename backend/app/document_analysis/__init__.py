"""PDF document inspection package."""

from app.document_analysis.pdf_inspector import (
    MAX_PDF_BYTES,
    inspect_pdf_offer_letter,
)

__all__ = ["MAX_PDF_BYTES", "inspect_pdf_offer_letter"]
