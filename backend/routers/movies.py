import json

from fastapi import APIRouter, HTTPException, Query

from backend.database import connection
from backend.routers import Id

router = APIRouter()


def serialize(row):
    return {**row, "genres": json.loads(row["genres"])}


def find_movie(db, movie_id):
    row = db.execute("SELECT * FROM movies WHERE movie_id=?", (movie_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Movie not found")
    return serialize(row)


@router.get("/movies")
def movies(page: int = Query(1, ge=1, le=10**9), page_size: int = Query(20, ge=1, le=100)):
    with connection() as db:
        total = db.execute("SELECT COUNT(*) FROM movies").fetchone()[0]
        rows = db.execute("SELECT * FROM movies ORDER BY movie_id LIMIT ? OFFSET ?",
                          (page_size, (page - 1) * page_size))
        return {"page": page, "page_size": page_size, "total": total,
                "items": [serialize(row) for row in rows]}


@router.get("/movies/{id}")
def detail(id: Id):
    with connection() as db:
        return find_movie(db, id)
