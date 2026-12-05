# ElMwal 🐄 — early illness detection for dairy cows from ear-tag data

**Kodikos 3.0 — Wildcard track (Agri-Tech for dairy operations)**

Dairy farmers spot sick cows by eye at milking. By the time fever or off-feed
behaviour is visible, the illness has already cost milk, treatment is costlier,
and some cows never recover production. Commercial ear tags already measure body
temperature and movement every few hours — but the farmer gets raw numbers, not
decisions.

**ElMwal turns ear-tag readings into a trust-worthy early alert**: a Random
Forest trained on each cow's own temperature and activity history flags illness
12 h ahead, with ~2× fewer false alarms than the fever-threshold rule farmers
use today. Every alert lands before the next milking, and a human decides every
action.

> ⚠️ **All herd data is SIMULATED** (`generate_data.py` / `synth.py`). The
> simulation encodes explicit assumptions (listed below) so the numbers measure
> whether the *method* works under those assumptions, not real-world accuracy.
> The movement module is validated on a **real** public dataset. A pilot farm's
> real data drops into the same pipeline as soon as it exists.

---

## 1. Quick start (3 commands)

```bash
pip install -r requirements.txt      # 1. python deps

python generate_data.py              # 2. regenerate the simulated tag data
python src/model.py                  # 3. train + evaluate -> results/

python src/real_movement.py          # optional: stage-1 validation on REAL cows

# the live demo (server + farmer app in one):
python src/server.py --tick 1.5      # -> open http://localhost:8000 (any browser)
                                     #    phone: http://<PC-IP>:8000 (same Wi-Fi)

# native app variant (Expo Go):
cd mobile && npm install && npx expo start
```

Everything is reproducible from these commands — no pre-baked demo outputs.

## 2. Architecture

```
                 ┌─────────────────────── TRAINING (offline) ───────────────────────┐
                 │  generate_data.py ──► data/ (simulated tags, 20 cows × 21 days)  │
                 │        │                                                          │
                 │        ▼                                                          │
                 │  src/model.py                                                     │
                 │    ├─ animal_features()  22 causal features per reading          │
                 │    ├─ baselines          temp / activity / OR rules (tuned)      │
                 │    ├─ RandomForest       500 trees, GroupKFold by animal         │
                 │    └─ results/           metrics.json · oof_flags.csv · model.joblib
                 └──────────────────────────────┬───────────────────────────────────┘
                                                │ model artifact
                 ┌──────────────────────────────▼─────── LIVE (demo = production path) ─┐
                 │  src/server.py  (FastAPI + WebSocket)                                 │
                 │    simulator (fresh herd per restart) ──► src/live.py                 │
                 │    reading ─► append to cow's history ─► animal_features() ─►         │
                 │    RandomForest ─► risk ─► ALERT / watch / ok ─► WebSocket            │
                 └──────────────────────────────┬────────────────────────────────────────┘
                                                │ ws://…:8000/ws
                 ┌──────────────────────────────▼─────────────────────────────────┐
                 │  web/index.html    farmer app (mobile-first, 3 tabs)           │
                 │  mobile/           same app as native React Native/Expo        │
                 └────────────────────────────────────────────────────────────────┘
```

In production only the transport changes: the tag gateway (BLE at the milking
parlor) replaces the simulator, and the alert goes to WhatsApp/SMS. The scoring
path is identical.

### Modules (separation of concerns)

