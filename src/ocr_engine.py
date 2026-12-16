from pathlib import Path
import os
import shutil
import statistics
import re

from PIL import Image, ImageOps, ImageEnhance, ImageFilter
import pytesseract
from pytesseract import Output
from pypdf import PdfReader
from docx import Document
import pypdfium2 as pdfium

from src.utils import load_config

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"} | IMAGE_EXTENSIONS


def configure_tesseract():
    """Resolve Tesseract explicitly and fail clearly instead of indexing error text."""
    config = load_config().get("ocr", {})
    command = config.get("tesseract_cmd", "").strip()
    if command:
        candidate = Path(command).expanduser()
        if not candidate.is_file():
            raise FileNotFoundError(
                f"Tesseract was configured at '{command}', but that file does not exist. "
                "Install Tesseract or correct ocr.tesseract_cmd in config.json."
            )
        pytesseract.pytesseract.tesseract_cmd = str(candidate)
    else:
        discovered = shutil.which("tesseract")
        if not discovered:
            common_paths = [
                Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
                Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe",
            ]
            discovered = next((str(p) for p in common_paths if p.is_file()), None)
        if discovered:
            pytesseract.pytesseract.tesseract_cmd = discovered
        else:
            raise FileNotFoundError(
                "Tesseract OCR is not installed or not on PATH. Install Tesseract, "
                "or set ocr.tesseract_cmd in config.json to the full path of tesseract.exe."
            )
    os.environ.setdefault("OMP_THREAD_LIMIT", str(config.get("tesseract_threads", 2)))


def clean_extracted_text(text):
    """Remove the known downloader watermark conservatively; preserve other content."""
    cleaned = []
    for line in str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        normalized = re.sub(r"\s+", " ", line).strip()
        if not normalized:
            cleaned.append("")
            continue
        if re.fullmatch(r"scan\s+to\s+download", normalized, flags=re.IGNORECASE):
            continue
        cleaned.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned)).strip()


def preprocess_image(image, max_dimension=2600):
    """Prepare a copy of an image for OCR while keeping useful text detail."""
    image = ImageOps.exif_transpose(image)
    image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)
    image = ImageEnhance.Contrast(image).enhance(1.18)
    return ImageEnhance.Sharpness(image).enhance(1.08)


def extract_image_text(image):
    configure_tesseract()
    config = load_config().get("ocr", {})
    language = config.get("language", "eng")
    max_dimension = int(config.get("max_image_dimension", 2600))
    psm = int(config.get("psm", 3))
    prepared = preprocess_image(image.copy(), max_dimension=max_dimension)
    data = pytesseract.image_to_data(
        prepared,
        lang=language,
        output_type=Output.DICT,
        config=f"--oem 3 --psm {psm}",
        timeout=int(config.get("timeout_seconds", 60)),
    )
    lines, confidences = {}, []
    keys = zip(data["block_num"], data["par_num"], data["line_num"], data["text"], data["conf"])
    for block, paragraph, line, word, raw_conf in keys:
        word = word.strip()
        try:
            confidence = float(raw_conf)
        except (TypeError, ValueError):
            confidence = -1
        if word:
            line_key = (block, paragraph, line)
            lines.setdefault(line_key, []).append(word)
            if confidence >= 0:
                confidences.append(confidence)
    text = clean_extracted_text("\n".join(" ".join(words) for words in lines.values()))
    average_confidence = statistics.mean(confidences) / 100 if confidences else 0.0
    return text, average_confidence


def extract_pdf_text(path, include_warnings=False):
    """Extract selectable PDF text and OCR scanned/image-only pages with PDFium."""
    config = load_config().get("ocr", {})
    dpi = max(120, min(int(config.get("pdf_dpi", 180)), 300))
    reader = PdfReader(str(path))
    page_texts, ocr_confidences = [], []
    scanned_pages, failed_pages, error_details = [], [], []

    pdf = None
    try:
        for page_number, page in enumerate(reader.pages, start=1):
            text = clean_extracted_text(page.extract_text() or "")
            if text:
                page_texts.append(f"[Page {page_number}]\n{text}")
                continue

            scanned_pages.append(page_number)
            if pdf is None:
                pdf = pdfium.PdfDocument(str(path))
            pdf_page = bitmap = image = None
            try:
                pdf_page = pdf[page_number - 1]
                bitmap = pdf_page.render(scale=dpi / 72)
                image = bitmap.to_pil()
                ocr_text, confidence = extract_image_text(image)
                if ocr_text.strip():
                    page_texts.append(f"[Page {page_number} · OCR]\n{ocr_text}")
                    ocr_confidences.append(confidence)
                else:
                    failed_pages.append(page_number)
            except Exception as exc:
                failed_pages.append(page_number)
                error_details.append(f"Page {page_number}: {exc}")
            finally:
                if image is not None:
                    image.close()
                if bitmap is not None:
                    bitmap.close()
                if pdf_page is not None:
                    pdf_page.close()
    finally:
        if pdf is not None:
            pdf.close()

    result = clean_extracted_text("\n\n".join(page_texts))
    confidence = statistics.mean(ocr_confidences) if ocr_confidences else None
    warnings = []
    if failed_pages:
        page_list = ", ".join(map(str, failed_pages))
        if error_details:
            warnings.append(
                f"OCR could not read scanned PDF page(s) {page_list}. "
                f"{error_details[0]}"
            )
        else:
            warnings.append(
                f"OCR found no readable text on scanned PDF page(s) {page_list}."
            )
    # A PDF can contain selectable text on most pages and scanned pages elsewhere.
    # Keep the usable text instead of rejecting the entire document when OCR is unavailable.
    if not result:
        if warnings:
            raise RuntimeError(warnings[0])
        raise RuntimeError("No selectable or OCR-readable text was found in this PDF.")
    if include_warnings:
        return result, confidence, warnings
    return result, confidence


def extract_docx_text(path):
    """Extract Word paragraphs and tables in document order where possible."""
    document = Document(str(path))
    parts = []
    for paragraph in document.paragraphs:
        value = paragraph.text.strip()
        if value:
            parts.append(value)
    for table_number, table in enumerate(document.tables, start=1):
        parts.append(f"[Table {table_number}]")
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " / ") for cell in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return clean_extracted_text("\n".join(parts)), None


def extract_document(path, include_warnings=False):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        result = (clean_extracted_text(path.read_text(encoding="utf-8", errors="replace")), None)
        return (*result, []) if include_warnings else result
    if suffix == ".pdf":
        return extract_pdf_text(path, include_warnings=include_warnings)
    if suffix == ".docx":
        result = extract_docx_text(path)
        return (*result, []) if include_warnings else result
    if suffix in IMAGE_EXTENSIONS:
        with Image.open(path) as image:
            result = extract_image_text(image)
        return (*result, []) if include_warnings else result
    raise ValueError(f"Unsupported file type: {suffix}")
