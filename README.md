# FROSTPATH — Persistent Operational Memory for Cold-Chain Logistics

**Team VEXORIN** | **HackWithHyderabad 4.0**  
*Every shipment leaves a trail. Every verified outcome becomes experience.*

> **Synthetic Data & Safety Notice:** All shipment records and sensor telemetry CSVs in this demo are synthetic and explicitly labeled. FROSTPATH treats historical incidents strictly as **evidence, not proof** — it never fabricates engineer sign-offs, never issues autonomous refrigeration controls, and requires human verification before operational decisions.

## Problem
When a refrigerated truck carrying perishable food experiences a temperature excursion (e.g., fresh strawberries hitting `8.7°C`), conventional monitoring dashboards only trigger an alert. Operations teams still cannot quickly tell whether the spike came from a routine warehouse dock delay or a recurring mechanical fault on that specific vehicle.

## How Hindsight Memory Powers FROSTPATH
FROSTPATH uses **Hindsight Cloud** as its central operational memory layer across vehicles, routes, hubs, and verified outcomes:
- **Retain:** Stores distilled shipment experiences and human-verified incident resolutions synchronously (`retain_async=False`) so new outcomes are available immediately.
- **Recall:** Retrieves relevant past shipments, entities, and consolidated observations when a new anomaly occurs.
- **Reflect:** Synthesizes cross-shipment patterns (e.g., distinguishing recurring compressor failures on vehicle `TS-09-UA-4821` from afternoon loading delays at `Bowenpally Cold Hub Dock B`).
- **Memory Battle:** Runs the exact same LLM (`openai/gpt-oss-120b` via Groq, with automatic fallback to `qwen/qwen3-32b`) on the exact same telemetry with and without Hindsight memory side-by-side.

## Agent Tools
1. `analyze_telemetry` — Parses shipment CSVs for peak temperature, excursion duration, warming rate, and transit phase.
2. `recall_shipments` — Queries Hindsight for relevant vehicle, hub, cargo, and symptom precedents.
3. `reflect_on_patterns` — Synthesizes recurring network-level operational patterns and conflicting evidence.
4. `compare_precedents_and_synthesize` — Compares matched vs. differing clues and highlights missing evidence.
5. `retain_outcome` — Persists operator-verified root causes and outcomes back into Hindsight for immediate learning.

## Quick Local Run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Add your HINDSIGHT_API_KEY and GROQ_API_KEY
python seed_hindsight.py
uvicorn app:app --reload --port 8000
{ ble-edit/exec:gexec/.save-lastarg; } &>/dev/null

## Tools Used
- **Hindsight Cloud** (Persistent Memory Engine)
- **Groq API** (`openai/gpt-oss-120b` + `qwen/qwen3-32b` fallback)
- **FastAPI + Python** (Backend & 5-Tool Agent)
- **Band AI Desktop** (Used by Team VEXORIN during development and collaboration)
