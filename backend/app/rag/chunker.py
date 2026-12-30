import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class KnowledgeChunk:
    chunk_id: str
    doc_id: str
    title: str
    section: str
    source: str
    category: str
    language: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


def _detect_language(text: str) -> str:
    devanagari = sum(1 for c in text if "\u0900" <= c <= "\u097f")
    return "hi" if devanagari > 12 else "en"


def _infer_category(filename: str, text: str) -> str:
    low = (filename + " " + text[:200]).lower()
    if "price" in low or "charge" in low or "₹" in text:
        return "pricing"
    if "safety" in low or "hazard" in low or "burning" in low:
        return "safety"
    if "faq" in low or "warranty" in low:
        return "faq"
    return "general"


def chunk_markdown_document(
    doc_id: str, title: str, text: str, source: str, category: str | None = None
) -> list[KnowledgeChunk]:
    """Splits markdown documents by level-2 headings preserving section context."""
    cat = category or _infer_category(source, text)
    sections = re.split(r"(?m)^##\s+", text)
    chunks: list[KnowledgeChunk] = []

    for idx, raw_section in enumerate(sections):
        cleaned = raw_section.strip()
        if not cleaned:
            continue
        lines = cleaned.splitlines()
        if idx == 0 and lines[0].startswith("# "):
            heading = lines[0].lstrip("# ").strip()
            body = "\n".join(lines[1:]).strip()
            if not body:
                continue
        else:
            heading = lines[0].strip()
            body = "\n".join(lines[1:]).strip() or heading

        digest = hashlib.sha1(f"{doc_id}:{heading}:{body[:80]}".encode("utf-8")).hexdigest()[:10]
        chunks.append(
            KnowledgeChunk(
                chunk_id=f"{doc_id}-{idx}-{digest}",
                doc_id=doc_id,
                title=title,
                section=heading,
                source=source,
                category=cat,
                language=_detect_language(body),
                content=f"{heading}\n{body}",
                metadata={
                    "char_count": len(body),
                    "has_rupee_prices": "₹" in body,
                    "mentions_escalation": any(
                        w in body.lower()
                        for w in ("escalate", "human", "cannot be quoted", "मानव सहायता")
                    ),
                },
            )
        )
    return chunks


def load_corpus_directory(corpus_dir: Path) -> tuple[list[dict[str, Any]], list[KnowledgeChunk]]:
    documents: list[dict[str, Any]] = []
    chunks: list[KnowledgeChunk] = []
    if not corpus_dir.exists():
        return documents, chunks

    for path in sorted(corpus_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        doc_id = path.stem
        first_line = next((ln for ln in raw.splitlines() if ln.strip()), path.stem)
        title = first_line.lstrip("# ").strip()
        doc_chunks = chunk_markdown_document(
            doc_id=doc_id,
            title=title,
            text=raw,
            source=path.name,
        )
        documents.append(
            {
                "doc_id": doc_id,
                "title": title,
                "source": path.name,
                "category": _infer_category(path.name, raw),
                "chunk_count": len(doc_chunks),
                "char_count": len(raw),
                "content": raw,
            }
        )
        chunks.extend(doc_chunks)
    return documents, chunks
