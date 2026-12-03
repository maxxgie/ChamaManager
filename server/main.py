"""FastAPI application entry point.

Run: uvicorn server.main:app --reload
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from server.api import routers

app = FastAPI(title="Chama Manager API", version="0.1.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.exception_handler(Exception)
async def unhandled(_request, exc: Exception):  # pragma: no cover
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal", "message": "unexpected error"}},
    )


for r in routers:
    app.include_router(r)