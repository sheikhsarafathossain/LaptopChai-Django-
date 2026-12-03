# 💻 LaptopChai? — Enterprise AI Laptop Recommender & FAISS Benchmark Platform

[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![Django 5.0+](https://img.shields.io/badge/django-5.0%2B-green.svg)](https://www.djangoproject.com/)
[![FAISS](https://img.shields.io/badge/FAISS-Flat%20%7C%20IVF%20%7C%20PQ%20%7C%20HNSW-purple.svg)](https://github.com/facebookresearch/faiss)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> An enterprise-grade, clean, maintainable web application transforming the `laptopchai.ipynb` machine learning and vector search prototype into a production-ready Django platform. Features clean architectural separation of `frontend/` and `backend/`, hybrid metadata constraint filtering, multi-index FAISS vector search, Groq LLM synthesis, and turn-key deployment configurations.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    User["Client (Browser / API Client)"] --> ReverseProxy["Reverse Proxy / WhiteNoise"]
    
    subgraph Frontend ["frontend/ (Dedicated UI Directory)"]
        Templates["templates/\n(layouts, partials, pages)"]
        Static["static/\n(design-system.css, components.css, app.js, benchmark.js)"]
    end
    
    subgraph Backend ["backend/ (Enterprise Django)"]
        WSGI["Gunicorn WSGI / ASGI"]
        Urls["config/urls.py"]
        
        subgraph Apps ["Django Apps Layer"]
            RecommenderApp["apps/recommender\n(Hybrid RAG Views)"]
            CatalogApp["apps/catalog\n(Product Filter & Search)"]
            BenchmarkApp["apps/benchmark\n(FAISS Benchmark Views)"]
            ApiApp["apps/api\n(REST JSON Endpoints)"]
        end
        
        subgraph ServiceLayer ["Service Layer (Pure Python & ML)"]
            QueryParser["query_parser.py\n(Regex & Intent Extractor)"]
            EmbeddingService["embedding_service.py\n(SentenceTransformer all-MiniLM-L6-v2)"]
            FaissEngine["faiss_engine.py\n(KNN, IVF, PQ, IVF+PQ, HNSW)"]
            VectorStore["vector_store.py\n(Local Cache & ChromaDB Cloud)"]
            LLMService["llm_service.py\n(Groq LLM Client & Formatter)"]
        end
        
        subgraph Storage ["Data & Storage"]
            DataFiles["data/\n(merged_laptops.csv, vector_cache.pkl)"]
            SQLite["Django DB\n(Config & Sessions)"]
        end
    end

    User --> WSGI
    WSGI --> Urls
    Urls --> Apps
    Apps --> Templates
    Templates -.-> Static
    Apps --> ServiceLayer
    ServiceLayer --> Storage
```

---

## 📂 Directory Structure

```
LaptopChai/
├── backend/                              # Enterprise Django Backend
│   ├── manage.py                         # CLI management utility
│   ├── requirements.txt                  # Python dependencies
│   ├── .env.example                      # Environment variables template
│   ├── config/                           # Master settings & routing
│   │   ├── settings.py                   # Multi-env settings (WhiteNoise, ML, security)
│   │   ├── urls.py                       # Master URL dispatcher
│   │   ├── wsgi.py                       # Production WSGI application
│   │   └── asgi.py                       # Production ASGI application
│   ├── apps/                             # Modular applications
│   │   ├── recommender/                  # Natural language RAG search views
│   │   ├── catalog/                      # Faceted product browsing & pagination
│   │   ├── benchmark/                    # FAISS ANN algorithm evaluation
│   │   └── api/                          # REST API JSON endpoints
│   ├── services/                         # Decoupled Service Layer
│   │   ├── data_cleaner.py               # 12-stage cleaning pipeline from notebook
│   │   ├── query_parser.py               # Zero-hallucination constraint extractor
│   │   ├── embedding_service.py          # Sentence-transformers singleton
│   │   ├── vector_store.py               # In-memory matrix & vector cache
│   │   ├── faiss_engine.py               # 5 FAISS indices (KNN, IVF, PQ, IVF+PQ, HNSW)
│   │   └── llm_service.py                # Groq RAG with fallback engine
│   ├── management/commands/              # Django commands
│   │   ├── ingest_data.py                # Clean & merge raw datasets
│   │   └── sync_chromadb.py              # Optional ChromaDB Cloud sync
│   ├── data/                             # Dataset storage & precomputed embeddings
│   └── tests/                            # Unit & integration test suites
│
├── frontend/                             # Dedicated Frontend Directory
│   ├── templates/                        # Server-rendered HTML templates
│   │   ├── layouts/base.html             # Master layout with Inter & FontAwesome
│   │   ├── partials/                     # Reusable UI components (navbar, cards, footer)
│   │   └── pages/                        # home.html, products.html, comparison.html
│   └── static/                           # Static assets
│       ├── css/                          # design-system.css, components.css
│       └── js/                           # app.js (3D tilt, keyboard shortcuts)
│
├── api/
│   └── index.py                          # Vercel serverless WSGI entrypoint
├── Dockerfile                            # Production multi-stage Docker build
├── docker-compose.yml                    # Container orchestration
├── requirements.txt                      # Root dependencies for Vercel serverless runtime
├── vercel.json                           # Vercel deployment & rewrite configuration
├── .vercelignore                         # Excludes dev/test/heavy files from Vercel bundle
└── README.md                             # Documentation
```

---

## 🚀 Quickstart Guide

### 1. Prerequisites
- Python 3.10, 3.11, or 3.12
- Git

### 2. Clone and Setup Environment
```bash
# Clone the repository
git clone https://github.com/sheikhsarafathossain/laptopchai.git
cd laptopchai

# Create and activate virtual environment
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt
```

### 3. Initialize Dataset & Vector Cache
```bash
cd backend
python manage.py migrate
python manage.py ingest_data
```

### 4. Run Development Server
```bash
python manage.py runserver 0.0.0.0:8000
```
Open [http://localhost:8000](http://localhost:8000) in your browser.

---

## 🐳 Docker Deployment

Run the entire application in a container with a single command:

```bash
docker compose up --build
```
The application will be live at `http://localhost:8000` with automated health checks enabled.

---

## ☁️ Deploying to Vercel (Free Serverless Hosting)

1. Push your repository to GitHub.
2. Go to [vercel.com](https://vercel.com) -> **Add New...** -> **Project** and import your GitHub repository.
3. Leave the **Framework Preset** as **Other** (Vercel automatically detects `vercel.json` and `api/index.py`).
4. Under **Environment Variables**, optionally configure:
   - `SECRET_KEY`: Any long random string
   - `DEBUG`: `False`
   - `GROQ_API_KEY`: *(Optional)* Groq API key for LLM explanations (built-in recommendation fallback works without it)
   - `HF_TOKEN`: *(Optional)* Hugging Face token for remote `all-MiniLM-L6-v2` embeddings (pure-NumPy centroid fallback works without it)
5. Click **Deploy**. Your app will be live on a free `.vercel.app` HTTPS URL!

---

## 📊 FAISS Benchmarking Suite

The `/comparison/` dashboard compares 5 vector search algorithms across:
- **Search Latency (ms)**: Measured over multiple iterations.
- **Recall@5**: Overlap with exhaustive KNN ground truth.
- **Precision@5**: Target ranking accuracy.
- **Retrieval Match Inspection**: Side-by-side product card display.

| Index Algorithm | Structure | Complexity | Use Case |
|---|---|---|---|
| **KNN (Ground Truth)** | `IndexFlatL2` | $O(N \cdot d)$ | Exact benchmark baseline |
| **IVF** | `IndexIVFFlat` ($nlist=32$) | $O(nprobe \cdot N/nlist)$ | Fast inverted list clustering |
| **PQ** | `IndexPQ` ($m=16, nbits=8$) | Compact codes | Memory-constrained systems |
| **IVF+PQ** | `IndexIVFPQ` | Hybrid clustered PQ | Large-scale compressed ANN |
| **HNSW** | `IndexHNSWFlat` ($M=32$) | $O(\log N)$ | Production recommendation engines |

---

## 🔌 REST API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/health/` | System health and vector store status |
| `POST` | `/api/v1/recommend/` | Hybrid RAG laptop recommendation (`{"query": "..."}`) |
| `GET` | `/api/v1/products/` | Filterable catalog JSON with pagination |
| `POST` | `/api/v1/faiss/compare/` | FAISS index benchmark evaluation (`{"query": "...", "k": 5}`) |

---

## 🛡️ License
Released under the MIT License.

