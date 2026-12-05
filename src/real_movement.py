"""Real-data validation of ElMwal's movement module.

Dataset: "A dataset for detecting walking, grazing, and resting behaviors in
free-grazing cattle using IoT collar IMU signals"
Frontiers in Veterinary Science, 2025, doi:10.3389/fvets.2025.1630083
(cloned into data/real_collar/ from github.com/WASP-lab/db-cow-walking)

What this script proves for the hackathon: the activity-recognition stage of
the ElMwal pipeline generalizes to REAL collar signals from REAL cows — not
just the simulator. Protocol here is STRICTER than the paper: the paper used a
random split (macro F1 0.9625, SVM); we use leave-one-cow-out, so the model
always predicts on a cow it has never seen.

Classes (paper's grouping): walking, grazing, resting + miscellaneous
(standing, licking, shaking, ...). Body-frame BNO055 acceleration + gyro.
Windows: 5 s @ 10 Hz, 50 % overlap (same as the paper).

Run:  python src/real_movement.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from sklearn.neighbors import NearestCentroid
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "real_collar"
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

FS = 10.0
WIN = 50                       # 5 s windows
STRIDE = 25                    # 50 % overlap
RNG = 7

# 12 raw behaviors -> 4 classes (paper's grouping)
CLASS_MAP = {
    "Walking": "walking", "Grazing": "grazing", "Resting": "resting",
    "Standing": "misc", "Licking": "misc", "Shaking": "misc",
    "Drinking": "misc", "Rising": "misc", "LyingDown": "misc",
    "Trotting": "misc", "Scratching": "misc", "Pitching": "misc",
}
CLASSES = ["walking", "grazing", "resting", "misc"]
ACC_COLS = ["BNO055_AX", "BNO055_AY", "BNO055_AZ"]
ACC2_COLS = ["MPU9250_AX", "MPU9250_AY", "MPU9250_AZ"]
GYRO_COLS = ["BNO055_GX", "BNO055_GY", "BNO055_GZ"]
TIME_COL = "Time"


def load_windows():
    """Parse every event CSV into 5 s windows: features, class, cow id."""
    X, y, cow = [], [], []
    skipped = 0
    for f in sorted(DATA.glob("*/*.csv")):
        parts = f.name.split("_")
        beh = CLASS_MAP.get(parts[1])
        if beh is None:
            continue
        try:
            df = pd.read_csv(f, usecols=ACC_COLS + GYRO_COLS).to_numpy()
        except Exception:
            skipped += 1
            continue
        if len(df) < WIN:
            skipped += 1
            continue
        a = df[:, :3]                          # body-frame accel (m/s^2)
        g = df[:, 3:]                          # gyro (deg/s)
        for i in range(0, len(df) - WIN + 1, STRIDE):
            X.append(features(a[i:i + WIN], g[i:i + WIN]))
            y.append(beh)
            cow.append(int(parts[2]))
    print(f"windows: {len(X)}  (skipped {skipped} short/unparsable events)")
    return np.array(X), np.array(y), np.array(cow)


def features(a: np.ndarray, g: np.ndarray) -> np.ndarray:
    """Orientation-invariant statistics on a 5 s window (same recipe as the
    synthetic movement module, adapted to 10 Hz)."""
    mag = np.linalg.norm(a, axis=1)
    dyn = a - a.mean(axis=0, keepdims=True)
    dmag = np.linalg.norm(dyn, axis=1)
    gmag = np.linalg.norm(g, axis=1)

    freqs = np.fft.rfftfreq(WIN, 1 / FS)
    spec = np.abs(np.fft.rfft(mag - mag.mean())) ** 2
    tot = spec.sum() + 1e-12
    dom = freqs[np.argmax(spec[1:]) + 1] if tot > 0 else 0.0
    band = lambda lo, hi: spec[(freqs >= lo) & (freqs < hi)].sum() / tot
    jerk = np.abs(np.diff(a, axis=0)).mean()
    zc = ((mag[1:] - mag.mean()) * (mag[:-1] - mag.mean()) < 0).mean()
    return np.array([
        mag.std(), dmag.mean(), dmag.std(), dmag.max(),
        dyn.std(axis=0).sum(), dom, jerk,
        band(0, 0.7), band(0.7, 1.5), band(1.5, 2.5), band(2.5, 5.0),
        np.log(tot), zc, gmag.mean(), gmag.std(),
    ])


def main():
    X, y, cow = load_windows()
    cows = np.unique(cow)
    print("classes:", {c: int((y == c).sum()) for c in CLASSES})

    # (a) paper-style protocol: random split over windows (cows mix across
    #     train/test — reproduces their setup for comparison)
    from sklearn.model_selection import train_test_split
    idx = np.arange(len(y))
    itr, iva = train_test_split(idx, test_size=0.2, random_state=RNG, stratify=y)
    sc = StandardScaler().fit(X[itr])
    svm_rand = LinearSVC(random_state=RNG, max_iter=5000, class_weight="balanced")
    svm_rand.fit(sc.transform(X[itr]), y[itr])
    mf1_rand = f1_score(y[iva], svm_rand.predict(sc.transform(X[iva])),
                        labels=CLASSES, average="macro", zero_division=0)
    print(f"\npaper-style random split (SVM): macro F1 {mf1_rand:.3f}  "
          f"(paper reports 0.9625)")

    names = ["majority", "nearest_centroid", "svm", "gradient_boosting"]
    models = {
        "nearest_centroid": NearestCentroid(),
        "svm": LinearSVC(random_state=RNG, max_iter=5000, class_weight="balanced"),
        "gradient_boosting": GradientBoostingClassifier(n_estimators=300,
                                                        learning_rate=0.06,
                                                        max_depth=3, subsample=0.8,
                                                        random_state=RNG),
    }
    y_hat = {n: np.full(len(y), "", dtype=object) for n in names}
    fold_f1 = {n: [] for n in names}

    for c in cows:
        tr = cow != c
        va = ~tr
        maj = pd.Series(y[tr]).mode()[0]
        y_hat["majority"][va] = maj
        for n, mdl in models.items():
            sc = StandardScaler().fit(X[tr])
            mdl.fit(sc.transform(X[tr]), y[tr])
            y_hat[n][va] = mdl.predict(sc.transform(X[va]))
        for n in names:
            fold_f1[n].append(f1_score(y[va], y_hat[n][va], labels=CLASSES,
                                       average="macro", zero_division=0))

    rows = []
    for n in names:
        acc = accuracy_score(y, y_hat[n])
        mf1 = float(np.mean(fold_f1[n]))
        pf1 = f1_score(y, y_hat[n], labels=CLASSES, average=None, zero_division=0)
        rows.append({"method": n, "accuracy": round(float(acc), 3),
                     "macro_f1": round(mf1, 3),
                     **{f"f1_{c}": round(float(v), 3) for c, v in zip(CLASSES, pf1)}})
    table = pd.DataFrame(rows)
    print("\nleave-one-cow-out (10 folds), 4 classes:")
    print(table.to_string(index=False))

    # confusion matrix for the best model
    best = max(["nearest_centroid", "svm", "gradient_boosting"],
               key=lambda n: float(np.mean(fold_f1[n])))
    cm = confusion_matrix(y, y_hat[best], labels=CLASSES)
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    im = ax.imshow(cm / cm.sum(axis=1, keepdims=True), vmin=0, vmax=1, cmap="Greens")
    ax.set_xticks(range(4), CLASSES, rotation=20)
    ax.set_yticks(range(4), CLASSES)
    for i in range(4):
        for j in range(4):
            ax.text(j, i, f"{cm[i, j]}", ha="center", va="center",
                    color="white" if cm[i, j] / max(cm[i].sum(), 1) > 0.6 else "black", fontsize=9)
    ax.set_xlabel("predicted"); ax.set_ylabel("true")
    ax.set_title(f"confusion matrix — {best} on REAL collar data\n"
                 "(leave-one-cow-out, 10 real cows)")
    fig.colorbar(im, label="row-normalized")
    fig.tight_layout()
    fig.savefig(RES / "real_movement_cm.png", dpi=130)
    plt.close(fig)

    out = {"source": "doi:10.3389/fvets.2025.1630083",
           "protocol": "leave-one-cow-out, 10 folds, 5s windows @10Hz, 50% overlap",
           "n_windows": len(X), "n_cows": len(cows),
           "best_model": best,
           "paper_random_split_macro_f1": 0.9625,
           "our_random_split_macro_f1": round(float(mf1_rand), 3),
           "table": rows}
    with open(RES / "real_movement_metrics.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nwrote {RES / 'real_movement_metrics.json'}")


if __name__ == "__main__":
    main()
