"""Utilities to normalize heterogeneous GreenHorizon documents into text."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, cast


@dataclass
class Document:
    """Lightweight representation of loaded content."""

    path: Path
    text: str
    metadata: Dict[str, Any]


Parser = Callable[[Path], Document]


def _ensure_path(path: Path | str) -> Path:
    return path if isinstance(path, Path) else Path(path)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="ignore")


def parse_plain_text(path: Path) -> Document:
    text = _read_text(path)
    return Document(path=path, text=text, metadata={"extension": path.suffix.lower() or ""})


def parse_csv(path: Path) -> Document:
    buffer = io.StringIO(_read_text(path))
    reader = csv.reader(buffer)
    rows = [", ".join(cell.strip() for cell in row) for row in reader]
    text = "\n".join(rows)
    return Document(path=path, text=text, metadata={"extension": ".csv"})


def parse_json(path: Path) -> Document:
    data = json.loads(_read_text(path))
    text = json.dumps(data, indent=2, ensure_ascii=False)
    return Document(path=path, text=text, metadata={"extension": ".json"})


def parse_yaml(path: Path) -> Document:
    try:
        import yaml
    except ImportError:  # pragma: no cover - optional dependency
        return parse_plain_text(path)
    data = yaml.safe_load(_read_text(path))
    text = json.dumps(data, indent=2, ensure_ascii=False)
    return Document(path=path, text=text, metadata={"extension": path.suffix.lower()})


def parse_pdf(path: Path) -> Document:
    parts: List[str] = []
    try:
        import pdfplumber
    except ImportError:  # pragma: no cover - optional dependency
        pdfplumber = None
    if pdfplumber:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text() or ""
                if extracted:
                    parts.append(extracted.strip())
    else:
        try:
            import PyPDF2
        except ImportError:  # pragma: no cover - optional dependency
            PyPDF2 = None
        if PyPDF2:  # pragma: no cover
            with path.open("rb") as handle:
                reader = PyPDF2.PdfReader(handle)
                for page in reader.pages:
                    text = page.extract_text() or ""
                    if text:
                        parts.append(text.strip())
    if not parts:
        parts.append("[No text extracted from PDF]")
    text = "\n\n".join(parts)
    return Document(path=path, text=text, metadata={"extension": ".pdf"})


def parse_docx(path: Path) -> Document:
    try:
        from docx import Document as DocxDocument
    except ImportError:  # pragma: no cover - optional dependency
        return Document(path=path, text="", metadata={"extension": ".docx", "warning": "python-docx missing"})
    doc = DocxDocument(str(path))
    parts: List[str] = []
    for paragraph in doc.paragraphs:
        content = paragraph.text.strip()
        if content:
            parts.append(content)
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text)
            if row_text:
                parts.append(row_text)
    text = "\n".join(parts)
    return Document(path=path, text=text, metadata={"extension": ".docx"})


def parse_pptx(path: Path) -> Document:
    try:
        from pptx import Presentation
    except ImportError:  # pragma: no cover - optional dependency
        return Document(path=path, text="", metadata={"extension": ".pptx", "warning": "python-pptx missing"})
    presentation = Presentation(str(path))
    parts: List[str] = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        slide_parts: List[str] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text_frame = shape.text_frame  # type: ignore[attr-defined]
                paragraphs = [p.text.strip() for p in text_frame.paragraphs if p.text]
                content = "\n".join(fragment for fragment in paragraphs if fragment)
                if content:
                    slide_parts.append(content)
        if slide_parts:
            parts.append(f"Slide {slide_number}:\n" + "\n".join(slide_parts))
    text = "\n\n".join(parts)
    return Document(path=path, text=text, metadata={"extension": ".pptx"})


def parse_xlsx(path: Path) -> Document:
    try:
        import openpyxl
    except ImportError:  # pragma: no cover - optional dependency
        return Document(path=path, text="", metadata={"extension": ".xlsx", "warning": "openpyxl missing"})
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheets: List[str] = []
    for name in workbook.sheetnames:
        ws = workbook[name]
        rows: List[str] = []
        for row in ws.iter_rows(values_only=True):
            cells = ["" if cell is None else str(cell) for cell in row]
            cleaned = ", ".join(cells).strip(", ")
            if cleaned:
                rows.append(cleaned)
        if rows:
            sheets.append(f"Sheet: {name}\n" + "\n".join(rows))
    text = "\n\n".join(sheets)
    return Document(path=path, text=text, metadata={"extension": ".xlsx"})


def parse_html(path: Path) -> Document:
    try:
        from bs4 import BeautifulSoup
    except ImportError:  # pragma: no cover - optional dependency
        return parse_plain_text(path)
    soup = BeautifulSoup(_read_text(path), "html.parser")
    text = soup.get_text("\n")
    metadata = {"extension": ".html", "title": soup.title.string if soup.title else None}
    return Document(path=path, text=text, metadata=metadata)


def parse_eml(path: Path) -> Document:
    with path.open("rb") as handle:
        message = BytesParser(policy=policy.default).parse(handle)
    headers = {
        "from": message.get("From"),
        "to": message.get("To"),
        "cc": message.get("Cc"),
        "subject": message.get("Subject"),
        "date": message.get("Date"),
    }
    parts: List[str] = []
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                try:
                    parts.append(part.get_content())
                except Exception:  # pragma: no cover - robustness guard
                    payload = cast(bytes, part.get_payload(decode=True) or b"")
                    parts.append(payload.decode("utf-8", errors="ignore"))
    else:
        plain = message.get_body(preferencelist=("plain",))
        if plain is not None:
            parts.append(plain.get_content())
        else:
            parts.append(message.get_content())
    text = "\n".join(fragment.strip() for fragment in parts if fragment)
    return Document(path=path, text=text, metadata={"extension": ".eml", **headers})


def parse_image(path: Path) -> Document:
    metadata: Dict[str, Any] = {"extension": path.suffix.lower(), "mode": None, "size": None}
    try:
        from PIL import Image, ExifTags
    except ImportError:  # pragma: no cover - optional dependency
        text = "[Binary image not parsed; Pillow missing]"
        return Document(path=path, text=text, metadata=metadata)
    with Image.open(path) as img:
        metadata["mode"] = img.mode
        metadata["size"] = f"{img.width}x{img.height}"
        exif_data = img.getexif() if hasattr(img, "getexif") else None
        if exif_data:
            decoded: Dict[str, Any] = {}
            for key, value in exif_data.items():
                label = ExifTags.TAGS.get(key, str(key))
                decoded[label] = value
            metadata["exif"] = decoded
    text = f"Image file {path.name} ({metadata['size']}, mode {metadata['mode']})"
    return Document(path=path, text=text, metadata=metadata)


def parse_zip(path: Path) -> Document:
    snippets: List[str] = []
    metadata: Dict[str, Any] = {"extension": ".zip", "members": []}
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            metadata["members"].append({"name": info.filename, "size": info.file_size})
            if info.is_dir() or info.file_size > 200_000:
                continue
            with archive.open(info) as handle:
                payload = handle.read()
            try:
                data = payload.decode("utf-8")
            except UnicodeDecodeError:
                data = payload.decode("utf-8", errors="ignore")
            snippet = data.strip()
            if snippet:
                snippets.append(f"### {info.filename}\n{snippet}")
    text = "\n\n".join(snippets) if snippets else "[Archive members indexed; no text extracted]"
    return Document(path=path, text=text, metadata=metadata)


def parse_binary_fallback(path: Path) -> Document:
    metadata = {"extension": path.suffix.lower(), "warning": "No parser available; binary content not extracted."}
    return Document(path=path, text="", metadata=metadata)


PARSER_REGISTRY: Dict[str, Parser] = {
    "": parse_plain_text,
    ".txt": parse_plain_text,
    ".log": parse_plain_text,
    ".md": parse_plain_text,
    ".tex": parse_plain_text,
    ".py": parse_plain_text,
    ".json": parse_json,
    ".csv": parse_csv,
    ".yml": parse_yaml,
    ".yaml": parse_yaml,
    ".html": parse_html,
    ".eml": parse_eml,
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".pptx": parse_pptx,
    ".xlsx": parse_xlsx,
    ".gif": parse_image,
    ".jpg": parse_image,
    ".jpeg": parse_image,
    ".png": parse_image,
    ".zip": parse_zip,
}


def register_parser(extension: str, parser: Parser) -> None:
    PARSER_REGISTRY[extension.lower()] = parser


def load_document(path: Path | str) -> Document:
    target = _ensure_path(path)
    parser = PARSER_REGISTRY.get(target.suffix.lower(), parse_binary_fallback)
    return parser(target)


def load_documents(paths: Iterable[Path | str]) -> List[Document]:
    return [load_document(path) for path in paths]
