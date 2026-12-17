from typing import Literal

from fastapi import APIRouter

from backend.database import connection
from backend.routers import Id
from backend.routers.movies import serialize
from backend.routers.users import require_user
from backend.services.ai import recommend

router = APIRouter()


@router.get("/recommendations/{user_id}")
def recommendations(user_id: Id, model: Literal["cf", "svd", "content", "popularity"] = "cf"):
    with connection() as db:
        require_user(db, user_id)
        seen = {row[0] for row in db.execute(
            "SELECT movie_id FROM ratings WHERE user_id=?", (user_id,))}
        actual, candidates = recommend(db, user_id, model, seen)
        items = []
        for movie_id, score in candidates:
            movie_id = int(movie_id)
            if movie_id in seen:
                continue
            row = db.execute("SELECT * FROM movies WHERE movie_id=?", (movie_id,)).fetchone()
            if row:
                items.append({**serialize(row), "score": float(score)})
                seen.add(movie_id)
            if len(items) == 10:
                break
        return {"user_id": user_id, "model": actual, "items": items}
