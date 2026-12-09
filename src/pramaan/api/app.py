"""FastAPI application factory."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from pramaan.api.pipeline import ResearchService
from pramaan.api.routes import create_router
from pramaan.api.service import RunService

BASE_DIR = Path(__file__).parent


def create_app(service: RunService | None = None) -> FastAPI:
    app = FastAPI(title="pramaan", version="0.1.0")
    app.include_router(create_router(service or ResearchService()))
    app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
    return app


app = create_app()


def main() -> None:
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("PRAMAAN_HOST", "127.0.0.1"),
        port=int(os.environ.get("PRAMAAN_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
