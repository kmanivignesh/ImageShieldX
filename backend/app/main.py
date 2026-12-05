import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.app.config import STORAGE_DIR, UPLOADS_DIR, PREVIEWS_DIR, SIMULATIONS_DIR, SAMPLE_DATA_DIR, BASE_DIR
from backend.app.database.session import engine, Base, ensure_schema_migrations
from backend.app.database import models
from backend.app.api import (
    routes_health,
    routes_analysis,
    routes_crypto,
    routes_reconstruction,
    routes_simulation,
    routes_history,
)

# Initialize database schema and run additive column migrations
Base.metadata.create_all(bind=engine)
ensure_schema_migrations()

app = FastAPI(
    title="ImageShieldX API",
    description="Adaptive AI-Driven Privacy-Preserving Image Security Framework Using Intelligent ROI Encryption and Hybrid Cryptography",
    version="1.0.0"
)

# CORS Middleware for local frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static file directories for image previews, simulations, and sample assets
app.mount("/storage/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.mount("/storage/previews", StaticFiles(directory=str(PREVIEWS_DIR)), name="previews")
app.mount("/storage/simulations", StaticFiles(directory=str(SIMULATIONS_DIR)), name="simulations")
if SAMPLE_DATA_DIR.exists():
    app.mount("/sample_data", StaticFiles(directory=str(SAMPLE_DATA_DIR)), name="sample_data")

# Register Routers
app.include_router(routes_health.router)
app.include_router(routes_analysis.router)
app.include_router(routes_crypto.router)
app.include_router(routes_reconstruction.router)
app.include_router(routes_simulation.router)
app.include_router(routes_history.router)

# Mount production frontend build if present
dist_dir = BASE_DIR / "frontend" / "dist"
assets_dir = dist_dir / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

@app.get("/{full_path:path}")
def serve_frontend_or_root(full_path: str):
    # If path starts with api/ or storage/, let it 404 naturally
    if full_path.startswith("api/") or full_path.startswith("storage/") or full_path.startswith("docs") or full_path.startswith("openapi.json"):
        return {"error": "Not Found"}

    index_file = dist_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))

    return {
        "message": "ImageShieldX Security API is running",
        "docs_url": "/docs",
        "health_url": "/api/health/status"
    }
