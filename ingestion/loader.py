"""Utilities to normalize heterogeneous GreenHorizon documents into text."""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import tempfile
import zipfile
from dataclasses import dataclass, field
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, cast

logger = logging.getLogger(__name__)


@dataclass
class Document:
    """Lightweight representation of loaded content."""

    path: Path
    text: str
    metadata: Dict[str, Any]
    related_documents: List["Document"] = field(default_factory=list)  # For images extracted from parent docs


# Global vision client instance (lazy loaded)
_vision_client: Optional[Any] = None
_processed_data_dir: Optional[Path] = None


Parser = Callable[[Path], Document]


def set_vision_client(client: Any) -> None:
    """Set the global vision client for image processing."""
    global _vision_client
    _vision_client = client


def set_processed_data_dir(directory: Path | str) -> None:
    """Set the directory for saving processed image descriptions."""
    global _processed_data_dir
    _processed_data_dir = Path(directory)
    _processed_data_dir.mkdir(parents=True, exist_ok=True)


def get_vision_client() -> Optional[Any]:
    """Get the global vision client instance."""
    return _vision_client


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
    text = _read_text(path)
    docs = [d for d in yaml.safe_load_all(text) if d is not None]
    text = json.dumps(docs, indent=2, ensure_ascii=False)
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
    """
    Parse DOCX file including text content and embedded images.
    
    Returns:
        Document with text content and related image documents
    """
    try:
        from docx import Document as DocxDocument
    except ImportError:  # pragma: no cover - optional dependency
        return Document(path=path, text="", metadata={"extension": ".docx", "warning": "python-docx missing"})
    
    doc = DocxDocument(str(path))
    parts: List[str] = []
    related_docs: List[Document] = []
    
    # Extract text content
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
    
    # Extract and process embedded images
    vision_client = get_vision_client()
    if vision_client and _processed_data_dir:
        try:
            image_count = 0
            temp_dir = Path(tempfile.mkdtemp())
            
            # Extract images from document relationships
            for rel in doc.part.rels.values():
                if "image" in rel.target_ref:
                    image_count += 1
                    image_data = rel.target_part.blob
                    
                    # Determine image extension from content type
                    content_type = rel.target_part.content_type
                    ext = ".png"
                    if "jpeg" in content_type or "jpg" in content_type:
                        ext = ".jpg"
                    elif "gif" in content_type:
                        ext = ".gif"
                    elif "bmp" in content_type:
                        ext = ".bmp"
                    
                    # Save temporary image file
                    temp_image_path = temp_dir / f"{path.stem}_image_{image_count:03d}{ext}"
                    temp_image_path.write_bytes(image_data)
                    
                    # Process image with vision model
                    image_doc = parse_image(temp_image_path, parent_doc=str(path))
                    related_docs.append(image_doc)
            
            if image_count > 0:
                logger.info("Extracted and analyzed %d images from DOCX: %s", image_count, path.name)
        
        except Exception as e:
            logger.warning("Failed to extract images from DOCX %s: %s", path, e)
    
    metadata = {
        "extension": ".docx",
        "embedded_images_count": len(related_docs),
    }
    
    main_doc = Document(path=path, text=text, metadata=metadata)
    main_doc.related_documents = related_docs
    
    return main_doc


def parse_pptx(path: Path) -> Document:
    """
    Parse PPTX file including text content and embedded images.
    
    Returns:
        Document with text content and related image documents
    """
    try:
        from pptx import Presentation
    except ImportError:  # pragma: no cover - optional dependency
        return Document(path=path, text="", metadata={"extension": ".pptx", "warning": "python-pptx missing"})
    
    presentation = Presentation(str(path))
    parts: List[str] = []
    related_docs: List[Document] = []
    
    # Extract text content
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
    
    # Extract and process embedded images
    vision_client = get_vision_client()
    if vision_client and _processed_data_dir:
        try:
            image_count = 0
            temp_dir = Path(tempfile.mkdtemp())
            
            for slide_number, slide in enumerate(presentation.slides, start=1):
                for shape in slide.shapes:
                    if hasattr(shape, "image"):
                        image_count += 1
                        image = shape.image  # type: ignore[attr-defined]
                        
                        # Determine extension from content type
                        ext = image.ext or ".png"
                        if not ext.startswith("."):
                            ext = f".{ext}"
                        
                        # Save temporary image file
                        temp_image_path = temp_dir / f"{path.stem}_slide{slide_number:03d}_image_{image_count:03d}{ext}"
                        temp_image_path.write_bytes(image.blob)
                        
                        # Process image with vision model
                        image_doc = parse_image(temp_image_path, parent_doc=str(path))
                        # Add slide context to metadata
                        image_doc.metadata["slide_number"] = slide_number
                        related_docs.append(image_doc)
            
            if image_count > 0:
                logger.info("Extracted and analyzed %d images from PPTX: %s", image_count, path.name)
        
        except Exception as e:
            logger.warning("Failed to extract images from PPTX %s: %s", path, e)
    
    metadata = {
        "extension": ".pptx",
        "embedded_images_count": len(related_docs),
    }
    
    main_doc = Document(path=path, text=text, metadata=metadata)
    main_doc.related_documents = related_docs
    
    return main_doc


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


