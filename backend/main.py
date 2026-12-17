from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import init_db

from backend.routers import movies
from backend.routers import users
from backend.routers import ratings
from backend.routers import recommendations

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="MovieLens 100K", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(movies.router)
app.include_router(users.router)
app.include_router(ratings.router)
app.include_router(recommendations.router)
