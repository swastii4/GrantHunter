"""
matcher/store.py — ChromaDB vector store for GrantHunter scholarships.
"""

import json
import uuid
from pathlib import Path

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain.schema import Document

CHROMA_DIR  = "./data/chroma_db"
EMBED_MODEL = "all-MiniLM-L6-v2"

_embeddings  = None
_vectorstore = None


def _get_store() -> Chroma:
    global _embeddings, _vectorstore
    if _vectorstore is None:
        _embeddings  = HuggingFaceEmbeddings(model_name=EMBED_MODEL)
        _vectorstore = Chroma(
            persist_directory=CHROMA_DIR,
            embedding_function=_embeddings,
            collection_name="scholarships",
        )
    return _vectorstore


def save_scholarship(scholarship: dict):
    """
    Save a scholarship into the vector store.
    scholarship dict must have: title, description, source_type, eligibility,
    amount, deadline, url, state, category, min_percentage, max_income
    """
    store = _get_store()
    sid = scholarship.get("id") or str(uuid.uuid4())

    # Build a rich text blob for semantic search
    text = f"""
    {scholarship.get('title', '')}
    {scholarship.get('description', '')}
    Eligibility: {scholarship.get('eligibility', '')}
    Amount: {scholarship.get('amount', '')}
    Source: {scholarship.get('source_type', '')}
    State: {scholarship.get('state', 'All India')}
    Category: {scholarship.get('category', 'All')}
    """.strip()

    doc = Document(
        page_content=text,
        metadata={
            "id":             sid,
            "title":          scholarship.get("title", ""),
            "amount":         scholarship.get("amount", ""),
            "deadline":       scholarship.get("deadline", ""),
            "url":            scholarship.get("url", ""),
            "source_type":    scholarship.get("source_type", ""),
            "state":          scholarship.get("state", "All India"),
            "category":       scholarship.get("category", "All"),
            "min_percentage": str(scholarship.get("min_percentage", 0)),
            "max_income":     str(scholarship.get("max_income", 9999999)),
            "course":         scholarship.get("course", "All"),
        }
    )
    store.add_documents([doc])


def search_scholarships(query: str, top_k: int = 20) -> list:
    """Semantic search — returns list of (Document, score)."""
    store = _get_store()
    total = store._collection.count()
    if total == 0:
        return []
    top_k = min(top_k, total)
    return store.similarity_search_with_relevance_scores(query, k=top_k)


def count_scholarships() -> int:
    return _get_store()._collection.count()


def clear_scholarships():
    store = _get_store()
    store._collection.delete(where={"source_type": {"$ne": ""}})
