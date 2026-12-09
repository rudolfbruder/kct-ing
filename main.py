"""The HTTP API: uvicorn main:app --host 0.0.0.0 --port 8000 --reload

Routes are in routes/api.py, controllers in app/Http/Controllers/, error codes in
app/Http/exception_handlers.py. Docs at /docs while it runs.
"""
from __future__ import annotations

from fastapi import FastAPI

from app.Http import exception_handlers
from routes.api import router

app = FastAPI(title="KCT evidence to JSON", version="0.4.0")
app.include_router(router)
exception_handlers.register(app)
