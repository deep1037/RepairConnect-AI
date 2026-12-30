"""Hybrid RAG Retriever combining BM25 lexical search + TF-IDF semantic cosine similarity.

Fuses ranked lists using Reciprocal Rank Fusion (RRF), computes grounded confidence
scores, attaches source citations, and detects unsupported / unknown-price questions so
the system never hallucinates repair costs or safety advice.
"""

import re
from pathlib import Path
from typing import Any, Optional

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.db.mongo import get_mongo_db
from app.rag.chunker import KnowledgeChunk, chunk_markdown_document, load_corpus_directory

CORPUS_DIR = Path(__file__).resolve().parent / "corpus"

_TOKEN_RE = re.compile(r"[\w\u0900-\u097f]+", re.UNICODE)

# Keywords indicating a customer is asking for a repair cost quote
PRICE_QUERY_PATTERNS = re.compile(
    r"\b(how much|price|cost|charge|charges|fee|fees|kitna|kitne|paisa|rupee|rupees|rs|quote|kharcha)\b|₹|लागत|कीमत|कितना|खर्च",
    re.IGNORECASE,
)

# Specific known fixed-fee services in our price list (matches safely)
KNOWN_FIXED_PRICE_HINTS = (
    "inspection",
    "visiting",
    "visit fee",
    "diagnosis",
    "jet-pump",
    "foam clean",
    "routine servic",
    "window ac servic",
    "gas refill",
    "drain pipe",
    "belt",
    "inlet valve",
    "gasket",
    "thermostat",
    "turntable",
    "descaling",
    "chimney deep",
    "filter service",
    "sediment",
    "emergency",
    "surcharge",
    "जांच शुल्क",
    "विजिटिंग",
    "गैस रिफिल",
)

# Explicitly unquoted / variable-cost parts & generic vague questions
UNKNOWN_PRICE_HINTS = (
    "compressor",
    "pcb",
    "board",
    "inverter",
    "motor rewind",
    "drum assembly",
    "magnetron",
    "evaporator",
    "sealed-system",
    "sealed system",
    "glass cavity",
    "chimney motor",
    "heating element",
    "कंप्रेसर",
    "मोटर",
)


_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "do", "does", "did",
    "what", "when", "where", "who", "how", "why", "if", "on", "in", "at", "to", "for",
    "of", "and", "or", "i", "my", "me", "we", "you", "your", "it", "this", "that",
    "there", "here", "should", "can", "will", "would", "get", "from", "with", "about",
    "much", "any", "have", "has", "not", "no", "by", "as",
}


def _tokenize(text: str) -> list[str]:
    tokens = [t.lower() for t in _TOKEN_RE.findall(text)]
    filtered = [t for t in tokens if t not in _STOPWORDS and len(t) > 1]
    return filtered or tokens


def _normalize_for_tfidf(text: str) -> str:
    return " ".join(_tokenize(text))


