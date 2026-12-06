# GauRaksha — Cattle Farm Management

GauRaksha is a web application for managing a cattle farm's animal records,
health screening, veterinary cases, milk-quality readings, and finances. It is
made up of a React/Vite frontend and a FastAPI backend backed by SQLAlchemy and
SQLite by default.

The project is designed for one owner account per farm. Farm records are
scoped to that farm in the API. Health and mobility outputs are screening
signals only; they are not veterinary diagnoses. Milk readings are comparisons
with configured ranges, not laboratory certification.

## Contents

- [Product goals and planning](#product-goals-and-planning)
- [Features and user workflows](#features-and-user-workflows)
- [Architecture and connections](#architecture-and-connections)
- [Technology and tools](#technology-and-tools)
- [Repository structure](#repository-structure)
- [Database and data model](#database-and-data-model)
- [Machine learning and datasets](#machine-learning-and-datasets)
- [Run locally](#run-locally)
- [API reference](#api-reference)
- [Security, limitations, and operations](#security-limitations-and-operations)
- [Tests and current repository notes](#tests-and-current-repository-notes)
- [Presentation and interview questions](#presentation-and-interview-questions)

## Product goals and planning

The product goal is to bring common farm workflows into one private workspace,
and connect their records instead of treating them as unrelated screens.
The scope currently represented in the code is:

1. **Accounts and farm boundaries:** create an owner account and farm, then
   scope farm data to the signed-in owner's `farm_id`.
2. **Animal and health records:** register cattle, record measured vital signs,
   calculate a transparent rule-based health-risk signal, and inspect history.
3. **Veterinary support:** request cautious first-aid information, search
   nearby listings, keep case history, and provide a shareable video-room link.
4. **Milk screening:** compare entered instrument readings with explicit
   reference ranges, save the result, and optionally produce a PDF report.
5. **Farm finances:** record milk sales and expenses, calculate reports, rank
   animal profitability, and maintain buyers.
6. **Cross-workflow connections:** associate health and milk records with
   cattle; associate sales with cattle, buyers, and optionally a passed milk
   test; write prescription costs to the finance ledger.
7. **Evaluation and safety:** validate user input, isolate farm data, test the
   important workflows, and clearly label synthetic data and model
   limitations.

This sequence is a useful way to explain the implementation: define the
entities and privacy boundary first, implement authenticated APIs, build each
domain workflow, connect the frontend through shared API clients, and then
validate the complete data path. `PRODUCT.md` records product scope and
privacy principles.

## Features and user workflows

### Dashboard

- Summarizes cattle count, latest health-risk categories, milk-screening
  results, and finance information.
- Shows recent records and recent milk sales.
- Offers optional synthetic sample data for trying the application. Sample
  rows are visibly labeled and the endpoint does not replace existing records.

### Health and cattle

- Register cattle with a tag, breed, age, weight, and optional farm node.
- Record temperature, heart rate, respiratory rate, measured daily milk
  volume, body-condition score, and activity level.
- Review a low/medium/high risk category, advice text, recent records, animal
  history, and high-risk alerts.
- The general health-risk calculation is currently **rule-based**, not an
  ML prediction. It adds weighted signals for unusual temperature, heart
  rate, respiratory rate, low measured milk volume, low body condition, and
  low activity.
- A separate **mobility screening** workflow uses a trained regression model
  and physiological/behavioral inputs. It is an estimate, not a diagnosis.

### Veterinary care

- Send symptom text to a locally hosted Ollama model for cautious first-aid
  information. The prompt prohibits diagnosis, prescribing, and medication
  doses. If Ollama is unavailable, the API returns generic safety guidance.
- Search veterinary listings near browser-provided coordinates using
  OpenStreetMap's Overpass API.
- Save consultation history and prescriptions. A positive medication cost is
  automatically recorded as a negative finance expense.
- Create a Jitsi Meet room URL. The application creates a link; it does not
  contact or invite a veterinarian.
- Socket.IO provides farm-scoped consultation updates and chat events.

### Milk quality screening

- Compare six user-entered readings (fat, SNF, pH, collection temperature,
  adulteration sensor, and bacteria count) with configured thresholds.
- Save the readings, verdict, and proportion of checks inside configured
  ranges; optionally generate a PDF screening report.
- The report is explicitly **not** a lab result, food-safety certification,
  or regulatory certificate.
- The previous daily milk-yield estimation feature and its API/model training
  path have been removed. The `milk_yield` field in health records remains an
  actual measured daily volume entered by a user; it is not an estimate.

### Finance

- Record milk sales, expenses, buyers, and buyer details.
- Generate a transaction ledger, monthly profit-and-loss report, dashboard
  totals, and per-animal profitability ranking.
- Milk sales store litres, price per litre, buyer, and optional cattle/test
  links. If a sale has a cattle ID but no specified test, the API can attach
  that animal's latest passed milk screening.

## Architecture and connections

```text
Browser (React + Vite)
  ├─ React Router pages: Dashboard, Health, Vet, Milk, Finance, Account
  ├─ Axios clients: authAPI, healthAPI, vetAPI, milkAPI, financeAPI, demoAPI
  ├─ Cookie credentials + CSRF header for browser writes
  └─ Socket.IO client for vet consultation/chat updates
            │ HTTP / JSON, cookies, CSRF, Socket.IO
            ▼
FastAPI + Socket.IO ASGI application (main.py)
  ├─ Authentication and farm-scoped routers
  ├─ Health rules + mobility model
  ├─ Ollama / OpenStreetMap / Jitsi integrations
  ├─ Milk screening + PDF generation
  └─ Finance reports
            │ SQLAlchemy ORM
            ▼
SQLite by default (cattle_farm.db); DATABASE_URL can override it
```

### Typical request path

1. The frontend calls `GET /api/auth/csrf`; the API sets a CSRF cookie and
   returns its token.
2. A write request is sent with the session cookie and matching
   `X-CSRF-Token` header. Axios adds the header automatically.
3. The backend validates the request origin and CSRF token. Protected routers
   resolve the HTTP-only session cookie to a user.
4. Each data query or write uses the authenticated user's `farm_id`.
5. SQLAlchemy persists the row in SQLite. The endpoint returns JSON; the page
   updates its state and may refresh related dashboard data.
6. Some veterinary actions also emit a Socket.IO event to a room scoped to
   that farm.

The server is mounted as `socket_app`, so run Uvicorn against
`main:socket_app` rather than only `main:app` when Socket.IO is needed.

## Technology and tools

| Area | Technologies used |
|---|---|
| Frontend | React 18, JavaScript/JSX, Vite, React Router |
| HTTP and state | Axios, React Context/hooks |
| Charts and icons | Recharts, Lucide React |
| Styling | CSS, Tailwind/PostCSS tooling, project CSS variables |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Persistence | SQLAlchemy ORM, SQLite by default |
| Realtime | Python Socket.IO ASGI server and `socket.io-client` |
| ML/data processing | scikit-learn, pandas, NumPy, joblib, openpyxl |
| PDF reports | ReportLab |
| Local AI | Ollama HTTP API (default model name: `gemma3:4b`) |
| External listings/video | OpenStreetMap Overpass, Jitsi Meet |
| Development/test tooling | npm scripts, Python virtual environment, pytest tests |

Pinned Python runtime dependencies are in
[`cattle-farm-backend/requirements.txt`](./cattle-farm-backend/requirements.txt);
frontend dependencies and scripts are in
[`cattle-farm-frontend/package.json`](./cattle-farm-frontend/package.json).

## Repository structure

```text
GauRaksha/
├── README.md                         # This project guide
├── PRODUCT.md                        # Product scope and privacy principles
├── cattle-farm-frontend/
│   ├── package.json                  # npm dependencies and Vite scripts
│   ├── index.html                    # Vite HTML entry
│   └── src/
│       ├── App.jsx                   # Routes and authenticated layout
│       ├── Main.jsx                  # React/browser-router bootstrap
│       ├── index.css                 # Global styles and design tokens
│       ├── assets/                   # Images and static assets
│       ├── components/Navbar.jsx     # Main application navigation
│       ├── context/AuthContext.jsx   # Session/profile state and route guards
│       ├── services/api.js           # Axios, CSRF, API clients
│       ├── services/socket.js        # Socket.IO browser connection
│       └── pages/
│           ├── AccountPage.jsx
│           ├── AuthPage.jsx
│           ├── Dashboard.jsx
│           ├── Finance.jsx
│           ├── Health.jsx
│           ├── Milk.jsx
│           └── Vet.jsx
└── cattle-farm-backend/
    ├── main.py                       # FastAPI, middleware, routers, Socket.IO
    ├── auth.py                       # Password/session helpers
    ├── database.py                   # Engine, DB dependency, SQLite migration
    ├── models.py                     # SQLAlchemy entities and relationships
    ├── requirements.txt
    ├── cattle_farm.db                # Local SQLite database (created/used here)
    ├── routers/
    │   ├── auth.py                   # Signup, signin, profile, signout, CSRF
    │   ├── demo.py                   # Optional synthetic sample data
    │   ├── finance.py                # Sales, expenses, and reports
    │   ├── health.py                 # Cattle, records, health/mobility screens
    │   ├── milk.py                   # Screening, tests, PDF reports
    │   └── vet.py                    # Guidance, map, cases, prescription, room
    ├── ml/
    │   ├── data/                     # Training input and prepared mobility CSV
    │   ├── prepare_public_datasets.py
    │   ├── train_mobility_model.py   # Active mobility model training workflow
    │   ├── mobility_model.pkl        # Runtime mobility model artifact
    │   ├── mobility_metrics.json     # Saved evaluation metrics
    │   ├── train_health_model.py     # Older/offline training code
    │   ├── train_milk_model.py       # Older/offline training code
    │   └── health_model.pkl, milk_model.pkl # Not loaded by current API routes
    └── tests/
        ├── test_auth_and_tenant_isolation.py
        ├── test_finance_and_screening.py
        ├── test_sample_data.py
        └── test_vet_guidance.py
```

The backend directory also creates/uses `certificates/` for generated PDF
reports. `venv/`, `node_modules/`, built frontend output, local databases, and
large input datasets are local runtime/development material and should not be
committed as application source.

## Database and data model

The database URL defaults to `sqlite:///./cattle_farm.db`; because this is a
relative SQLite URL, start the backend from `cattle-farm-backend` to use the
database file in that directory. Set `DATABASE_URL` to use a different
SQLAlchemy-supported database URL. The startup code creates missing tables
and runs a tenant-schema migration. The current migration explicitly supports
SQLite only; back up the database before deploying schema changes.

| Table/model | What it stores | Main relationships |
|---|---|---|
| `Farm` | Farm name and creation time | One owner account; many farm records |
| `User` | Owner profile, unique email, password hash, farm ID | One farm per user in the current signup flow |
| `AuthSession` | Hashed session token, owner, expiry | Belongs to a user |
| `Cattle` | Tag, name, breed, age, weight, farm node, farm ID | Has health, milk-test, and finance records |
| `HealthRecord` | Measured vitals, milk volume, body condition, activity, screening score/label | Belongs to cattle and a farm |
| `VetConsultation` | Symptoms, guidance, prescription, cost, status | Optional cattle link; farm-scoped |
| `MilkTest` | Six readings, verdict, range score, PDF path | Optional cattle link; may be linked from a sale |
| `FinanceRecord` | Income/expense, type, description, litres, price, buyer, links | Optional cattle and milk-test links |
| `Buyer` | Name, contact/location, type, average price | Farm-scoped directory |
| `DemoSampleSeed`, `DemoSampleExpansion` | Idempotency markers for sample data | One marker per farm |

`farm_id` is present on the farm-owned records. The API filters records by the
authenticated user's farm before reading or changing them. Older records can
remain unassigned (`farm_id` is nullable on legacy-compatible tables); they
are not automatically assigned to the first newly registered farm.

## Machine learning and datasets

### Active mobility screening model

The active trained model is separate from the general vital-sign rules:

- **Dataset:** public dairy-cow physiological and behavioral observations from
  [Zenodo record 18462150](https://zenodo.org/records/18462150), credited in
  the backend documentation as CC BY 4.0. The current prepared dataset has
  4,467 observations from 209 animals.
- **Preparation:** `ml/prepare_public_datasets.py` downloads the source
  workbook if needed, selects and cleans the required columns, converts
  animal identifiers into group IDs for split control, and writes
  `ml/data/mobility_training.csv`. Animal IDs are not prediction features.
- **Features:** lactation number, measured milk yield (kg/day), body-condition
  score, mean heart rate, RMSSD, pNN50, and LF/HF ratio.
- **Target:** expert-assigned locomotion/mobility score, 1–4.
- **Candidates:** Random Forest, Extra Trees, and HistGradientBoosting
  regressors. The best mean grouped cross-validation MAE is selected.
- **Evaluation:** a reproducible 80/20 animal-grouped holdout is kept separate
  from training; GroupKFold is used for model selection. A median
  `DummyRegressor` baseline is compared on the same holdout.
- **Deployment gate:** the API enables the model only when holdout MAE beats
  the baseline. The chosen model is then fitted on all records and saved as
  `mobility_model.pkl`; metrics and a 90th-percentile absolute-error margin
  are saved with it.
- **Current saved evaluation:** Random Forest; holdout MAE 0.258 and RMSE
  0.483 on a 1–4 score scale; R² 0.0997. Median-baseline MAE is 0.287.
  Be candid that the improvement is modest and the low R² means this signal
  does not explain most score variation. It is research screening from one
  regional dataset, not a general diagnostic model.
- **Runtime:** `/api/health/mobility-predict` receives measured features,
  loads the saved bundle at backend startup, predicts and clamps the score
  to 1–4, and returns a point estimate, approximate error range, model
  metrics, and limitation note. Restart the backend after retraining.

From `cattle-farm-backend`, with its virtual environment active:

```powershell
python -m pip install -r requirements.txt
python ml/prepare_public_datasets.py
python ml/train_mobility_model.py
```

### Other prediction/AI behavior

- **General health risk:** weighted deterministic rules in
  `routers/health.py`; the live `/api/health/predict` endpoint does not load
  `health_model.pkl`.
- **Milk quality:** configured threshold comparisons in `routers/milk.py`;
  the live endpoint does not load `milk_model.pkl`.
- **Veterinary text guidance:** Ollama is called over HTTP; this is generative
  guidance, not a trained project-specific veterinary model.
- **Legacy artifacts:** `health_model.pkl`, `milk_model.pkl`, and their older
  training scripts remain in the repository but are not loaded by the current
  route implementations. Do not describe them as the live health/milk
  screening models without first wiring and validating them.

## Run locally

### Prerequisites

- Python with support for the pinned dependencies in
  `cattle-farm-backend/requirements.txt`.
- Node.js and npm for the frontend.
- Ollama is optional; without it, veterinary guidance uses the documented
  offline safety response.

### 1. Start the backend (PowerShell)

```powershell
Set-Location 'D:\path\to\GauRaksha\cattle-farm-backend'
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn main:socket_app --reload --port 8000
```

The API is available at `http://localhost:8000`; interactive OpenAPI docs are
at `http://localhost:8000/docs`. Database tables and the tenant migration run
when the app starts.

### 2. Start the frontend in a second terminal

```powershell
Set-Location 'D:\path\to\GauRaksha\cattle-farm-frontend'
npm install
$env:VITE_API_URL = 'http://localhost:8000'
npm run dev
```

Vite normally serves the app at `http://localhost:5173`. The frontend API
client defaults to `http://localhost:8000` if `VITE_API_URL` is unset.
The backend's default allowed-origin list includes localhost ports 5173 and
3000.

### 3. Optional local integrations and sample data

- Install and start Ollama, then run `ollama pull gemma3:4b` for local
  veterinary first-aid text generation. `OLLAMA_URL` and `OLLAMA_MODEL`
  can override the defaults.
- Sign up for a private farm account, then use the dashboard's sample-data
  action to create clearly labeled synthetic records. Do not treat these as
  real animal or financial measurements.
- Clinic search needs browser location permission and internet access to
  OpenStreetMap Overpass. Jitsi rooms open on the public Jitsi service.

## API reference

All domain, demo, and finance/health/milk/vet endpoints below require the
authenticated session cookie. Browser write requests also require a valid
origin and CSRF token. The unauthenticated account bootstrap endpoints are
`GET /api/auth/csrf`, `POST /api/auth/signup`, and `POST /api/auth/signin`.

### Authentication — `/api/auth`

| Method | Path | Purpose |
|---|---|---|
| GET | `/csrf` | Set/return a CSRF token for browser requests |
| POST | `/signup` | Create one farm and its owner account |
| POST | `/signin` | Authenticate and set a session cookie |
| POST | `/signout` | Revoke session and clear cookies |
| GET | `/me` | Read current owner/farm profile |
| PATCH | `/profile` | Update owner name, phone, or farm name |

### Health — `/api/health`

| Method | Path | Purpose |
|---|---|---|
| POST | `/cattle` | Register cattle |
| GET | `/cattle` | List this farm's cattle |
| GET | `/cattle/{cattle_id}` | Read one animal |
| POST | `/predict` | Save vitals and calculate rule-based health risk |
| GET | `/model-info` | Describe the general rule-based screening |
| GET | `/records/{cattle_id}` | Read an animal's health history |
| GET | `/alerts` | Read latest high-risk records |
| GET | `/dashboard-stats` | Health totals and latest risk counts |
| GET | `/recent-records` | Read recent health records |
| GET | `/mobility-model-info` | Read mobility model status/metrics |
| POST | `/mobility-predict` | Estimate a mobility score from measured features |

### Veterinary — `/api/vet`

| Method | Path | Purpose |
|---|---|---|
| POST | `/first-aid` | Get cautious guidance and save a consultation |
| POST | `/map` | Search OpenStreetMap veterinary listings |
| POST | `/prescription/{consultation_id}` | Save prescription and optionally log medicine expense |
| GET | `/consultations` | List recent farm consultations |
| GET | `/consultations/{consultation_id}` | Read one consultation |
| POST | `/video-room` | Create a shareable Jitsi room URL |

### Milk — `/api/milk`

| Method | Path | Purpose |
|---|---|---|
| POST | `/test` | Save readings and classify against configured ranges |
| GET | `/certificate/{test_id}` | Download a generated screening PDF |
| GET | `/tests` | List this farm's screenings |
| GET | `/stats` | Read screening totals and rates |

### Finance — `/api/finance`

| Method | Path | Purpose |
|---|---|---|
| POST | `/milk-sale` | Record milk litres, price, and total income |
| POST | `/expense` | Record an expense |
| GET | `/ledger` | List transactions, with optional filters |
| GET | `/pl-report` | Calculate monthly income, expenses, and net |
| GET | `/animal-ranking` | Rank cattle by recorded net profit |
| GET | `/dashboard` | Read daily/monthly finance summary and sales |
| POST | `/buyers` | Add a buyer |
| GET | `/buyers` | List this farm's buyers |

### Sample data — `/api/demo`

| Method | Path | Purpose |
|---|---|---|
| GET | `/status` | Check whether the farm's sample set is loaded |
| POST | `/sample-data` | Add/expand synthetic records without replacing existing data |

### Socket.IO events

The browser connects to the same backend origin at `/socket.io` with the
authenticated session cookie. The server validates origin and session and
scopes rooms by farm.

| Event | Direction | Purpose |
|---|---|---|
| `join_room` | Client → server | Join a validated farm-scoped chat room |
| `chat_message` | Both | Send/receive bounded text messages |
| `system_message` | Server → client | Connection notification |
| `consultation_update` | Server → client | Notify about saved/updated cases |

## Security, limitations, and operations

- Passwords are stored as PBKDF2-SHA256 hashes with per-password random salts.
  Session tokens are random; only their SHA-256 hashes are stored server-side.
  Session cookies are HTTP-only and expire after 14 days.
- Browser write requests are protected by a double-submit CSRF token and
  origin allowlist. Axios sends credentials and adds the CSRF header.
- Protected router queries filter by `farm_id`. The intended account model is
  one owner per farm; team sharing is not implemented.
- This is not end-to-end encryption. A host/database administrator can access
  stored database contents. Secure server access and backups accordingly.
- For deployment, use HTTPS, set `COOKIE_SECURE=true`, and configure an exact
  `CORS_ALLOWED_ORIGINS`. `COOKIE_SAMESITE=none` requires secure cookies;
  same-site deployments normally use `lax`.
- Do not publish private contact details or commit `.env` files, databases,
  credentials, or real farm records.
- AI and model outputs can be wrong. Vet guidance is not diagnosis or
  prescription; mobility scores are not clinical assessments; configured milk
  ranges are not lab/safety certification.
- OpenStreetMap listings can be incomplete or stale. Jitsi room links are
  public to anyone who obtains the unpredictable URL; share them deliberately.

## Tests and current repository notes

Backend tests are in `cattle-farm-backend/tests/`. They cover account/session
and tenant isolation, health/milk screening and finance behavior, sample data,
and veterinary guidance. The repository's `requirements.txt` does not include
pytest, so install it in the backend virtual environment before running:

```powershell
Set-Location 'D:\path\to\GauRaksha\cattle-farm-backend'
python -m pip install pytest
python -m pytest tests -q
```

The frontend package currently defines `npm run dev`, `npm run build`, and
`npm run preview`; it does not define a test script.

**Known frontend build blocker in the current checkout:** `src/App.jsx`
imports `./pages/Landingpage`, but that file is absent from the current
`src/pages/` directory. Consequently, `npm run build` currently fails to
resolve that import. Restore/create the intended landing page or remove/update
the route import before expecting a production build to complete.

`cattle-farm-backend/seed.py` is an older script that posts directly to
protected APIs without establishing the current browser session/CSRF flow.
For a current demo, sign in through the app and use the dashboard's sample
data action instead.

## Presentation and interview questions

**What problem does GauRaksha solve?**  
It puts cattle records, basic health screening, veterinary case support, milk
quality checks, and farm finances into one farm-scoped application.

**How does the frontend communicate with the backend?**  
React pages call grouped Axios clients in `src/services/api.js`. Requests use
the configured API base URL, cookies, and a CSRF header for writes. Socket.IO
is used for realtime veterinary updates/chat.

**How is farm data kept separate?**  
Signup creates a farm and a user linked to it. Protected requests resolve the
user from a session cookie, then query or write records using that user's
`farm_id`. Legacy unassigned rows are not silently assigned to a new farm.

**Is health risk an ML prediction?**  
No. The live general health-risk endpoint uses explicit weighted rules. The
separate mobility screening endpoint uses the trained scikit-learn regressor.

**Why split validation by animal?**  
Observations from the same animal can be highly related. Holding out animal
groups tests whether the model transfers to unseen animals and reduces
animal-level data leakage.

**Is the mobility model highly accurate?**  
Its current holdout MAE is 0.258 on a 1–4 scale, only modestly better than a
0.287 median baseline; its R² is 0.0997. It should be described as a limited
research screening signal, not a general diagnostic.

**How is milk quality determined?**  
Six input values are compared with fixed configured thresholds. The saved
result and PDF are screening records, not laboratory or regulatory
certification.

**What external services are used?**  
Ollama for optional local text guidance, OpenStreetMap Overpass for clinic
listings, and Jitsi Meet for video-room links. The project-specific mobility
model is trained locally from its documented public dataset.

**What is a distinctive integration in the project?**  
A recorded milk sale can link to its cattle and a passed milk test, while a
saved veterinary prescription can automatically create a medicine expense.
This keeps operational, screening, and financial records connected.

**What must not be overstated in a presentation?**  
The health rules are not a diagnosis, mobility performance is limited, milk
screening is not lab certification, third-party listings can be stale, and
server/database operators can access stored records.
