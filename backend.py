"""
FROSTPATH (Team VEXORIN) — Backend Telemetry Analyzer, Hindsight Memory Service & 5-Tool Agent.
All demonstration shipment records are synthetic and explicitly labeled.
"""

from __future__ import annotations

import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from groq import Groq
from hindsight_client import Hindsight
from pydantic import BaseModel, Field

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TELEMETRY_DIR = DATA_DIR / "telemetry"
SHIPMENTS_FILE = DATA_DIR / "shipments.json"

PRIMARY_MODEL = "openai/gpt-oss-120b"
FALLBACK_MODEL = "qwen/qwen3-32b"

EPISTEMIC_SYSTEM_RULE = """
You are FROSTPATH, a cold-chain logistics operational memory assistant for food distribution.
CRITICAL EPISTEMIC & SAFETY RULES (NON-NEGOTIABLE):
1. A historical incident is EVIDENCE, NOT PROOF. Never present correlation or similarity as confirmed root cause.
2. Never fabricate historical outcomes, sensor readings, or engineer sign-offs.
3. Explicitly list missing evidence and uncertainty in every investigation.
4. Never issue autonomous refrigeration control commands or declare cargo safe/edible; all operational decisions require human verification.
5. Keep language sharp, practical, and tailored to a cold-chain operations manager.
"""


class PrecedentComparison(BaseModel):
    reference: str
    matched_evidence: list[str] = Field(default_factory=list)
    differing_evidence: list[str] = Field(default_factory=list)
    past_intervention: str = ""
    verified_outcome: str = ""


class InvestigationResult(BaseModel):
    mode: Literal["stateless", "frostpath"]
    model_used: str
    headline_assessment: str
    leading_hypotheses: list[str] = Field(default_factory=list)
    precedent_comparisons: list[PrecedentComparison] = Field(default_factory=list)
    network_pattern_reflection: str = ""
    recommended_human_checks: list[str] = Field(default_factory=list)
    uncertainty_and_missing_evidence: list[str] = Field(default_factory=list)
    safety_notice: str = (
        "Advisory evidence only. Never treat historical correlation as confirmed proof. "
        "No autonomous refrigeration control or cargo-safety clearance is performed; human operator verification required."
    )
    synthetic_data_badge: bool = True


class TraceStep(BaseModel):
    step: int
    tool: str
    status: str
    latency_ms: int
    summary: str


def load_shipments() -> list[dict[str, Any]]:
    if not SHIPMENTS_FILE.exists():
        return []
    with open(SHIPMENTS_FILE, "r") as f:
        return json.load(f)


def get_shipment_by_id(shipment_id: str) -> dict[str, Any] | None:
    for s in load_shipments():
        if s["shipment_id"].lower() == shipment_id.lower():
            return s
    return None


def _parse_iso_ts(value: str) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def parse_csv_rows(csv_text: str) -> tuple[list[dict[str, Any]], int]:
    reader = csv.DictReader(csv_text.strip().splitlines())
    rows: list[dict[str, Any]] = []
    skipped_invalid_rows = 0
    for r in reader:
        try:
            temp_c = float(r["temp_c"])
            ambient_raw = r.get("ambient_c")
            ambient_c = float(ambient_raw) if ambient_raw not in (None, "") else 35.0
        except (KeyError, ValueError, TypeError):
            skipped_invalid_rows += 1
            continue
        if temp_c != temp_c or ambient_c != ambient_c:  # NaN
            skipped_invalid_rows += 1
            continue
        ts_raw = str(r.get("timestamp", "")).strip()
        ts_dt = _parse_iso_ts(ts_raw)
        if ts_raw and ts_dt is None:
            skipped_invalid_rows += 1
            continue
        door_open_raw = str(r.get("door_open", "false")).strip().lower()
        rows.append(
            {
                "timestamp": ts_raw,
                "timestamp_dt": ts_dt,
                "temp_c": round(temp_c, 2),
                "ambient_c": round(ambient_c, 1),
                "door_open": door_open_raw in {"true", "1", "yes"},
                "handoff_event": str(r.get("handoff_event", "in_transit")).strip() or "in_transit",
            }
        )
    if len(rows) < 2:
        raise ValueError(
            f"Telemetry CSV must contain at least 2 valid rows with numeric temp_c. Skipped invalid rows: {skipped_invalid_rows}."
        )
    return rows, skipped_invalid_rows


