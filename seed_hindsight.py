"""
FROSTPATH (Team VEXORIN) — Synthetic Cold-Chain Dataset Generator & Hindsight Seeder.
ALL DATA IS SYNTHETIC AND CLEARLY LABELED FOR DEMONSTRATION PURPOSES.
"""

import csv
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from hindsight_client import Hindsight

load_dotenv()

DATA_DIR = Path("data")
TELEMETRY_DIR = DATA_DIR / "telemetry"
DATA_DIR.mkdir(exist_ok=True)
TELEMETRY_DIR.mkdir(exist_ok=True)


def write_telemetry_csv(
    shipment_id: str,
    start_iso: str,
    base_temp: float,
    ambient_c: float,
    pattern: str,
    peak_temp: float,
):
    """Generates a 2-hour (24-point, 5-min interval) temperature telemetry CSV."""
    start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    rows = []
    for i in range(24):
        ts = (start_dt + timedelta(minutes=i * 5)).isoformat().replace("+00:00", "Z")
        door_open = "false"
        handoff_event = "in_transit"
        temp = base_temp + (0.1 if i % 2 == 0 else -0.1)

        if pattern == "dock_delay":
            if 12 <= i <= 19:
                door_open = "true"
                handoff_event = "dock_b_handoff_delay"
                progress = (i - 11) / 8.0
                temp = base_temp + (peak_temp - base_temp) * progress
            elif i > 19:
                handoff_event = "cold_storage_intake"
                temp = max(base_temp + 0.5, peak_temp - (i - 19) * 1.4)

        elif pattern == "compressor_climb":
            if i >= 6:
                handoff_event = "mid_highway_transit"
                slope_steps = i - 5
                temp = min(peak_temp, base_temp + slope_steps * 0.48)
            if i >= 21:
                handoff_event = "dock_arrival"

        elif pattern == "sensor_drift":
            if i >= 10:
                temp = peak_temp
                handoff_event = "in_transit_probe_alert"

        elif pattern == "mixed_hybrid":
            if 7 <= i <= 17:
                handoff_event = "mid_highway_transit"
                temp = min(peak_temp - 0.6, base_temp + (i - 6) * 0.55)
            elif 18 <= i <= 21:
                door_open = "true"
                handoff_event = "dock_b_handoff_delay"
                temp = peak_temp
            elif i > 21:
                handoff_event = "emergency_inspection"
                temp = peak_temp - 0.3

        elif pattern == "door_seal_idle":
            if 10 <= i <= 15:
                door_open = "false"
                handoff_event = "shamshabad_dock_a_idle"
                temp = base_temp + (peak_temp - base_temp) * ((i - 9) / 6.0)
            elif i > 15:
                handoff_event = "dock_a_unloading"
                temp = peak_temp - (i - 15) * 0.4

        rows.append(
            {
                "timestamp": ts,
                "temp_c": round(temp, 2),
                "ambient_c": round(ambient_c + (0.2 if i % 3 == 0 else 0.0), 1),
                "door_open": door_open,
                "handoff_event": handoff_event,
            }
        )

    csv_path = TELEMETRY_DIR / f"{shipment_id}.csv"
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["timestamp", "temp_c", "ambient_c", "door_open", "handoff_event"]
        )
        writer.writeheader()
        writer.writerows(rows)
    return str(csv_path)


