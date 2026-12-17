from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from backend.database import connection
from backend.routers import Id

router = APIRouter()


class NewUser(BaseModel):
    model_config = ConfigDict(extra="forbid")


def require_user(db, user_id):
    if not db.execute("SELECT 1 FROM users WHERE user_id=?", (user_id,)).fetchone():
        raise HTTPException(404, "User not found")


@router.post("/users", status_code=201)
def create_user(body: NewUser = NewUser()):
    with connection() as db:
        return {"user_id": db.execute("INSERT INTO users DEFAULT VALUES").lastrowid}


@router.get("/users")
def list_users():
    with connection() as db:
        return [dict(row) for row in db.execute("SELECT user_id FROM users ORDER BY user_id")]


@router.get("/users/{id}/ratings")
def history(id: Id):
    with connection() as db:
        require_user(db, id)
        return [dict(row) for row in db.execute("""
            SELECT movie_id,title,rating,rated_at FROM ratings JOIN movies USING(movie_id)
            WHERE user_id=? ORDER BY rated_at DESC, movie_id
        """, (id,))]
