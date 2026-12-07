"""Hybrid Content + Metadata + 32D SVD Movie Recommender on TMDB 5000."""

from __future__ import annotations

import ast
import json
import pickle
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize


def _parse_names(val: Any, limit: int = 5) -> list[str]:
    if not isinstance(val, str) or not val.strip():
        return []
    try:
        items = ast.literal_eval(val)
        return [str(x["name"]).strip() for x in items[:limit] if isinstance(x, dict) and "name" in x]
    except (ValueError, SyntaxError):
        return []


def _get_director(crew_val: Any) -> str:
    if not isinstance(crew_val, str) or not crew_val.strip():
        return ""
    try:
        for item in ast.literal_eval(crew_val):
            if isinstance(item, dict) and item.get("job") == "Director":
                return str(item.get("name", "")).strip()
    except (ValueError, SyntaxError):
        pass
    return ""


def build_recommender(project_root: Path) -> dict[str, Any]:
    raw_dir = project_root / "data" / "raw" / "tmdb"
    proc_dir = project_root / "data" / "processed"
    proc_dir.mkdir(parents=True, exist_ok=True)

    movies = pd.read_csv(raw_dir / "tmdb_5000_movies.csv")
    credits = pd.read_csv(raw_dir / "tmdb_5000_credits.csv")
    df = movies.merge(credits[["movie_id", "cast", "crew"]], left_on="id", right_on="movie_id", how="left")
    df = df.dropna(subset=["title"]).drop_duplicates(subset=["title"]).reset_index(drop=True)

    df["genres_list"] = df["genres"].map(lambda x: _parse_names(x, 5))
    df["keywords_list"] = df["keywords"].map(lambda x: _parse_names(x, 8))
    df["cast_list"] = df["cast"].map(lambda x: _parse_names(x, 3))
    df["director"] = df["crew"].map(_get_director)
    df["overview"] = df["overview"].fillna("").astype(str)
    df["year"] = pd.to_datetime(df["release_date"], errors="coerce").dt.year.fillna(2000).astype(int)

    # Weighted rating (IMDB formula)
    C = float(df["vote_average"].mean())
    m = float(df["vote_count"].quantile(0.70))
    v = df["vote_count"].astype(float)
    R = df["vote_average"].astype(float)
    df["weighted_rating"] = ((v / (v + m)) * R + (m / (v + m)) * C).round(3)

    soups = []
    for row in df.itertuples(index=False):
        g = " ".join(x.replace(" ", "") for x in row.genres_list)
        k = " ".join(x.replace(" ", "") for x in row.keywords_list)
        c = " ".join(x.replace(" ", "") for x in row.cast_list)
        d = row.director.replace(" ", "")
        soups.append(f"{row.title} {g} {g} {k} {c} {d} {d} {row.overview}")

    vec = TfidfVectorizer(max_features=16000, ngram_range=(1, 2), stop_words="english", sublinear_tf=True, min_df=2)
    tfidf = vec.fit_transform(soups)
    svd = TruncatedSVD(n_components=32, random_state=42)
    dense = normalize(svd.fit_transform(tfidf), norm="l2").astype(np.float32)

    coords_raw = dense[:, :3]
    scale = np.percentile(np.abs(coords_raw), 98, axis=0)
    scale[scale == 0] = 1.0
    xyz = np.clip(coords_raw / scale, -1.2, 1.2) * 2.8

    movies_out = []
    genre_counts = Counter()
    for idx, row in enumerate(df.itertuples(index=False)):
        prim = row.genres_list[0] if row.genres_list else "Other"
        for g in row.genres_list:
            genre_counts[g] += 1
        movies_out.append(
            {
                "id": idx,
                "tmdb_id": int(row.id),
                "title": str(row.title),
                "year": int(row.year),
                "primary_genre": prim,
                "genres": row.genres_list,
                "director": row.director,
                "cast": row.cast_list,
                "overview": row.overview,
                "vote_average": round(float(row.vote_average), 2),
                "vote_count": int(row.vote_count),
                "weighted_rating": float(row.weighted_rating),
                "xyz": [round(float(xyz[idx, 0]), 4), round(float(xyz[idx, 1]), 4), round(float(xyz[idx, 2]), 4)],
            }
        )

    sparse.save_npz(proc_dir / "tfidf_matrix.npz", tfidf)
    np.save(proc_dir / "dense_svd.npy", dense)
    with (proc_dir / "rec_models.pkl").open("wb") as f:
        pickle.dump({"vectorizer": vec, "svd": svd}, f)
    (proc_dir / "movies.json").write_text(json.dumps(movies_out, ensure_ascii=False), encoding="utf-8")

    metrics = {
        "total_movies": len(movies_out),
        "vocab_size": len(vec.vocabulary_),
        "svd_dims": 32,
        "mean_rating": round(C, 2),
        "top_genres": [{"genre": k, "count": v} for k, v in genre_counts.most_common(10)],
    }
    (proc_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


class MovieRecommender:
    def __init__(self, proc_dir: Path) -> None:
        self.movies: list[dict[str, Any]] = json.loads((proc_dir / "movies.json").read_text(encoding="utf-8"))
        self.tfidf = sparse.load_npz(proc_dir / "tfidf_matrix.npz")
        self.dense = np.load(proc_dir / "dense_svd.npy")
        self.title_to_idx = {m["title"].lower(): m["id"] for m in self.movies}

    def recommend_by_id(self, movie_id: int, top_k: int = 8, quality_boost: float = 0.15) -> dict[str, Any]:
        if movie_id < 0 or movie_id >= len(self.movies):
            raise IndexError("Movie ID out of range")
        lex = cosine_similarity(self.tfidf[movie_id], self.tfidf).ravel()
        sem = (self.dense @ self.dense[movie_id]).ravel()
        wr = np.array([m["weighted_rating"] / 10.0 for m in self.movies], dtype=np.float32)
        score = (1.0 - quality_boost) * (0.6 * lex + 0.4 * sem) + quality_boost * wr
        score[movie_id] = -1.0

        top_idx = np.argpartition(score, -top_k)[-top_k:]
        top_idx = top_idx[np.argsort(score[top_idx])[::-1]]
        recs = [{**self.movies[int(i)], "match_score": round(float(score[int(i)]), 4)} for i in top_idx]
        return {"seed": self.movies[movie_id], "recommendations": recs}


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    print(json.dumps(build_recommender(root), indent=2))