| file | responsibility |
|---|---|
| `synth.py` | the simulation model + all assumptions (one place) |
| `generate_data.py` | writes the simulated datasets to `data/` |
| `src/model.py` | features, baselines, training, evaluation, plots |
| `src/live.py` | inference-only pipeline (state = each cow's history) |
| `src/server.py` | transport: FastAPI + WebSocket, loads the model artifact |
| `src/export_app_data.py` | packs results into `mobile/assets/app_data.json` |
| `src/real_movement.py` | stage-1 validation on the real public dataset |
| `web/index.html` | farmer app (mobile-first web) |
| `mobile/` | farmer app (native, Expo) — same design, same live feed |

`animal_features()` is the single source of truth for feature computation —
training and live inference call the same function, so there is no train/serve
skew. The model travels as a joblib artifact containing the estimator, the
feature list and the calibrated thresholds — swapping the model means
retraining, nothing else changes.

## 3. Data

### Simulated herd (the engine fuel)

20 cows × 21 days, readings every 4 h (`data/herd_long.csv`), 7 ground-truth
illness events (`data/events.csv`). Per reading: body temperature (°C), activity
(steps/4 h), time-of-day — the `sick` column is ground truth and is **never**
shown to the model.

Assumptions encoded in `synth.py` (stated honestly everywhere):
1. tags read temp ±0.12 °C noise and activity (lognormal σ≈0.18), every 4 h —
   like current commercial tags;
2. illness: activity starts dropping **12–48 h before** clinical onset,
   temperature ramps up over ~24 h after onset, severity varies;
3. the farmer notices illness **24–72 h after** true onset — that is the
   baseline we beat;
4. no public dataset pairs continuous temperature with illness ground truth,
   which is why this simulator exists.

### Real dataset (the proof) — `data/real_collar/`

Morales-Vargas et al., *"A dataset for detecting walking, grazing, and resting
behaviors in free-grazing cattle using IoT collar IMU signals"*, Front. Vet. Sci.
2025, doi:10.3389/fvets.2025.1630083 — 10 real dairy cows, 441 labeled events,
10 Hz collar IMU (cloned from github.com/WASP-lab/db-cow-walking).

## 4. Features (22, causal, per animal)

All features use **only past/present values** and are computed **against the
cow's own 3-day baseline**, never the herd's:

- temperature (8): raw, z vs own baseline, 24 h rolling mean/std, z vs last
  48 h, 12 h slope, diff vs 24 h ago, max z over 24 h;
- activity (11): steps ÷ own recent median over 12/24/48/72 h windows, min
  ratio over 24 h, z vs baseline, z vs last 48 h, rolling mean, 12 h slope,
  ratio vs 24 h ago;
- combined (1): `cross_z` = temp z − activity z (fever + lethargy together);
- time (2): hour-of-day as sin/cos.

Stage 1 (movement) uses the same recipe at 25/10 Hz on raw accelerometer
windows: magnitude statistics, spectral bands, jerk, zero-crossings.

## 5. Models

**Stage 2 — illness detector (the product).** Random Forest, 500 trees,
class-weighted, 12 h horizon label ("sick at some point in the next 12 h").
Thresholds: ALERT ≥ 0.48, watch ≥ 0.34 (calibrated on a full replay to match
the out-of-fold false-alarm rate). AUC 0.81.

**Stage 1 — movement classifier (the real-data proof).** Linear SVM on the
real Chilean dataset, leave-one-cow-out (the model only predicts cows it never
saw): macro F1 **0.62** vs 0.59 nearest-centroid, 0.12 majority. The paper's
random-split protocol scores 0.77 (they report 0.96) — random splits mix the
same cow across train/test and inflate the score; we report the strict number.
Per class: grazing 0.93, resting 0.84, walking 0.62, misc 0.48.

**Baselines (the rules the AI must beat).** temp rule (fever threshold),
activity rule, OR rule — thresholds tuned on training folds only, same
protocol as the model.

## 6. Evaluation & results (out-of-fold, GroupKFold by animal)

| method | precision | recall | F1 | false alarms /100 cow-days | events | median ahead of farmer |
|---|---|---|---|---|---|---|
| temp rule | 0.71 | 0.40 | 0.51 | 11.8 | 7/7 | 1.4 d |
| activity rule | 0.17 | 0.32 | 0.22 | 119.3 | 7/7 | 5.2 d |
| OR rule | 0.72 | 0.40 | 0.51 | 11.5 | 7/7 | 1.8 d |
| **ElMwal (random forest)** | **0.88** | **0.55** | **0.67** | **5.3** | 6/7 | **2.1 d** |

The activity rule finds illness earliest and is unusable (farmers mute noisy
alerts — the false-alarm column *is* the product). The temp rule is too late.
The model reaches the part of the frontier no rule can: best F1, half the
false alarms of the temp rule, ~15 h more lead, and it fires **before clinical
onset** on the 2 most severe events (`results/timeline_demo.png`).

All metrics live in `results/metrics.json`; per-reading out-of-fold predictions
in `results/oof_flags.csv`.

## 7. Live pipeline (the demo)

`src/server.py` simulates a **fresh herd on every restart** (new seed) and
scores every reading with the real trained model. Nothing in the demo is
pre-baked. Latency per reading: milliseconds (pandas rolling + tree scoring);
cost: zero (CPU, no external service).

**HTTP endpoints**

| route | purpose |
|---|---|
| `GET /` | the farmer app (web/index.html) |
| `GET /api/meta` | sizes, tick, thresholds, ground-truth events |
| `GET /api/snapshot` | current state of every cow |
| `POST /api/restart` | new herd, new seed, reset the clock |
| `POST /api/decide?animal=N` | farmer acknowledges an alert (human in the loop) |
| `GET /api/evidence` | metrics.json + stage-1 numbers for the AI Proof tab |

**WebSocket `/ws` message types**

| type | payload | meaning |
|---|---|---|
| `hello` | `n_animals, total_hours, thresholds, running` | handshake on connect |
| `reading` | `animal, hours, temp, dtemp, act, dact, risk, tier` | one scored reading (dtemp/dact = deltas vs her own baseline) |
| `alert` | `animal, hours, temp, risk` | new ALERT episode (deduplicated; ack keeps her quiet) |
| `clock` | `hours, readings, alerts` | tick summary (progress bar) |
| `done` | `alerts, events` | run finished — the app shows the scoreboard vs ground truth |

**Farmer app tabs** (web + native, same design system — deep teal `#003441`):
- **Alerts** — hero triage counter, filter chips with live counts, priority
  alert cards (temp + delta, activity %, why-line, Review & Decide → ack);
- **Herd** — live card grid per cow (heat, steps, risk bar) → tap for detail
  charts (temp/activity/risk vs the illness window, rule flags vs model flags);
- **AI Proof** — the evidence tables above + stage-1 real-cow validation.

The web app runs in any browser; the native app (Expo) auto-detects the PC's
address from the dev server. Both also offer an **offline replay** of the
bundled out-of-fold data when no server is reachable.

## 8. Repository layout

```
generate_data.py / synth.py   simulated data generator + assumptions
src/model.py                  features, baselines, training, evaluation, plots
src/live.py                   inference pipeline (production scoring path)
src/server.py                 live simulator server (FastAPI + WebSocket)
src/real_movement.py          stage-1 validation on real cows (leave-one-cow-out)
src/experiments.py            model-selection sweep log (horizon × model × threshold)
src/export_app_data.py        packs results into mobile/assets/app_data.json
web/index.html                farmer app (mobile-first web)
mobile/                       farmer app (native React Native/Expo)
data/                         simulated data + real_collar/ (public dataset)
results/                      all outputs (metrics, predictions, model, plots)
docs/                         problem form, evidence pack, pitch outline
```

## 9. AI tools disclosure

Built with **Claude Code** (Anthropic) for code generation, debugging and
iteration. All modeling decisions (features, evaluation protocol, thresholds,
baseline fairness) were reviewed and verified by the team. The simulation
design and its assumptions are ours.

## 10. Core references

1. Morales-Vargas et al., Front. Vet. Sci. 2025 — doi:10.3389/fvets.2025.1630083 ·
   dataset: https://github.com/WASP-lab/db-cow-walking
2. scikit-learn (RandomForestClassifier, GroupKFold) · FastAPI/WebSocket ·
   React Native/Expo · Streamlit
3. Evaluation protocol per the hackathon rule: *"show accuracy next to a
   simple-rules baseline; if a rule can do the job, the AI score drops."*

---

*ElMwal — "المال" gets healthy, the farm keeps it.*
