"""FastAPI entry point."""

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from . import llm, via_litellm
from .db import init_db
from .paths import FRONTEND_DIST
from .problem import Problem
from .routes.articles import router as articles_router
from .routes.backup import router as backup_router
from .routes.llm_settings import router as llm_settings_router
from .routes.opml import router as opml_router
from .routes.directory import router as directory_router
from .routes.other_apps import router as other_apps_router
from .routes.pages import router as pages_router
from .routes.settings import router as settings_router
from .routes.subscriptions import router as subscriptions_router
from .routes.words import router as words_router

llm.send = via_litellm.send


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    # LiteLLM takes seconds to load; the app opens without waiting for it.
    threading.Thread(target=via_litellm.load, daemon=True).start()
    yield


app = FastAPI(title="sos-my-feed", lifespan=lifespan)
app.include_router(articles_router)
app.include_router(backup_router)
app.include_router(directory_router)
app.include_router(llm_settings_router)
app.include_router(opml_router)
app.include_router(other_apps_router)
app.include_router(pages_router)
app.include_router(settings_router)
app.include_router(subscriptions_router)
app.include_router(words_router)


@app.exception_handler(Problem)
def report(_: Request, problem: Problem) -> JSONResponse:
    return JSONResponse({"detail": problem.detail}, status_code=problem.status)


@app.get("/api/health")
def health() -> dict[str, str]:
    """Lets the desktop shell know the server is ready."""
    return {"status": "ok"}


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str) -> FileResponse:
    """Serve the built frontend, so the whole app runs from this one server."""
    index = FRONTEND_DIST / "index.html"
    if path.startswith("api/") or not index.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    file = (FRONTEND_DIST / path).resolve()
    if file.is_file() and file.is_relative_to(FRONTEND_DIST.resolve()):
        return FileResponse(file)
    # Any other path is a client-side route; the Vue router takes it from here.
    return FileResponse(index)
