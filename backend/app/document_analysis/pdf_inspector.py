"""PDF offer letter inspector using PyMuPDF and pikepdf.

Security & accuracy notes:
- Enforces a strict 5 MB file size limit, MIME validation, and %PDF- magic bytes.
- Processes uploads purely in memory without persisting untrusted files to disk.
- Explicitly notes that metadata anomalies alone do NOT prove forgery.
"""

from __future__ import annotations

import io
import re
from typing import Any

MAX_PDF_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_MIME_TYPES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",  # Only accepted if %PDF- magic bytes also match
    }
)
PDF_MAGIC_BYTES = b"%PDF-"

METADATA_DISCLAIMER = (
    "Important: PDF metadata indicators (creator, producer, modification dates, or "
    "embedded image attributes) do NOT prove forgery or authenticity on their own. "
    "Legitimate companies routinely generate or re-save offer letters using office suites, "
    "design tools, or online PDF utilities, and metadata can be altered or stripped during "
    "normal email or ATS processing."
)

CONSUMER_EDITORS: tuple[str, ...] = (
    "canva",
    "ilovepdf",
    "smallpdf",
    "sejda",
    "photoshop",
    "gimp",
    "picsart",
    "paint",
    "foxit phantompdf",
    "pdfescape",
    "pdffiller",
    "libreoffice",
    "wps",
)

_PDF_DATE_RE = re.compile(r"D:(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})")


def _normalize_pdf_date(raw: str | None) -> str | None:
    if not raw:
        return None
    text = str(raw).strip()
    if not text:
        return None
    match = _PDF_DATE_RE.search(text)
    if match:
        y, mo, d, h, mi, s = match.groups()
        return f"{y}-{mo}-{d}T{h}:{mi}:{s}"
    return text


def _safe_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def validate_pdf_upload(
    content: bytes,
    *,
    content_type: str | None = None,
    filename: str | None = None,
) -> None:
    """Validate PDF size (<= 5 MB), MIME type, and %PDF- magic header."""
    if not content:
        raise ValueError("Uploaded PDF file is empty.")
    if len(content) > MAX_PDF_BYTES:
        raise ValueError(
            f"Uploaded file exceeds the maximum allowed size of {MAX_PDF_BYTES // (1024 * 1024)} MB."
        )

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_TYPES:
        raise ValueError(
            f"Unsupported MIME type '{mime}'. Only PDF files ('application/pdf') are accepted."
        )

    if not content[:8].lstrip().startswith(PDF_MAGIC_BYTES):
        raise ValueError(
            "Invalid PDF file header. The uploaded content does not appear to be a valid PDF."
        )

    if filename and not filename.lower().endswith(".pdf") and mime == "application/octet-stream":
        raise ValueError("File must have a .pdf extension when uploaded with generic MIME type.")


