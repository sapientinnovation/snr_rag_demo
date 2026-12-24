"""Build the SNR Electronics Gemini-embedding index from the source document.

Run from the repository root:
    python backend/scripts/ingest_rag.py

Optional:
    python backend/scripts/ingest_rag.py --source "docs/another-source.docx"
"""
import argparse
import json
import sys
from pathlib import Path

from docx import Document
from google import genai
from google.genai import types

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPOSITORY_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402


DEFAULT_SOURCE = (
    REPOSITORY_ROOT
    / "docs"
    / "SNR_Electronics_Company_Product_Knowledge_Base.docx"
)
INDEX_PATH = REPOSITORY_ROOT / settings.RAG_INDEX_PATH

SOURCE_URLS = [
    "https://www.snrelectronics.in/",
    "https://www.snrelectronics.in/company-profile.htm",
    "https://www.snrelectronics.in/products.htm",
    "https://www.snrelectronics.in/gallery.htm",
    "https://www.snrelectronics.in/contact-us.htm",
]
REVIEW_DATE = "2026-12-23"
BATCH_SIZE = 16
CHUNK_SIZE = 1800
CHUNK_OVERLAP = 250


def extract_docx_text(path: Path) -> str:
    """Extract paragraphs and table cells from a Word document."""
    document = Document(str(path))
    sections: list[str] = []

    for paragraph in document.paragraphs:
        value = paragraph.text.strip()
        if value:
            sections.append(value)

    for table_number, table in enumerate(document.tables, start=1):
        sections.append(f"Table {table_number}")
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " / ") for cell in row.cells]
            row_text = " | ".join(cell for cell in cells if cell)
            if row_text:
                sections.append(row_text)

    return "\n".join(sections)


def read_source(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix in {".md", ".txt"}:
        return path.read_text(encoding="utf-8")
    raise ValueError("Source must be a .docx, .md, or .txt file.")


def split_into_chunks(text: str) -> list[str]:
    """Split text by character windows with overlap, preferring paragraph breaks."""
    normalized = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    chunks: list[str] = []
    start = 0

    while start < len(normalized):
        end = min(start + CHUNK_SIZE, len(normalized))
        if end < len(normalized):
            boundary = normalized.rfind("\n", start + int(CHUNK_SIZE * 0.60), end)
            if boundary > start:
                end = boundary

        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= len(normalized):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)

    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Index SNR Electronics knowledge source.")
    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
        help="Path to the SNR source DOCX, Markdown, or text file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=INDEX_PATH,
        help="Output JSON index path.",
    )
    args = parser.parse_args()

    source_path = args.source if args.source.is_absolute() else REPOSITORY_ROOT / args.source
    output_path = args.output if args.output.is_absolute() else REPOSITORY_ROOT / args.output

    if not source_path.exists():
        raise SystemExit(
            f"Knowledge source not found: {source_path}\n"
            "Place SNR_Electronics_Company_Product_Knowledge_Base.docx in the "
            "repository's docs folder, or pass --source with the correct path."
        )
    if not settings.GOOGLE_API_KEY:
        raise SystemExit(
            "GOOGLE_API_KEY is missing. Add it to the repository-root .env "
            "or backend/.env file."
        )

    source_text = read_source(source_path)
    if not source_text.strip():
        raise SystemExit("The source document did not contain extractable text.")

    chunks = split_into_chunks(source_text)
    client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    indexed_chunks: list[dict] = []

    print(f"Extracted {len(source_text):,} characters; creating {len(chunks)} chunks.")

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start : start + BATCH_SIZE]
        response = client.models.embed_content(
            model=settings.RAG_EMBEDDING_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_DOCUMENT",
                output_dimensionality=settings.RAG_EMBEDDING_DIMENSIONS,
                title="SNR Electronics Company and Product Knowledge Base",
            ),
        )

        embeddings = response.embeddings or []
        if len(embeddings) != len(batch):
            raise RuntimeError(
                f"Embedding count mismatch for batch starting at chunk {start + 1}."
            )

        for offset, (chunk_text, embedding) in enumerate(zip(batch, embeddings)):
            index_number = start + offset + 1
            indexed_chunks.append({
                "id": f"snr-{index_number:04d}",
                "text": chunk_text,
                "embedding": list(embedding.values),
                "metadata": {
                    "source": source_path.name,
                    "source_path": str(source_path.relative_to(REPOSITORY_ROOT))
                    if source_path.is_relative_to(REPOSITORY_ROOT)
                    else str(source_path),
                    "review_date": REVIEW_DATE,
                    "source_urls": SOURCE_URLS,
                },
            })

        print(f"Embedded {min(start + len(batch), len(chunks))}/{len(chunks)} chunks.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "knowledge_base": "SNR Electronics",
        "embedding_model": settings.RAG_EMBEDDING_MODEL,
        "embedding_dimensions": settings.RAG_EMBEDDING_DIMENSIONS,
        "source_file": str(source_path),
        "review_date": REVIEW_DATE,
        "chunk_count": len(indexed_chunks),
        "chunks": indexed_chunks,
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"RAG index created successfully: {output_path}")
    print(f"Indexed chunks: {len(indexed_chunks)}")


if __name__ == "__main__":
    main()