def parse_image(path: Path, parent_doc: Optional[str] = None) -> Document:
    """
    Parse image file with vision model analysis.
    
    Args:
        path: Path to the image file
        parent_doc: Optional parent document path (for images from ZIP/DOCX/PPTX)
    
    Returns:
        Document with detailed image description or basic metadata
    """
    metadata: Dict[str, Any] = {
        "extension": path.suffix.lower(),
        "mode": None,
        "size": None,
        "parent_document": parent_doc,
    }
    
    # Extract basic image metadata
    try:
        from PIL import Image, ExifTags
    except ImportError:  # pragma: no cover - optional dependency
        text = "[Binary image not parsed; Pillow missing]"
        return Document(path=path, text=text, metadata=metadata)
    
    try:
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
    except Exception as e:
        logger.warning("Failed to extract image metadata from %s: %s", path, e)
        text = f"[Image file {path.name} - metadata extraction failed]"
        return Document(path=path, text=text, metadata=metadata)
    
    # Try to get detailed description from vision model
    vision_client = get_vision_client()
    if vision_client and _processed_data_dir:
        try:
            # Run async analysis in sync context
            description = asyncio.run(vision_client.analyze_image(path))
            
            if description:
                # Save description to processed data directory
                if parent_doc:
                    # Create subdirectory structure for extracted images
                    parent_name = Path(parent_doc).stem
                    image_dir = _processed_data_dir / parent_name / "images"
                else:
                    image_dir = _processed_data_dir / "images"
                
                image_dir.mkdir(parents=True, exist_ok=True)
                
                # Create descriptive filename
                desc_filename = f"{path.stem}_description.txt"
                desc_path = image_dir / desc_filename
                
                # Write description to file
                desc_path.write_text(description, encoding="utf-8")
                
                metadata["vision_analysis"] = True
                metadata["description_file"] = str(desc_path)
                
                # Create comprehensive text combining metadata and description
                text_parts = [
                    f"Image Analysis: {path.name}",
                    f"Dimensions: {metadata['size']}, Mode: {metadata['mode']}",
                ]
                
                if parent_doc:
                    text_parts.append(f"Source: Extracted from {parent_doc}")
                
                text_parts.append("\n=== Detailed Visual Analysis ===\n")
                text_parts.append(description)
                
                text = "\n".join(text_parts)
                
                logger.info("Generated vision analysis for image: %s", path.name)
            else:
                # Fallback to basic description
                text = f"Image file {path.name} ({metadata['size']}, mode {metadata['mode']})"
                metadata["vision_analysis"] = False
                logger.warning("Vision model returned empty description for: %s", path.name)
        
        except Exception as e:
            # Fallback to basic description on any error
            logger.error("Vision analysis failed for %s: %s", path, e)
            text = f"Image file {path.name} ({metadata['size']}, mode {metadata['mode']})"
            metadata["vision_analysis"] = False
    else:
        # No vision client available, use basic description
        text = f"Image file {path.name} ({metadata['size']}, mode {metadata['mode']})"
        metadata["vision_analysis"] = False
    
    return Document(path=path, text=text, metadata=metadata)


def parse_zip(path: Path) -> Document:
    """
    Parse ZIP archive including text files and images.
    
    Returns:
        Document with archive content and related image documents
    """
    snippets: List[str] = []
    related_docs: List[Document] = []
    metadata: Dict[str, Any] = {"extension": ".zip", "members": []}
    
    # Image extensions to process with vision model
    image_extensions = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}
    
    vision_client = get_vision_client()
    temp_dir = None
    
    if vision_client and _processed_data_dir:
        temp_dir = Path(tempfile.mkdtemp())
    
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            metadata["members"].append({"name": info.filename, "size": info.file_size})
            
            if info.is_dir() or info.file_size > 200_000:
                continue
            
            # Check if it's an image file
            file_ext = Path(info.filename).suffix.lower()
            
            if file_ext in image_extensions and temp_dir:
                # Extract and process image
                try:
                    with archive.open(info) as handle:
                        image_data = handle.read()
                    
                    # Save to temporary file
                    temp_image_path = temp_dir / Path(info.filename).name
                    temp_image_path.write_bytes(image_data)
                    
                    # Process with vision model
                    image_doc = parse_image(temp_image_path, parent_doc=f"{path.name}/{info.filename}")
                    image_doc.metadata["archive_path"] = info.filename
                    related_docs.append(image_doc)
                    
                except Exception as e:
                    logger.warning("Failed to process image %s from ZIP %s: %s", info.filename, path, e)
            
            else:
                # Process as text file
                try:
                    with archive.open(info) as handle:
                        payload = handle.read()
                    
                    try:
                        data = payload.decode("utf-8")
                    except UnicodeDecodeError:
                        data = payload.decode("utf-8", errors="ignore")
                    
                    snippet = data.strip()
                    if snippet:
                        snippets.append(f"### {info.filename}\n{snippet}")
                
                except Exception as e:
                    logger.warning("Failed to read file %s from ZIP %s: %s", info.filename, path, e)
    
    # Build main text content
    if snippets:
        text = "\n\n".join(snippets)
    else:
        # add the name of the files in the archive if no text was extracted
        text = "\n\n".join([f"File: {info.filename} (size: {info.file_size})" for info in archive.infolist() if not info.is_dir()])

    if related_docs:
        text += f"\n\n[Archive contains {len(related_docs)} images that have been analyzed separately]"
    
    metadata["embedded_images_count"] = len(related_docs)
    
    main_doc = Document(path=path, text=text, metadata=metadata)
    main_doc.related_documents = related_docs
    
    logger.info("Processed ZIP archive %s: %d text files, %d images", path.name, len(snippets), len(related_docs))
    
    return main_doc


