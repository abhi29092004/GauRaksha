# Cattle Farm Backend — FastAPI

Farm records, veterinary consultation, milk-reading screening, and finance APIs.

---

## Quick Start

```bash
# 1. Create & activate virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac / Linux

# 2. Install all dependencies
pip install -r requirements.txt

# 3. Start the server
uvicorn main:socket_app --reload --port 8000

# 4. Open API docs in browser
http://localhost:8000/docs

# 5. (Optional) Seed sample data
python seed.py
```

---

## Project Structure

```
cattle-farm-backend/
├── main.py           — FastAPI app + Socket.IO setup
├── database.py       — SQLAlchemy engine + session
├── models.py         — All database table definitions
├── requirements.txt  — Python dependencies
├── seed.py           — Sample data for testing
└── routers/
    ├── health.py     — Animal records + screening endpoints
    ├── vet.py        — Module 2: AI first-aid + vet consultation
    ├── milk.py       — Milk-reading screening
    └── finance.py    — Module 4: finance
```

---

## API Endpoints

### Accounts
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/auth/csrf | Issue a browser CSRF token |
| POST | /api/auth/signup | Create a private farm and owner account |
| POST | /api/auth/signin | Start an authenticated session |
| POST | /api/auth/signout | Revoke the current session |
| GET | /api/auth/me | Read the signed-in owner's private contact details |
| PATCH | /api/auth/profile | Update owner contact and farm name |

All health, vet, milk, and finance API routes require a signed-in session.
Browser writes also require the CSRF token issued by `/api/auth/csrf`. Session
credentials are stored in an HTTP-only cookie, not browser local storage.

### Module 1 — Health
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/health/cattle | Register new animal |
| GET  | /api/health/cattle | List all cattle |
| POST | /api/health/predict | Run health risk prediction |
| GET  | /api/health/records/{id} | Health history for animal |
| GET  | /api/health/alerts | All high-risk animals |
| GET  | /api/health/dashboard-stats | Summary for dashboard |
| GET  | /api/health/recent-records | Recent screening values with animal tags |
| GET  | /api/health/mobility-model-info | Grouped validation details for the mobility model |
| POST | /api/health/mobility-predict | Mobility screening estimate from measured inputs |

### Module 2 — Vet
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/vet/first-aid | Get AI first-aid response |
| POST | /api/vet/map | Nearby OpenStreetMap listings; JSON body: `{"lat": 12.3, "lng": 76.6, "radius_km": 25}` |
| POST | /api/vet/prescription/{id} | Save prescription + auto-log expense |
| POST | /api/vet/video-room | Create a shareable Jitsi room link |
| GET  | /api/vet/consultations | List all consultations |

### Module 3 — Milk
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/milk/test | Compare measured readings with configured ranges |
| GET  | /api/milk/certificate/{id} | Download screening report (not a lab certificate) |
| GET  | /api/milk/tests | All test records |
| GET  | /api/milk/stats | Range-screening counts |

### Module 4 — Finance
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/finance/milk-sale | Record milk sale |
| POST | /api/finance/expense | Record expense |
| GET  | /api/finance/ledger | Full transaction ledger |
| GET  | /api/finance/pl-report | Monthly P&L report |
| GET  | /api/finance/animal-ranking | Per-animal profit ranking |
| GET  | /api/finance/dashboard | Finance summary |
| POST | /api/finance/buyers | Add buyer to directory |
| GET  | /api/finance/buyers | List all buyers |

### Sample data
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | /api/demo/status | Check whether this farm has the current sample dataset |
| POST | /api/demo/sample-data | Add or upgrade the synthetic dataset for the signed-in farm |

Sample data is optional, visibly labeled, and never replaces existing records.
The current dataset includes 10 cattle with related health, milk, and finance
records. Farms with the earlier four-cattle sample set can use the same action
to add the six additional animals and their records once. Sample values are for
demonstration only and must not be treated as measured animal or financial data.

---

## Socket.IO Events (Module 2 — Live Chat)

Connect to `ws://localhost:8000` with socket.io-client and an active browser
session. The server validates the session and origin and scopes event rooms to
the signed-in farm.