def analyze_telemetry_rows(
    rows: list[dict[str, Any]],
    safe_min_c: float = 0.0,
    safe_max_c: float = 2.0,
    skipped_invalid_rows: int = 0,
) -> dict[str, Any]:
    temps = [r["temp_c"] for r in rows]
    ambients = [r["ambient_c"] for r in rows]
    min_temp = min(temps)
    max_temp = max(temps)
    start_temp = temps[0]
    end_temp = temps[-1]

    excursion_rows = [r for r in rows if r["temp_c"] < safe_min_c or r["temp_c"] > safe_max_c]

    # Prefer real elapsed minutes from ISO timestamps; fall back to 5-min sampling.
    ts_list = [r.get("timestamp_dt") for r in rows]
    has_real_timestamps = all(isinstance(ts, datetime) for ts in ts_list) and len(ts_list) >= 2
    interval_minutes: list[float] = []
    if has_real_timestamps:
        for i in range(1, len(rows)):
            dt_min = (ts_list[i] - ts_list[i - 1]).total_seconds() / 60.0
            if dt_min <= 0:
                has_real_timestamps = False
                interval_minutes = []
                break
            interval_minutes.append(dt_min)

    if has_real_timestamps:
        excursion_minutes = 0.0
        for i, row in enumerate(rows):
            if row["temp_c"] < safe_min_c or row["temp_c"] > safe_max_c:
                left = interval_minutes[i - 1] if i > 0 else 0.0
                right = interval_minutes[i] if i < len(interval_minutes) else 0.0
                if left and right:
                    excursion_minutes += (left + right) / 2.0
                else:
                    excursion_minutes += (left or right or 0.0)
        excursion_minutes = round(excursion_minutes, 2)
    else:
        interval_minutes = [5.0] * (len(rows) - 1)
        excursion_minutes = len(excursion_rows) * 5

    max_slope_per_min = 0.0
    peak_slope_event = "none"
    for i in range(1, len(rows)):
        dt_min = interval_minutes[i - 1] if i - 1 < len(interval_minutes) and interval_minutes[i - 1] > 0 else 5.0
        slope = (rows[i]["temp_c"] - rows[i - 1]["temp_c"]) / dt_min
        if abs(slope) > abs(max_slope_per_min):
            max_slope_per_min = round(slope, 3)
            peak_slope_event = rows[i]["handoff_event"]

    door_open_events = sorted({r["handoff_event"] for r in rows if r["door_open"]})
    excursion_events = sorted({r["handoff_event"] for r in excursion_rows})

    first_excursion_phase = excursion_rows[0]["handoff_event"] if excursion_rows else "none_detected"
    if any("highway" in ev or "transit" in ev for ev in excursion_events):
        transit_context = "mid_transit_or_mixed"
    elif any("dock" in ev or "handoff" in ev or "idle" in ev for ev in excursion_events):
        transit_context = "dock_or_handoff_window"
    else:
        transit_context = "normal_or_unclear"

    return {
        "sample_count": len(rows),
        "skipped_invalid_rows": int(skipped_invalid_rows),
        "timestamp_mode": "actual_iso" if has_real_timestamps else "fallback_5min",
        "safe_range_c": [safe_min_c, safe_max_c],
        "start_temp_c": start_temp,
        "end_temp_c": end_temp,
        "min_temp_c": min_temp,
        "max_temp_c": max_temp,
        "avg_ambient_c": round(sum(ambients) / len(ambients), 1),
        "excursion_detected": len(excursion_rows) > 0,
        "excursion_duration_minutes": excursion_minutes,
        "max_rate_of_change_c_per_min": max_slope_per_min,
        "peak_change_event": peak_slope_event,
        "first_excursion_phase": first_excursion_phase,
        "transit_context": transit_context,
        "excursion_events": excursion_events,
        "door_open_events": door_open_events,
    }


