from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import export, geocode, presets, preview
from backend.config import APP_NAME, APP_VERSION, ensure_directories


ensure_directories()

app = FastAPI(title=APP_NAME, version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}


app.include_router(geocode.router)
app.include_router(preview.router)
app.include_router(export.router)
app.include_router(presets.router)
