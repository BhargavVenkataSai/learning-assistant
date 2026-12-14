"""
RAG Service using ChromaDB.

Indexes ResearchSource objects into a persistent ChromaDB collection.
Enforces session-level isolation by filtering retrieval to session_id.
"""
import os
import logging
from typing import List, Dict, Any

from django.conf import settings

from apps.learning.models import LearningSession
from apps.research.models import ResearchSource

logger = logging.getLogger(__name__)

_chroma_client = None
_collection = None


def _get_collection():
    global _chroma_client, _collection
    if _collection is None:
        try:
            import chromadb
            # Default to backend/chroma_data
            path = getattr(settings, "CHROMA_DATA_PATH", "./chroma_data")
            os.makedirs(path, exist_ok=True)
            _chroma_client = chromadb.PersistentClient(path=path)
            
            # We use one central collection for all sessions, filtering by metadata
            _collection = _chroma_client.get_or_create_collection(name="research_context")
            logger.info("ChromaDB connected at %s", path)
        except ImportError:
            logger.error("chromadb is not installed!")
            raise
    return _collection


def _chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
    """Simple character-level chunking. Could be replaced by Langchain's TextSplitter."""
    chunks = []
    if not text:
        return chunks
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += (chunk_size - overlap)
    return chunks


def index_sources(session: LearningSession, sources: List[ResearchSource]) -> int:
    """
    Chunk and index the provided ResearchSources into ChromaDB.
    Labels every chunk with the session_id to enforce isolation.
    """
    if not sources:
        return 0

    collection = _get_collection()
    
    documents = []
    metadatas = []
    ids = []

    session_id_str = str(session.id)

    for source in sources:
        # Use full content if available, else summary
        content = source.raw_content if source.raw_content else source.summary
        if not content:
            continue
            
        chunks = _chunk_text(content)
        source_id_str = str(source.id)
        
        for i, chunk in enumerate(chunks):
            documents.append(f"Title: {source.title}\nSource Type: {source.source_type}\n\n{chunk}")
            metadatas.append({
                "session_id": session_id_str,
                "source_id": source_id_str,
                "source_type": source.source_type,
                "title": source.title,
                "url": source.url,
                "chunk_index": i,
            })
            ids.append(f"{source_id_str}_{i}")

    if documents:
        # Upsert allows re-indexing without throwing errors for existing IDs
        collection.upsert(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )
        logger.info("Indexed %d chunks for session %s", len(documents), session_id_str)
        
    return len(documents)


def retrieve_context(session: LearningSession, query: str, n_results: int = 8) -> List[Dict[str, Any]]:
    """
    Retrieve semantic context for a given query, STRICTLY limited to the user's session.
    """
    collection = _get_collection()
    session_id_str = str(session.id)
    
    logger.info("RAG retrieval for session %s: query='%s'", session_id_str, query)

    # Note: where filter enforces strict isolation so chunks cannot leak across sessions
    results = collection.query(
        query_texts=[query],
        n_results=n_results,
        where={"session_id": session_id_str}
    )
    
    retrieved_chunks = []
    if results and results.get("documents") and results["documents"][0]:
        for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
            retrieved_chunks.append({
                "content": doc,
                "source_id": meta.get("source_id", ""),
                "title": meta.get("title", ""),
                "url": meta.get("url", ""),
            })
            
    logger.info("Retrieved %d relevant chunks", len(retrieved_chunks))
    return retrieved_chunks


def delete_session_index(session: LearningSession) -> None:
    """Delete all chunks belonging to a session."""
    collection = _get_collection()
    collection.delete(where={"session_id": str(session.id)})
    logger.info("Deleted ChromaDB index for session %s", session.id)
