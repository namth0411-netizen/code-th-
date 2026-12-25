"""SVD (Matrix Factorization) recommender module — TV3 (Nguyễn Thanh Liêm).

Implements truncated SVD over the user-mean-centered User-Item rating matrix,
with fast O(|I_u| * f) orthogonal fold-in updates (`update_user`) so live
ratings submitted through the website immediately personalize recommendations
without re-decomposing the full matrix.

Modes are strictly separated:
- Benchmark mode: call ``train_svd(train_data, n_factors=...)`` directly. It
  never touches SQLite or any module-level serving cache.
- Website serving mode: call ``recommend_svd(user_id, top_k=10)`` (without
  passing ``model``) and ``update_user(user_id, movie_id, rating)``. These load
  and maintain an in-memory model trained on the configured SQLite database
  (``MOVIE_DB`` env var or ``backend/database/db.sqlite3``).

Interface aligns with TV1's ``ai_engine/base.py`` contract:
``fit``, ``score_all``, ``rating_predictions``, ``update_user``, ``recommend``.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import numpy as np

try:
    from ai_engine.base import BaseRecommender as _BaseRecommender
except (ImportError, ModuleNotFoundError):
    _BaseRecommender = object

# Locked via MovieLens 100K validation tuning (f in {5, 10, 20, 30, 50}, seed=42):
# f=10 achieved best Val P@10=0.1153, Val RMSE=0.9853 (Test P@10=0.1707, Test RMSE=0.9826).
DEFAULT_N_FACTORS = 10
DEFAULT_DAMPING = 1.0
DEFAULT_CLIP_RANGE = (1.0, 5.0)
DEFAULT_MIN_MOVIE_RATINGS = 5
DEFAULT_SEED = 42
DEFAULT_RELEVANT_THRESHOLD = 4.0
CANDIDATE_FACTORS = (5, 10, 20, 30, 50)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_DB_PATH = _PROJECT_ROOT / "backend" / "database" / "db.sqlite3"
_SERVING_MODELS: dict[Path, SVDRecommender] = {}


def _extract_triples(data: Any) -> list[tuple[int, int, float]]:
    """Normalize supported training containers into (user_id, movie_id, rating)."""
    if data is None:
        return []

    # Pandas-like DataFrame detection without requiring pandas as a dependency.
    if hasattr(data, "columns") and hasattr(data, "iterrows"):
        cols = [str(c) for c in data.columns]
        col_set = set(cols)
        if {"user_id", "movie_id", "rating"}.issubset(col_set):
            return [
                (int(u), int(m), float(r))
                for u, m, r in zip(data["user_id"], data["movie_id"], data["rating"])
                if not _is_missing(r)
            ]
        if {"user", "item", "rating"}.issubset(col_set):
            return [
                (int(u), int(m), float(r))
                for u, m, r in zip(data["user"], data["item"], data["rating"])
                if not _is_missing(r)
            ]

        # Wide pivoted User-Item matrix: index = user_id, columns = movie_id.
        triples: list[tuple[int, int, float]] = []
        values = np.asarray(data.to_numpy(dtype=float), dtype=float)
        users = list(data.index)
        movies = list(data.columns)
        rows, col_idxs = np.nonzero(~np.isnan(values))
        for r_idx, c_idx in zip(rows.tolist(), col_idxs.tolist()):
            triples.append((int(users[r_idx]), int(movies[c_idx]), float(values[r_idx, c_idx])))
        return triples

    if isinstance(data, Mapping):
        triples = []
        for user_id, items in data.items():
            if isinstance(items, Mapping):
                for movie_id, rating in items.items():
                    if not _is_missing(rating):
                        triples.append((int(user_id), int(movie_id), float(rating)))
        return triples

    triples = []
    for entry in data:
        if isinstance(entry, Mapping):
            u = entry.get("user_id", entry.get("user"))
            m = entry.get("movie_id", entry.get("item"))
            r = entry.get("rating")
        else:
            u, m, r = entry[0], entry[1], entry[2]
        if not _is_missing(r):
            triples.append((int(u), int(m), float(r)))
    return triples


def _extract_pairs(pairs: Any) -> list[tuple[int, int]]:
    """Normalize supported prediction containers into (user_id, movie_id)."""
    if pairs is None:
        return []

    if hasattr(pairs, "columns") and hasattr(pairs, "iterrows"):
        col_set = {str(c) for c in pairs.columns}
        if {"user_id", "movie_id"}.issubset(col_set):
            return [(int(u), int(m)) for u, m in zip(pairs["user_id"], pairs["movie_id"])]
        if {"user", "item"}.issubset(col_set):
            return [(int(u), int(m)) for u, m in zip(pairs["user"], pairs["item"])]

    result: list[tuple[int, int]] = []
    for entry in pairs:
        if isinstance(entry, Mapping):
            u = entry.get("user_id", entry.get("user"))
            m = entry.get("movie_id", entry.get("item"))
        else:
            u, m = entry[0], entry[1]
        result.append((int(u), int(m)))
    return result


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        return math.isnan(float(value))
    except (TypeError, ValueError):
        return False


def _compute_user_center(ratings: Iterable[float], global_mean: float, damping: float) -> float:
    """Return user mean, or damped mean toward global_mean when variance is zero.

    A brand-new website user with one 5-star rating has zero variance; damping
    prevents the centered residual from collapsing to 0 so fold-in produces a
    meaningful personalized latent vector immediately.
    """
    vals = list(ratings)
    if not vals:
        return float(global_mean)
    n = len(vals)
    total = sum(vals)
    mean = total / n
    has_variance = any(abs(v - mean) > 1e-12 for v in vals)
    if has_variance:
        return float(mean)
    return float((total + damping * global_mean) / (n + damping))


class SVDRecommender(_BaseRecommender):
    """Truncated SVD recommender over user-mean-centered ratings.

    Prediction formula:
        r_hat(u, i) = mu_u + p_u . q_i

    where ``R_c = U * Sigma * V^T``, ``P = U_f * Sigma_f``, and ``Q = V_f``.
    Because columns of ``V_f`` are orthonormal, ``p_u = R_c[u, :] @ V_f``,
    enabling exact O(|I_u| * f) fold-in updates for new/updated users.
    """

    name = "svd"

    def __init__(
        self,
        n_factors: int = DEFAULT_N_FACTORS,
        damping: float = DEFAULT_DAMPING,
        clip_range: tuple[float, float] = DEFAULT_CLIP_RANGE,
    ) -> None:
        if n_factors < 1:
            raise ValueError("n_factors must be >= 1")
        if damping < 0:
            raise ValueError("damping must be >= 0")

        self.n_factors = int(n_factors)
        self.effective_factors = 0
        self.damping = float(damping)
        self.clip_range = (float(clip_range[0]), float(clip_range[1]))

        self.is_fitted = False
        self.global_mean = 0.0
        self.user_ids: list[int] = []
        self.movie_ids: list[int] = []
        self.user_to_idx: dict[int, int] = {}
        self.movie_to_idx: dict[int, int] = {}
        self.user_means: dict[int, float] = {}
        self.user_ratings: dict[int, dict[int, float]] = {}

        self.user_factors = np.empty((0, 0), dtype=np.float64)
        self.item_factors = np.empty((0, 0), dtype=np.float64)
        self.singular_values = np.empty((0,), dtype=np.float64)

    def fit(self, train_data: Any) -> SVDRecommender:
        """Fit truncated SVD solely on ``train_data`` (never reads SQLite)."""
        triples = _extract_triples(train_data)
        self.user_ratings = {}
        if not triples:
            self.is_fitted = False
            self.effective_factors = 0
            self.global_mean = 0.0
            self.user_ids = []
            self.movie_ids = []
            self.user_to_idx = {}
            self.movie_to_idx = {}
            self.user_means = {}
            self.user_factors = np.empty((0, 0), dtype=np.float64)
            self.item_factors = np.empty((0, 0), dtype=np.float64)
            self.singular_values = np.empty((0,), dtype=np.float64)
            return self

        user_map: dict[int, dict[int, float]] = defaultdict(dict)
        movie_set: set[int] = set()
        for user_id, movie_id, rating in triples:
            user_map[user_id][movie_id] = rating
            movie_set.add(movie_id)

        self.user_ids = sorted(user_map.keys())
        self.movie_ids = sorted(movie_set)
        self.user_to_idx = {uid: idx for idx, uid in enumerate(self.user_ids)}
        self.movie_to_idx = {mid: idx for idx, mid in enumerate(self.movie_ids)}
        self.user_ratings = {uid: dict(user_map[uid]) for uid in self.user_ids}

        all_ratings = [r for items in self.user_ratings.values() for r in items.values()]
        self.global_mean = float(np.mean(all_ratings))

        n_users = len(self.user_ids)
        n_movies = len(self.movie_ids)
        centered = np.zeros((n_users, n_movies), dtype=np.float64)

        self.user_means = {}
        for uid, u_idx in self.user_to_idx.items():
            ratings_dict = self.user_ratings[uid]
            mu_u = _compute_user_center(ratings_dict.values(), self.global_mean, self.damping)
            self.user_means[uid] = mu_u
            for mid, rating in ratings_dict.items():
                centered[u_idx, self.movie_to_idx[mid]] = rating - mu_u

        f = min(self.n_factors, n_users, n_movies)
        u_mat, s_vec, vt_mat = np.linalg.svd(centered, full_matrices=False)
        u_f = u_mat[:, :f]
        s_f = s_vec[:f]
        vt_f = vt_mat[:f, :]

        self.effective_factors = int(f)
        self.singular_values = s_f.copy()
        self.user_factors = u_f * s_f
        self.item_factors = vt_f.T.copy()
        self.is_fitted = True
        return self

    def _clip(self, score: float) -> float:
        lo, hi = self.clip_range
        if score < lo:
            return lo
        if score > hi:
            return hi
        return float(score)

    def _raw_user_scores(self, user_id: int) -> np.ndarray | None:
        if not self.is_fitted:
            return None
        uid = int(user_id)
        u_idx = self.user_to_idx.get(uid)
        if u_idx is None:
            return None
        mu_u = self.user_means.get(uid, self.global_mean)
        return mu_u + self.item_factors @ self.user_factors[u_idx]

    def score_all(self, user_id: int) -> dict[int, float]:
        """Return predicted scores ``{movie_id: score}`` for all known items."""
        scores = self._raw_user_scores(user_id)
        if scores is None:
            return {}
        return {mid: float(scores[idx]) for idx, mid in enumerate(self.movie_ids)}

    def predict_rating(self, user_id: int, movie_id: int) -> float:
        """Predict a single rating clipped to ``clip_range``."""
        if not self.is_fitted:
            return self._clip(self.global_mean if self.global_mean else 3.0)
        uid = int(user_id)
        mid = int(movie_id)
        u_idx = self.user_to_idx.get(uid)
        if u_idx is None:
            return self._clip(self.global_mean)
        mu_u = self.user_means.get(uid, self.global_mean)
        m_idx = self.movie_to_idx.get(mid)
        if m_idx is None:
            return self._clip(mu_u)
        pred = mu_u + float(np.dot(self.user_factors[u_idx], self.item_factors[m_idx]))
        return self._clip(pred)

    def rating_predictions(self, pairs: Any) -> list[float]:
        """Return clipped predicted ratings for each ``(user_id, movie_id)`` pair."""
        return [self.predict_rating(u, m) for u, m in _extract_pairs(pairs)]

    def recommend(
        self,
        user_id: int,
        top_k: int = 10,
        exclude_seen: bool = True,
    ) -> list[tuple[int, float]]:
        """Return up to ``top_k`` ``(movie_id, score)`` recommendations descending."""
        if not self.is_fitted or top_k <= 0:
            return []
        uid = int(user_id)
        scores = self._raw_user_scores(uid)
        if scores is None:
            return []

        seen = self.user_ratings.get(uid, {}) if exclude_seen else {}
        ranked = [
            (mid, float(scores[idx]))
            for idx, mid in enumerate(self.movie_ids)
            if mid not in seen
        ]
        ranked.sort(key=lambda pair: (-pair[1], pair[0]))
        return ranked[: int(top_k)]

    def update_user(self, user_id: int, movie_id: int, rating: float) -> None:
        """Fast fold-in update keeping item latent factors ``Q = V_f`` fixed."""
        if not self.is_fitted:
            return
        uid = int(user_id)
        mid = int(movie_id)
        score = float(rating)

        ratings_dict = self.user_ratings.setdefault(uid, {})
        ratings_dict[mid] = score

        mu_u = _compute_user_center(ratings_dict.values(), self.global_mean, self.damping)
        self.user_means[uid] = mu_u

        # Project residual rating vector onto orthonormal item factor matrix V_f.
        p_u = np.zeros(self.effective_factors, dtype=np.float64)
        for rated_mid, rated_val in ratings_dict.items():
            m_idx = self.movie_to_idx.get(rated_mid)
            if m_idx is not None:
                p_u += (rated_val - mu_u) * self.item_factors[m_idx]

        u_idx = self.user_to_idx.get(uid)
        if u_idx is not None:
            self.user_factors[u_idx] = p_u
        else:
            new_idx = len(self.user_ids)
            self.user_ids.append(uid)
            self.user_to_idx[uid] = new_idx
            self.user_factors = np.vstack([self.user_factors, p_u.reshape(1, -1)])


# ---------------------------------------------------------------------------
# Pure benchmark API (never reads SQLite or global cache)
# ---------------------------------------------------------------------------

def train_svd(
    train_data: Any,
    n_factors: int = DEFAULT_N_FACTORS,
    damping: float = DEFAULT_DAMPING,
    clip_range: tuple[float, float] = DEFAULT_CLIP_RANGE,
) -> SVDRecommender:
    """Train and return a standalone ``SVDRecommender`` on ``train_data``."""
    return SVDRecommender(
        n_factors=n_factors,
        damping=damping,
        clip_range=clip_range,
    ).fit(train_data)


# ---------------------------------------------------------------------------
# Website serving mode (isolated from benchmark)
# ---------------------------------------------------------------------------

def _resolve_db_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path).resolve()
    env_path = os.getenv("MOVIE_DB")
    if env_path:
        return Path(env_path).resolve()
    return _DEFAULT_DB_PATH.resolve()


def _load_ratings_from_sqlite(db_path: Path) -> list[tuple[int, int, float]]:
    if not db_path.exists():
        return []
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute("SELECT user_id, movie_id, rating FROM ratings").fetchall()
        return [(int(u), int(m), float(r)) for u, m, r in rows]
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()


def get_serving_model(
    db_path: str | Path | None = None,
    force_reload: bool = False,
) -> SVDRecommender:
    """Return cached SVD serving model trained on all ratings in SQLite."""
    resolved = _resolve_db_path(db_path)
    if force_reload or resolved not in _SERVING_MODELS:
        triples = _load_ratings_from_sqlite(resolved)
        _SERVING_MODELS[resolved] = train_svd(triples, n_factors=DEFAULT_N_FACTORS)
    return _SERVING_MODELS[resolved]


def reset_serving_model() -> None:
    """Clear cached website serving SVD models."""
    _SERVING_MODELS.clear()


def recommend_svd(
    user_id: int,
    top_k: int = 10,
    model: SVDRecommender | None = None,
) -> list[tuple[int, float]]:
    """Return Top-K ``(movie_id, score)`` unseen recommendations using SVD."""
    active_model = model if model is not None else get_serving_model()
    return active_model.recommend(int(user_id), top_k=int(top_k))


def update_user(
    user_id: int,
    movie_id: int,
    rating: float,
    model: SVDRecommender | None = None,
) -> None:
    """Apply fast SVD fold-in update after a website rating is saved."""
    if model is not None:
        model.update_user(int(user_id), int(movie_id), float(rating))
        return

    resolved = _resolve_db_path()
    cached = _SERVING_MODELS.get(resolved)
    if cached is None:
        # Not loaded yet; next get_serving_model() reads directly from SQLite.
        return
    if not cached.is_fitted:
        # DB was previously empty; drop stale empty model so next call retrains.
        _SERVING_MODELS.pop(resolved, None)
        return
    cached.update_user(int(user_id), int(movie_id), float(rating))


update_svd_user = update_user


# ---------------------------------------------------------------------------
# Reproducible tuning & evaluation helpers (MovieLens 100K)
# ---------------------------------------------------------------------------

def filter_min_movie_ratings(
    triples: list[tuple[int, int, float]],
    min_ratings: int = DEFAULT_MIN_MOVIE_RATINGS,
) -> list[tuple[int, int, float]]:
    """Keep ratings whose movie has at least ``min_ratings`` observations."""
    counts: dict[int, int] = defaultdict(int)
    for _, movie_id, _ in triples:
        counts[movie_id] += 1
    return [row for row in triples if counts[row[1]] >= min_ratings]


def split_train_test_per_user(
    triples: list[tuple[int, int, float]],
    test_ratio: float = 0.2,
    seed: int = DEFAULT_SEED,
) -> tuple[list[tuple[int, int, float]], list[tuple[int, int, float]]]:
    """Deterministic per-user train/test split matching team protocol."""
    by_user: dict[int, list[tuple[int, int, float]]] = defaultdict(list)
    for row in triples:
        by_user[row[0]].append(row)

    rng = random.Random(seed)
    train_rows: list[tuple[int, int, float]] = []
    test_rows: list[tuple[int, int, float]] = []
    for uid in sorted(by_user.keys()):
        items = sorted(by_user[uid], key=lambda x: (x[1], x[2]))
        rng.shuffle(items)
        if len(items) <= 1:
            train_rows.extend(items)
            continue
        n_test = max(1, int(round(len(items) * test_ratio)))
        if n_test >= len(items):
            n_test = len(items) - 1
        test_rows.extend(items[:n_test])
        train_rows.extend(items[n_test:])
    return train_rows, test_rows


def evaluate_svd(
    model: SVDRecommender,
    eval_rows: list[tuple[int, int, float]],
    k: int = 10,
    relevant_threshold: float = DEFAULT_RELEVANT_THRESHOLD,
) -> dict[str, float]:
    """Compute Precision@K (relevant >= threshold) and RMSE on ``eval_rows``."""
    relevant_by_user: dict[int, set[int]] = defaultdict(set)
    for uid, mid, rating in eval_rows:
        if rating >= relevant_threshold:
            relevant_by_user[uid].add(mid)

    precisions: list[float] = []
    for uid in sorted(relevant_by_user.keys()):
        relevant = relevant_by_user[uid]
        if not relevant:
            continue
        recs = model.recommend(uid, top_k=k, exclude_seen=True)
        hits = sum(1 for mid, _ in recs if mid in relevant)
        precisions.append(hits / float(k))

    preds = model.rating_predictions([(u, m) for u, m, _ in eval_rows])
    actuals = [r for _, _, r in eval_rows]
    mse = sum((p - a) ** 2 for p, a in zip(preds, actuals)) / len(actuals) if actuals else 0.0
    rmse = math.sqrt(mse)
    precision_at_k = float(np.mean(precisions)) if precisions else 0.0
    return {"precision_at_k": precision_at_k, "rmse": rmse, "n_users_eval": len(precisions)}


def tune_svd(
    triples: list[tuple[int, int, float]],
    factor_grid: Iterable[int] = CANDIDATE_FACTORS,
    min_movie_ratings: int = DEFAULT_MIN_MOVIE_RATINGS,
    seed: int = DEFAULT_SEED,
    k: int = 10,
    damping: float = DEFAULT_DAMPING,
) -> dict[str, Any]:
    """Select best ``f`` on an internal validation split, then report test metrics."""
    filtered = filter_min_movie_ratings(triples, min_ratings=min_movie_ratings)
    train_full, test_rows = split_train_test_per_user(filtered, test_ratio=0.2, seed=seed)
    train_sub, val_rows = split_train_test_per_user(train_full, test_ratio=0.2, seed=seed)

    rows: list[dict[str, Any]] = []
    for f in factor_grid:
        val_model = train_svd(train_sub, n_factors=f, damping=damping)
        val_metrics = evaluate_svd(val_model, val_rows, k=k)
        test_model = train_svd(train_full, n_factors=f, damping=damping)
        test_metrics = evaluate_svd(test_model, test_rows, k=k)
        rows.append(
            {
                "f": int(f),
                "val_precision_at_10": val_metrics["precision_at_k"],
                "val_rmse": val_metrics["rmse"],
                "test_precision_at_10": test_metrics["precision_at_k"],
                "test_rmse": test_metrics["rmse"],
            }
        )

    best = max(rows, key=lambda r: (round(r["val_precision_at_10"], 6), -r["val_rmse"]))
    return {
        "n_raw": len(triples),
        "n_filtered": len(filtered),
        "n_train": len(train_full),
        "n_test": len(test_rows),
        "n_train_sub": len(train_sub),
        "n_val": len(val_rows),
        "best_f": best["f"],
        "best": best,
        "results": rows,
    }


def _load_u_data(folder: Path) -> list[tuple[int, int, float]]:
    triples: list[tuple[int, int, float]] = []
    with (folder / "u.data").open(encoding="utf-8") as stream:
        for line in stream:
            user, movie, rating, _ = line.split()
            triples.append((int(user), int(movie), float(rating)))
    return triples


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune SVD latent factors on MovieLens 100K")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Optional MovieLens 100K directory containing u.data. Defaults to SQLite DB.",
    )
    parser.add_argument(
        "--factors",
        type=int,
        nargs="+",
        default=list(CANDIDATE_FACTORS),
        help="Candidate latent factor counts f to evaluate.",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    if args.data_dir is not None:
        triples = _load_u_data(args.data_dir)
        source = str(args.data_dir / "u.data")
    else:
        db_path = _resolve_db_path()
        triples = _load_ratings_from_sqlite(db_path)
        source = str(db_path)

    if not triples:
        raise SystemExit(f"No ratings found at {source}")

    summary = tune_svd(triples, factor_grid=args.factors, seed=args.seed)
    print(f"Source: {source}")
    print(
        f"Ratings: raw={summary['n_raw']} -> filtered={summary['n_filtered']} "
        f"(train={summary['n_train']}, test={summary['n_test']}; "
        f"val split: train_sub={summary['n_train_sub']}, val={summary['n_val']})"
    )
    print(f"{'f':>4} | {'Val P@10':>10} | {'Val RMSE':>10} | {'Test P@10':>10} | {'Test RMSE':>10}")
    print("-" * 56)
    for row in summary["results"]:
        print(
            f"{row['f']:>4} | {row['val_precision_at_10']:>10.4f} | "
            f"{row['val_rmse']:>10.4f} | {row['test_precision_at_10']:>10.4f} | "
            f"{row['test_rmse']:>10.4f}"
        )
    print(
        f"Selected f = {summary['best_f']} "
        f"(Val P@10={summary['best']['val_precision_at_10']:.4f}, "
        f"Val RMSE={summary['best']['val_rmse']:.4f}, "
        f"Test P@10={summary['best']['test_precision_at_10']:.4f}, "
        f"Test RMSE={summary['best']['test_rmse']:.4f})"
    )


if __name__ == "__main__":
    main()