def inspect_pdf_offer_letter(
    content: bytes,
    *,
    content_type: str | None = None,
    filename: str | None = None,
) -> dict[str, Any]:
    """Inspect a PDF offer letter in memory using PyMuPDF and pikepdf."""
    validate_pdf_upload(content, content_type=content_type, filename=filename)

    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf  # type: ignore[no-redef]
        except ImportError as exc:
            raise RuntimeError(
                "PyMuPDF (pymupdf) is not installed. Install it to inspect PDF documents."
            ) from exc

    try:
        import pikepdf
    except ImportError as exc:
        raise RuntimeError(
            "pikepdf is not installed. Install it to inspect PDF metadata and structure."
        ) from exc

    indicators: list[dict[str, Any]] = []
    indicator_score = 0

    def add_indicator(code: str, severity: str, points: int, detail: str) -> None:
        nonlocal indicator_score
        indicators.append(
            {"code": code, "severity": severity, "points": points, "detail": detail}
        )
        indicator_score += points

    # ------------------------------------------------------------------
    # 1. PyMuPDF inspection: metadata, page count, text, embedded images
    # ------------------------------------------------------------------
    pymupdf_metadata: dict[str, Any] = {}
    embedded_images: list[dict[str, Any]] = []
    text_chunks: list[str] = []
    page_count = 0
    is_encrypted = False

    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Unable to parse PDF with PyMuPDF: {exc}") from exc

    try:
        is_encrypted = bool(doc.is_encrypted)
        if is_encrypted:
            add_indicator(
                "encrypted_pdf",
                "info",
                5,
                "PDF is encrypted or password-protected; full content inspection may be limited.",
            )
        page_count = int(doc.page_count)
        raw_meta = doc.metadata or {}
        pymupdf_metadata = {
            "title": _safe_str(raw_meta.get("title")),
            "author": _safe_str(raw_meta.get("author")),
            "subject": _safe_str(raw_meta.get("subject")),
            "keywords": _safe_str(raw_meta.get("keywords")),
            "creator": _safe_str(raw_meta.get("creator")),
            "producer": _safe_str(raw_meta.get("producer")),
            "creation_date": _normalize_pdf_date(raw_meta.get("creationDate")),
            "modification_date": _normalize_pdf_date(raw_meta.get("modDate")),
            "format": _safe_str(raw_meta.get("format")),
        }

        if not is_encrypted:
            seen_xrefs: set[int] = set()
            for page_idx in range(page_count):
                page = doc.load_page(page_idx)
                text_chunks.append(page.get_text("text") or "")

                for img_info in page.get_images(full=True):
                    xref = int(img_info[0])
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    try:
                        extracted = doc.extract_image(xref)
                    except Exception:
                        extracted = {}
                    image_entry: dict[str, Any] = {
                        "page": page_idx + 1,
                        "xref": xref,
                        "width": extracted.get("width") or img_info[2],
                        "height": extracted.get("height") or img_info[3],
                        "bpc": extracted.get("bpc") or img_info[4],
                        "colorspace": _safe_str(extracted.get("colorspace") or img_info[5]),
                        "ext": _safe_str(extracted.get("ext")),
                        "size_bytes": len(extracted.get("image", b"")) if extracted.get("image") else None,
                    }
                    # Attempt lightweight Pillow EXIF / metadata inspection if available
                    if extracted.get("image"):
                        try:
                            from PIL import Image

                            with Image.open(io.BytesIO(extracted["image"])) as pil_img:
                                image_entry["image_mode"] = pil_img.mode
                                image_entry["image_format"] = pil_img.format
                                pil_info: dict[str, Any] = {}
                                for k, v in (pil_img.info or {}).items():
                                    if k in ("dpi", "software", "Software", "Author", "Comment"):
                                        pil_info[str(k)] = str(v)
                                exif = pil_img.getexif() if hasattr(pil_img, "getexif") else None
                                if exif:
                                    # Standard EXIF tags: 305=Software, 306=DateTime, 315=Artist
                                    exif_map = {305: "Software", 306: "DateTime", 315: "Artist"}
                                    for tag_id, tag_name in exif_map.items():
                                        if tag_id in exif:
                                            pil_info[f"exif_{tag_name}"] = str(exif[tag_id])
                                if pil_info:
                                    image_entry["metadata"] = pil_info
                                    if any(
                                        ed in str(pil_info).lower()
                                        for ed in ("photoshop", "canva", "gimp", "picsart")
                                    ):
                                        add_indicator(
                                            "image_editor_metadata",
                                            "low",
                                            10,
                                            f"Embedded image on page {page_idx + 1} contains editing tool metadata "
                                            "(informational only; does not prove forgery).",
                                        )
                        except Exception:
                            pass
                    embedded_images.append(image_entry)
    finally:
        doc.close()

    # ------------------------------------------------------------------
    # 2. pikepdf inspection: docinfo, XMP metadata, PDF version, flags
    # ------------------------------------------------------------------
    pikepdf_info: dict[str, Any] = {}
    xmp_metadata: dict[str, Any] = {}
    pdf_version: str | None = None
    has_javascript = False

    try:
        with pikepdf.open(io.BytesIO(content)) as pdf:
            pdf_version = str(pdf.pdf_version)
            docinfo = pdf.docinfo or {}
            pikepdf_info = {
                "title": _safe_str(docinfo.get("/Title")),
                "author": _safe_str(docinfo.get("/Author")),
                "subject": _safe_str(docinfo.get("/Subject")),
                "keywords": _safe_str(docinfo.get("/Keywords")),
                "creator": _safe_str(docinfo.get("/Creator")),
                "producer": _safe_str(docinfo.get("/Producer")),
                "creation_date": _normalize_pdf_date(_safe_str(docinfo.get("/CreationDate"))),
                "modification_date": _normalize_pdf_date(_safe_str(docinfo.get("/ModDate"))),
            }

            try:
                with pdf.open_metadata() as meta:
                    for key in (
                        "dc:title",
                        "dc:creator",
                        "xmp:CreatorTool",
                        "xmp:CreateDate",
                        "xmp:ModifyDate",
                        "pdf:Producer",
                    ):
                        val = meta.get(key)
                        if val is not None:
                            xmp_metadata[key] = str(val)
            except Exception:
                pass

            # Check for embedded JavaScript actions inside PDF catalog
            try:
                names = pdf.Root.get("/Names")
                if names and "/JavaScript" in names:
                    has_javascript = True
                    add_indicator(
                        "embedded_javascript",
                        "high",
                        35,
                        "PDF contains embedded JavaScript entries, which is unusual and risky for an offer letter.",
                    )
            except Exception:
                pass
    except pikepdf.PasswordError:
        is_encrypted = True
    except Exception as exc:
        add_indicator(
            "pikepdf_parse_warning",
            "low",
            10,
            f"pikepdf reported a structural warning while reading the PDF: {exc}",
        )

    # ------------------------------------------------------------------
    # 3. Informational metadata consistency observations
    # ------------------------------------------------------------------
    creator_producer = " ".join(
        filter(
            None,
            [
                pymupdf_metadata.get("creator"),
                pymupdf_metadata.get("producer"),
                pikepdf_info.get("creator"),
                pikepdf_info.get("producer"),
            ],
        )
    ).lower()

    matched_editors = [tool for tool in CONSUMER_EDITORS if tool in creator_producer]
    if matched_editors:
        add_indicator(
            "consumer_editor_metadata",
            "low",
            10,
            f"PDF creator/producer metadata references consumer/online editor tool(s): "
            f"{', '.join(matched_editors)}. This alone does NOT prove forgery.",
        )

    cdate = pymupdf_metadata.get("creation_date") or pikepdf_info.get("creation_date")
    mdate = pymupdf_metadata.get("modification_date") or pikepdf_info.get("modification_date")
    if cdate and mdate and mdate < cdate:
        add_indicator(
            "date_order_anomaly",
            "low",
            15,
            f"PDF modification date ({mdate}) precedes creation date ({cdate}). "
            "Metadata timestamps can be skewed by software or clocks and do not prove forgery.",
        )
    elif cdate and mdate and cdate != mdate:
        add_indicator(
            "modified_after_creation",
            "info",
            5,
            f"PDF was modified after initial creation (created: {cdate}, modified: {mdate}). "
            "Normal edits/signatures can cause this.",
        )

    if not pymupdf_metadata.get("author") and not pymupdf_metadata.get("creator") and not pymupdf_metadata.get("producer"):
        add_indicator(
            "stripped_or_empty_metadata",
            "info",
            5,
            "PDF metadata fields (author/creator/producer) are empty or stripped. "
            "Many ATS systems strip metadata for privacy.",
        )

    # Cross-check creator/producer mismatch between DocInfo and XMP
    doc_producer = pikepdf_info.get("producer")
    xmp_producer = xmp_metadata.get("pdf:Producer")
    if doc_producer and xmp_producer and doc_producer.strip().lower() != xmp_producer.strip().lower():
        add_indicator(
            "docinfo_xmp_producer_mismatch",
            "low",
            12,
            f"DocInfo producer ('{doc_producer}') differs from XMP producer ('{xmp_producer}'). "
            "This may reflect re-saving or editing, but does not prove forgery alone.",
        )

    extracted_text = "\n".join(text_chunks).strip()
    if page_count > 0 and len(extracted_text) == 0 and embedded_images:
        add_indicator(
            "image_only_pdf",
            "low",
            12,
            "PDF contains embedded image(s) with no selectable text (scanned/image-only document).",
        )

    indicator_score = max(0, min(100, indicator_score))

    return {
        "filename": filename,
        "file_size_bytes": len(content),
        "page_count": page_count,
        "pdf_version": pdf_version,
        "is_encrypted": is_encrypted,
        "has_javascript": has_javascript,
        "metadata": pymupdf_metadata,
        "docinfo_metadata": pikepdf_info,
        "xmp_metadata": xmp_metadata,
        "embedded_image_count": len(embedded_images),
        "embedded_images": embedded_images[:25],  # Cap returned list for response size safety
        "extracted_text_length": len(extracted_text),
        "extracted_text_preview": extracted_text[:1000] if extracted_text else "",
        "extracted_text": extracted_text,
        "metadata_risk_score": indicator_score,
        "indicators": indicators,
        "disclaimer": METADATA_DISCLAIMER,
    }