| Event (emit) | Payload | Description |
|---|---|---|
| `join_room` | `{room: "consult-123"}` | Join a consultation room |
| `chat_message` | `{room, sender, text, timestamp}` | Send a message |

| Event (listen) | Payload | Description |
|---|---|---|
| `chat_message` | `{sender, text, timestamp}` | Receive a message |
| `system_message` | `{text}` | System notifications |
| `consultation_update` | `{consultation_id, status}` | A saved consultation was created or updated |

---

## Environment / Integrations

- **Local guidance** — Install Ollama, then `ollama pull gemma3:4b`. The first reply can take longer while the local model loads. AI guidance may be wrong; it does not diagnose, prescribe, or replace a veterinarian.
- **Clinic search** — Uses OpenStreetMap Overpass listings after the farmer grants browser location access. A regional Overpass service is used if the primary service is unavailable. Listings can be incomplete or out of date; confirm details with the clinic.
- **Jitsi video** — Creates a public Jitsi room with an unpredictable URL. Share it directly with a veterinarian; GauRaksha does not contact a clinic or guarantee that a veterinarian will join.
  Until then the API returns an explicit insufficient-data response.
- **Mobility model** — Optional research screening estimate;
  use the training workflow below and read the model limitations before use.

## Reproducible real-data model training

From `cattle-farm-backend`, with the virtual environment active:

```powershell
python -m pip install -r requirements.txt
python ml/prepare_public_datasets.py
python ml/train_mobility_model.py
```

The preparation step writes an anonymized mobility training table to
`ml/data/`. Source animal identifiers are not included in model features or
the derived table. The training script selects among three regressors using
grouped cross-validation, reserves unseen animals for its final holdout
evaluation, compares the result with a median baseline, and writes model
metrics as JSON. The API enables estimates only when holdout MAE beats that
baseline.

The mobility source is [Production, physiological (HRV) and behavioral data
(locomotion scores) of dairy cows (Zenodo record
18462150)](https://zenodo.org/records/18462150), by Levente Kovács, CC BY 4.0.
It contains 4,467 observations from 209 animals, with expert-assigned
locomotion scores on a 1–4 scale. Current grouped holdout results: MAE 0.258 score, RMSE
0.483, R² 0.0997; median baseline MAE 0.287. This is modest performance on
data from one Hungarian farm: it is a mobility screening signal, not a general
health model or veterinary diagnosis. Validate on local farm data before
relying on the model for operational decisions.

The milk-quality route uses explicit instrument-reading thresholds; it does
not certify milk safety, purity, or regulatory compliance. Use an accredited
laboratory for decisions requiring those conclusions.

## Account privacy and deployment

Each signup creates one owner account and a separate farm. Application queries
scope cattle, health, vet, milk, finance, and buyer records to that farm;
existing unassigned records remain hidden from new accounts. There is no
website-operator account or application-level operator access. This is not
end-to-end encryption: anyone with direct server or database access can read
stored records. Protect the host, database backups, and deployment credentials.

Back up the SQLite database before deploying schema changes. The startup
migration preserves legacy records as unassigned and changes cattle tag
uniqueness to be per farm. Decide separately whether legacy records should be
archived or deliberately assigned; the application does not assign them to the
first registrant.

For production, serve the frontend and API over HTTPS, set
`COOKIE_SECURE=true`, and configure an exact `CORS_ALLOWED_ORIGINS` list for
the deployed frontend. Keep `COOKIE_SAMESITE=lax` when frontend and API are
same-site; cross-site deployments require `COOKIE_SAMESITE=none` together with
secure cookies. The browser client also requires a production `VITE_API_URL`.
Do not publish personal signup contact details as public support information.

---
uvicorn main:socket_app --reload --port 8000
## Frontend URL

Set the API URL in the frontend `.env`:
```
VITE_API_URL=http://localhost:8000
```

Set these in the backend environment:
```
CORS_ALLOWED_ORIGINS=http://localhost:5173
COOKIE_SECURE=false
COOKIE_SAMESITE=lax
OLLAMA_URL=http://localhost:11434/api/generate
OLLAMA_MODEL=gemma3:4b
```