"""
Django management command to sync embeddings from ChromaDB Cloud into local vector cache.
Usage:
    python manage.py sync_chromadb
"""

import os
import pickle
import numpy as np
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = "Sync vector embeddings and metadata directly from ChromaDB Cloud."

    def handle(self, *args, **options):
        api_key = os.getenv("CHROMADB_API_KEY", "ck-97jxMPJWSGBKjaRbFBG13nsfbY5kJJuiYNLyE1oSTFpE")
        tenant = os.getenv("CHROMADB_TENANT", "175f8fce-d64e-4be3-9c00-b4f48288dcb9")
        database = os.getenv("CHROMADB_DATABASE", "laptop_dataset")
        collection_name = os.getenv("CHROMADB_COLLECTION", "laptop_embeddings")

        self.stdout.write(f"Connecting to ChromaDB Cloud (tenant: {tenant}, database: {database})...")
        try:
            import chromadb
            client = chromadb.CloudClient(
                api_key=api_key,
                tenant=tenant,
                database=database
            )
            col = client.get_collection(collection_name)
            total = col.count()
            self.stdout.write(self.style.SUCCESS(f"Connected! Collection contains {total} records."))
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Failed to connect to ChromaDB Cloud: {e}"))
            return

        all_metas = []
        all_prods = []
        all_embeddings = []
        seen_ids = set()
        brand_set = set()
        cat_set = set()

        batch_size = 500
        for offset in range(0, total, batch_size):
            self.stdout.write(f"Fetching batch offset {offset}...")
            batch = col.get(
                limit=batch_size,
                offset=offset,
                include=["embeddings", "metadatas"]
            )
            count = len(batch["ids"])
            for i in range(count):
                meta = batch["metadatas"][i]
                emb = batch["embeddings"][i]
                all_metas.append(meta)
                all_embeddings.append(emb)

                lid = meta.get("laptop_ID")
                if lid not in seen_ids:
                    all_prods.append(meta)
                    seen_ids.add(lid)
                    if "company" in meta:
                        brand_set.add(meta["company"])
                    if "type_name" in meta:
                        cat_set.add(meta["type_name"])

        raw_embeddings = np.array(all_embeddings, dtype=np.float32)

        data_dir = os.path.join(settings.BASE_DIR, "data")
        os.makedirs(data_dir, exist_ok=True)
        cache_file = os.path.join(data_dir, "vector_cache.pkl")

        with open(cache_file, "wb") as f:
            pickle.dump({
                "all_metadatas": all_metas,
                "all_products": all_prods,
                "raw_embeddings": raw_embeddings,
                "brands": sorted(list(brand_set)),
                "categories": sorted(list(cat_set))
            }, f)

        self.stdout.write(self.style.SUCCESS(f"Saved {len(all_prods)} products and {len(all_metas)} embeddings to {cache_file}."))

