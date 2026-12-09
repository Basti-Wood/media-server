from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from . import admin, auth, catalog, doodstream, manga_reader, providers, release_templates, title_links
from .auth import Db
from .config import config

app = FastAPI(title="BastiMedia", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def protect(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and (
        (origin is not None and origin != config.origin)
        or request.headers.get("x-bastimedia-client") != "web"
    ):
        return JSONResponse({"detail": "Diese Anfrage kommt außerhalb der App."}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/v1/auth/google"):
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/api/v1/health")
def health(db: Db):
    db.execute(text("SELECT 1"))
    return {"ok": True}


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(doodstream.router)
app.include_router(catalog.router)
app.include_router(manga_reader.router)
app.include_router(providers.router)
app.include_router(title_links.router)
app.include_router(release_templates.router)
