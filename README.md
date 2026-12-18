# FROSTPATH — Persistent Operational Memory for Cold-Chain Logistics

**Live App:** [https://frostpath.vercel.app](https://frostpath.vercel.app)  
**Built by:** Team VEXORIN

> **Every shipment leaves a trail. Every verified outcome becomes experience.**

---

## Why FROSTPATH Exists

When a refrigerated truck carrying perishable food warms up (for example, fresh strawberries climbing to **8.7°C**), standard monitoring dashboards only trigger a generic temperature alert. Operations teams still cannot quickly tell whether the spike happened because:
- A loading dock door was simply left open during a routine handoff, **or**
- That specific vehicle's compressor relay has a recurring history of overheating mid-route.

Without memory, every incident is investigated from scratch—leading to delayed decisions, unnecessary cargo loss, or missed recurring equipment faults. **FROSTPATH** gives cold-chain operations teams a persistent operational memory layer powered by **Hindsight Cloud**, turning past shipments, warehouse bottlenecks, and engineer-verified outcomes into actionable, grounded context before food spoils.

---

## Key Features & Live Experience

| Feature | What It Does |
| :--- | :--- |
| **Memory Battle Mode** | Runs the **exact same LLM** on the **exact same telemetry CSV** side-by-side—once with zero memory (*Standard AI*) and once backed by *Hindsight Operational Memory* (*FROSTPATH*)—so anyone can immediately see the value of persistent memory. |
| **Hindsight Retain · Recall · Reflect** | **Retains** structured shipment experiences, **Recalls** relevant vehicle, hub, and cargo precedents, and **Reflects** across the network to separate vehicle mechanical patterns from warehouse dock bottlenecks. |
| **Honest Evidence Comparison** | Compares what matched vs. what differed against past shipments, cites past interventions and verified outcomes, and explicitly flags missing sensor evidence. |
| **Human-in-the-Loop Learning** | Operators confirm real-world root causes and outcomes in the UI, saving them synchronously (`retain_async=False`) into Hindsight so the very next shipment recalls that lesson immediately. |
| **Interactive Telemetry Studio** | Visualizes cargo temperature curves against safe thresholds, calculates excursion duration and thermal climb rate (`°C/min`), and supports custom CSV sensor uploads. |
| **Live 5-Tool Execution Trace** | Displays every tool step and real API latency transparently during each investigation. |

---

## 60-Second Interactive Walkthrough (Try It Live)

Open **[https://frostpath.vercel.app](https://frostpath.vercel.app)** and follow the 4-step guided tour:

1. **Step 1 — Memory Battle (`SHP-3091`):** Compare *Standard AI* vs. *FROSTPATH* on fresh strawberries reaching `8.7°C` on vehicle `TS-09-UA-4821` heading to `Bowenpally Cold Hub (Dock B)`.
2. **Step 2 — Unseen Anomaly (`SHP-3095`):** Inspect a new temperature spike (`9.1°C`) during an idle window at `Shamshabad Perishable Terminal (Dock A)` on vehicle `TS-12-UD-9030`, and see how FROSTPATH reports missing evidence without guessing.
3. **Step 3 — Teach FROSTPATH:** Scroll to the **Teach FROSTPATH** panel, review/edit the engineer-verified cause (e.g., door seal frost buildup), and click **Save to Hindsight**.
4. **Step 4 — Instant Recall Proof (`SHP-3096`):** Run the very next shipment on `TS-12-UD-9030` and watch FROSTPATH immediately cite the verified outcome you just saved.

---

## System Architecture

```text
┌─────────────────────────┐       ┌──────────────────────────────────────────────┐
│  FROSTPATH Web Studio   │──────▶│              FastAPI Backend                 │
│  (index.html + CSS)     │       │         (app.py + backend.py)                │
└─────────────────────────┘       └──────────────────────┬───────────────────────┘
                                                         │
                         ┌───────────────────────────────┼───────────────────────────────┐
                         ▼                               ▼                               ▼
          ┌─────────────────────────────┐ ┌─────────────────────────────┐ ┌─────────────────────────────┐
          │   1. Telemetry Analyzer     │ │   2. Hindsight Cloud        │ │   3. Groq Reasoning Engine  │
          │   Peak, duration, slope,    │ │   Retain · Recall · Reflect │ │   openai/gpt-oss-120b       │
          │   door & phase extraction   │ │   (frostpath-vexorin-v1)    │ │   (qwen/qwen3-32b fallback) │
          └─────────────────────────────┘ └─────────────────────────────┘ └─────────────────────────────┘
```

---

## Team Perspectives & Community Write-Ups

Each member of **Team Vexorin** documented their engineering perspective on building **FROSTPATH** and integrating persistent operational memory with Hindsight across Medium, LinkedIn, and Reddit.

> **Disclaimer (Reddit Links):** Because most of our team's Reddit accounts are newly created, automated subreddit anti-spam and account-age filters (e.g., accounts under 7 days old) may hold or automatically remove some of these posts pending moderator review.

### Michael Abhishek Duggi
- **Medium:** [Beyond Temperature Alerts: How Hindsight Gives Cold-Chain Logistics a Persistent Memory](https://medium.com/@michaelduggi/beyond-temperature-alerts-how-hindsight-gives-cold-chain-logistics-a-persistent-memory-36ba9c9d77cf)
- **LinkedIn:** [LinkedIn Post](https://www.linkedin.com/posts/michael-abhishek-duggi-4a30b8216_beyond-temperature-alerts-how-hindsight-activity-7539361415661330432-r_c5)
- **Reddit:** [r/aiagents Post](https://www.reddit.com/r/aiagents/s/Asw4pKzswi)

### Ralapatti Sai Kumar
- **Medium:** [How Hindsight Turns One Investigation Into Experience](https://medium.com/@ralapattisaikumar/how-hindsight-turns-one-investigation-into-experience-e3b90cc66a3f)
- **LinkedIn:** [LinkedIn Post](https://www.linkedin.com/posts/ralapatti-saikumar_how-hindsight-turns-one-investigation-into-activity-7539362670701965312-XRuN)
- **Reddit:** [r/aiagents Post](https://www.reddit.com/r/aiagents/s/DNCGJCnXmq)

### Hari Chandana Thatikayala
- **Medium:** [Hindsight for the Knowledge That Shift Changes Lose](https://medium.com/@harichandanathatikayala/hindsight-for-the-knowledge-that-shift-changes-lose-8f3dd8fae742)
- **LinkedIn:** [LinkedIn Post](https://www.linkedin.com/posts/thatikayala-hari-chandana-739a803b0_hindsight-agentmemory-aiagents-activity-7539321718960549888-QGXg)
- **Reddit:** [r/SideProject Post](https://www.reddit.com/r/SideProject/s/atGZYRv25j)

### Sai Charan Teja Velishala
- **Medium:** [Why I Made Hindsight Memory Wait for Human Verification](https://medium.com/@velishalacharan06/why-i-made-hindsight-memory-wait-for-human-verification-b344e192e076)
- **LinkedIn:** [LinkedIn Post](https://www.linkedin.com/posts/velishala-sai-charan-teja-30bbb63bb_github-the-omega-madfrostpath-activity-7539334750625431552-y6F6)
- **Reddit:** [r/SideProject Post](https://www.reddit.com/r/SideProject/s/rnZHcfVrTw)

### Ashwitha Narahari
- **Medium:** [I Gave Operational AI a Memory With Hindsight](https://medium.com/@ashwithanarahari/i-gave-operational-ai-a-memory-with-hindsight-21b8179d1612)
- **LinkedIn:** [LinkedIn Post](https://www.linkedin.com/posts/ashwitha-narahari-968922432_hindsight-agentmemory-aiagents-activity-7539328116104716288-znGg)
- **Reddit:** [r/SideProject Post](https://www.reddit.com/r/SideProject/s/LuQaEgeFHJ)

### Shreyas Uppin
- **Medium:** [Why I Made Hindsight Memory Wait for Human Verification](https://medium.com/@uppinshreyas/why-i-made-hindsight-memory-wait-for-human-verification-f5f87d406cb1)
- **LinkedIn:** [LinkedIn Post](https://www.linkedin.com/posts/shreyas-uppin-7497853b4_github-the-omega-madfrostpath-activity-7539342943183138817-DIdd)
- **Reddit:** [r/SideProject Post](https://www.reddit.com/r/SideProject/s/XRekk7Toyo)