"""ElMwal live simulation server.

This is the production architecture with the tag gateway replaced by a
simulator: a new simulated herd (fresh seed) generates readings continuously,
each reading is scored by the REAL trained model (results/model.joblib), and
every update is streamed to connected clients over WebSocket.

    simulator ─► history ─► 22 features ─► random forest ─► risk/tier ─► ws ─► app

Run:
    python src/server.py                # http://0.0.0.0:8000
    python src/server.py --seed 42 --tick 2.0 --days 21

Endpoints:
    GET  /api/meta        thresholds, sizes, tick, ground-truth events (for the reveal)
    GET  /api/snapshot    current state of every cow
    POST /api/restart     new herd, new seed, reset the clock
    WS   /ws              streams {type: reading|alert|clock|done, ...}
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

try:                                    # run as script: python src/server.py
    from live import LivePipeline
except ImportError:
    from src.live import LivePipeline
from synth import make_herd

RES = ROOT / "results"

@asynccontextmanager
async def lifespan(app: FastAPI):
    sim.start()
    yield


app = FastAPI(title="ElMwal live simulator", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])


class Simulation:
    def __init__(self, seed: int, tick: float, days: int, n_animals: int):
        self.seed = seed
        self.tick = tick
        self.days = days
        self.n_animals = n_animals
        self.pipe = LivePipeline()
        self.state = {}          # animal -> last reading dict
        self.alerts = []         # alert episodes (first ALERT per cow per episode)
        self.prev_tier = {}      # animal -> tier (dedup)
        self.hour_idx = 0
        self.running = False
        self.clients: set[WebSocket] = set()
        self.acked: set[int] = set()
        self._task: asyncio.Task | None = None
        self.reset()

    # -- data ----------------------------------------------------------------
    def reset(self):
        herd = make_herd(self.n_animals, self.days, seed=self.seed)
        self.temp = herd["temp"]
        self.act = herd["act"]
        self.hours = herd["hours"]
        self.events = herd["events"]
        self.hour_idx = 0
        self.state = {}
        self.alerts = []
        self.prev_tier = {}
        self.acked = set()
        self.pipe = LivePipeline()          # fresh per-cow histories

    # -- broadcast -----------------------------------------------------------
    async def broadcast(self, msg: dict):
        dead = []
        for ws in self.clients:
            try:
                await ws.send_text(json.dumps(msg))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    # -- the loop ------------------------------------------------------------
    async def loop(self):
        while self.running and self.hour_idx < len(self.hours):
            h = float(self.hours[self.hour_idx])
            slot = int(self.hour_idx % 6)
            msgs = []
            new_alerts = []
            for a in range(self.n_animals):
                r = self.pipe.update(a, h, slot, float(self.temp[a, self.hour_idx]),
                                     float(self.act[a, self.hour_idx]))
                # deltas vs the cow's own baseline (for the app's "why" lines)
                hist = self.pipe.hist.get(a)
                dtemp = dact = None
                if hist is not None and len(hist) >= 18:
                    base = hist.iloc[:18]
                    dtemp = float(r["temp_c"] - base["temp_c"].mean())
                    dact = float(r["activity_steps"] / base["activity_steps"].median() - 1) * 100
                self.state[a] = r
                msgs.append({"type": "reading", "animal": a, "hours": h,
                             "temp": round(r.get("temp_c", 0), 2),
                             "dtemp": round(dtemp, 2) if dtemp is not None else None,
                             "act": int(r.get("activity_steps", 0)),
                             "dact": round(dact, 1) if dact is not None else None,
                             "risk": r.get("prob"), "tier": r.get("tier")})
                prev = self.prev_tier.get(a)
                if a in self.acked and r["tier"] in ("ALERT", "watch"):
                    prev = "ALERT"          # acknowledged: stay quiet this episode
                if r["tier"] == "ALERT" and prev != "ALERT":
                    new_alerts.append({"type": "alert", "animal": a, "hours": h,
                                       "temp": round(r.get("temp_c", 0), 2),
                                       "risk": r.get("prob")})
                self.prev_tier[a] = prev if (a in self.acked and r["tier"] in ("ALERT", "watch")) else r["tier"]
            self.alerts += new_alerts
            for m in msgs:
                await self.broadcast(m)
            for m in new_alerts:
                await self.broadcast(m)
            self.hour_idx += 1
            await self.broadcast({"type": "clock", "hours": h,
                                  "total": float(self.hours[-1]),
                                  "readings": self.hour_idx * self.n_animals,
                                  "alerts": len(self.alerts)})
            await asyncio.sleep(self.tick)
        self.running = False
        await self.broadcast({"type": "done", "alerts": self.alerts,
                              "events": self.events})

    def start(self):
        if not self.running:
            self.running = True
            self._task = asyncio.create_task(self.loop())


sim = Simulation(seed=1234, tick=1.5, days=21, n_animals=20)


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/api/evidence")
def evidence():
    m = json.loads((RES / "metrics.json").read_text(encoding="utf-8"))
    rm = json.loads((RES / "real_movement_metrics.json").read_text(encoding="utf-8"))
    rows = {r["method"]: r for r in rm["table"]}
    best = max((r["macro_f1"] for r in rows.values() if r["method"] not in ("majority", "nearest_centroid")), default=0)
    return {
        "methods": ["temp_rule", "act_rule", "or_rule", "model"],
        "point_metrics": m["point_metrics"],
        "event_metrics": m["event_metrics"],
        "false_alarms": m["false_alarms_per_100_animal_days"],
        "model_auc": m["model_auc"],
        "stage1": {"n_cows": rm["n_cows"], "n_windows": rm["n_windows"],
                   "best": best,
                   "centroid": rows.get("nearest_centroid", {}).get("macro_f1", 0),
                   "majority": rows.get("majority", {}).get("macro_f1", 0)},
    }


@app.post("/api/decide")
async def decide(animal: int):
    sim.acked.add(animal)
    sim.prev_tier[animal] = "ALERT"
    return {"ok": True, "animal": animal, "acked": True}


@app.get("/api/meta")
def meta():
    return {"n_animals": sim.n_animals, "days": sim.days, "tick_s": sim.tick,
            "alert_thr": sim.pipe.alert_thr, "watch_thr": sim.pipe.watch_thr,
            "events": sim.events, "running": sim.running,
            "hours_elapsed": float(sim.hours[sim.hour_idx - 1]) if sim.hour_idx else 0}


@app.get("/api/snapshot")
def snapshot():
    return {"state": sim.state, "alerts": sim.alerts,
            "hours_elapsed": float(sim.hours[sim.hour_idx - 1]) if sim.hour_idx else 0}


@app.post("/api/restart")
async def restart(seed: int | None = None):
    sim.reset()
    sim.seed = seed if seed is not None else sim.seed + 1
    sim.reset()
    sim.start()
    return {"ok": True, "seed": sim.seed}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    sim.clients.add(ws)
    await ws.send_text(json.dumps({"type": "hello",
                                   "n_animals": sim.n_animals,
                                   "total_hours": float(sim.hours[-1]),
                                   "alert_thr": sim.pipe.alert_thr,
                                   "watch_thr": sim.pipe.watch_thr,
                                   "running": sim.running}))
    try:
        while True:
            await ws.receive_text()          # keep-alive; ignores client pings
    except WebSocketDisconnect:
        sim.clients.discard(ws)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1234)
    ap.add_argument("--tick", type=float, default=1.5)
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--n-animals", type=int, default=20)
    args = ap.parse_args()
    sim = Simulation(seed=args.seed, tick=args.tick, days=args.days,
                     n_animals=args.n_animals)
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
