"""Export every artifact the mobile app needs into one JSON bundle.

Run after src/model.py:
    python src/export_app_data.py   ->  mobile/assets/app_data.json

The React Native app is fully offline: it reads this bundle, so no server is
needed for the demo. The live-feed mode replays the same readings client-side.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
OUT = ROOT / "mobile" / "assets" / "app_data.json"


def main():
    flags = pd.read_csv(RES / "oof_flags.csv")
    metrics = json.loads((RES / "metrics.json").read_text(encoding="utf-8"))
    events = pd.read_csv(ROOT / "data" / "events.csv")
    rm = json.loads((RES / "real_movement_metrics.json").read_text(encoding="utf-8"))

    # per-animal series (compact: round to 2 decimals)
    animals = []
    for a, g in flags.groupby("animal"):
        ser = []
        for _, r in g.sort_values("hours").iterrows():
            ser.append({
                "h": round(float(r.hours) / 24, 1),          # day
                "t": round(float(r.temp_raw), 2),
                "s": int(r.activity_steps),
                "p": round(float(r.model_prob), 2),
                "f": int(r.model_flag),                      # alert
                "w": int(r.model_watch),                     # watch
                "tr": int(r.temp_rule),                      # temp-rule flag
                "sick": int(r.sick_now),                     # ground truth
            })
        animals.append({"id": int(a), "series": ser})

    # alert episodes (first flag of each run)
    feed = []
    for a, g in flags.groupby("animal"):
        g = g.sort_values("hours")
        in_run = False
        for _, r in g.iterrows():
            if r.model_flag == 1 and not in_run:
                feed.append({"animal": int(a), "day": round(float(r.hours) / 24, 1),
                             "temp": round(float(r.temp_raw), 2),
                             "risk": round(float(r.model_prob), 2)})
                in_run = True
            elif r.model_flag == 0:
                in_run = False
    feed.sort(key=lambda x: x["day"])

    # herd summary (last reading per animal)
    herd = []
    latest = flags.sort_values("hours").groupby("animal").tail(1)
    for _, r in latest.iterrows():
        tier = "alert" if r.model_flag else ("watch" if r.model_watch else "ok")
        herd.append({"id": int(r.animal), "day": round(float(r.hours) / 24, 1),
                     "temp": round(float(r.temp_raw), 2), "steps": int(r.activity_steps),
                     "risk": round(float(r.model_prob), 2), "tier": tier})
    herd.sort(key=lambda x: -x["risk"])

    # ground-truth events (for the demo reveal)
    evs = []
    for _, e in events.iterrows():
        evs.append({"animal": int(e.animal), "pre": round(e.pre_start / 24, 1),
                    "t0": round(e.t0 / 24, 1), "end": round(e.end / 24, 1),
                    "notice": round(e.notice / 24, 1)})

    pm = metrics["point_metrics"]
    fa = metrics["false_alarms_per_100_animal_days"]
    em = metrics["event_metrics"]
    bundle = {
        "meta": {"generated_by": "src/export_app_data.py", "horizon_h": metrics["horizon_h"],
                 "model": metrics["model"], "alert_thr": metrics["model_alert_threshold"],
                 "watch_thr": metrics["watch_threshold"], "sim_days": 21,
                 "n_animals": int(flags.animal.nunique())},
        "herd": herd,
        "animals": animals,
        "feed": feed,
        "events": evs,
        "comparison": {
            "methods": ["temp_rule", "act_rule", "or_rule", "model"],
            "labels": ["temp rule", "activity rule", "OR rule", "ElMwal"],
            "precision": [pm[k]["precision"] for k in ["temp_rule", "act_rule", "or_rule", "model"]],
            "recall": [pm[k]["recall"] for k in ["temp_rule", "act_rule", "or_rule", "model"]],
            "f1": [pm[k]["f1"] for k in ["temp_rule", "act_rule", "or_rule", "model"]],
            "false_alarms": [fa[k] for k in ["temp_rule", "act_rule", "or_rule", "model"]],
            "days_ahead": [round(em[k]["median_days_ahead_of_farmer"], 2)
                           for k in ["temp_rule", "act_rule", "or_rule", "model"]],
            "detected": [f"{em[k]['n_detected']}/{em[k]['n_events']}"
                         for k in ["temp_rule", "act_rule", "or_rule", "model"]],
        },
        "model_stats": {"auc": metrics["model_auc"], "f1": pm["model"]["f1"],
                        "precision": pm["model"]["precision"], "recall": pm["model"]["recall"]},
        "stage1": {"source": rm["source"], "table": rm["table"],
                   "n_cows": rm["n_cows"], "n_windows": rm["n_windows"]},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(bundle, f)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB, "
          f"{len(animals)} animals, {len(feed)} alert episodes)")


if __name__ == "__main__":
    main()
