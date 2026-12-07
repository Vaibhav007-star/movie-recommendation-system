"""FastAPI backend for Movie Recommendation System."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.recommender import MovieRecommender

PROJECT_ROOT = Path(__file__).resolve().parent
PROC_DIR = PROJECT_ROOT / "data" / "processed"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR = PROJECT_ROOT / "static"

app = FastAPI(title="Movie Recommendation System", version="1.0.0")
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_REC: MovieRecommender | None = None


def get_rec() -> MovieRecommender:
    global _REC
    if _REC is None:
        if not (PROC_DIR / "movies.json").exists():
            raise HTTPException(status_code=503, detail="Recommender index not built yet.")
        _REC = MovieRecommender(PROC_DIR)
    return _REC


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((TEMPLATES_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/metrics")
def metrics() -> Any:
    return json.loads((PROC_DIR / "metrics.json").read_text(encoding="utf-8"))


@app.get("/api/movies")
def list_movies(search: str = Query(""), genre: str = Query("all"), limit: int = Query(150)) -> list[dict[str, Any]]:
    rec = get_rec()
    q = search.strip().lower()
    out = []
    for m in rec.movies:
        if genre != "all" and genre not in m["genres"]:
            continue
        if q and q not in m["title"].lower() and q not in m["director"].lower():
            continue
        out.append(m)
    out.sort(key=lambda x: x["vote_count"], reverse=True)
    return out[:limit]


@app.get("/api/galaxy")
def galaxy() -> list[dict[str, Any]]:
    return [{"id": m["id"], "title": m["title"], "primary_genre": m["primary_genre"], "xyz": m["xyz"]} for m in get_rec().movies[:1600]]


@app.get("/api/recommend/{movie_id}")
def recommend(movie_id: int, top_k: int = Query(8, ge=1, le=20), quality_boost: float = Query(0.15, ge=0.0, le=0.5)) -> dict[str, Any]:
    try:
        return get_rec().recommend_by_id(movie_id, top_k=top_k, quality_boost=quality_boost)
    except IndexError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