def build_datasets():
    now = datetime.now(timezone.utc)

    def days_ago(d: int) -> str:
        return (now - timedelta(days=d)).strftime("%Y-%m-%dT13:00:00Z")

    historical = [
        {
            "shipment_id": "SHP-2048", "synthetic": True, "is_demo": False,
            "date": days_ago(52), "vehicle_id": "TS-07-UB-1194",
            "cargo": "Fresh Strawberries", "safe_min_c": 0.0, "safe_max_c": 2.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 38.2,
            "pattern": "dock_delay", "base_temp": 1.4, "peak_temp": 7.9,
            "verified_cause": "42-minute afternoon handoff delay at Bowenpally Dock B with door open in 38.2C ambient heat. Refrigeration unit healthy.",
            "intervention": "Inspected reefer unit (passed), expedited pallet transfer to cold room.",
            "verified_outcome": "Cargo passed QA inspection; 0% spoilage.",
            "engineer": "R. Kulkarni (Cold-Chain QA)"
        },
        {
            "shipment_id": "SHP-2061", "synthetic": True, "is_demo": False,
            "date": days_ago(47), "vehicle_id": "AP-39-TC-7742",
            "cargo": "Fresh Leafy Greens", "safe_min_c": 1.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 37.5,
            "pattern": "dock_delay", "base_temp": 2.2, "peak_temp": 8.4,
            "verified_cause": "38-minute forklift queue at Bowenpally Dock B during peak afternoon heat. Reefer compressor normal.",
            "intervention": "Verified rapid temp recovery after door close; logged dock bottleneck.",
            "verified_outcome": "Cargo passed QA inspection; full shelf life retained.",
            "engineer": "S. Reddy (Hub Ops)"
        },
        {
            "shipment_id": "SHP-2104", "synthetic": True, "is_demo": False,
            "date": days_ago(41), "vehicle_id": "TS-12-UD-9030",
            "cargo": "Raw Pasteurized Milk", "safe_min_c": 2.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 39.0,
            "pattern": "dock_delay", "base_temp": 2.8, "peak_temp": 8.1,
            "verified_cause": "40-minute unloading delay at Bowenpally Dock B; thermal spike aligned strictly with door_open window.",
            "intervention": "Checked core milk temp (3.6C) and reefer pressure; no repair needed.",
            "verified_outcome": "Passed dairy lab bacteria test; 100% accepted.",
            "engineer": "R. Kulkarni (Cold-Chain QA)"
        },
        {
            "shipment_id": "SHP-2189", "synthetic": True, "is_demo": False,
            "date": days_ago(33), "vehicle_id": "AP-39-TC-7742",
            "cargo": "Fresh Strawberries", "safe_min_c": 0.0, "safe_max_c": 2.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 36.8,
            "pattern": "dock_delay", "base_temp": 1.2, "peak_temp": 7.4,
            "verified_cause": "35-minute Dock B staging delay; cooling unit recovered to 1.8C within 15 minutes of intake.",
            "intervention": "Spot-checked berry pulp temp; cleared for supermarket dispatch.",
            "verified_outcome": "Cargo passed QA inspection; 0% spoilage.",
            "engineer": "M. Verma (QA Lead)"
        },
        {
            "shipment_id": "SHP-2290", "synthetic": True, "is_demo": False,
            "date": days_ago(24), "vehicle_id": "TS-07-UB-1194",
            "cargo": "Fresh Leafy Greens", "safe_min_c": 1.0, "safe_max_c": 4.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 38.6,
            "pattern": "dock_delay", "base_temp": 2.0, "peak_temp": 8.6,
            "verified_cause": "44-minute Bowenpally Dock B handoff bottleneck in high ambient heat.",
            "intervention": "Used thermal curtain during transfer; verified compressor amps normal.",
            "verified_outcome": "Passed QA; minimal wilting (<2%).",
            "engineer": "S. Reddy (Hub Ops)"
        },
        {
            "shipment_id": "SHP-2150", "synthetic": True, "is_demo": False,
            "date": days_ago(39), "vehicle_id": "TS-09-UA-4821",
            "cargo": "Fresh Strawberries", "safe_min_c": 0.0, "safe_max_c": 2.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 36.1,
            "pattern": "compressor_climb", "base_temp": 1.3, "peak_temp": 8.9,
            "verified_cause": "Intermittent compressor relay dropout on vehicle TS-09-UA-4821 during mid-highway transit (steady +0.42C/min climb with doors closed).",
            "intervention": "Driver waited until dock arrival; compressor was reset late.",
            "verified_outcome": "60% strawberry cargo spoiled and rejected by buyer.",
            "engineer": "A. Nair (Fleet Maintenance)"
        },
        {
            "shipment_id": "SHP-2312", "synthetic": True, "is_demo": False,
            "date": days_ago(29), "vehicle_id": "TS-09-UA-4821",
            "cargo": "Raw Pasteurized Milk", "safe_min_c": 2.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 35.4,
            "pattern": "compressor_climb", "base_temp": 2.5, "peak_temp": 9.2,
            "verified_cause": "Recurring compressor relay overheat on TS-09-UA-4821 causing steady mid-transit temperature rise before hub arrival.",
            "intervention": "Emergency diversion to nearest cold-storage cross-dock at Shadnagar after 40 mins.",
            "verified_outcome": "Early diversion saved 85% of milk batch; relay temporarily patched.",
            "engineer": "A. Nair (Fleet Maintenance)"
        },
        {
            "shipment_id": "SHP-2672", "synthetic": True, "is_demo": False,
            "date": days_ago(16), "vehicle_id": "TS-09-UA-4821",
            "cargo": "Fresh Strawberries", "safe_min_c": 0.0, "safe_max_c": 2.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 37.0,
            "pattern": "compressor_climb", "base_temp": 1.5, "peak_temp": 8.8,
            "verified_cause": "Refrigeration compressor relay & low refrigerant pressure fault on TS-09-UA-4821 mid-highway.",
            "intervention": "No mid-route diversion performed; inspected only after reaching Bowenpally.",
            "verified_outcome": "55% cargo degraded; downgraded to jam-grade processing at financial loss.",
            "engineer": "R. Kulkarni (Cold-Chain QA)"
        },
        {
            "shipment_id": "SHP-2801", "synthetic": True, "is_demo": False,
            "date": days_ago(9), "vehicle_id": "TS-09-UA-4821",
            "cargo": "Frozen Green Peas", "safe_min_c": -20.0, "safe_max_c": -16.0,
            "route": "Kurnool Agro-Chill Center -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 34.8,
            "pattern": "compressor_climb", "base_temp": -18.5, "peak_temp": -10.4,
            "verified_cause": "TS-09-UA-4821 compressor relay tripped again on highway stretch; gradual climb with doors sealed.",
            "intervention": "Ops dispatched mobile backup reefer transfer mid-route within 35 mins.",
            "verified_outcome": "95% frozen peas saved; vehicle flagged for full compressor overhaul.",
            "engineer": "A. Nair (Fleet Maintenance)"
        },
        {
            "shipment_id": "SHP-2215", "synthetic": True, "is_demo": False,
            "date": days_ago(35), "vehicle_id": "TS-07-UB-1194",
            "cargo": "Raw Pasteurized Milk", "safe_min_c": 2.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 33.0,
            "pattern": "sensor_drift", "base_temp": 2.9, "peak_temp": 6.1,
            "verified_cause": "Primary probe #1 on TS-07-UB-1194 had an instant +3.2C flat step jump with zero thermal curve; secondary probe remained at 2.9C.",
            "intervention": "Cross-checked handheld infrared thermometer & secondary logger; avoided unnecessary rejection.",
            "verified_outcome": "Cargo 100% safe; probe #1 scheduled for calibration.",
            "engineer": "M. Verma (QA Lead)"
        },
        {
            "shipment_id": "SHP-2499", "synthetic": True, "is_demo": False,
            "date": days_ago(21), "vehicle_id": "TS-07-UB-1194",
            "cargo": "Frozen Green Peas", "safe_min_c": -20.0, "safe_max_c": -16.0,
            "route": "Nashik Farm Packhouse -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 34.2,
            "pattern": "sensor_drift", "base_temp": -18.0, "peak_temp": -14.8,
            "verified_cause": "Recurring +3.2C instant step offset on TS-07-UB-1194 primary sensor wire harness.",
            "intervention": "Verified manual core temp (-18.1C); replaced sensor connector at hub.",
            "verified_outcome": "Cargo 100% safe; zero financial loss.",
            "engineer": "A. Nair (Fleet Maintenance)"
        },
        {
            "shipment_id": "SHP-2710", "synthetic": True, "is_demo": False,
            "date": days_ago(12), "vehicle_id": "TS-07-UB-1194",
            "cargo": "Fresh Strawberries", "safe_min_c": 0.0, "safe_max_c": 2.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 35.1,
            "pattern": "sensor_drift", "base_temp": 1.4, "peak_temp": 4.6,
            "verified_cause": "Flat +3.2C step jump on TS-07-UB-1194 probe #1; refrigeration unit normal.",
            "intervention": "Verified backup logger before unloading; cleared shipment immediately.",
            "verified_outcome": "Cargo passed QA; 0% spoilage.",
            "engineer": "R. Kulkarni (Cold-Chain QA)"
        },
        {
            "shipment_id": "SHP-2380", "synthetic": True, "is_demo": False,
            "date": days_ago(27), "vehicle_id": "AP-39-TC-7742",
            "cargo": "Fresh Strawberries", "safe_min_c": 0.0, "safe_max_c": 2.0,
            "route": "Nashik Farm Packhouse -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 36.5,
            "pattern": "compressor_climb", "base_temp": 1.6, "peak_temp": 7.8,
            "verified_cause": "Condenser fan belt snapped mid-highway on AP-39-TC-7742.",
            "intervention": "Replaced belt at roadside service bay within 50 mins.",
            "verified_outcome": "20% bruising/softening; 80% salvaged.",
            "engineer": "A. Nair (Fleet Maintenance)"
        },
        {
            "shipment_id": "SHP-2445", "synthetic": True, "is_demo": False,
            "date": days_ago(23), "vehicle_id": "TS-12-UD-9030",
            "cargo": "Frozen Green Peas", "safe_min_c": -20.0, "safe_max_c": -16.0,
            "route": "Kurnool Agro-Chill Center -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 35.0,
            "pattern": "dock_delay", "base_temp": -18.2, "peak_temp": -12.5,
            "verified_cause": "Extended 50-minute pallet count delay at Shamshabad Dock A.",
            "intervention": "Moved pallets immediately into blast freezer.",
            "verified_outcome": "Partial surface thaw caused clumping; 15% rejected by retail QA.",
            "engineer": "S. Reddy (Hub Ops)"
        },
        {
            "shipment_id": "SHP-2550", "synthetic": True, "is_demo": False,
            "date": days_ago(19), "vehicle_id": "AP-39-TC-7742",
            "cargo": "Raw Pasteurized Milk", "safe_min_c": 2.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 37.8,
            "pattern": "dock_delay", "base_temp": 3.0, "peak_temp": 8.9,
            "verified_cause": "55-minute Bowenpally Dock B delay (longer than usual) combined with warm pre-loading.",
            "intervention": "Lab acidity test performed at intake.",
            "verified_outcome": "CONFLICTING OUTCOME: Unlike shorter Dock B delays, 30% of milk soured due to longer duration.",
            "engineer": "M. Verma (QA Lead)"
        },
        {
            "shipment_id": "SHP-2610", "synthetic": True, "is_demo": False,
            "date": days_ago(17), "vehicle_id": "TS-12-UD-9030",
            "cargo": "Fresh Leafy Greens", "safe_min_c": 1.0, "safe_max_c": 4.0,
            "route": "Nashik Farm Packhouse -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 33.5,
            "pattern": "dock_delay", "base_temp": 2.1, "peak_temp": 6.8,
            "verified_cause": "Brief 25-minute customs/manifest check at Shamshabad Dock A.",
            "intervention": "Closed strip curtains; verified rapid re-chill.",
            "verified_outcome": "100% cargo passed QA.",
            "engineer": "S. Reddy (Hub Ops)"
        },
        {
            "shipment_id": "SHP-2745", "synthetic": True, "is_demo": False,
            "date": days_ago(11), "vehicle_id": "AP-39-TC-7742",
            "cargo": "Fresh Leafy Greens", "safe_min_c": 1.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 38.0,
            "pattern": "dock_delay", "base_temp": 2.3, "peak_temp": 7.6,
            "verified_cause": "32-minute afternoon handoff delay at Bowenpally Dock B.",
            "intervention": "Prioritized leafy greens pallet; checked reefer discharge temp.",
            "verified_outcome": "100% cargo passed QA.",
            "engineer": "R. Kulkarni (Cold-Chain QA)"
        },
        {
            "shipment_id": "SHP-2830", "synthetic": True, "is_demo": False,
            "date": days_ago(7), "vehicle_id": "TS-12-UD-9030",
            "cargo": "Raw Pasteurized Milk", "safe_min_c": 2.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 36.2,
            "pattern": "compressor_climb", "base_temp": 2.6, "peak_temp": 7.5,
            "verified_cause": "Low evaporator airflow caused by iced-over coil on TS-12-UD-9030 mid-transit.",
            "intervention": "Driver triggered manual defrost cycle en route.",
            "verified_outcome": "Temp stabilized; 100% cargo passed lab QA.",
            "engineer": "A. Nair (Fleet Maintenance)"
        },
        {
            "shipment_id": "SHP-2890", "synthetic": True, "is_demo": False,
            "date": days_ago(4), "vehicle_id": "TS-07-UB-1194",
            "cargo": "Fresh Leafy Greens", "safe_min_c": 1.0, "safe_max_c": 4.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 37.9,
            "pattern": "dock_delay", "base_temp": 1.9, "peak_temp": 7.7,
            "verified_cause": "36-minute Bowenpally Dock B handoff delay; reefer healthy.",
            "intervention": "Verified secondary probe; expedited cold-room intake.",
            "verified_outcome": "100% cargo passed QA.",
            "engineer": "M. Verma (QA Lead)"
        },
        {
            "shipment_id": "SHP-2915", "synthetic": True, "is_demo": False,
            "date": days_ago(2), "vehicle_id": "AP-39-TC-7742",
            "cargo": "Frozen Green Peas", "safe_min_c": -20.0, "safe_max_c": -16.0,
            "route": "Kurnool Agro-Chill Center -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 35.8,
            "pattern": "dock_delay", "base_temp": -18.4, "peak_temp": -14.1,
            "verified_cause": "28-minute Shamshabad Dock A staging wait.",
            "intervention": "Immediate transfer to -20C cold room.",
            "verified_outcome": "100% cargo passed QA.",
            "engineer": "S. Reddy (Hub Ops)"
        },
    ]

    demo_shipments = [
        {
            "shipment_id": "SHP-3091", "synthetic": True, "is_demo": True,
            "demo_label": "Demo 1: Battle Mode (TS-09-UA-4821 Mid-Highway + Dock B)",
            "date": now.strftime("%Y-%m-%dT13:15:00Z"), "vehicle_id": "TS-09-UA-4821",
            "cargo": "Fresh Strawberries", "safe_min_c": 0.0, "safe_max_c": 2.0,
            "route": "Nashik Farm Packhouse -> Bowenpally Cold Hub (Dock B)",
            "hub": "Bowenpally Cold Hub (Dock B)", "ambient_c": 37.6,
            "pattern": "mixed_hybrid", "base_temp": 1.4, "peak_temp": 8.7,
            "verified_cause": None, "intervention": None, "verified_outcome": None, "engineer": None
        },
        {
            "shipment_id": "SHP-3095", "synthetic": True, "is_demo": True,
            "demo_label": "Demo 2: Live Learning Case (Log Outcome Here)",
            "date": now.strftime("%Y-%m-%dT14:00:00Z"), "vehicle_id": "TS-12-UD-9030",
            "cargo": "Fresh Leafy Greens", "safe_min_c": 1.0, "safe_max_c": 4.0,
            "route": "Nashik Farm Packhouse -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 36.4,
            "pattern": "door_seal_idle", "base_temp": 2.0, "peak_temp": 9.1,
            "verified_cause": None, "intervention": None, "verified_outcome": None, "engineer": None
        },
        {
            "shipment_id": "SHP-3096", "synthetic": True, "is_demo": True,
            "demo_label": "Demo 3: Immediate Recall Test (Run Right After Demo 2)",
            "date": (now + timedelta(minutes=30)).strftime("%Y-%m-%dT14:30:00Z"),
            "vehicle_id": "TS-12-UD-9030",
            "cargo": "Fresh Leafy Greens", "safe_min_c": 1.0, "safe_max_c": 4.0,
            "route": "Kurnool Agro-Chill Center -> Shamshabad Perishable Terminal (Dock A)",
            "hub": "Shamshabad Perishable Terminal (Dock A)", "ambient_c": 36.9,
            "pattern": "door_seal_idle", "base_temp": 2.1, "peak_temp": 9.3,
            "verified_cause": None, "intervention": None, "verified_outcome": None, "engineer": None
        },
    ]

    all_shipments = historical + demo_shipments
    for s in all_shipments:
        csv_path = write_telemetry_csv(
            shipment_id=s["shipment_id"],
            start_iso=s["date"],
            base_temp=s["base_temp"],
            ambient_c=s["ambient_c"],
            pattern=s["pattern"],
            peak_temp=s["peak_temp"],
        )
        s["csv_path"] = csv_path

    with open(DATA_DIR / "shipments.json", "w") as f:
        json.dump(all_shipments, f, indent=2)

    print(f"✅ Generated {len(historical)} historical + {len(demo_shipments)} demo shipments and 23 CSVs in data/")
    return historical


