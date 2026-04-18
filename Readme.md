<div align="center">

# 🎵 **MoodSync**

### *Feel the music. Not just hear it.*

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![React](https://img.shields.io/badge/React-TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org/)

---

**A context-aware music recommendation engine** that combines audio feature analysis, NLP-based mood detection, and taste evolution tracking to deliver deeply personalized song recommendations.

*Tell MoodSync how you feel → Get music that matches your moment.*

</div>

---

## ✨ What Makes MoodSync Different

| Feature | Description |
|---------|-------------|
| 🧠 **Mood-Aware NLP** | Describe your mood in natural language — MoodSync understands context, not just keywords |
| 🎧 **Audio DNA Analysis** | Goes beyond genre — analyzes tempo, energy, valence, spectral features to find sonic matches |
| 📈 **Taste Evolution** | Tracks how your music preferences drift over time using sliding-window analysis |
| ⚡ **Multi-Signal Fusion** | Combines NLP mood vectors + audio features + collaborative signals for recommendations |
| 🏗️ **Production-Grade Architecture** | Async FastAPI, connection pooling, Redis caching, Docker Compose — built like real infrastructure |

---

## 🛠️ Tech Stack

```
┌─────────────────────────────────────────────────────┐
│                    FRONTEND                         │
│          React + TypeScript + React Query            │
├─────────────────────────────────────────────────────┤
│                  BACKEND (FastAPI)                   │
│    REST API │ JWT Auth │ Middleware │ Rate Limiting   │
├──────────┬──────────────┬───────────────────────────┤
│  User    │     Rec      │        Song               │
│ Service  │   Service    │       Service              │
├──────────┴──────────────┴───────────────────────────┤
│                   ML MODULE                         │
│     Mood Classifier │ FAISS Search │ Taste Tracker   │
├─────────────┬───────────────┬───────────────────────┤
│ PostgreSQL  │     Redis     │     FAISS Index        │
│  (Source    │   (Cache +    │    (Embeddings)        │
│  of Truth)  │    Broker)    │                        │
├─────────────┴───────────────┴───────────────────────┤
│     Docker Compose  │  GCP Cloud Run  │  CI/CD       │
└─────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

**Prerequisites:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running.

```bash
# Clone the repo
git clone https://github.com/HappyPanchal22/MoodSync.git
cd MoodSync

# Set up environment
cp .env.example .env
# Edit .env and add your Last.fm API key

# Launch everything
docker compose up --build
```

Then visit:
- 🏠 **App:** [http://localhost:8000](http://localhost:8000)
- 📋 **API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- 💚 **Health Check:** [http://localhost:8000/health](http://localhost:8000/health)

---

## 📁 Project Structure

```
MoodSync/
├── backend/
│   ├── app/
│   │   ├── api/routes/     # HTTP endpoints (controllers)
│   │   ├── core/           # Config, database, security
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic request/response validation
│   │   ├── services/       # Business logic layer
│   │   ├── ml/             # ML module (mood classifier, FAISS)
│   │   ├── tasks/          # Celery async tasks
│   │   └── utils/          # Shared helpers
│   ├── tests/              # Pytest test suite
│   └── scripts/            # Data ingestion scripts
├── frontend/               # React + TypeScript (coming soon)
├── docker-compose.yml      # Full dev stack definition
└── data/                   # Downloaded datasets (gitignored)
```

---

## 🏗️ Architecture Highlights

- **Layered Architecture** — Routes → Services → Models → DB. Clean separation of concerns.
- **Async Everything** — FastAPI + asyncpg for non-blocking I/O across the full request lifecycle.
- **Connection Pooling** — 20 persistent + 10 overflow connections with pre-ping health checks.
- **Health-Gated Startup** — API waits for PostgreSQL and Redis to be fully ready before accepting traffic.
- **Session-Per-Request** — Each API request gets an isolated DB session, automatically cleaned up.
- **Progressive Data Enrichment** — Song metadata and audio features are ingested independently and cross-referenced.

---

## 📊 Data Sources

| Source | What It Provides | Cost |
|--------|-----------------|------|
| [Last.fm API](https://www.last.fm/api) | Song metadata, tags, similar tracks, artist info | Free |
| [FMA Dataset](https://github.com/mdeff/fma) | Pre-computed audio features (MFCCs, chroma, spectral) | Free |
| [MusicBrainz](https://musicbrainz.org/) | Canonical IDs for cross-referencing sources | Free |

---

---

## 👤 Author

**Bhumi Panchal** — M.S. in Artificial Intelligence, Northeastern University (Khoury College)

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=flat-square&logo=linkedin)](https://www.linkedin.com/in/bhumi-panchal-58a28a24b/)
[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=flat-square&logo=github)](https://github.com/HappyPanchal22)

---

<div align="center">

*Built with intention. Engineered for Impact. Designed for learning.*

</div>