"""Local embedding generator using FastEmbed (all-MiniLM-L6-v2 ONNX).

Zero-cost, lightweight (~50MB), runs on CPU within Railway budget.
Produces 384-dimensional dense vectors for pgvector.
"""

import logging
from typing import List, Union

logger = logging.getLogger("casagrand.ai.embeddings")

_model = None


def get_embedding_model():
    """Singleton getter for FastEmbed ONNX embedding model."""
    global _model
    if _model is None:
        logger.info("Initializing FastEmbed (sentence-transformers/all-MiniLM-L6-v2)...")
        # Direct import of TextEmbedding bypasses fastembed.sparse / mmh3 DLL block
        from fastembed.text.text_embedding import TextEmbedding
        _model = TextEmbedding(model_name="sentence-transformers/all-MiniLM-L6-v2")
    return _model


def generate_embedding(text: str) -> List[float]:
    """Generate 384-dimensional dense vector for a single text."""
    model = get_embedding_model()
    embeddings = list(model.embed([text]))
    return embeddings[0].tolist()


def generate_batch_embeddings(texts: List[str]) -> List[List[float]]:
    """Generate dense vectors for a batch of texts."""
    model = get_embedding_model()
    embeddings = list(model.embed(texts))
    return [e.tolist() for e in embeddings]


def build_property_embedding_text(prop: dict) -> str:
    """Format property information into rich descriptive text for semantic search."""
    import json
    pricing = prop.get("pricing") or {}
    if isinstance(pricing, str):
        try:
            pricing = json.loads(pricing)
        except Exception:
            pricing = {}

    bhk_configs = prop.get("bhk_configs") or []
    if isinstance(bhk_configs, str):
        try:
            bhk_configs = json.loads(bhk_configs)
        except Exception:
            bhk_configs = []

    parts = [
        f"Project: {prop.get('project_name', '')}",
        f"City: {prop.get('city', '')}",
        f"Location: {prop.get('location', '')}",
        f"Category: {prop.get('category', 'Residential')}",
        f"Configurations: {', '.join(bhk_configs)}",
    ]
    if prop.get("description"):
        parts.append(f"Description: {prop['description']}")
    if prop.get("amenities"):
        amenities = prop["amenities"]
        if isinstance(amenities, list):
            parts.append(f"Amenities: {', '.join(amenities)}")
    if isinstance(pricing, dict) and pricing.get("raw_text"):
        parts.append(f"Pricing: {pricing['raw_text']}")

    return ". ".join(parts)
