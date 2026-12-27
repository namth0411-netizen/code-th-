import time

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from backend.database import connection
from backend.routers import Id
from backend.routers.movies import find_movie
from backend.routers.users import require_user

from backend.services.ai import update_rating

router = APIRouter()


class Rating(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    user_id: Id
    movie_id: Id
    rating: int = Field(ge=1, le=5)


@router.post("/ratings")
def rate(body: Rating):
    with connection() as db:
        require_user(db, body.user_id)
        find_movie(db, body.movie_id)
        db.execute("""
            INSERT INTO ratings VALUES(?,?,?,?,'web')
            ON CONFLICT(user_id,movie_id) DO UPDATE SET
            rating=excluded.rating, rated_at=excluded.rated_at, source='web'
        """, (body.user_id, body.movie_id, body.rating, int(time.time())))
    update_rating(body.user_id, body.movie_id, body.rating)
    return body
