from contextlib import asynccontextmanager

import sqlite3

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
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


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    error = exc.errors()[0]
    field = ".".join(map(str, error["loc"]))
    return JSONResponse({"detail": f"{field}: {error['msg']}"}, status_code=422)


@app.exception_handler(sqlite3.OperationalError)
async def unavailable(request, exc):
    return JSONResponse({"detail": "Database unavailable"}, status_code=503)


@app.exception_handler(Exception)
async def internal_error(request, exc):
    return JSONResponse({"detail": "Internal server error"}, status_code=500)
