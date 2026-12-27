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
def movies(
    page: int = Query(1, ge=1, le=10**9),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    genre: str | None = Query(None),
):
    conditions = []
    params = []
    if search is not None and search.strip():
        conditions.append("INSTR(lower(title), lower(?)) > 0")
        params.append(search.strip())
    if genre is not None and genre.strip():
        conditions.append(
            "EXISTS (SELECT 1 FROM json_each(genres) WHERE lower(value) = lower(?))"
        )
        params.append(genre.strip())
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    with connection() as db:
        total = db.execute(f"SELECT COUNT(*) FROM movies{where}", params).fetchone()[0]
        rows = db.execute(
            f"SELECT * FROM movies{where} ORDER BY movie_id LIMIT ? OFFSET ?",
            [*params, page_size, (page - 1) * page_size],
        )
        return {"page": page, "page_size": page_size, "total": total,
                "items": [serialize(row) for row in rows]}


@router.get("/movies/{id}")
def detail(id: Id):
    with connection() as db:
        return find_movie(db, id)
