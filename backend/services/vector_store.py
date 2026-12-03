"""
Vector Store & In-Memory Product Matrix.
Manages metadata, normalized vector embeddings, candidate filtering, and vector retrieval.
Supports fast local disk cache (instant startup) and ChromaDB Cloud synchronization.
"""

import os
import pickle
import threading
import numpy as np
from typing import List, Dict, Any, Optional

from .embedding_service import encode_texts
from .query_parser import metadata_matches

_lock = threading.RLock()
_instance = None


class VectorStore:
    """Singleton Vector Store holding cached product metadata and embeddings."""

    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = data_dir or os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
        self.cache_file = os.path.join(self.data_dir, "vector_cache.pkl")
        self.dataset_file = os.path.join(self.data_dir, "merged_laptops.csv")

        self.all_metadatas: List[Dict[str, Any]] = []
        self.all_products: List[Dict[str, Any]] = []
        self.raw_embeddings: Optional[np.ndarray] = None
        self.brands: List[str] = []
        self.categories: List[str] = []
        self.initialized = False

    def initialize(self, force_rebuild: bool = False):
        """Initialize data and embeddings from cache or rebuild from CSV."""
        with _lock:
            if self.initialized and not force_rebuild:
                return

            os.makedirs(self.data_dir, exist_ok=True)

            if not force_rebuild and os.path.exists(self.cache_file):
                print(f"[VectorStore] Loading cached vector index from {self.cache_file}...")
                try:
                    with open(self.cache_file, "rb") as f:
                        data = pickle.load(f)
                    self.all_metadatas = data["all_metadatas"]
                    self.all_products = data["all_products"]
                    self.raw_embeddings = data["raw_embeddings"]
                    self.brands = data["brands"]
                    self.categories = data["categories"]
                    self.initialized = True
                    print(f"[VectorStore] Loaded {len(self.all_products)} products, {len(self.all_metadatas)} vectors in memory.")
                    return
                except Exception as e:
                    print(f"[VectorStore] Warning: Failed to load cache ({e}). Rebuilding from dataset...")

            self._build_from_dataset()
            self.initialized = True

    def _build_from_dataset(self):
        """Build metadata and embeddings from merged_laptops.csv."""
        import pandas as pd

        if not os.path.exists(self.dataset_file):
            print(f"[VectorStore] Dataset {self.dataset_file} not found. Attempting auto-ingestion...")
            from .data_cleaner import clean_and_merge_datasets
            public_path = os.path.join(self.data_dir, "public_dataset.csv")
            scrapped_path = os.path.join(self.data_dir, "scrapped.csv")

            if not os.path.exists(public_path) or not os.path.exists(scrapped_path):
                import urllib.request
                print("[VectorStore] Downloading official dataset files...")
                pub_url = "https://raw.githubusercontent.com/sheikhsarafathossain/laptopchai/main/Datasets/public_dataset.csv?raw=true"
                scr_url = "https://raw.githubusercontent.com/sheikhsarafathossain/laptopchai/main/Datasets/scrapped.csv?raw=true"
                headers = {"User-Agent": "Mozilla/5.0"}
                try:
                    req_pub = urllib.request.Request(pub_url, headers=headers)
                    with urllib.request.urlopen(req_pub, timeout=15) as resp:
                        with open(public_path, "wb") as f:
                            f.write(resp.read())
                    req_scr = urllib.request.Request(scr_url, headers=headers)
                    with urllib.request.urlopen(req_scr, timeout=15) as resp:
                        with open(scrapped_path, "wb") as f:
                            f.write(resp.read())
                except Exception as e:
                    print(f"[VectorStore] Error downloading datasets: {e}")

            df_pub = pd.read_csv(public_path, encoding="latin1")
            df_scr = pd.read_csv(scrapped_path, encoding="latin1")
            merged_df = clean_and_merge_datasets(df_pub, df_scr)
            merged_df.to_csv(self.dataset_file, index=False)
            print(f"[VectorStore] Cleaned merged dataset saved to {self.dataset_file}")
        else:
            merged_df = pd.read_csv(self.dataset_file)

        from .data_cleaner import build_spec_text, chunk_laptop_text

        print(f"[VectorStore] Processing {len(merged_df)} laptops for chunking and embeddings...", flush=True)
        seen_laptop_ids = set()
        all_metas = []
        all_prods = []
        brand_set = set()
        cat_set = set()
        chunk_texts = []

        for _, row in merged_df.iterrows():
            laptop_id = int(row["laptop_ID"])
            company = str(row["Company"]).strip()
            product = str(row["Product"]).strip()
            typename = str(row["TypeName"]).strip()
            inches = float(row["Inches"])
            screen_res = str(row["ScreenResolution"]).strip()
            cpu = str(row["Cpu"]).strip()
            ram = str(row["Ram"]).strip()
            memory = str(row["Memory"]).strip()
            gpu = str(row["Gpu"]).strip()
            opsys = str(row["OpSys"]).strip()
            weight = str(row["Weight"]).strip()
            price_euros = float(row["Price_euros"])

            meta = {
                "laptop_ID": laptop_id,
                "company": company,
                "product": product,
                "type_name": typename,
                "inches": inches,
                "screen_resolution": screen_res,
                "cpu": cpu,
                "ram": ram,
                "memory": memory,
                "gpu": gpu,
                "opsys": opsys,
                "weight": weight,
                "price_euros": price_euros
            }

            if laptop_id not in seen_laptop_ids:
                all_prods.append(meta)
                seen_laptop_ids.add(laptop_id)
                brand_set.add(company)
                cat_set.add(typename)

            spec_text = build_spec_text(row)
            chunks = chunk_laptop_text(spec_text)
            for c_idx, c_text in enumerate(chunks):
                c_meta = meta.copy()
                c_meta["chunk_id"] = f"{laptop_id}_c{c_idx}"
                all_metas.append(c_meta)
                chunk_texts.append(c_text)

        print(f"[VectorStore] Encoding {len(chunk_texts)} specification chunks with SentenceTransformer...", flush=True)
        embeddings = encode_texts(chunk_texts, normalize=True)
        print(f"[VectorStore] Encoding complete. Generated shape: {embeddings.shape}", flush=True)

        self.all_metadatas = all_metas
        self.all_products = all_prods
        self.raw_embeddings = embeddings
        self.brands = sorted(list(brand_set))
        self.categories = sorted(list(cat_set))

        # Save cache
        try:
            with open(self.cache_file, "wb") as f:
                pickle.dump({
                    "all_metadatas": self.all_metadatas,
                    "all_products": self.all_products,
                    "raw_embeddings": self.raw_embeddings,
                    "brands": self.brands,
                    "categories": self.categories
                }, f)
            print(f"[VectorStore] Successfully saved vector cache to {self.cache_file}", flush=True)
        except Exception as e:
            print(f"[VectorStore] Warning: Could not write cache ({e})", flush=True)

    def get_metadata_candidates(self, filters: Dict[str, Any]) -> List[int]:
        """Find indices of vectors matching structured metadata constraints."""
        candidates = []
        for idx, meta in enumerate(self.all_metadatas):
            if metadata_matches(meta, filters):
                candidates.append(idx)
        return candidates


def get_vector_store() -> VectorStore:
    """Thread-safe getter for VectorStore singleton."""
    global _instance
    if _instance is None:
        with _lock:
            if _instance is None:
                vs = VectorStore()
                vs.initialize()
                _instance = vs
    return _instance
