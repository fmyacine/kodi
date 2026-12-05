"""Quick experiments to find the best early-detection configuration.
Not part of the main pipeline; results inform model.py defaults."""
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import f1_score, precision_score, recall_score, fbeta_score, roc_auc_score
from sklearn.model_selection import GroupKFold

from model import (load, build_features, add_labels, FEATS, event_metrics,
                   summarize_events, false_alarm_rate, RNG, rule_flags, tune_rules)

FOLDS = 5


def extra_features(df):
    g = df.groupby("animal")
    df = df.copy()
    df["act_ratio_72h"] = (df["activity_steps"] /
                           g["activity_steps"].transform(lambda s: s.rolling(18, min_periods=6).median()))
    df["act_min_ratio_24h"] = (g["act_ratio_48h"].transform(lambda s: s.rolling(6, min_periods=3).min()))
    df["temp_max_z_24h"] = g["temp_z"].transform(lambda s: s.rolling(6, min_periods=3).max())
    return df


def run(horizon_slots, feats, model_name, beta):
    herd, events = load()
    df = add_labels(build_features(herd).dropna(), horizon_slots)
    if feats != "base":
        df = extra_features(df).dropna()
    F = FEATS + (["act_ratio_72h", "act_min_ratio_24h", "temp_max_z_24h"] if feats == "extra" else [])
    X, y, groups = df[F].to_numpy(), df["y"].to_numpy(), df["animal"].to_numpy()
    cv = GroupKFold(FOLDS)
    if model_name == "gb":
        mdl = GradientBoostingClassifier(n_estimators=400, learning_rate=0.05,
                                         max_depth=3, subsample=0.8, random_state=RNG)
    else:
        mdl = RandomForestClassifier(n_estimators=500, min_samples_leaf=5,
                                     class_weight="balanced_subsample", random_state=RNG, n_jobs=-1)
    oof = np.zeros(len(df)); thrs = []
    for tr, va in cv.split(X, y, groups):
        mdl.fit(X[tr], y[tr])
        tp = mdl.predict_proba(X[tr])[:, 1]
        oof[va] = mdl.predict_proba(X[va])[:, 1]
        thrs.append(max(np.arange(0.05, 0.91, 0.05),
                        key=lambda t: fbeta_score(y[tr], tp >= t, beta=beta)))
    thr = float(np.mean(thrs))
    flags = pd.DataFrame({"model": (oof >= thr).astype(int)}, index=df.index)
    ev = event_metrics(df, flags, events)
    es = summarize_events(ev)["model"]
    fa = false_alarm_rate(df, flags)["model"]
    p = precision_score(y, oof >= thr); r = recall_score(y, oof >= thr)
    return dict(horizon=horizon_slots * 4, feats=feats, model=model_name, beta=beta, thr=round(thr, 2),
                P=round(p, 2), R=round(r, 2), F1=round(f1_score(y, oof >= thr), 2),
                AUC=round(roc_auc_score(y, oof), 3), det=f"{es['n_detected']}/7",
                early24=f"{es['n_flagged_24h_before_onset']}/7",
                lead=round(es["median_lead_vs_onset_h"], 0),
                ahead=round(es["median_days_ahead_of_farmer"], 2), FA=fa)


if __name__ == "__main__":
    rows = []
    for beta in (1, 2):
        for hs in (3, 6):
            for f in ("base", "extra"):
                for m in ("gb", "rf"):
                    rows.append(run(hs, f, m, beta))
    print(pd.DataFrame(rows).to_string(index=False))
