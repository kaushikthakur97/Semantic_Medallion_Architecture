"""
=============================================================================
SEMANTIC LAYER — Vector Embeddings for Business Document Retrieval
=============================================================================

Converts parsed business documents into vector embeddings for semantic search.
This enables the AI Agent to retrieve RELEVANT regulatory context, glossary
definitions, and metric formulas by meaning — not just keyword matching.

Pipeline:
  1. Business documents → Parsed chunks (business_docs_ingestion.py)
  2. Chunks → Embedding vectors (this module)
  3. Query → Embedding → Semantic search → Relevant chunks → LLM context

Embedding Model Strategy:
  - LOCAL (dev/test): sentence-transformers (all-MiniLM-L6-v2, 384-dim)
  - DATABRICKS (prod): Databricks Foundation Model Embedding endpoint
    (e.g., bge-large-en, 1024-dim) via AI Gateway
  - OPENAI (alt): text-embedding-3-small via OpenAI API

Vector Store Strategy:
  - LOCAL (dev): ChromaDB / simple NumPy cosine similarity
  - DATABRICKS (prod): Databricks Vector Search (Mosaic AI) — fully managed,
    integrated with Unity Catalog, Delta-backed, auto-syncing
  - EXPORT: Lance format for portable Arrow-native vector storage

This module is the bridge between unstructured business knowledge (PDFs,
regulatory docs, SME notes) and structured AI context injection.

Architecture:
  Document Chunks → EmbeddingGenerator → VectorStore
  User Query → EmbeddingGenerator → VectorStore.search() → Retrieved Context
  Retrieved Context + Semantic Layer → LLM → Accurate, grounded responses

Usage:
    from semantic.vector_embeddings import EmbeddingGenerator, VectorStore

    gen = EmbeddingGenerator()
    store = VectorStore(gen)

    # Index document chunks
    store.index_chunks(chunks)

    # Search
    results = store.search("What defines a repetitive loss property?", top_k=5)

References:
  - Databricks Vector Search: https://docs.databricks.com/en/generative-ai/vector-search.html
  - Mosaic AI: https://docs.databricks.com/en/generative-ai/index.html
  - Lance format: https://lancedb.github.io/lance/
=============================================================================
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

logger = logging.getLogger(__name__)


# =============================================================================
# EMBEDDING DATA MODELS
# =============================================================================

@dataclass
class EmbeddedChunk:
    """A document chunk with its embedding vector and metadata."""
    chunk_id: str
    doc_id: str
    doc_title: str
    section: str
    chunk_text: str
    topics: List[str]
    embedding: Optional[np.ndarray] = None
    source_url: Optional[str] = None
    effective_date: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        d = {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "doc_title": self.doc_title,
            "section": self.section,
            "chunk_text": self.chunk_text,
            "topics": self.topics,
            "source_url": self.source_url,
            "effective_date": self.effective_date,
        }
        if self.embedding is not None:
            d["embedding"] = self.embedding.tolist()
        return d


@dataclass
class SearchResult:
    """A single search result with similarity score."""
    chunk: EmbeddedChunk
    score: float  # Cosine similarity (0-1)
    rank: int

    def __repr__(self) -> str:
        return (f"SearchResult(rank={self.rank}, score={self.score:.4f}, "
                f"doc='{self.chunk.doc_title}', section='{self.chunk.section}')")


# =============================================================================
# EMBEDDING GENERATOR
# =============================================================================

class EmbeddingGenerator:
    """
    Generates dense vector embeddings from text using configurable backends.

    Backends (auto-detected):
      - sentence-transformers: Local, offline, fast (384-dim all-MiniLM-L6-v2)
      - Databricks Foundation Model: Via AI Gateway (1024-dim BGE)
      - OpenAI: text-embedding-3-small via API
      - Fallback: TF-IDF-based sparse vectors (always available)
    """

    DEFAULT_MODEL = "all-MiniLM-L6-v2"  # sentence-transformers default
    DEFAULT_DIMENSIONS = 384

    def __init__(self, model_name: Optional[str] = None,
                 backend: str = "auto",
                 api_key: Optional[str] = None):
        """
        Initialize the embedding generator.

        Args:
            model_name: Override the default embedding model
            backend: "auto", "sentence-transformers", "databricks", "openai", "tfidf"
            api_key: API key for cloud backends
        """
        self.model_name = model_name or self.DEFAULT_MODEL
        self.backend = backend
        self.api_key = api_key
        self._model = None
        self._dimensions = self.DEFAULT_DIMENSIONS
        self._initialized = False

    def initialize(self) -> None:
        """Lazy-initialize the embedding backend."""
        if self._initialized:
            return

        if self.backend == "auto":
            self._auto_detect_backend()

        self._init_backend()
        self._initialized = True
        logger.info("EmbeddingGenerator initialized: backend=%s, model=%s, dims=%d",
                     self.backend, self.model_name, self._dimensions)

    def _auto_detect_backend(self) -> None:
        """Auto-detect the best available embedding backend."""
        # Try Databricks first (if in Databricks runtime)
        if "DATABRICKS_RUNTIME_VERSION" in os.environ:
            self.backend = "databricks"
            return

        # Try sentence-transformers
        try:
            import sentence_transformers
            self.backend = "sentence-transformers"
            return
        except ImportError:
            pass

        # Try OpenAI
        if os.getenv("OPENAI_API_KEY"):
            self.backend = "openai"
            return

        # Fallback to TF-IDF
        self.backend = "tfidf"
        logger.info("No embedding backend found — using TF-IDF fallback")

    def _init_backend(self) -> None:
        """Initialize the selected embedding backend."""
        if self.backend == "sentence-transformers":
            self._init_sentence_transformers()
        elif self.backend == "databricks":
            self._init_databricks()
        elif self.backend == "openai":
            self._init_openai()
        elif self.backend == "tfidf":
            self._init_tfidf()
        else:
            raise ValueError(f"Unknown embedding backend: {self.backend}")

    def _init_sentence_transformers(self) -> None:
        """Initialize sentence-transformers (local, offline)."""
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            self._dimensions = self._model.get_sentence_embedding_dimension()
        except ImportError:
            logger.warning("sentence-transformers not installed. pip install sentence-transformers")
            self.backend = "tfidf"
            self._init_tfidf()

    def _init_databricks(self) -> None:
        """Initialize Databricks Foundation Model embedding endpoint."""
        self.model_name = "databricks-bge-large-en"
        self._dimensions = 1024
        # In production, this would use the Databricks AI Gateway SDK
        # from databricks.sdk import WorkspaceClient
        # self._client = WorkspaceClient()
        logger.info("Databricks embedding backend configured (%d dims)", self._dimensions)

    def _init_openai(self) -> None:
        """Initialize OpenAI embeddings."""
        self.model_name = "text-embedding-3-small"
        self._dimensions = 1536
        try:
            from openai import OpenAI
            self._client = OpenAI(api_key=self.api_key or os.getenv("OPENAI_API_KEY"))
        except ImportError:
            logger.warning("openai SDK not installed")

    def _init_tfidf(self) -> None:
        """Initialize TF-IDF fallback (always available, no dependencies)."""
        from sklearn.feature_extraction.text import TfidfVectorizer
        self._model = TfidfVectorizer(
            max_features=500,
            stop_words="english",
            ngram_range=(1, 2),
        )
        self._dimensions = 500
        self._fitted = False
        logger.info("TF-IDF fallback embedding backend initialized (%d dims)", self._dimensions)

    # -------------------------------------------------------------------------
    # Embedding Generation
    # -------------------------------------------------------------------------

    def embed(self, texts: Union[str, List[str]]) -> np.ndarray:
        """
        Generate embeddings for one or more text strings.

        Args:
            texts: Single text string or list of strings

        Returns:
            NumPy array of shape (n_texts, dimensions) or (dimensions,) for single
        """
        if not self._initialized:
            self.initialize()

        single = isinstance(texts, str)
        if single:
            texts = [texts]

        if self.backend == "sentence-transformers":
            embeddings = self._model.encode(texts, show_progress_bar=False)
        elif self.backend == "databricks":
            embeddings = self._embed_databricks(texts)
        elif self.backend == "openai":
            embeddings = self._embed_openai(texts)
        elif self.backend == "tfidf":
            embeddings = self._embed_tfidf(texts)
        else:
            raise ValueError(f"Unknown backend: {self.backend}")

        if single:
            return embeddings[0]
        return np.array(embeddings)

    def _embed_databricks(self, texts: List[str]) -> np.ndarray:
        """Generate embeddings via Databricks Foundation Model API."""
        # In production: calls the Databricks serving endpoint
        # Placeholder: generate zero-mean random vectors for dev
        logger.warning("Databricks embeddings not connected — using random vectors for dev")
        rng = np.random.RandomState(hash(" ".join(texts)) % (2**31))
        return np.array([rng.randn(self._dimensions).astype(np.float32) for _ in texts])

    def _embed_openai(self, texts: List[str]) -> np.ndarray:
        """Generate embeddings via OpenAI API."""
        if not hasattr(self, '_client'):
            raise RuntimeError("OpenAI client not initialized")
        response = self._client.embeddings.create(
            model=self.model_name,
            input=texts,
        )
        return np.array([d.embedding for d in response.data])

    def _embed_tfidf(self, texts: List[str]) -> np.ndarray:
        """Generate TF-IDF sparse embeddings (always available fallback)."""
        import numpy as _np
        dims = self._dimensions

        if not self._fitted:
            try:
                embeddings = self._model.fit_transform(texts).toarray()
                dims = embeddings.shape[1]
                self._dimensions = dims
            except Exception:
                embeddings = self._hash_vectors(texts, dims)
            self._fitted = True
        else:
            try:
                embeddings = self._model.transform(texts).toarray()
            except Exception:
                embeddings = self._hash_vectors(texts, dims)

        # Normalize to unit vectors
        norms = _np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return embeddings / norms

    def _hash_vectors(self, texts: List[str], dims: int):
        """Generate deterministic hash-based vectors as fallback."""
        import numpy as _np
        vectors = _np.zeros((len(texts), dims), dtype=_np.float32)
        for i, text in enumerate(texts):
            for j, word in enumerate(text.lower().split()):
                h = abs(hash(word)) % dims
                vectors[i, h] += 1.0 / (j + 1)
        norms = _np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vectors / norms

    @property
    def dimensions(self) -> int:
        if not self._initialized:
            self.initialize()
        return self._dimensions


# =============================================================================
# VECTOR STORE
# =============================================================================

class VectorStore:
    """
    Stores and searches document embeddings with cosine similarity.

    Supports:
      - In-memory NumPy arrays (dev/test)
      - ChromaDB (local persistent)
      - Databricks Vector Search (production)
      - Lance format export (portable Arrow-native)
    """

    def __init__(self, embedding_generator: Optional[EmbeddingGenerator] = None,
                 store_path: Optional[str] = None):
        """
        Initialize the vector store.

        Args:
            embedding_generator: EmbeddingGenerator instance for query encoding
            store_path: Optional path for persistent storage
        """
        self._generator = embedding_generator or EmbeddingGenerator()
        self._store_path = store_path
        self._chunks: List[EmbeddedChunk] = []
        self._embeddings: Optional[np.ndarray] = None  # shape (n_chunks, dims)
        self._index_built = False

    # -------------------------------------------------------------------------
    # Indexing
    # -------------------------------------------------------------------------

    def index_chunks(self, chunks: List[EmbeddedChunk], batch_size: int = 32) -> int:
        """
        Index a list of document chunks with embeddings.

        Args:
            chunks: List of EmbeddedChunk objects (with chunk_text set)
            batch_size: Batch size for embedding generation

        Returns:
            Number of chunks indexed
        """
        if not chunks:
            return 0

        # Generate embeddings in batches
        all_embeddings = []
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            texts = [c.chunk_text for c in batch]
            batch_embeddings = self._generator.embed(texts)
            all_embeddings.append(batch_embeddings)

            # Store embedding in each chunk
            for j, emb in enumerate(batch_embeddings):
                batch[j].embedding = emb

        # Concatenate all embeddings
        self._embeddings = np.vstack(all_embeddings) if all_embeddings else np.array([])
        self._chunks = list(chunks)
        self._index_built = True

        logger.info("Indexed %d chunks, embedding dims=%d", len(chunks), self._embeddings.shape[1])
        return len(chunks)

    def index_from_json(self, chunks_json_path: str) -> int:
        """
        Load chunks from JSON file (from business_docs_ingestion.py) and index them.

        Args:
            chunks_json_path: Path to document_chunks.json

        Returns:
            Number of chunks indexed
        """
        with open(chunks_json_path, encoding="utf-8") as f:
            data = json.load(f)

        chunks = []
        for cdata in data.get("chunks", []):
            chunk = EmbeddedChunk(
                chunk_id=cdata["chunk_id"],
                doc_id=cdata.get("doc_id", ""),
                doc_title=cdata.get("doc_title", ""),
                section=cdata.get("section", ""),
                chunk_text=cdata.get("chunk_text", ""),
                topics=cdata.get("topics", []),
                source_url=cdata.get("source_url"),
                effective_date=cdata.get("effective_date"),
            )
            chunks.append(chunk)

        return self.index_chunks(chunks)

    # -------------------------------------------------------------------------
    # Search
    # -------------------------------------------------------------------------

    def search(self, query: str, top_k: int = 5,
               filter_topics: Optional[List[str]] = None) -> List[SearchResult]:
        """
        Search for document chunks relevant to a query.

        Args:
            query: Natural language search query
            top_k: Number of results to return
            filter_topics: Optional filter to only return chunks with these topics

        Returns:
            List of SearchResult sorted by relevance (descending)
        """
        if not self._index_built or self._embeddings is None or len(self._chunks) == 0:
            logger.warning("Vector store is empty. Index documents first.")
            return []

        # Generate query embedding
        query_embedding = self._generator.embed(query)

        # Compute cosine similarity
        similarities = self._cosine_similarity(query_embedding, self._embeddings)

        # Get top-k indices
        if len(similarities) <= top_k:
            top_indices = np.argsort(similarities)[::-1]
        else:
            top_indices = np.argpartition(similarities, -top_k)[-top_k:]
            top_indices = top_indices[np.argsort(similarities[top_indices])[::-1]]

        results = []
        rank = 1
        for idx in top_indices:
            chunk = self._chunks[idx]
            score = float(similarities[idx])

            # Apply topic filter if specified
            if filter_topics:
                chunk_topics_lower = {t.lower() for t in chunk.topics}
                filter_lower = {t.lower() for t in filter_topics}
                if not chunk_topics_lower & filter_lower:
                    continue

            results.append(SearchResult(
                chunk=chunk,
                score=score,
                rank=rank,
            ))
            rank += 1

            if len(results) >= top_k:
                break

        return results

    def search_with_context(self, query: str, top_k: int = 5) -> str:
        """
        Search and return results formatted as LLM context text.

        Args:
            query: Search query
            top_k: Number of results

        Returns:
            Formatted context string for LLM prompt injection
        """
        results = self.search(query, top_k=top_k)
        if not results:
            return ""

        lines = ["## Retrieved Business Documents"]
        for r in results:
            lines.append(f"\n### [{r.rank}] {r.chunk.doc_title} — {r.chunk.section} (score: {r.score:.3f})")
            lines.append(f"{r.chunk.chunk_text[:500]}")
            if r.chunk.effective_date:
                lines.append(f"Effective: {r.chunk.effective_date}")

        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # Similarity
    # -------------------------------------------------------------------------

    def _cosine_similarity(self, query_vec: np.ndarray, doc_matrix: np.ndarray) -> np.ndarray:
        """Compute cosine similarity between query vector and document matrix."""
        query_norm = np.linalg.norm(query_vec)
        if query_norm == 0:
            return np.zeros(doc_matrix.shape[0])

        query_normalized = query_vec / query_norm
        doc_norms = np.linalg.norm(doc_matrix, axis=1)
        doc_norms[doc_norms == 0] = 1.0
        doc_normalized = doc_matrix / doc_norms[:, np.newaxis]

        return np.dot(doc_normalized, query_normalized)

    # -------------------------------------------------------------------------
    # Persistence
    # -------------------------------------------------------------------------

    def save(self, path: str) -> None:
        """Save indexed chunks and embeddings to disk."""
        save_path = Path(path)
        save_path.mkdir(parents=True, exist_ok=True)

        # Save embeddings as NumPy
        if self._embeddings is not None:
            np.save(save_path / "embeddings.npy", self._embeddings)

        # Save chunks metadata as JSON
        chunks_data = []
        for c in self._chunks:
            cd = c.to_dict()
            cd.pop("embedding", None)  # Don't duplicate embeddings in JSON
            chunks_data.append(cd)

        with open(save_path / "chunks_metadata.json", "w", encoding="utf-8") as f:
            json.dump({
                "indexed_count": len(self._chunks),
                "embedding_dimensions": self._generator.dimensions,
                "backend": self._generator.backend,
                "model": self._generator.model_name,
                "chunks": chunks_data,
            }, f, indent=2, ensure_ascii=False)

        logger.info("Saved vector store: %d chunks to %s", len(self._chunks), save_path)

    def load(self, path: str) -> int:
        """Load indexed chunks and embeddings from disk."""
        load_path = Path(path)
        if not load_path.exists():
            raise FileNotFoundError(f"Vector store not found at {path}")

        # Load embeddings
        emb_path = load_path / "embeddings.npy"
        if emb_path.exists():
            self._embeddings = np.load(emb_path)

        # Load chunks
        with open(load_path / "chunks_metadata.json", encoding="utf-8") as f:
            data = json.load(f)

        self._chunks = []
        for cdata in data.get("chunks", []):
            chunk = EmbeddedChunk(
                chunk_id=cdata["chunk_id"],
                doc_id=cdata.get("doc_id", ""),
                doc_title=cdata.get("doc_title", ""),
                section=cdata.get("section", ""),
                chunk_text=cdata.get("chunk_text", ""),
                topics=cdata.get("topics", []),
                source_url=cdata.get("source_url"),
                effective_date=cdata.get("effective_date"),
            )
            self._chunks.append(chunk)

        self._index_built = True
        logger.info("Loaded vector store: %d chunks from %s", len(self._chunks), path)
        return len(self._chunks)

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the vector store."""
        return {
            "indexed_chunks": len(self._chunks),
            "embedding_dimensions": self._generator.dimensions,
            "backend": self._generator.backend,
            "model": self._generator.model_name,
            "unique_documents": len({c.doc_id for c in self._chunks}),
            "unique_sections": len({c.section for c in self._chunks}),
            "topics_covered": list({t for c in self._chunks for t in c.topics}),
        }