class HybridRAGRetriever:
    def __init__(self, corpus_dir: Path = CORPUS_DIR) -> None:
        self.corpus_dir = corpus_dir
        self.documents: list[dict[str, Any]] = []
        self.chunks: list[KnowledgeChunk] = []
        self._bm25: Optional[BM25Okapi] = None
        self._word_vec: Optional[TfidfVectorizer] = None
        self._word_matrix = None
        self._char_vec: Optional[TfidfVectorizer] = None
        self._char_matrix = None
        self.reload()

    def reload(self) -> None:
        docs, chunks = load_corpus_directory(self.corpus_dir)

        # Also pull dynamically ingested documents from MongoDB if available
        try:
            db = get_mongo_db()
            for mdoc in db.rag_documents.find({"is_custom": True}):
                doc_id = mdoc["doc_id"]
                if any(d["doc_id"] == doc_id for d in docs):
                    continue
                new_chunks = chunk_markdown_document(
                    doc_id=doc_id,
                    title=mdoc.get("title", doc_id),
                    text=mdoc.get("content", ""),
                    source=mdoc.get("source", f"{doc_id}.md"),
                    category=mdoc.get("category"),
                )
                docs.append(
                    {
                        "doc_id": doc_id,
                        "title": mdoc.get("title", doc_id),
                        "source": mdoc.get("source", f"{doc_id}.md"),
                        "category": mdoc.get("category", "general"),
                        "chunk_count": len(new_chunks),
                        "char_count": len(mdoc.get("content", "")),
                        "content": mdoc.get("content", ""),
                        "is_custom": True,
                    }
                )
                chunks.extend(new_chunks)
        except Exception:
            pass

        self.documents = docs
        self.chunks = chunks
        self._build_indexes()

    def _build_indexes(self) -> None:
        if not self.chunks:
            self._bm25 = None
            self._word_vec = None
            self._char_vec = None
            return
        corpus_texts = [_normalize_for_tfidf(f"{c.title} {c.section} {c.content}") for c in self.chunks]
        tokenized = [_tokenize(f"{c.title} {c.section} {c.content}") for c in self.chunks]
        self._bm25 = BM25Okapi(tokenized)
        self._word_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self._word_matrix = self._word_vec.fit_transform(corpus_texts)
        self._char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self._char_matrix = self._char_vec.fit_transform(corpus_texts)

    def ingest_document(
        self, doc_id: str, title: str, content: str, category: str = "general"
    ) -> dict[str, Any]:
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "-", doc_id.lower()).strip("-") or "custom-doc"
        new_chunks = chunk_markdown_document(
            doc_id=safe_id,
            title=title,
            text=content,
            source=f"{safe_id}.md",
            category=category,
        )
        doc_record = {
            "doc_id": safe_id,
            "title": title,
            "source": f"{safe_id}.md",
            "category": category,
            "content": content,
            "chunk_count": len(new_chunks),
            "char_count": len(content),
            "is_custom": True,
        }
        try:
            db = get_mongo_db()
            db.rag_documents.update_one(
                {"doc_id": safe_id}, {"$set": doc_record}, upsert=True
            )
        except Exception:
            pass

        self.documents = [d for d in self.documents if d["doc_id"] != safe_id]
        self.chunks = [c for c in self.chunks if c.doc_id != safe_id]
        self.documents.append(doc_record)
        self.chunks.extend(new_chunks)
        self._build_indexes()
        return {k: v for k, v in doc_record.items() if k != "content"}

    def delete_document(self, doc_id: str) -> bool:
        target = next((d for d in self.documents if d["doc_id"] == doc_id), None)
        if not target or not target.get("is_custom"):
            return False
        try:
            db = get_mongo_db()
            db.rag_documents.delete_one({"doc_id": doc_id})
        except Exception:
            pass
        self.documents = [d for d in self.documents if d["doc_id"] != doc_id]
        self.chunks = [c for c in self.chunks if c.doc_id != doc_id]
        self._build_indexes()
        return True

    def retrieve(
        self, query: str, top_k: int = 3, conversation_context: str = ""
    ) -> dict[str, Any]:
        if not self.chunks or not self._bm25:
            return {
                "query": query,
                "supported": False,
                "unknown_price": False,
                "confidence": 0.0,
                "results": [],
                "citations": [],
                "answer_draft": "Knowledge base is currently empty. Escalating to a human agent.",
            }

        combined = f"{query} {conversation_context}".strip()
        q_tokens = _tokenize(combined)
        q_norm = _normalize_for_tfidf(combined)
        bm25_scores = np.array(self._bm25.get_scores(q_tokens), dtype=float)
        word_scores = cosine_similarity(
            self._word_vec.transform([q_norm]), self._word_matrix
        ).flatten()
        char_scores = cosine_similarity(
            self._char_vec.transform([q_norm]), self._char_matrix
        ).flatten()
        semantic_scores = 0.68 * word_scores + 0.32 * char_scores

        # Reciprocal Rank Fusion (RRF, k=60) only on positive-signal chunks
        rrf = np.zeros(len(self.chunks), dtype=float)
        bm25_pos = np.where(bm25_scores > 0)[0]
        if len(bm25_pos) > 0:
            for rank, idx in enumerate(bm25_pos[np.argsort(-bm25_scores[bm25_pos])]):
                rrf[idx] += 1.0 / (60.0 + rank + 1)
        sem_pos = np.where(semantic_scores > 0.05)[0]
        if len(sem_pos) > 0:
            for rank, idx in enumerate(sem_pos[np.argsort(-semantic_scores[sem_pos])]):
                rrf[idx] += 1.0 / (60.0 + rank + 1)

        combined_rank_score = rrf * 10.0 + semantic_scores * 2.2
        top_indices = np.argsort(-combined_rank_score)[:top_k]

        results: list[dict[str, Any]] = []
        max_bm25 = float(np.max(bm25_scores))
        for idx in top_indices:
            chunk = self.chunks[int(idx)]
            norm_lex = float(bm25_scores[idx] / (max_bm25 + 1e-9)) if max_bm25 > 0 else 0.0
            norm_sem = float(semantic_scores[idx])
            confidence = float(round(min(1.0, 0.72 * norm_sem + 0.28 * norm_lex), 3))
            results.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "doc_id": chunk.doc_id,
                    "title": chunk.title,
                    "section": chunk.section,
                    "source": chunk.source,
                    "category": chunk.category,
                    "language": chunk.language,
                    "snippet": chunk.content[:500],
                    "lexical_score": float(round(float(bm25_scores[idx]), 3)),
                    "semantic_score": float(round(norm_sem, 3)),
                    "rrf_score": float(round(float(rrf[idx]), 4)),
                    "confidence": confidence,
                }
            )

        best_conf = float(results[0]["confidence"]) if results else 0.0
        best_sem = float(results[0]["semantic_score"]) if results else 0.0
        best_lex = float(results[0]["lexical_score"]) if results else 0.0
        q_low = query.lower()
        is_price_query = bool(PRICE_QUERY_PATTERNS.search(query))
        has_known_fixed_price = any(h in q_low for h in KNOWN_FIXED_PRICE_HINTS)
        has_unknown_part = any(h in q_low for h in UNKNOWN_PRICE_HINTS)

        # Conservative anti-hallucination guardrail for pricing & out-of-scope domains
        unknown_price = is_price_query and (has_unknown_part or not has_known_fixed_price)
        supported = (best_sem >= 0.12) and (best_lex >= 2.5) and (best_conf >= 0.25) and not unknown_price

        if unknown_price:
            answer_draft = (
                "I cannot confirm the exact repair cost without technician inspection and I do not "
                "have a fixed price for that repair. Standard inspection is ₹299 (adjusted against "
                "the final bill), and I am passing your request to a human specialist for an accurate quote."
            )
            citations = [f"{r['source']}#{r['section']}" for r in results[:2]]
        elif not supported:
            answer_draft = (
                "I do not have a verified answer for that question in our knowledge base. "
                "I am escalating this query to a human support specialist so you get accurate information."
            )
            citations = []
        else:
            top = results[0]
            # Extract clean bullet/lines from top chunk
            lines = [ln.strip() for ln in top["snippet"].splitlines() if ln.strip()]
            body = " ".join(lines[1:4]) if len(lines) > 1 else lines[0]
            answer_draft = body
            citations = [f"{r['source']}#{r['section']}" for r in results if r["confidence"] >= 0.18]

        return {
            "query": query,
            "supported": supported,
            "unknown_price": unknown_price,
            "confidence": round(best_conf, 3),
            "retrieval_mode": "hybrid_bm25_tfidf_rrf_offline",
            "results": results,
            "citations": citations,
            "answer_draft": answer_draft,
        }


_retriever: Optional[HybridRAGRetriever] = None


def get_retriever() -> HybridRAGRetriever:
    global _retriever
    if _retriever is None:
        _retriever = HybridRAGRetriever()
    return _retriever
