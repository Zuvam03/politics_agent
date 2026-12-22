"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.intel_routes import router as intel_router
from app.config import settings
from app.data.store import store


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.load_data()
    yield


app = FastAPI(
    title=settings.app_name,
    description="Electoral Redistricting & Scenario Optimiser",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(intel_router)