def parse_binary_fallback(path: Path) -> Document:
    metadata = {"extension": path.suffix.lower(), "warning": "No parser available; binary content not extracted."}
    return Document(path=path, text="", metadata=metadata)


PARSER_REGISTRY: Dict[str, Parser] = {
    # Plain text and markup
    "": parse_plain_text,
    ".txt": parse_plain_text,
    ".log": parse_plain_text,
    ".md": parse_plain_text,
    ".mdx": parse_plain_text,
    ".mdown": parse_plain_text,
    ".rst": parse_plain_text,
    ".tex": parse_plain_text,
    ".rtf": parse_plain_text,
    
    # Structured data
    ".json": parse_json,
    ".csv": parse_csv,
    ".yml": parse_yaml,
    ".yaml": parse_yaml,
    ".xml": parse_plain_text,
    
    # Web formats
    ".html": parse_html,
    ".htm": parse_html,
    ".mht": parse_html,
    ".mhtml": parse_html,
    
    # Email formats
    ".eml": parse_eml,
    ".emlx": parse_eml,
    ".msg": parse_eml,
    
    # Office documents
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".pptx": parse_pptx,
    ".xlsx": parse_xlsx,
    ".odt": parse_docx,  # OpenDocument Text (similar to DOCX)
    ".odp": parse_pptx,  # OpenDocument Presentation (similar to PPTX)
    ".ods": parse_xlsx,  # OpenDocument Spreadsheet (similar to XLSX)
    
    # Other formats
    ".vcf": parse_plain_text,  # vCard format
    ".ics": parse_plain_text,  # iCalendar format
    ".epub": parse_binary_fallback,  # eBook format (needs special handling)
    
    # Image formats
    ".png": parse_image,
    ".jpg": parse_image,
    ".jpeg": parse_image,
    ".gif": parse_image,
    ".bmp": parse_image,
    ".tiff": parse_image,
    ".webp": parse_image,
    
    # Archive formats
    ".zip": parse_zip,
    ".tar": parse_binary_fallback,
    ".tgz": parse_binary_fallback,
    ".rar": parse_binary_fallback,
    ".7z": parse_binary_fallback,
    
    # Programming languages
    ".py": parse_plain_text,
    ".java": parse_plain_text,
    ".js": parse_plain_text,
    ".ts": parse_plain_text,
    ".go": parse_plain_text,
    ".rb": parse_plain_text,
    ".php": parse_plain_text,
    ".c": parse_plain_text,
    ".cpp": parse_plain_text,
    ".h": parse_plain_text,
    ".rs": parse_plain_text,
    ".swift": parse_plain_text,
    ".kt": parse_plain_text,
    ".scala": parse_plain_text,
    
    # Shell scripts
    ".sh": parse_plain_text,
    ".zsh": parse_plain_text,
    ".bat": parse_plain_text,
    ".ps1": parse_plain_text,
}


def register_parser(extension: str, parser: Parser) -> None:
    PARSER_REGISTRY[extension.lower()] = parser


def load_document(path: Path | str) -> Document:
    """
    Load a single document from path.
    
    Returns:
        Document with potential related documents (e.g., extracted images)
    """
    target = _ensure_path(path)
    parser = PARSER_REGISTRY.get(target.suffix.lower(), parse_binary_fallback)
    return parser(target)


def load_documents(paths: Iterable[Path | str]) -> List[Document]:
    """
    Load multiple documents from paths.
    
    Returns:
        Flattened list of documents including all related documents
    """
    all_docs: List[Document] = []
    
    for path in paths:
        main_doc = load_document(path)
        all_docs.append(main_doc)
        
        # Add related documents (e.g., images from ZIP/DOCX/PPTX)
        if main_doc.related_documents:
            all_docs.extend(main_doc.related_documents)
    
    return all_docs
