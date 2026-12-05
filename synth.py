"""Synthetic herd simulator for ElMwal.

EVERYTHING HERE IS SIMULATED. The generator encodes assumptions (listed in README.md),
so results measure whether the METHOD works under those assumptions, not real-world accuracy.
Replace with real tag data / public datasets as soon as you have them.
"""
import numpy as np

# ----------------------------------------------------------------------------
# Herd: ear-tag readings every 4 h (like the ET-100 default), with illness events
# ----------------------------------------------------------------------------
SLOTS = 6                    # readings per day
READ_H = 24 // SLOTS         # 4 h


def make_herd(n_animals, days, seed, p_sick=0.25):
    """Simulate temperature (deg C, tag reading) and activity (steps / 4 h) per animal.

    Returns dict with arrays shaped (A, T), T = days*6, plus ground-truth event table.
    Assumptions baked in (see README): activity starts dropping before temperature rises;
    the farmer notices an illness 24-72 h after true onset.
    """
    rng = np.random.default_rng(seed)
    T = days * SLOTS
    hours = np.arange(T) * READ_H
    slot = np.arange(T) % SLOTS
    hod = (slot * READ_H) % 24

    # herd-wide weather: shifts temp readings (sun/heat) and suppresses activity
    weather = rng.normal(0, 0.5, size=days)
    w_t = np.repeat(weather, SLOTS)
    sun = np.clip(np.sin(np.pi * (hod - 6) / 14), 0, None)          # daytime only
    temp_env = (0.45 * w_t * (0.4 + sun))[None, :]

    base_temp = rng.normal(38.6, 0.25, size=(n_animals, 1))
    circ = 0.22 * np.sin(2 * np.pi * (hod - 10) / 24)[None, :]
    temp = base_temp + circ + temp_env + rng.normal(0, 0.12, size=(n_animals, T))

    base_act = rng.lognormal(np.log(600), 0.30, size=(n_animals, 1))
    day_mult = (0.55 + 0.9 * np.clip(np.sin(np.pi * (hod - 5) / 15), 0, None))[None, :]
    act_env = (1 - 0.12 * w_t)[None, :]
    act = base_act * day_mult * act_env * rng.lognormal(0, 0.18, size=(n_animals, T))

    sick = np.zeros((n_animals, T), dtype=bool)       # "in an illness window" (pre-clinical -> recovery)
    events = []
    for a in range(n_animals):
        if rng.random() > p_sick:
            continue
        n_ev = 1 + (rng.random() < 0.15)
        last_end = 10 * 24
        for _ in range(n_ev):
            lo = last_end + 24
            hi = hours[-1] - 8 * 24
            if hi <= lo:
                break
            t0 = rng.uniform(lo, hi)                   # clinical onset (hours)
            lead = rng.uniform(12, 48)                 # activity drop begins this many hours earlier
            dur = rng.uniform(4, 8) * 24
            sev = rng.uniform(0.3, 1.0)
            notice = t0 + rng.uniform(24, 72)          # when the farmer would notice (ASSUMPTION)
            rise = sev * rng.uniform(1.0, 2.0)         # peak temp rise (deg C)
            # temperature profile: ramp up 24 h from t0, hold, decay in last 24 h
            tt = hours - t0
            tp = np.clip(tt / 24, 0, 1) * np.clip((dur - tt) / 24, 0, 1) * ((tt >= 0) & (tt <= dur))
            # small pre-clinical temp creep
            pre = np.clip((tt + lead) / lead, 0, 1) * (tt < 0) * 0.15 * sev
            temp[a] += rise * tp + pre
            # activity profile: starts at t0-lead, deepens until t0+24, recovers at the end
            ta = hours - (t0 - lead)
            ap = np.clip(ta / (lead + 24), 0, 1) * np.clip((dur - tt) / 36, 0, 1) * ((ta >= 0) & (tt <= dur))
            act[a] *= 1 - (0.15 + 0.5 * sev) * ap
            win = (hours >= t0 - lead) & (hours <= t0 + dur)
            sick[a] |= win
            events.append(dict(animal=a, t0=t0, pre_start=t0 - lead, end=t0 + dur, notice=notice, severity=sev,
                               rise=rise))
            last_end = t0 + dur
    act = np.clip(act, 0, None)
    return dict(temp=temp, act=act, sick=sick, hours=hours, slot=slot, events=events,
                n_animals=n_animals, T=T, days=days)