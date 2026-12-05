# Pitch — 5 minutes (outline)

## 0:00–0:45 — Problem
"`[FARMER NAME]` in `[WILAYA]` has `[N]` cows. He finds a sick cow with his
eyes, at milking — so by definition he's 1–3 days late. `[QUOTE from call:
"…"]`. One late case: 15–25 k DZD of vet bills, discarded milk and lost
production. And sometimes the cow."

## 0:45–1:30 — Evidence (what changed our minds)
- 3+ conversations, `[name]` says `[quote]`.
- The thermometer-rule math: even the *best* fever threshold flags 1.4 days
  after onset and cries wolf 12× per 100 cow-days — so farmers turn alerts off.
- The activity-only rule finds illness 5 days early — and cries wolf 120×.
  A rule can't do this job. That's the gap.

## 1:30–3:30 — Live AI demo
PC runs the simulator server (`python src/server.py`). Open the app — browser
on the laptop or the phone at `http://<PC-IP>:8000`, no install. Alerts tab:
readings stream over WebSocket in real time — the real model scores each one,
the hero counter ticks, a High Risk card appears for a cow **before** clinical
onset, with temp and activity vs her own baseline. Tap **Review & Decide** →
acknowledge (human in the loop). Herd tab: the live card grid. AI Proof tab:
F1 0.67 vs 0.51, half the false alarms, 2.1 days ahead of the farmer vs 1.4,
and stage 1 on real cows (leave-one-cow-out 0.62 vs 0.59 centroid baseline).

## 3:30–4:15 — Business model & pricing
- `[ ]` DZD/cow/month. 100 cows ≈ `[ ]` DZD/yr vs ~`[ ]` DZD/yr of episodes.
- Sold through the cooperative + vets; WhatsApp delivers the alert — no new
  habit. Pilot signed with `[NAME]`.

## 4:15–4:45 — Go-to-market & ask
- Month 1: pilot (free). Month 3: 10 farms via `[COOP NAME]`. Then the other
  milk basins, then Maghreb — same alerts, same tags, local language layer.
- We're looking for `[ASK: intro to cooperative X / first paid pilot / …]`.

## 4:45–5:00 — The one line
"Your cow tells you she's sick before your eyes can. We translate."

---

Backup: record the demo with OBS/Windows capture **now** in case the venue
internet fails (the rules ask for a recorded fallback).
