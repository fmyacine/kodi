"""ElMwal live inference pipeline.

This is the production path: readings arrive one at a time (from a tag
gateway / API in production; from the simulator replay in the demo), each
reading is appended to the cow's own history, the 22 causal features for the
new row are recomputed, and the trained model scores it in milliseconds.

    reading ─► append to history ─► animal_features(last row) ─► predict ─►
    ALERT / watch / ok ─► WhatsApp/SMS (human approves)

The only difference in production is the transport: an HTTP/MQTT endpoint
instead of the replay loop. The scoring code is identical.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

try:                                    # run as script:  python src/live.py
    from model import animal_features, FEATS, BASELINE_SLOTS
except ImportError:                     # imported as src.live from the app
    from src.model import animal_features, FEATS, BASELINE_SLOTS
ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"


class LivePipeline:
    def __init__(self):
        bundle = joblib.load(RES / "model.joblib")
        self.model = bundle["model"]
        self.alert_thr = float(bundle["alert_thr"])
        self.watch_thr = float(bundle["watch_thr"])
        self.hist = {}            # animal -> history DataFrame (temp, act, slot, hours)

    def update(self, animal: int, hours: float, slot: int,
               temp_c: float, activity_steps: float) -> dict:
        """Ingest ONE reading, return risk score + tier. This is the whole
        real-time loop body: O(history) pandas, a few milliseconds."""
        rec = pd.DataFrame({"animal": [animal], "hours": [hours], "slot": [slot],
                            "temp_c": [temp_c], "activity_steps": [activity_steps],
                            "sick": [0]})
        h = self.hist.get(animal)
        self.hist[animal] = h = (pd.concat([h, rec], ignore_index=True)
                                 if h is not None else rec)

        if len(h) < BASELINE_SLOTS:
            return {"animal": animal, "hours": hours, "prob": None, "tier": "warming up",
                    "temp_c": temp_c, "activity_steps": activity_steps}

        row = animal_features(h).iloc[-1]
        x = row[FEATS].to_numpy(dtype=float).reshape(1, -1)
        if not np.isfinite(x).all():
            return {"animal": animal, "hours": hours, "prob": None, "tier": "warming up",
                    "temp_c": temp_c, "activity_steps": activity_steps}
        p = float(self.model.predict_proba(x)[0, 1])
        tier = ("ALERT" if p >= self.alert_thr else
                "watch" if p >= self.watch_thr else "ok")
        return {"animal": animal, "hours": hours, "prob": p, "tier": tier,
                "temp_c": temp_c, "activity_steps": activity_steps}


def replay_readings(herd: pd.DataFrame):
    """Yield readings grouped by time step (every 4 h, all cows), as a tag
    gateway would deliver them."""
    for hours, grp in herd.sort_values(["hours", "animal"]).groupby("hours"):
        yield hours, grp[["animal", "slot", "temp_c", "activity_steps"]].itertuples(
            index=False, name=None)


def main():
    """CLI smoke test: replay the 21 days, print alert EPISODES (first alert
    per animal — a real system fires once, then keeps the cow on alert)."""
    herd = pd.read_csv(ROOT / "data" / "herd_long.csv")
    pipe = LivePipeline()
    n_alerts, n_watch = 0, 0
    state = {}
    for hours, readings in replay_readings(herd):
        for animal, slot, temp, act in readings:
            r = pipe.update(int(animal), float(hours), int(slot), float(temp), float(act))
            if r["tier"] == "ALERT" and state.get(r["animal"]) != "ALERT":
                n_alerts += 1
                print(f"ALERT  day {hours/24:5.1f}  cow {r['animal']:2d}  "
                      f"temp {r['temp_c']:.2f}°C  risk {r['prob']:.2f}")
            if r["tier"] == "watch" and state.get(r["animal"]) != "watch":
                n_watch += 1
            state[r["animal"]] = r["tier"]
    print(f"\n{n_alerts} alert episodes, {n_watch} watch episodes "
          f"over 21 simulated days (alert_thr={pipe.alert_thr:.3f})")


if __name__ == "__main__":
    main()