class HindsightMemoryClient:
    def __init__(self):
        self.api_key = os.getenv("HINDSIGHT_API_KEY", "").strip()
        self.base_url = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai").strip()
        self.bank_id = os.getenv("HINDSIGHT_BANK_ID", "frostpath-vexorin-v1").strip()
        if not self.api_key:
            raise RuntimeError("HINDSIGHT_API_KEY is missing in .env")
        self._client = Hindsight(base_url=self.base_url, api_key=self.api_key, timeout=60.0)
        self._recent_retain_keys: dict[str, float] = {}

    def _call_with_retry(self, operation: str, fn):
        last_err: Exception | None = None
        for attempt in range(2):
            try:
                return fn()
            except Exception as e:
                last_err = e
                if attempt == 0:
                    time.sleep(0.25)
        raise RuntimeError(f"Hindsight {operation} failed: {last_err}")

    def recall_memories(self, query: str) -> list[dict[str, str]]:
        try:
            res = self._call_with_retry("recall", lambda: self._client.recall(bank_id=self.bank_id, query=query))
        except Exception:
            return []
        items: list[dict[str, str]] = []
        for m in getattr(res, "results", [])[:6]:
            items.append(
                {
                    "type": str(getattr(m, "type", "memory")),
                    "text": str(getattr(m, "text", "")),
                }
            )
        return items

    def reflect_patterns(self, query: str) -> str:
        try:
            ref = self._call_with_retry(
                "reflect",
                lambda: self._client.reflect(bank_id=self.bank_id, query=query, include_facts=True),
            )
            return str(getattr(ref, "text", "")).strip()
        except Exception:
            return ""

    def retain_verified_outcome(
        self,
        shipment_id: str,
        vehicle_id: str,
        hub: str,
        cargo: str,
        verified_cause: str,
        intervention: str,
        verified_outcome: str,
        engineer: str,
        notes: str = "",
    ) -> str:
        dedupe_key = "|".join(
            [
                str(shipment_id).strip().lower(),
                str(verified_cause).strip().lower(),
                str(intervention).strip().lower(),
            ]
        )
        now = time.time()
        # Drop stale keys and skip duplicate confirms in a short window.
        self._recent_retain_keys = {k: v for k, v in self._recent_retain_keys.items() if now - v < 300}
        if dedupe_key in self._recent_retain_keys:
            return (
                f"[DUPLICATE IGNORED] Shipment {shipment_id} already has an identical verified outcome retained recently. "
                f"Cause: {verified_cause}. Intervention: {intervention}."
            )
        self._recent_retain_keys[dedupe_key] = now

        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        summary = (
            f"[SYNTHETIC VERIFIED OUTCOME] Shipment {shipment_id} | Date: {ts} | "
            f"Vehicle: {vehicle_id} | Hub: {hub} | Cargo: {cargo}. "
            f"Confirmed Cause: {verified_cause}. "
            f"Intervention Taken: {intervention}. "
            f"Verified Outcome: {verified_outcome}. "
            f"Operator Notes: {notes or 'None'}. "
            f"Verified by: {engineer}."
        )
        self._call_with_retry(
            "retain",
            lambda: self._client.retain(
                bank_id=self.bank_id,
                content=summary,
                context="operator_verified_outcome",
                timestamp=ts,
                metadata={
                    "shipment_id": shipment_id,
                    "vehicle_id": vehicle_id,
                    "hub": hub,
                    "cargo": cargo,
                    "verified_by_operator": "true",
                    "synthetic": "true",
                },
                retain_async=False,
            ),
        )
        return summary


