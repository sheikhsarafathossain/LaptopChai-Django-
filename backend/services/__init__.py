"""
Services package for LaptopChai.
"""

from .query_parser import parse_query_filters, metadata_matches
from .embedding_service import get_embedding_model, encode_texts
from .vector_store import get_vector_store, VectorStore
from .faiss_engine import get_faiss_engine, FaissEngine
from .llm_service import generate_recommendation

try:
    from .data_cleaner import clean_and_merge_datasets, build_spec_text, chunk_laptop_text
except ImportError:
    pass

