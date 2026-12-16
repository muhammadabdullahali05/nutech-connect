"""FastAPI service + static web UI.

    uvicorn phishguard.api:app --reload --port 8000
    open http://localhost:8000

Endpoints
    GET  /api/health          service + model status
    GET  /api/model           model metadata, metrics, feature importances
    POST /api/scan            {"url": "..."}            -> full verdict
    POST /api/scan/batch      {"urls": ["...", "..."]}  -> up to 200 verdicts
    GET  /api/features/{url}  raw feature vector (debugging / report figures)
    GET  /api/rules           the rule table, for documentation
    GET  /api/examples        demo URLs used by the UI
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .dataset import HARD_BENIGN, HARD_PHISH
from .features import FEATURE_NAMES, extract_features
from .heuristics import RULES
from .predict import Scanner

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
MAX_BATCH = 200

scanner = Scanner()

app = FastAPI(
    title="PhishGuard API",
    version=__version__,
    description="Explainable URL phishing detection - lexical features, "
                "machine learning and a transparent rule engine.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # prototype: open. Restrict to your domain in production.
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------------

class ScanRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=4000, examples=["paypal-verify.tk/login"])
    explain: bool = True


class BatchRequest(BaseModel):
    urls: List[str] = Field(..., min_length=1, max_length=MAX_BATCH)
    explain: bool = False


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------

@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "version": __version__,
        "model_loaded": scanner.model_loaded,
        "scoring_mode": "ml+rules" if scanner.model_loaded else "rules-only",
        "feature_count": len(FEATURE_NAMES),
        "rule_count": len(RULES),
    }


@app.get("/api/model")
def model_info() -> Dict[str, Any]:
    importances = sorted(
        scanner.feature_importances.items(), key=lambda kv: -kv[1]
    )[:20]
    return {
        "model_loaded": scanner.model_loaded,
        "model_path": str(scanner.model_path),
        "metadata": scanner.metadata,
        "feature_names": FEATURE_NAMES,
        "top_features": [{"feature": n, "importance": round(v, 5)} for n, v in importances],
    }


@app.post("/api/scan")
def scan(request: ScanRequest) -> Dict[str, Any]:
    result = scanner.scan(request.url, explain=request.explain)
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.post("/api/scan/batch")
def scan_batch(request: BatchRequest) -> Dict[str, Any]:
    urls = [u for u in (s.strip() for s in request.urls) if u][:MAX_BATCH]
    if not urls:
        raise HTTPException(status_code=400, detail="no usable urls supplied")
    results = scanner.scan_many(urls, explain=request.explain)
    buckets: Dict[str, int] = {}
    for item in results:
        buckets[item["verdict"]] = buckets.get(item["verdict"], 0) + 1
    return {
        "count": len(results),
        "summary": buckets,
        "average_risk": round(sum(r["risk_score"] for r in results) / len(results), 1),
        "results": results,
    }


@app.get("/api/features/{url:path}")
def features(url: str) -> Dict[str, Any]:
    if not url:
        raise HTTPException(status_code=400, detail="url required")
    values = extract_features(url)
    return {
        "url": url,
        "feature_count": len(values),
        "features": values,
        "active_features": {k: v for k, v in values.items() if v},
    }


@app.get("/api/rules")
def rules() -> Dict[str, Any]:
    return {
        "count": len(RULES),
        "rules": [
            {"id": r.id, "title": r.title, "severity": r.severity, "weight": r.weight}
            for r in RULES
        ],
    }


@app.get("/api/examples")
def examples() -> Dict[str, List[str]]:
    return {"benign": list(HARD_BENIGN[:12]), "phishing": list(HARD_PHISH[:12])}


# --------------------------------------------------------------------------
# Static UI (mounted last so /api/* wins)
# --------------------------------------------------------------------------

@app.get("/")
def index() -> Any:
    page = WEB_DIR / "index.html"
    if page.exists():
        return FileResponse(page)
    return JSONResponse({"message": "PhishGuard API running. Web UI not found.",
                         "docs": "/docs"})


@app.get("/engine.js")
def engine_js() -> Any:
    """Served next to index.html so the page's relative import resolves."""
    script = WEB_DIR / "engine.js"
    if not script.exists():
        raise HTTPException(status_code=404, detail="engine.js not found")
    return FileResponse(script, media_type="text/javascript")


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
