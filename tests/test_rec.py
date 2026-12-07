"""Tests for Movie Recommendation System."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app import app


def test_health() -> None:
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200


def test_recommend_when_built() -> None:
    proc_dir = Path(__file__).resolve().parents[1] / "data" / "processed"
    if not (proc_dir / "movies.json").exists():
        return
    client = TestClient(app)
    m = client.get("/api/metrics")
    assert m.status_code == 200
    assert m.json()["total_movies"] == 4800

    rec = client.get("/api/recommend/0?top_k=5")
    assert rec.status_code == 200
    assert len(rec.json()["recommendations"]) == 5
