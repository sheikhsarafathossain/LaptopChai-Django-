"""
Django management command to download, clean, merge, and embed datasets.
Usage:
    python manage.py ingest_data [--force]
"""

import os
import urllib.request
import pandas as pd
from django.core.management.base import BaseCommand
from django.conf import settings

from services.data_cleaner import clean_and_merge_datasets
from services.vector_store import get_vector_store


class Command(BaseCommand):
    help = "Download, clean, merge datasets and generate precomputed vector cache."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force download and regeneration even if files exist."
        )

    def handle(self, *args, **options):
        data_dir = os.path.join(settings.BASE_DIR, "data")
        os.makedirs(data_dir, exist_ok=True)

        public_path = os.path.join(data_dir, "public_dataset.csv")
        scrapped_path = os.path.join(data_dir, "scrapped.csv")
        merged_path = os.path.join(data_dir, "merged_laptops.csv")

        pub_url = "https://raw.githubusercontent.com/sheikhsarafathossain/laptopchai/main/Datasets/public_dataset.csv?raw=true"
        scr_url = "https://raw.githubusercontent.com/sheikhsarafathossain/laptopchai/main/Datasets/scrapped.csv?raw=true"

        headers = {"User-Agent": "Mozilla/5.0"}
        if options["force"] or not os.path.exists(public_path):
            self.stdout.write("Downloading public dataset...")
            req = urllib.request.Request(pub_url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                with open(public_path, "wb") as f:
                    f.write(resp.read())

        if options["force"] or not os.path.exists(scrapped_path):
            self.stdout.write("Downloading scrapped dataset...")
            req2 = urllib.request.Request(scr_url, headers=headers)
            with urllib.request.urlopen(req2, timeout=15) as resp:
                with open(scrapped_path, "wb") as f:
                    f.write(resp.read())

        self.stdout.write("Cleaning and merging datasets...")
        df_pub = pd.read_csv(public_path, encoding="latin1")
        df_scr = pd.read_csv(scrapped_path, encoding="latin1")
        merged_df = clean_and_merge_datasets(df_pub, df_scr)
        merged_df.to_csv(merged_path, index=False)
        self.stdout.write(self.style.SUCCESS(f"Merged {len(merged_df)} laptops to {merged_path}"))

        self.stdout.write("Building vector cache...")
        vs = get_vector_store()
        vs.initialize(force_rebuild=True)
        self.stdout.write(self.style.SUCCESS("Vector cache successfully generated and ready for production!"))
