"""Format-specific text and metadata extraction for uploaded study documents."""

import csv
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List

from docx import Document as DocxDocument
from pypdf import PdfReader

logger = logging.getLogger(__name__)


@dataclass
class ExtractedSegment:
    """Normalized extracted page or logical section from a source document."""

    page_number: int
    text: str
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_number": self.page_number,
            "text": self.text,
            "metadata": self.metadata,
        }


def _decode_text_file(file_path: Path) -> str:
    """Read a text-based file with UTF-8 first and latin-1 fallback."""
    raw = file_path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Unable to decode file as readable text.")


def extract_pdf(file_path: Path) -> List[ExtractedSegment]:
    """Extract text from each PDF page while preserving 1-based page numbers."""
    reader = PdfReader(str(file_path))
    segments: List[ExtractedSegment] = []

    for index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            segments.append(
                ExtractedSegment(
                    page_number=index,
                    text=text,
                    metadata={"source_type": "pdf", "total_pdf_pages": len(reader.pages)},
                )
            )

    if not segments:
        raise ValueError(
            "No selectable text could be extracted from this PDF. "
            "Scanned image-only PDFs require OCR before ingestion."
        )
    return segments


def extract_docx(file_path: Path) -> List[ExtractedSegment]:
    """Extract paragraphs, tables, and structural metadata from a DOCX file."""
    doc = DocxDocument(str(file_path))
    core = doc.core_properties
    base_meta = {
        "source_type": "docx",
        "doc_title": core.title or None,
        "doc_author": core.author or None,
    }

    sections: List[tuple[str, List[str]]] = []
    current_heading = "Document Overview"
    current_lines: List[str] = []

    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = paragraph.style.name if paragraph.style else ""
        if style_name.startswith("Heading"):
            if current_lines:
                sections.append((current_heading, current_lines))
            current_heading = text
            current_lines = [text]
        else:
            current_lines.append(text)

    for table_idx, table in enumerate(doc.tables, start=1):
        rows_text: List[str] = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                rows_text.append(" | ".join(cells))
        if rows_text:
            current_lines.append(f"[Table {table_idx}]\n" + "\n".join(rows_text))

    if current_lines:
        sections.append((current_heading, current_lines))

    segments: List[ExtractedSegment] = []
    for index, (heading, lines) in enumerate(sections, start=1):
        combined = "\n".join(lines).strip()
        if combined:
            segments.append(
                ExtractedSegment(
                    page_number=index,
                    text=combined,
                    metadata={**base_meta, "section_heading": heading},
                )
            )

    if not segments:
        raise ValueError("The uploaded DOCX document contains no readable text.")
    return segments


def extract_plain_text(file_path: Path, source_type: str) -> List[ExtractedSegment]:
    """Extract text from TXT or Markdown files, splitting Markdown by top headings."""
    content = _decode_text_file(file_path).strip()
    if not content:
        raise ValueError("The uploaded text file is empty.")

    if source_type == "md":
        sections: List[tuple[str, List[str]]] = []
        current_heading = "Introduction"
        current_lines: List[str] = []

        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                if current_lines:
                    sections.append((current_heading, current_lines))
                current_heading = stripped.lstrip("#").strip() or "Section"
                current_lines = [line]
            else:
                current_lines.append(line)

        if current_lines:
            sections.append((current_heading, current_lines))

        segments = [
            ExtractedSegment(
                page_number=idx,
                text="\n".join(lines).strip(),
                metadata={"source_type": "md", "section_heading": heading},
            )
            for idx, (heading, lines) in enumerate(sections, start=1)
            if "\n".join(lines).strip()
        ]
        if segments:
            return segments

    return [
        ExtractedSegment(
            page_number=1,
            text=content,
            metadata={"source_type": source_type},
        )
    ]


def extract_csv(file_path: Path) -> List[ExtractedSegment]:
    """Extract CSV rows while preserving column headers and row numbers."""
    raw_text = _decode_text_file(file_path)
    lines = [line for line in raw_text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("The uploaded CSV file is empty.")

    reader = csv.reader(lines)
    rows = list(reader)
    if not rows:
        raise ValueError("No rows found in CSV file.")

    headers = [col.strip() or f"column_{idx}" for idx, col in enumerate(rows[0], start=1)]
    data_rows = rows[1:] if len(rows) > 1 else []

    if not data_rows:
        return [
            ExtractedSegment(
                page_number=1,
                text="Columns: " + ", ".join(headers),
                metadata={"source_type": "csv", "columns": headers, "row_count": 0},
            )
        ]

    # Group rows into logical batches of 25 rows per segment for clean citation browsing
    batch_size = 25
    segments: List[ExtractedSegment] = []
    for batch_idx in range(0, len(data_rows), batch_size):
        batch = data_rows[batch_idx : batch_idx + batch_size]
        formatted_rows: List[str] = []
        for offset, row in enumerate(batch, start=batch_idx + 1):
            pairs = [
                f"{headers[col_idx] if col_idx < len(headers) else f'col_{col_idx + 1}'}: {val.strip()}"
                for col_idx, val in enumerate(row)
            ]
            formatted_rows.append(f"Row {offset}: " + " | ".join(pairs))

        segments.append(
            ExtractedSegment(
                page_number=(batch_idx // batch_size) + 1,
                text="\n".join(formatted_rows),
                metadata={
                    "source_type": "csv",
                    "columns": headers,
                    "row_start": batch_idx + 1,
                    "row_end": batch_idx + len(batch),
                },
            )
        )

    return segments


def extract_document_segments(file_path: Path, file_type: str) -> List[ExtractedSegment]:
    """Dispatch extraction by normalized file extension."""
    normalized = file_type.lower().lstrip(".")
    if normalized == "pdf":
        return extract_pdf(file_path)
    if normalized == "docx":
        return extract_docx(file_path)
    if normalized in ("txt", "md"):
        return extract_plain_text(file_path, source_type=normalized)
    if normalized == "csv":
        return extract_csv(file_path)
    raise ValueError(f"Unsupported file type: {file_type}")


def save_extracted_segments(
    extracted_path: Path, segments: List[ExtractedSegment]
) -> None:
    """Persist extracted page segments as UTF-8 JSON for downstream chunking."""
    extracted_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [segment.to_dict() for segment in segments]
    extracted_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_extracted_segments(extracted_path: Path) -> List[dict[str, Any]]:
    """Read previously extracted JSON segments from disk."""
    if not extracted_path.exists():
        return []
    return json.loads(extracted_path.read_text(encoding="utf-8"))
