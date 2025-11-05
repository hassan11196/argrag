"""FastAPI application entrypoint with background ingestion watcher."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.dependencies import get_pipeline
from app.settings import get_settings
from ingestion.watcher import Watcher
from app.routers import query

logging.basicConfig(
    level=logging.INFO,  # change from default WARNING
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    print("=== Application lifespan starting ===")
    try:
        settings = get_settings()
        print("=== Settings loaded ===")
        pipeline = await get_pipeline()
        print("=== Pipeline initialized ===")
        watcher = Watcher(settings=settings, pipeline=pipeline)
        watcher_task = asyncio.create_task(watcher.run())
        print("=== Watcher started to monitor file changes ===")
        await pipeline.run_full()
        print("=== Full ingestion completed ===")
        try:
            yield
        finally:
            watcher.stop()
            await watcher_task
    except Exception as e:
        print(f"=== ERROR in lifespan: {e} ===")
        import traceback
        traceback.print_exc()
        raise


def create_app() -> FastAPI:
    application = FastAPI(lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(query.router)
    return application


app = create_app()