def _call_groq_structured_json(
    groq_client: Groq,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any], str]:
    """Calls Groq with model fallback and resilient JSON extraction."""
    last_err: Exception | None = None
    for model_name in (PRIMARY_MODEL, FALLBACK_MODEL):
        for attempt in range(2):
            try:
                resp = groq_client.chat.completions.create(
                    model=model_name,
                    temperature=0.2,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                content = (resp.choices[0].message.content or "").strip()
                # Strip markdown code fences if present
                if content.startswith("```"):
                    parts = content.split("```")
                    content = parts[1] if len(parts) > 1 else content
                    if content.startswith("json"):
                        content = content[4:]
                    content = content.strip()
                start_idx = content.find("{")
                end_idx = content.rfind("}")
                if start_idx != -1 and end_idx != -1:
                    content = content[start_idx : end_idx + 1]
                parsed = json.loads(content)
                if isinstance(parsed, dict):
                    return parsed, model_name
            except Exception as e:
                last_err = e
                time.sleep(0.35 * (attempt + 1))
    raise RuntimeError(f"Groq structured response failed across models: {last_err}")


def run_agent_investigation(
    shipment_meta: dict[str, Any],
    telemetry_stats: dict[str, Any],
    mode: Literal["stateless", "frostpath"],
    memory_client: HindsightMemoryClient | None = None,
) -> tuple[InvestigationResult, list[TraceStep]]:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_key:
        raise RuntimeError("GROQ_API_KEY is missing in .env")
    groq_client = Groq(api_key=groq_key)

    trace: list[TraceStep] = []

    # Tool 1: analyze_telemetry (already computed deterministically)
    t0 = time.perf_counter()
    trace.append(
        TraceStep(
            step=1,
            tool="analyze_telemetry",
            status="ok",
            latency_ms=max(1, int((time.perf_counter() - t0) * 1000)),
            summary=(
                f"Peak {telemetry_stats['max_temp_c']}C vs safe {telemetry_stats['safe_range_c']}C; "
                f"duration {telemetry_stats['excursion_duration_minutes']}m; "
                f"max slope {telemetry_stats['max_rate_of_change_c_per_min']}C/min; "
                f"phase={telemetry_stats['first_excursion_phase']}."
            ),
        )
    )

    recalled_memories: list[dict[str, str]] = []
    network_reflection = ""

    if mode == "frostpath":
        if memory_client is None:
            memory_client = HindsightMemoryClient()

        # Tool 2: recall_shipments
        t1 = time.perf_counter()
        recall_query = (
            f"Shipment {shipment_meta['shipment_id']} vehicle {shipment_meta['vehicle_id']} "
            f"cargo {shipment_meta['cargo']} route {shipment_meta['route']} hub {shipment_meta['hub']} "
            f"peak {telemetry_stats['max_temp_c']}C slope {telemetry_stats['max_rate_of_change_c_per_min']}C/min "
            f"events {','.join(telemetry_stats['excursion_events'])}"
        )
        recalled_memories = memory_client.recall_memories(recall_query)
        trace.append(
            TraceStep(
                step=2,
                tool="recall_shipments",
                status="ok",
                latency_ms=int((time.perf_counter() - t1) * 1000),
                summary=f"Retrieved {len(recalled_memories)} historical memories & observations from Hindsight.",
            )
        )

        # Tool 4: reflect_on_patterns
        t2 = time.perf_counter()
        reflect_query = (
            f"What recurring failure patterns, conflicting outcomes, and verified interventions exist for "
            f"vehicle {shipment_meta['vehicle_id']}, hub {shipment_meta['hub']}, or cargo {shipment_meta['cargo']}?"
        )
        network_reflection = memory_client.reflect_patterns(reflect_query)
        trace.append(
            TraceStep(
                step=3,
                tool="reflect_on_patterns",
                status="ok",
                latency_ms=int((time.perf_counter() - t2) * 1000),
                summary="Synthesized cross-shipment network pattern & conflicting evidence from Hindsight.",
            )
        )

    # Tool 3: compare_precedents + structured synthesis via Groq
    t3 = time.perf_counter()
    memory_section = (
        "NO HISTORICAL MEMORY PROVIDED (STATELESS MODE). Rely only on general cold-chain principles and current telemetry."
        if mode == "stateless"
        else (
            "RECALLED HINDSIGHT MEMORIES:\n"
            + "\n".join(f"- [{m['type']}] {m['text']}" for m in recalled_memories)
            + f"\n\nHINDSIGHT CROSS-SHIPMENT REFLECTION:\n{network_reflection}"
        )
    )

    user_prompt = f"""
Analyze this cold-chain shipment excursion using ONLY the facts below. Return STRICT JSON matching the schema.

CURRENT SHIPMENT (SYNTHETIC TELEMETRY):
- Shipment ID: {shipment_meta['shipment_id']}
- Vehicle ID: {shipment_meta['vehicle_id']}
- Cargo: {shipment_meta['cargo']} (Safe range: {shipment_meta['safe_min_c']}C to {shipment_meta['safe_max_c']}C)
- Route: {shipment_meta['route']}
- Target Hub: {shipment_meta['hub']}
- Ambient Temp: {shipment_meta['ambient_c']}C

TELEMETRY ANALYSIS:
{json.dumps(telemetry_stats, indent=2)}

{memory_section}

Return ONLY valid JSON with keys:
{{
  "headline_assessment": "1-2 crisp sentences stating what stands out without claiming proven causation",
  "leading_hypotheses": ["hypothesis with (low/medium/high evidence strength) and why"],
  "precedent_comparisons": [
    {{
      "reference": "SHP-xxxx or memory summary",
      "matched_evidence": ["..."],
      "differing_evidence": ["..."],
      "past_intervention": "...",
      "verified_outcome": "..."
    }}
  ],
  "network_pattern_reflection": "1-3 sentences on cross-vehicle/hub pattern or 'None (stateless mode)'",
  "recommended_human_checks": ["actionable check for logistics/QA staff"],
  "uncertainty_and_missing_evidence": ["explicit sensor/data gaps or conflicting historical evidence"]
}}
"""
    raw_json, model_used = _call_groq_structured_json(groq_client, EPISTEMIC_SYSTEM_RULE, user_prompt)

    comparisons = [
        PrecedentComparison(
            reference=str(c.get("reference", "Historical Case")),
            matched_evidence=[str(x) for x in c.get("matched_evidence", [])],
            differing_evidence=[str(x) for x in c.get("differing_evidence", [])],
            past_intervention=str(c.get("past_intervention", "")),
            verified_outcome=str(c.get("verified_outcome", "")),
        )
        for c in (raw_json.get("precedent_comparisons") or [])[:4]
        if isinstance(c, dict)
    ]

    result = InvestigationResult(
        mode=mode,
        model_used=model_used,
        headline_assessment=str(raw_json.get("headline_assessment", "Telemetry excursion analyzed.")),
        leading_hypotheses=[str(x) for x in (raw_json.get("leading_hypotheses") or [])],
        precedent_comparisons=comparisons,
        network_pattern_reflection=str(
            raw_json.get("network_pattern_reflection")
            or (network_reflection[:400] if network_reflection else "Stateless mode — no historical memory used.")
        ),
        recommended_human_checks=[str(x) for x in (raw_json.get("recommended_human_checks") or [])],
        uncertainty_and_missing_evidence=[
            str(x) for x in (raw_json.get("uncertainty_and_missing_evidence") or [])
        ],
    )

    trace.append(
        TraceStep(
            step=4 if mode == "frostpath" else 2,
            tool="compare_precedents_and_synthesize",
            status="ok",
            latency_ms=int((time.perf_counter() - t3) * 1000),
            summary=f"Generated structured evidence report via {model_used} ({len(comparisons)} precedents compared).",
        )
    )

    return result, trace