def seed_to_hindsight(historical):
    api_key = os.getenv("HINDSIGHT_API_KEY")
    base_url = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai")
    bank_id = os.getenv("HINDSIGHT_BANK_ID", "frostpath-vexorin-v1")

    if not api_key or "paste_your" in api_key or "CENSORED" in api_key:
        print("❌ ERROR: Put your real HINDSIGHT_API_KEY inside .env first!")
        sys.exit(1)

    client = Hindsight(base_url=base_url, api_key=api_key, timeout=60.0)

    print(f"🔧 Configuring Hindsight memory bank '{bank_id}'...")
    try:
        client.create_bank(
            bank_id=bank_id,
            name="FROSTPATH Cold-Chain Operational Memory",
            background="Cold-chain logistics operational memory across vehicles, hubs, docks, routes, and verified outcomes.",
            enable_observations=True,
            reflect_mission=(
                "Synthesize recurring cold-chain patterns across vehicles, hubs, and routes. "
                "Treat historical incidents strictly as evidence, never proof. "
                "Highlight conflicting outcomes and missing evidence."
            ),
        )
        print("✅ Memory bank ready.")
    except Exception as e:
        print(f"ℹ️ Bank setup note: {e}")

    print(f"🧠 Retaining {len(historical)} historical shipments into Hindsight...")
    for idx, s in enumerate(historical, 1):
        summary = (
            f"[SYNTHETIC RECORD] Shipment {s['shipment_id']} | Date: {s['date']} | "
            f"Vehicle: {s['vehicle_id']} | Cargo: {s['cargo']} (safe {s['safe_min_c']}C to {s['safe_max_c']}C) | "
            f"Route: {s['route']} | Hub: {s['hub']} | Ambient: {s['ambient_c']}C | "
            f"Excursion Peak: {s['peak_temp']}C (pattern: {s['pattern']}). "
            f"Verified Cause: {s['verified_cause']} "
            f"Intervention Taken: {s['intervention']} "
            f"Verified Outcome: {s['verified_outcome']} (Signed off by {s['engineer']})."
        )
        client.retain(
            bank_id=bank_id,
            content=summary,
            context="verified_cold_chain_incident",
            timestamp=s["date"],
            metadata={
                "shipment_id": s["shipment_id"],
                "vehicle_id": s["vehicle_id"],
                "hub": s["hub"],
                "cargo": s["cargo"],
                "synthetic": "true",
            },
            retain_async=False,
        )
        print(f"  [{idx:02d}/20] Retained {s['shipment_id']} ({s['vehicle_id']} @ {s['hub']})")

    print("\n🔍 Running live verification: Hindsight RECALL + REFLECT...")
    rec = client.recall(
        bank_id=bank_id,
        query="Temperature excursion 8.7C on vehicle TS-09-UA-4821 heading to Bowenpally Cold Hub with Fresh Strawberries",
        limit=4,
    )
    print(f"✅ RECALL returned {len(rec.results)} memories:")
    for m in rec.results[:3]:
        print(f"   - [{getattr(m, 'type', 'memory')}] {m.text[:140]}...")

    ref = client.reflect(
        bank_id=bank_id,
        query="Compare recurring failure patterns for vehicle TS-09-UA-4821 versus Bowenpally Cold Hub Dock B.",
        include_facts=True,
    )
    print("\n✅ REFLECT synthesis:")
    print(f"   {ref.text[:350]}...\n")
    print("🎉 STEP 2 COMPLETE! Hindsight is live and loaded.")


if __name__ == "__main__":
    historical_records = build_datasets()
    seed_to_hindsight(historical_records)