"""
FROSTPATH (Team VEXORIN) — Web Dashboard & API Server.
Run locally: .venv/bin/uvicorn app:app --reload --port 8000
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, model_validator

from backend import (
    HindsightMemoryClient,
    analyze_telemetry_rows,
    get_shipment_by_id,
    load_shipments,
    parse_csv_rows,
    run_agent_investigation,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)

app = FastAPI(title="FROSTPATH — Cold-Chain Operational Memory", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class InvestigateRequest(BaseModel):
    shipment_id: str | None = None
    mode: Literal["stateless", "frostpath", "battle"] = "battle"
    csv_text: str | None = None
    vehicle_id: str = "TS-09-UA-4821"
    cargo: str = "Fresh Strawberries"
    safe_min_c: float = 0.0
    safe_max_c: float = 2.0
    route: str = "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)"
    hub: str = "Bowenpally Cold Hub (Dock B)"
    ambient_c: float = 37.5

    @model_validator(mode="after")
    def validate_safe_range(self):
        if self.safe_min_c > self.safe_max_c:
            raise ValueError("safe_min_c must be less than or equal to safe_max_c")
        return self


class ConfirmOutcomeRequest(BaseModel):
    shipment_id: str
    vehicle_id: str
    hub: str
    cargo: str
    verified_cause: str
    intervention: str
    verified_outcome: str
    engineer: str = "Ops Lead (Verified)"
    notes: str = ""


def _resolve_csv_path(raw_path: str) -> Path:
    p = Path(raw_path)
    return p if p.is_absolute() else (BASE_DIR / p)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    msgs = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", []) if x != "body")
        msg = err.get("msg", "Invalid request")
        msgs.append(f"{loc}: {msg}" if loc else msg)
    return JSONResponse(status_code=400, content={"detail": "; ".join(msgs) or "Invalid request"})


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "frostpath",
        "hindsight_configured": bool(os.getenv("HINDSIGHT_API_KEY", "").strip()),
        "groq_configured": bool(os.getenv("GROQ_API_KEY", "").strip()),
    }


@app.get("/api/shipments")
def list_shipments():
    shipments = load_shipments()
    return {"synthetic": True, "count": len(shipments), "shipments": shipments}


@app.get("/api/shipments/{shipment_id}/telemetry")
def shipment_telemetry(shipment_id: str):
    s = get_shipment_by_id(shipment_id)
    if not s:
        raise HTTPException(status_code=404, detail="Shipment not found")
    csv_path = _resolve_csv_path(s["csv_path"])
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="Telemetry CSV missing")
    try:
        rows, skipped = parse_csv_rows(csv_path.read_text(encoding="utf-8"))
        stats = analyze_telemetry_rows(rows, float(s["safe_min_c"]), float(s["safe_max_c"]), skipped_invalid_rows=skipped)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"shipment": s, "rows": rows, "stats": stats}


@app.post("/api/investigate")
def investigate(req: InvestigateRequest):
    if req.shipment_id:
        s = get_shipment_by_id(req.shipment_id)
        if not s:
            raise HTTPException(status_code=404, detail=f"Shipment {req.shipment_id} not found")
        csv_text = _resolve_csv_path(s["csv_path"]).read_text(encoding="utf-8")
        meta = dict(s)
    elif req.csv_text:
        csv_text = req.csv_text
        meta = {
            "shipment_id": "CUSTOM-UPLOAD",
            "synthetic": True,
            "vehicle_id": req.vehicle_id,
            "cargo": req.cargo,
            "safe_min_c": req.safe_min_c,
            "safe_max_c": req.safe_max_c,
            "route": req.route,
            "hub": req.hub,
            "ambient_c": req.ambient_c,
        }
    else:
        raise HTTPException(status_code=400, detail="Provide either shipment_id or csv_text.")

    try:
        rows, skipped = parse_csv_rows(csv_text)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    stats = analyze_telemetry_rows(
        rows,
        float(meta["safe_min_c"]),
        float(meta["safe_max_c"]),
        skipped_invalid_rows=skipped,
    )

    try:
        out: dict[str, Any] = {
            "synthetic": True,
            "shipment": meta,
            "rows": rows,
            "telemetry_stats": stats,
        }
        if req.mode == "battle":
            with ThreadPoolExecutor(max_workers=2) as pool:
                st_future = pool.submit(run_agent_investigation, meta, stats, "stateless", None)
                fp_future = pool.submit(run_agent_investigation, meta, stats, "frostpath", HindsightMemoryClient())
                st_res, st_trace = st_future.result()
                fp_res, fp_trace = fp_future.result()
            out["stateless"] = {"report": st_res.model_dump(), "trace": [t.model_dump() for t in st_trace]}
            out["frostpath"] = {"report": fp_res.model_dump(), "trace": [t.model_dump() for t in fp_trace]}
        elif req.mode == "stateless":
            st_res, st_trace = run_agent_investigation(meta, stats, "stateless", None)
            out["stateless"] = {"report": st_res.model_dump(), "trace": [t.model_dump() for t in st_trace]}
        else:
            fp_res, fp_trace = run_agent_investigation(meta, stats, "frostpath", HindsightMemoryClient())
            out["frostpath"] = {"report": fp_res.model_dump(), "trace": [t.model_dump() for t in fp_trace]}
        return out
    except HTTPException:
        raise
    except RuntimeError as e:
        msg = str(e)
        if "GROQ_API_KEY is missing" in msg:
            raise HTTPException(status_code=503, detail="GROQ_API_KEY is not configured")
        if "HINDSIGHT_API_KEY is missing" in msg:
            raise HTTPException(status_code=503, detail="HINDSIGHT_API_KEY is not configured")
        raise HTTPException(status_code=502, detail=f"Investigation service error: {msg}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {type(e).__name__}")


@app.post("/api/investigate/upload")
async def investigate_upload(
    file: UploadFile = File(...),
    mode: Literal["stateless", "frostpath", "battle"] = Form("battle"),
    vehicle_id: str = Form("TS-09-UA-4821"),
    cargo: str = Form("Fresh Strawberries"),
    safe_min_c: float = Form(0.0),
    safe_max_c: float = Form(2.0),
    route: str = Form("Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)"),
    hub: str = Form("Bowenpally Cold Hub (Dock B)"),
    ambient_c: float = Form(37.5),
):
    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Uploaded CSV must be UTF-8 encoded.")
    return investigate(
        InvestigateRequest(
            mode=mode,
            csv_text=csv_text,
            vehicle_id=vehicle_id,
            cargo=cargo,
            safe_min_c=safe_min_c,
            safe_max_c=safe_max_c,
            route=route,
            hub=hub,
            ambient_c=ambient_c,
        )
    )


@app.post("/api/outcomes/confirm")
def confirm_outcome(req: ConfirmOutcomeRequest):
    try:
        mem = HindsightMemoryClient()
        retained_text = mem.retain_verified_outcome(
            shipment_id=req.shipment_id,
            vehicle_id=req.vehicle_id,
            hub=req.hub,
            cargo=req.cargo,
            verified_cause=req.verified_cause,
            intervention=req.intervention,
            verified_outcome=req.verified_outcome,
            engineer=req.engineer,
            notes=req.notes,
        )
        duplicate = retained_text.startswith("[DUPLICATE IGNORED]")
        return {
            "status": "duplicate_ignored" if duplicate else "retained",
            "synthetic": True,
            "bank_id": mem.bank_id,
            "retained_memory": retained_text,
        }
    except RuntimeError as e:
        msg = str(e)
        if "HINDSIGHT_API_KEY is missing" in msg:
            raise HTTPException(status_code=503, detail="HINDSIGHT_API_KEY is not configured")
        raise HTTPException(status_code=502, detail=f"Hindsight retain failed: {msg}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {type(e).__name__}")


@app.get("/", response_class=HTMLResponse)
def dashboard():
    html_file = BASE_DIR / "index.html"
    if not html_file.exists():
        raise HTTPException(status_code=500, detail="index.html not found in project root.")
    return HTMLResponse(
        content=html_file.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/styles.css")
def legacy_styles():
    css_file = STATIC_DIR / "styles.css"
    if not css_file.exists():
        raise HTTPException(status_code=404, detail="styles.css not found")
    return HTMLResponse(content=css_file.read_text(encoding="utf-8"), media_type="text/css")