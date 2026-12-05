"""Generate the synthetic ElMwal herd dataset and save it to ./data.

Run:  python generate_data.py

Everything produced is SIMULATED (assumptions in synth.py and README.md).
"""
import csv
from pathlib import Path

import numpy as np

from synth import make_herd

# --- config ---------------------------------------------------------------
N_ANIMALS = 20
DAYS = 21
SEED = 1234
OUT_DIR = Path("data")


def save_npz(name, **arrays):
    path = OUT_DIR / name
    np.savez(path, **arrays)
    print(f"  wrote {path}")


def main():
    OUT_DIR.mkdir(exist_ok=True)

    print("Generating herd data...")
    herd = make_herd(N_ANIMALS, DAYS, SEED + 1)
    save_npz("herd.npz", temp=herd["temp"], act=herd["act"], sick=herd["sick"],
             hours=herd["hours"], slot=herd["slot"])

    A, T = herd["temp"].shape
    with open(OUT_DIR / "herd_long.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["animal", "hours", "slot", "temp_c", "activity_steps", "sick"])
        for a in range(A):
            for t in range(T):
                w.writerow([a, herd["hours"][t], herd["slot"][t],
                            f"{herd['temp'][a, t]:.4f}",
                            f"{herd['act'][a, t]:.4f}",
                            int(herd["sick"][a, t])])
    print(f"  wrote {OUT_DIR / 'herd_long.csv'}")

    with open(OUT_DIR / "events.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["animal", "t0", "pre_start", "end",
                                          "notice", "severity", "rise"])
        w.writeheader()
        for e in herd["events"]:
            w.writerow({k: f"{v:.2f}" if isinstance(v, float) else v for k, v in e.items()})
    print(f"  wrote {OUT_DIR / 'events.csv'}")

    print(f"\nSummary: {A} animals x {T} readings ({DAYS} days, every 4 h), "
          f"{len(herd['events'])} illness events (ground truth)")
    print(f"All files in {OUT_DIR.resolve()}/")


if __name__ == "__main__":
    main()
