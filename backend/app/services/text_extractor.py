from io import BytesIO
from pathlib import Path

import fitz
import pytesseract
from docx import Document
from PIL import Image
from pypdf import PdfReader

from app.core.config import settings


def _clean_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def extract_text_from_pdf_layer(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    pages: list[str] = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return _clean_text("\n".join(pages))


def _pixmap_to_image(pixmap: fitz.Pixmap) -> Image.Image:
    if pixmap.alpha:
        pixmap = fitz.Pixmap(fitz.csRGB, pixmap)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def extract_text_from_pdf_ocr(content: bytes) -> str:
    document = fitz.open(stream=content, filetype="pdf")
    zoom = settings.pdf_ocr_dpi / 72
    matrix = fitz.Matrix(zoom, zoom)
    pages: list[str] = []

    page_count = min(document.page_count, settings.max_ocr_pages)
    for page_index in range(page_count):
        page = document.load_page(page_index)
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        image = _pixmap_to_image(pixmap)
        pages.append(pytesseract.image_to_string(image, lang=settings.ocr_languages))

    document.close()
    return _clean_text("\n".join(pages))


def extract_text_from_pdf(content: bytes) -> str:
    text = extract_text_from_pdf_layer(content)
    if text:
        return text
    return extract_text_from_pdf_ocr(content)


def extract_text_from_docx(content: bytes) -> str:
    document = Document(BytesIO(content))
    return _clean_text("\n".join(paragraph.text for paragraph in document.paragraphs))


def extract_text(content: bytes, path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(content)
    if ext == ".docx":
        return extract_text_from_docx(content)
    raise ValueError("Unsupported file type")
