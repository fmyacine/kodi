# ElMwal — Product Summary & Evidence Pack

One page per scoring line. Replace every `[BRACKET]` with real names, dates
and quotes before submission. No invented quotes — judges may phone prospects.

---

## 1. Problem & Customer Evidence (signed form + conversation log)

| # | name / role | date | key quote | what changed because of it |
|---|---|---|---|---|
| 1 | `[NAME, owner, dairy farm, wilaya]` | `[ ]` | `[verbatim quote]` | `[e.g. "we added the mortality-risk line to the cost math"]` |
| 2 | `[NAME, vet]` | `[ ]` | `[verbatim]` | `[ ]` |
| 3 | `[NAME, cooperative manager]` | `[ ]` | `[verbatim]` | `[ ]` |
| 4 | `[ ]` | `[ ]` | `[ ]` | `[ ]` |
| 5 | `[ ]` | `[ ]` | `[ ]` | `[ ]` |

Commitment signals: `[e.g. farm X agreed to pilot next month / shared a
veterinary-cost record (anonymized)]`

## 2. Value, Offer & Pricing (one-pager)

**What they get**: an alert on their phone, before the next milking, naming the
cow and why it's flagged ("temp +0.9°C, activity −38% vs her usual").
Two tiers: ALERT (call vet) / WATCH (check at milking). The farmer app is
mobile-first (works in any browser, no install; native Expo variant included)
with three tabs: Alerts (priority list, filter chips, Review & Decide with
human acknowledgement), Herd (live card grid per cow: heat, steps, risk),
AI Proof (model-vs-rules evidence). Backstage: a Streamlit data-science
dashboard.

**Why it's worth more than it costs** (per 100 cows, per year):
- cost per episode avoided ≈ 15–25 k DZD (+ mortality risk on late cases),
- price: `[ ]` DZD/cow/month (to set after first call; starting point 70 DZD/cow/month
  ≈ 84 k DZD/yr per 100 cows vs ~600 k DZD/yr of episode cost at 30 cases),
- alternative: keep the thermometer rule (1.4 d late, 12 false alarms/100 cow-days)
  or buy EU tag platforms at `[ ]`× the price with no local support.

## 3. Market & Competitive Position (size + alternatives)

Bottom-up: Algeria ≈ 1.0–1.2 M dairy cows (verify with MADR stats). Beachhead:
farms ≥ 30 cows in `[WILAYA]` ≈ `[N]` farms ≈ `[N]` cows × price = `[ ]` DZD/yr
SOM; then the 4 main milk basins.

| alternative | price | what's missing |
|---|---|---|
| eyes + thermometer | free | 1–3 days late, nothing recorded |
| spreadsheet fever rule | free | 12 false alarms/100 cow-days → alerts ignored |
| CowManager / SenseTime / Moocall | $$$, EU pricing | no local support, no Darija, no BI for the owner |
| **ElMwal** | `[ ]` DZD/cow/mo | early + few false alarms + owner dashboard |

## 4. Go-to-Market & Pitch (channel plan + real action)

Channel: dairy cooperatives (they already visit farms weekly) + vets as
referrers; WhatsApp delivers the alert, so no new habit to learn.

Rollout: week 1–2: pilot on farm `[X]` (free, 30 days) → week 3–6: cooperative
presents results to its members → 10 farms by month 3.

One real action done during the sprint: `[screenshot of a WhatsApp/email
message to a named prospect + what came back]`

## 5. Business Model & Growth (one-pager)

SaaS per cow per month, billed per farm. Cost to serve ≈ hosting + SIM/data if
tags need a gateway (assumption: tags sync at milking via farm Wi-Fi or BLE
gateway). Expansion: same buyer more cows → more farms via coop → new species
→ Maghreb. Retention: the alert becomes part of the milking routine; switching
cost is retraining the vet's eye.

## 6. Feasibility: Lean + Legal (stack + legal map)

Stack: Python + scikit-learn model, FastAPI/WebSocket live server, React
Native (Expo) farmer app, Streamlit backstage dashboard, WhatsApp alerts;
everything runs on one small server (or a laptop at pilot). Build vs buy:
model built on open-source; tags bought off-the-shelf (we are not a hardware
company). Legal: animal data only → Law 18-07 triggered only if staff phone
numbers are stored → consent + minimization + local hosting (verify JORADP);
human approves every action; no medical claims.

## 7. Positioning & Messaging (audience test note)

Hook: **"Your cow tells you she's sick before your eyes can."** Voice: plain,
farm-level, Darija/French. Audience test: `[who saw the message + one reaction]`.
Promo assets: `[links to post/video/banner]`

## 8. AI results table (synthetic data, out-of-fold, GroupKFold by animal)

Label: ill within the next 12 h. 20 cows × 21 days, readings every 4 h, 7 true
events. Rules and model threshold both tuned on train folds only.

| method | P | R | F1 | AUC | false alarms /100 cow-days | detected | median ahead of farmer |
|---|---|---|---|---|---|---|---|
| temp rule | 0.71 | 0.40 | 0.51 | – | 11.8 | 7/7 | 1.4 d |
| activity rule | 0.17 | 0.32 | 0.22 | – | 119.3 | 7/7 | 5.2 d |
| OR rule | 0.72 | 0.40 | 0.51 | – | 11.5 | 7/7 | 1.8 d |
| **ElMwal** | **0.88** | **0.55** | **0.67** | **0.81** | **5.3** | 6/7 | **2.1 d** |

What the AI catches that the rule misses: on the 2 most severe events the model
fires **before clinical onset** (12–24 h), while the temp rule fires ~17 h
*after*. Reproduce: `python src/model.py` → `results/metrics.json`.

### Stage-1 validation on REAL cows (public dataset, leave-one-cow-out)

Chile — 10 dairy cows, 10 Hz collar IMU (Front. Vet. Sci. 2025,
doi:10.3389/fvets.2025.1630083): macro F1 **0.62** vs majority 0.12 and
centroid 0.59. The model is only scored on cows it never saw. Random-split
protocols score higher (we reproduce 0.77; the paper claims 0.96) because
they mix the same cow across train and test — we report the strict number.
Cross-cow generalization is the hard part of activity recognition → that is
why stage 2 uses per-animal baselines. The same per-animal design makes the
pipeline breed-agnostic: it learns each cow's own normal, so it works on any
Algerian herd. Reproduce: `python src/real_movement.py`.

## 9. Mentor log

| time | mentor | advice | what we changed |
|---|---|---|---|
| `[ ]` | `[ ]` | `[ ]` | `[ ]` |
| `[ ]` | `[ ]` | `[ ]` | `[ ]` |
