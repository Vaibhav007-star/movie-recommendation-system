# Movie Recommendation System

> Roadmap #27 (Intermediate, Priority 4/5) — Hybrid Content + Metadata + 32D SVD Movie Recommender over **4,800 real TMDB films** from Kaggle (`tmdb/tmdb-movie-metadata`), with IMDB weighted quality boost and a **Three.js 3D Cinema Galaxy**.

## Quickstart
```bash
pip install -r requirements.txt
python scripts/fetch_data.py
python -m src.recommender
uvicorn app:app --host 127.0.0.1 --port 8009
```

## Run Tests
```bash
python -m pytest -v
```
