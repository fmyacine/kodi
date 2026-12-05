"""ElMwal — early illness detection model for dairy cows from ear-tag data.

Pipeline: features -> baselines (simple rules) -> ML models -> evaluation.
One command regenerates every artifact:
    python src/model.py

All data is SIMULATED by generate_data.py / synth.py (see README). The metric
that matters for the product: how much EARLIER the model flags an illness than
the current workaround (farmer noticing fever / off-feed by eye), at a usable
false-alarm rate.

Evaluation protocol:
  * GroupKFold by animal (a model never sees the animal it predicts on).
  * Rule baselines AND the model's decision threshold are tuned on the
    training folds only, so the comparison is fair.
  * Point-in-time metrics: precision / recall / F1 / specificity / ROC-AUC on
    the early-warning label.
  * Event-level metrics: detection rate, median lead vs clinical onset, days
    saved vs when the farmer would have noticed, milk value avoided.

Final configuration (chosen from src/experiments.py sweep):
  * label: sick within the next 12 h (fits the twice-daily milking rhythm)
  * model: RandomForest (500 trees) on 22 causal features
  * threshold: per-fold F1-tuned on train folds (alert tier)
  * watch tier: probability >= 0.25 -> watch list (human reviews before action)
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import GroupKFold

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

RNG = 7
HORIZON_SLOTS = 3            # 3 slots x 4 h = 12 h early-warning window
BASELINE_SLOTS = 18          # first 3 days used to learn each animal's normal
FOLDS = 5
WATCH_THR = 0.25             # watch-list tier (below alert threshold)

# --- business assumptions (clearly labeled, editable) -----------------------
MILK_L_PER_DAY = 18.0        # liters/day lost per sick cow (conservative)
PRICE_DZD_PER_L = 75.0       # DZD per liter (assumption, Algeria 2026)


# ----------------------------------------------------------------------------
# load + features
# ----------------------------------------------------------------------------
def load():
    herd = pd.read_csv(DATA / "herd_long.csv")
    events = pd.read_csv(DATA / "events.csv")
    return herd, events


def animal_features(g: pd.DataFrame) -> pd.DataFrame:
    """Causal per-reading features for ONE animal's history (sorted by hours).
    Used both by the batch pipeline and by the live pipeline (src/live.py):
    appending a new reading and recomputing the last row IS the production
    inference path."""
    base_t = g["temp_c"].iloc[:BASELINE_SLOTS]
    base_a = g["activity_steps"].iloc[:BASELINE_SLOTS]

    f = pd.DataFrame(index=g.index)
    f["temp_raw"] = g["temp_c"]
    f["temp_z"] = (g["temp_c"] - base_t.mean()) / (base_t.std() + 1e-9)
    f["temp_roll_mean_24h"] = g["temp_c"].rolling(6, min_periods=3).mean()
    f["temp_roll_std_24h"] = g["temp_c"].rolling(6, min_periods=3).std()
    f["temp_z_48h"] = ((g["temp_c"] - g["temp_c"].rolling(12, min_periods=6).mean()) /
                       (g["temp_c"].rolling(12, min_periods=6).std() + 1e-9))
    f["temp_slope_12h"] = g["temp_c"].rolling(3, min_periods=3).apply(
        lambda x: np.polyfit(np.arange(len(x)), x, 1)[0], raw=True)
    f["temp_diff_24h"] = g["temp_c"] - g["temp_c"].shift(6)
    f["temp_max_z_24h"] = f["temp_z"].rolling(6, min_periods=3).max()

    med48 = g["activity_steps"].rolling(12, min_periods=4).median()
    f["act_ratio_12h"] = g["activity_steps"] / g["activity_steps"].rolling(3, min_periods=3).median()
    f["act_ratio_24h"] = g["activity_steps"] / g["activity_steps"].rolling(6, min_periods=3).median()
    f["act_ratio_48h"] = g["activity_steps"] / med48
    f["act_ratio_72h"] = g["activity_steps"] / g["activity_steps"].rolling(18, min_periods=6).median()
    f["act_min_ratio_24h"] = f["act_ratio_48h"].rolling(6, min_periods=3).min()
    f["act_z"] = (g["activity_steps"] - base_a.mean()) / (base_a.std() + 1e-9)
    f["act_z_48h"] = ((g["activity_steps"] - g["activity_steps"].rolling(12, min_periods=6).mean()) /
                      (g["activity_steps"].rolling(12, min_periods=6).std() + 1e-9))
    f["act_roll_mean_24h"] = g["activity_steps"].rolling(6, min_periods=3).mean()
    f["act_slope_12h"] = g["activity_steps"].rolling(3, min_periods=3).apply(
        lambda x: np.polyfit(np.arange(len(x)), x, 1)[0], raw=True)
    f["act_ratio_diff_24h"] = (g["activity_steps"] /
                               g["activity_steps"].shift(6)).replace([np.inf, -np.inf], np.nan)
    f["cross_z"] = f["temp_z"] - f["act_z"]      # fever + lethargy together

    hod = (g["slot"] * 4).astype(float)
    f["hod_sin"] = np.sin(2 * np.pi * hod / 24)
    f["hod_cos"] = np.cos(2 * np.pi * hod / 24)
    f["slot"] = g["slot"].astype(float)

    f["activity_steps"] = g["activity_steps"]   # kept for charts, not a feature
    f["sick_now"] = g["sick"].astype(int)
    f["hours"] = g["hours"]
    f["animal"] = int(g["animal"].iloc[0])
    return f


def build_features(herd: pd.DataFrame) -> pd.DataFrame:
    """Causal per-reading features for the whole herd."""
    rows = []
    for _, g in herd.groupby("animal"):
        g = g.sort_values("hours").reset_index(drop=True)
        rows.append(animal_features(g))
    return pd.concat(rows, ignore_index=True)


def add_labels(df: pd.DataFrame, horizon_slots: int) -> pd.DataFrame:
    """y = illness (incl. pre-clinical window) at some point in the next H hours."""
    ys = []
    for _, g in df.groupby("animal"):
        s = g["sick_now"].to_numpy()
        y = np.array([max(s[t:t + horizon_slots]) for t in range(len(s))])
        ys.append(y)
    df["y"] = np.concatenate(ys)
    return df


FEATS = ["temp_raw", "temp_z", "temp_roll_mean_24h", "temp_roll_std_24h",
         "temp_z_48h", "temp_slope_12h", "temp_diff_24h", "temp_max_z_24h",
         "act_ratio_12h", "act_ratio_24h", "act_ratio_48h", "act_ratio_72h",
         "act_min_ratio_24h", "act_z", "act_z_48h",
         "act_roll_mean_24h", "act_slope_12h", "act_ratio_diff_24h", "cross_z",
         "hod_sin", "hod_cos", "slot"]


# ----------------------------------------------------------------------------
# baselines: simple rules a farmer / spreadsheet could run
# ----------------------------------------------------------------------------
def rule_flags(df: pd.DataFrame, temp_thr: float, act_thr: float) -> pd.DataFrame:
    r = pd.DataFrame(index=df.index)
    r["temp_rule"] = (df["temp_z"] > temp_thr).astype(int)
    r["act_rule"] = (df["act_ratio_48h"] < act_thr).astype(int)
    r["or_rule"] = ((r["temp_rule"] == 1) | (r["act_rule"] == 1)).astype(int)
    return r


def tune_rules(df, groups, cv):
    """Pick the best thresholds on the TRAIN folds only (fair baseline)."""
    temp_grid = np.arange(1.5, 3.01, 0.25)
    act_grid = np.arange(0.35, 0.71, 0.05)
    best = {k: [] for k in ["temp_rule", "act_rule", "or_rule"]}
    for tr_idx, _ in cv.split(df, df["y"], groups):
        tr = df.iloc[tr_idx]
        y = tr["y"].to_numpy()
        t_best = max(temp_grid, key=lambda th: f1_score(y, tr["temp_z"] > th))
        best["temp_rule"].append(float(t_best))
        a_best = max(act_grid, key=lambda th: f1_score(y, tr["act_ratio_48h"] < th))
        best["act_rule"].append(float(a_best))
        cand = [(t, a) for t in [2.0, 2.5, 3.0] for a in [0.4, 0.5, 0.6]]
        or_best = max(cand, key=lambda p: f1_score(y, (tr["temp_z"] > p[0]) | (tr["act_ratio_48h"] < p[1])))
        best["or_rule"].append(list(or_best))
    return {
        "temp_rule": float(np.mean(best["temp_rule"])),
        "act_rule": float(np.mean(best["act_rule"])),
        "or_rule": [float(np.mean([x[0] for x in best["or_rule"]])),
                    float(np.mean([x[1] for x in best["or_rule"]]))],
    }


def point_metrics(y, p):
    return {
        "precision": float(precision_score(y, p, zero_division=0)),
        "recall": float(recall_score(y, p, zero_division=0)),
        "f1": float(f1_score(y, p, zero_division=0)),
        "specificity": float(recall_score(1 - y, 1 - p, zero_division=0)),
    }


# ----------------------------------------------------------------------------
# evaluation
# ----------------------------------------------------------------------------
def event_metrics(df, flags: pd.DataFrame, events: pd.DataFrame):
    """Per-event: detected? first flag lead vs onset t0, days ahead of farmer."""
    out = []
    for _, ev in events.iterrows():
        a = int(ev["animal"])
        t0 = float(ev["t0"])
        notice = float(ev["notice"])
        dur = float(ev["end"]) - t0
        g = df[df["animal"] == a]
        win = (g["hours"] >= t0 - 96) & (g["hours"] <= t0 + dur)
        for name in flags.columns:
            f = g.loc[win & (flags.loc[win.index, name] == 1), "hours"]
            detected = len(f) > 0
            first = float(f.min()) if detected else np.nan
            out.append({
                "animal": a, "t0": t0, "notice": notice, "method": name,
                "detected": int(detected),
                "lead_vs_onset_h": float(t0 - first) if detected else np.nan,
                "days_ahead_of_farmer": float((notice - first) / 24) if detected else np.nan,
            })
    return pd.DataFrame(out)


def summarize_events(ev: pd.DataFrame) -> dict:
    summ = {}
    for name, g in ev.groupby("method"):
        det = g[g["detected"] == 1]
        summ[name] = {
            "n_events": len(g),
            "n_detected": int(det["detected"].sum()),
            "detection_rate": float(det["detected"].sum() / len(g)),
            "n_flagged_24h_before_onset": int((det["lead_vs_onset_h"] >= 24).sum()),
            "median_lead_vs_onset_h": float(det["lead_vs_onset_h"].median()) if len(det) else None,
            "median_days_ahead_of_farmer": float(det["days_ahead_of_farmer"].median()) if len(det) else None,
            "milk_value_avoided_dzd": float(
                det["days_ahead_of_farmer"].clip(lower=0).sum()
                * MILK_L_PER_DAY * PRICE_DZD_PER_L),
        }
    return summ


def false_alarm_rate(df, flags: pd.DataFrame) -> dict:
    """Flags per 100 animal-days outside illness windows."""
    out = {}
    days = (df["hours"].max() / 24) * df["animal"].nunique()
    for name in flags.columns:
        mask = (df["sick_now"] == 0).to_numpy()
        n_false = int((flags[name].to_numpy()[mask] == 1).sum())
        out[name] = round(n_false / days * 100, 2)
    return out


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    herd, events = load()
    df = build_features(herd).dropna()
    df = add_labels(df, HORIZON_SLOTS)
    X = df[FEATS].to_numpy()
    y = df["y"].to_numpy()
    groups = df["animal"].to_numpy()
    cv = GroupKFold(FOLDS)
    print(f"rows={len(df)}  animals={df['animal'].nunique()}  "
          f"pos={y.mean():.3f}  events={len(events)}")

    # --- baselines (thresholds tuned on train folds) --------------------------
    thr = tune_rules(df, groups, cv)
    print("tuned rule thresholds:", {k: (round(v, 2) if isinstance(v, float) else [round(x, 2) for x in v])
                                     for k, v in thr.items()})
    base_flags = rule_flags(df, thr["temp_rule"], thr["act_rule"])
    base_flags["or_rule"] = ((df["temp_z"] > thr["or_rule"][0]) |
                             (df["act_ratio_48h"] < thr["or_rule"][1])).astype(int)

    # --- model: RandomForest, OOF predictions, per-fold F1-tuned threshold ----
    mdl = RandomForestClassifier(n_estimators=500, min_samples_leaf=5,
                                 class_weight="balanced_subsample",
                                 random_state=RNG, n_jobs=-1)
    oof = np.zeros(len(df))
    thr_folds = []
    for tr_idx, va_idx in cv.split(X, y, groups):
        mdl.fit(X[tr_idx], y[tr_idx])
        tr_p = mdl.predict_proba(X[tr_idx])[:, 1]
        oof[va_idx] = mdl.predict_proba(X[va_idx])[:, 1]
        thr_folds.append(max(np.arange(0.10, 0.91, 0.05),
                             key=lambda t: f1_score(y[tr_idx], tr_p >= t)))
    alert_thr = float(np.mean(thr_folds))
    print("tuned model alert threshold:", round(alert_thr, 3))

    flags = base_flags.copy()
    flags["model"] = (oof >= alert_thr).astype(int)
    watch_flags = pd.Series(((oof >= WATCH_THR) & (flags["model"] == 0)).astype(int),
                            index=df.index)

    # --- point-in-time metrics --------------------------------------------------
    pm = {k: point_metrics(y, flags[k]) for k in flags.columns}
    for name, p in pm.items():
        print(f"  {name:>10}  P={p['precision']:.2f}  R={p['recall']:.2f}  "
              f"F1={p['f1']:.2f}  Spec={p['specificity']:.2f}")
    auc = float(roc_auc_score(y, oof))
    print("  model ROC-AUC:", round(auc, 3))

    # --- event-level -------------------------------------------------------------
    ev = event_metrics(df, flags, events)
    evsum = summarize_events(ev)
    fa = false_alarm_rate(df, flags)
    print(json.dumps(evsum, indent=2))
    print("false alarms /100 animal-days:", fa)

    # --- save artifacts ----------------------------------------------------------
    out = df[["animal", "hours", "slot", "temp_raw", "temp_z", "activity_steps",
              "act_ratio_48h", "sick_now", "y"]].copy()
    for n in ["temp_rule", "act_rule", "or_rule"]:
        out[n] = flags[n].to_numpy()
    out["model_prob"] = oof
    out["model_flag"] = flags["model"].to_numpy()
    out["model_watch"] = watch_flags.to_numpy()
    out.rename(columns={"y": "y_true"}, inplace=True)
    out.to_csv(RES / "oof_flags.csv", index=False)

    # final model trained on all data (for deployment / live inference).
    # In-sample probabilities are overconfident, so the LIVE thresholds are
    # calibrated on a full replay to reproduce the OOF false-alarm rate.
    # The reported metrics stay out-of-fold.
    mdl.fit(X, y)
    probs_all = mdl.predict_proba(X)[:, 1]
    healthy = (df["sick_now"] == 0).to_numpy()
    target_frac = fa["model"] / (100 * 6)          # OOF FA rate -> per reading
    alert_thr_live = float(np.quantile(probs_all[healthy], 1 - target_frac))
    watch_thr_live = float(np.quantile(probs_all[healthy], 1 - 2 * target_frac))
    flags_live = pd.DataFrame({"model": (probs_all >= alert_thr_live).astype(int)},
                              index=df.index)
    ev_live = summarize_events(event_metrics(df, flags_live, events))["model"]
    print(f"live calibration: alert_thr {alert_thr_live:.3f}, watch_thr {watch_thr_live:.3f} "
          f"-> replay detects {ev_live['n_detected']}/{ev_live['n_events']} events, "
          f"FA {false_alarm_rate(df, flags_live)['model']}/100d")
    joblib.dump({"model": mdl, "features": FEATS, "alert_thr": alert_thr_live,
                 "watch_thr": watch_thr_live, "horizon_h": HORIZON_SLOTS * 4,
                 "note": "live thresholds calibrated on replay to the OOF FA rate"},
                RES / "model.joblib")

    results = {
        "horizon_h": HORIZON_SLOTS * 4,
        "model": "random_forest",
        "model_alert_threshold": round(alert_thr, 3),
        "watch_threshold": WATCH_THR,
        "model_auc": auc,
        "thresholds": thr,
        "point_metrics": pm,
        "event_metrics": evsum,
        "false_alarms_per_100_animal_days": fa,
        "milk_assumptions": {"liters_per_day": MILK_L_PER_DAY,
                             "dzd_per_liter": PRICE_DZD_PER_L},
        "note": "synthetic data (generate_data.py); OOF = out-of-fold predictions",
    }
    with open(RES / "metrics.json", "w") as f:
        json.dump(results, f, indent=2)

    # --- plots --------------------------------------------------------------------
    plot_demo(df, flags, watch_flags, events)
    plot_lead_times(ev)
    plot_comparison(results)
    plot_feature_importance(df)

    print(f"\nwrote results to {RES}/")


# ----------------------------------------------------------------------------
# plots
# ----------------------------------------------------------------------------
def plot_demo(df, flags, watch_flags, events):
    """Timeline for the animal caught in the pre-clinical phase."""
    ev_ = event_metrics(df, flags, events)
    ev_ = ev_[ev_.method == "model"]
    lead = ev_["lead_vs_onset_h"].max()
    a = int(ev_.loc[ev_["lead_vs_onset_h"].idxmax(), "animal"])
    ev0 = events[events.animal == a].iloc[0]
    g = df[df["animal"] == a]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6), sharex=True,
                                   gridspec_kw={"height_ratios": [1, 1]})
    h = g["hours"].to_numpy()
    ax1.plot(h, g["temp_raw"], color="#c0392b", lw=1.2, label="body temp (°C)")
    ax1.axhline(39.5, color="#c0392b", ls="--", lw=0.8, alpha=0.5, label="39.5 °C fever line")
    ax2.plot(h, g["activity_steps"], color="#2471a3", lw=1.2, label="activity (steps/4h)")

    for ax in (ax1, ax2):
        ax.axvspan(ev0["pre_start"], ev0["end"], color="#f1c40f", alpha=0.18,
                   label="illness window (incl. pre-clinical)")
        ax.axvline(ev0["t0"], color="#e67e22", ls="--", lw=1, label="clinical onset")
        ax.axvline(ev0["notice"], color="#7d3c98", ls=":", lw=1.2, label="farmer would notice")

    fr = g.loc[flags.loc[g.index, "temp_rule"] == 1, "hours"]
    fw = g.loc[watch_flags.loc[g.index] == 1, "hours"]
    fm = g.loc[flags.loc[g.index, "model"] == 1, "hours"]
    ymin = g["temp_raw"].min()
    ax1.scatter(fr, [ymin] * len(fr), marker="^", color="#999", s=30,
                label="temp-rule flags", zorder=5)
    ax1.scatter(fw, [ymin + 0.04] * len(fw), marker="o", color="#f39c12", s=25,
                label="ElMwal watch-list", zorder=5)
    ax1.scatter(fm, [ymin + 0.08] * len(fm), marker="*", color="#1e8449", s=60,
                label="ElMwal alert", zorder=5)
    ax1.set_ylabel("temp °C"); ax2.set_ylabel("steps")
    ax2.set_xlabel("hours since tag-on")
    ax1.legend(loc="upper right", fontsize=8); ax2.legend(loc="upper right", fontsize=8)
    fig.suptitle(f"ElMwal — animal {a}: alert fires {lead:.0f} h before clinical onset "
                 f"(synthetic data)", fontsize=12)
    fig.tight_layout()
    fig.savefig(RES / "timeline_demo.png", dpi=130)
    plt.close(fig)


def plot_lead_times(ev):
    fig, ax = plt.subplots(figsize=(8, 4))
    order = ["temp_rule", "act_rule", "or_rule", "model"]
    labels = {"temp_rule": "temp rule", "act_rule": "activity rule",
              "or_rule": "OR rule", "model": "ElMwal model"}
    meds = [ev[ev.method == m]["lead_vs_onset_h"].median() for m in order]
    cols = ["#bdc3c7", "#bdc3c7", "#bdc3c7", "#1e8449"]
    bars = ax.bar([labels[m] for m in order], meds, color=cols)
    for b, v in zip(bars, meds):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.8, f"{v:+.0f}h", ha="center", fontsize=10)
    ax.set_ylabel("median lead time vs clinical onset (hours)")
    ax.set_title("How early each method flags illness (higher = earlier)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(RES / "lead_times.png", dpi=130)
    plt.close(fig)


def plot_comparison(results):
    """F1 / false alarms / days-ahead side by side: rules vs model."""
    names = ["temp_rule", "act_rule", "or_rule", "model"]
    labels = ["temp rule", "activity rule", "OR rule", "ElMwal model"]
    f1 = [results["point_metrics"][n]["f1"] for n in names]
    fa = [results["false_alarms_per_100_animal_days"][n] for n in names]
    ahead = [results["event_metrics"][n]["median_days_ahead_of_farmer"] for n in names]

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6))
    axes[0].bar(labels, f1, color=["#bdc3c7"] * 3 + ["#1e8449"])
    axes[0].set_title("F1 score (higher = better)")
    axes[0].set_ylim(0, 0.8)
    axes[1].bar(labels, fa, color=["#bdc3c7"] * 3 + ["#1e8449"])
    axes[1].set_title("false alarms / 100 animal-days (lower = better)")
    axes[2].bar(labels, ahead, color=["#bdc3c7"] * 3 + ["#1e8449"])
    axes[2].set_title("days ahead of the farmer (median)")
    for ax in axes:
        ax.tick_params(axis="x", rotation=20)
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle("ElMwal model vs simple rules (synthetic data, out-of-fold)", fontsize=12)
    fig.tight_layout()
    fig.savefig(RES / "comparison.png", dpi=130)
    plt.close(fig)


def plot_feature_importance(df):
    mdl = RandomForestClassifier(n_estimators=500, min_samples_leaf=5,
                                 class_weight="balanced_subsample",
                                 random_state=RNG, n_jobs=-1)
    mdl.fit(df[FEATS].to_numpy(), df["y"].to_numpy())
    imp = mdl.feature_importances_
    idx = np.argsort(imp)[::-1]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh([FEATS[i] for i in idx][::-1], imp[idx][::-1], color="#1e8449")
    ax.set_xlabel("importance")
    ax.set_title("Feature importance (random forest, all data)")
    fig.tight_layout()
    fig.savefig(RES / "feature_importance.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