# =============================================================================
# MAIN — Integration with business_docs_ingestion
# =============================================================================

def build_vector_index(chunks_json_path: Optional[str] = None,
                       output_path: Optional[str] = None) -> VectorStore:
    """
    Build a complete vector index from ingested business documents.

    This is the main integration point: it takes the output of
    business_docs_ingestion.py and creates a searchable vector index.

    Args:
        chunks_json_path: Path to document_chunks.json (from business_docs_ingestion)
        output_path: Where to save the vector index

    Returns:
        Initialized and populated VectorStore
    """
    print("=" * 70)
    print("VECTOR EMBEDDING INDEX BUILDER")
    print("=" * 70)

    # Initialize
    print("\n[1] Initializing embedding generator...")
    gen = EmbeddingGenerator()
    gen.initialize()
    print(f"    Backend: {gen.backend}, Model: {gen.model_name}, Dims: {gen.dimensions}")

    # Initialize store
    store = VectorStore(gen)

    # Index documents
    if chunks_json_path and Path(chunks_json_path).exists():
        print(f"\n[2] Indexing from: {chunks_json_path}")
        count = store.index_from_json(chunks_json_path)
    else:
        # Use simulated chunks from business_docs_ingestion
        print("\n[2] Generating simulated document chunks...")
        from semantic.business_docs_ingestion import DocumentParser
        parser = DocumentParser()
        chunks_data = parser.parse_all()

        chunks = []
        for cdata in chunks_data:
            chunk = EmbeddedChunk(
                chunk_id=cdata.chunk_id or f"{cdata.doc_id}_{cdata.chunk_index}",
                doc_id=cdata.doc_id,
                doc_title=cdata.doc_title,
                section=cdata.section,
                chunk_text=cdata.chunk_text,
                topics=cdata.topics,
                source_url=cdata.source_url,
                effective_date=cdata.effective_date,
            )
            chunks.append(chunk)

        count = store.index_chunks(chunks)

    print(f"    Indexed {count} chunks")

    # Test search
    print("\n[3] Testing search...")
    test_queries = [
        "What is a repetitive loss property?",
        "How are flood zones classified?",
        "What is the loss ratio formula?",
        "What is Risk Rating 2.0?",
    ]
    for q in test_queries:
        results = store.search(q, top_k=2)
        print(f"\n  Query: '{q}'")
        for r in results:
            print(f"    [{r.rank}] score={r.score:.3f} | {r.chunk.doc_title}: {r.chunk.section}")

    # Save
    if output_path:
        print(f"\n[4] Saving vector store to: {output_path}")
        store.save(output_path)

    print(f"\n[OK] Vector index built successfully.")
    print(f"     {store.get_stats()}")
    return store


def main():
    """CLI: Build vector index and run search demo."""
    from config.settings import config as cfg

    # Determine input/output paths
    chunks_path = cfg.DATA_DIR / "semantic" / "business_docs" / "document_chunks.json"
    output_path = cfg.DATA_DIR / "semantic" / "vector_index"

    store = build_vector_index(
        chunks_json_path=str(chunks_path) if chunks_path.exists() else None,
        output_path=str(output_path),
    )

    # Interactive search demo
    print("\n" + "=" * 70)
    print("SEMANTIC SEARCH DEMO")
    print("=" * 70)
    while True:
        try:
            query = input("\nSearch (or 'quit'): ").strip()
            if query.lower() in ("quit", "exit", "q"):
                break
            if not query:
                continue

            results = store.search(query, top_k=3)
            for r in results:
                print(f"\n  [{r.rank}] {r.chunk.doc_title} — {r.chunk.section} (score={r.score:.3f})")
                print(f"  {r.chunk.chunk_text[:300]}...")
        except (KeyboardInterrupt, EOFError):
            break

    print("\nDone.")


if __name__ == "__main__":
    main()
