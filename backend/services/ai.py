import logging
from importlib import import_module

from fastapi import HTTPException

log = logging.getLogger(__name__)
MODELS = {
    "cf": ("user_knn", "recommend_for_user"),
    "svd": ("svd_model", "recommend_svd"),
    "content": ("content_based", "recommend_content_based"),
    "popularity": ("popularity", "recommend_popular"),
}


def optional_module(name):
    try:
        return import_module("ai_engine." + name)
    except ModuleNotFoundError as exc:
        if exc.name in ("ai_engine", "ai_engine." + name):
            return None
        raise


def recommend(db, user_id, model, seen):
    if not seen:
        model = "popularity"
    module, method = MODELS[model]
    engine = optional_module(module)
    if engine is None:
        model = "popularity"
        engine = optional_module("popularity")
        method = "recommend_popular"
    if engine is None:
        # Local demo ranking only. Never used in the benchmark.
        return model, db.execute("""
            SELECT m.movie_id, COALESCE(AVG(r.rating),0) FROM movies m
            LEFT JOIN ratings r USING(movie_id)
            WHERE NOT EXISTS (SELECT 1 FROM ratings mine
                WHERE mine.movie_id=m.movie_id AND mine.user_id=?)
            GROUP BY m.movie_id ORDER BY COUNT(r.rating) DESC, 2 DESC, m.movie_id LIMIT 10
        """, (user_id,))
    try:
        fn = getattr(engine, method)
        if model == "popularity":
            return model, fn(top_k=10 + len(seen))
        return model, fn(user_id, top_k=10)
    except Exception as exc:
        raise HTTPException(503, "Recommendation engine unavailable") from exc


def update_rating(user_id, movie_id, rating):
    try:
        service = optional_module("recommender_service")
        if service is not None:
            if hasattr(service, "update_rating"):
                service.update_rating(user_id, movie_id, rating)
            elif hasattr(service, "update_user"):
                service.update_user(user_id, movie_id, rating)
            return
        svd = optional_module("svd_model")
        if svd is not None and hasattr(svd, "update_user"):
            svd.update_user(user_id, movie_id, rating)
    except Exception:
        log.exception("Live retrain failed for user %s after saving rating", user_id)
