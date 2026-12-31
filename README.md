# Unmasking Fake Careers AI

A full-stack cybersecurity and ML-assisted platform designed to protect students and job seekers from fake job postings, recruitment scams, phishing links, and fraudulent offer letters.

## Architecture Overview

- **`backend/`** — FastAPI REST API, SQLAlchemy ORM (SQLite locally, PostgreSQL-ready via `.env`), JWT auth, bcrypt password hashing, HMAC-SHA-256 contact/URL deduplication, SSRF-safe URL analyzer, company/recruiter verifiers, WhatsApp/SMS message analyzer, PyMuPDF + pikepdf PDF inspector, explainable 0–100 risk engine, and Telegram alert delivery.
- **`training/`** — EMSCAD CSV preprocessing (`data_preprocessing.py`), TF-IDF + class-weighted model comparison (`compare_models.py` for LightGBM, Random Forest, XGBoost), and artifact exporter (`train_model.py`).
- **`frontend/`** — Responsive Student & Role-Protected Admin Web Dashboard (React, Vite, React Router, Axios, Recharts).
- **`chrome-extension/`** — Manifest V3 Chrome extension with debounced job extraction, Shadow DOM warning banner (risk score ≥ 60), `chrome.storage.local` caching, and desktop notifications.
- **`demo-job-site/`** — Local HTML test fixture with 1 genuine and 1 suspicious job posting for instant extension testing.
- **`telegram-bot/`** — `python-telegram-bot` service supporting `/start`, `/subscribe`, `/unsubscribe`, and `/alerts`.

---

## 1. Backend Setup & Run

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Review `backend/.env` (created with safe local defaults; see `backend/.env.example` for production/PostgreSQL configuration).

Start the FastAPI server on port `8000`:

```powershell
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Interactive API docs are available at `http://127.0.0.1:8000/docs`.

### Seed a Local Admin Account

```powershell
cd backend
.venv\Scripts\python.exe create_admin.py
```

---

## 2. ML Training Pipeline (EMSCAD Dataset)

1. Download `fake_job_postings.csv` from:
   - Kaggle: https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction
   - Official EMSCAD page: http://emscad.samos.aegean.gr/
2. Place the file at: `dataset/raw/fake_job_postings.csv`
3. Install training dependencies and train from the repository root:

```powershell
backend\.venv\Scripts\python.exe -m pip install -r training\requirements.txt
backend\.venv\Scripts\python.exe -m training.compare_models
backend\.venv\Scripts\python.exe -m training.train_model
```

This generates `lightgbm_model.pkl`, `tfidf_vectorizer.pkl`, and `model_metrics.json` inside `backend/trained_models/`. Until trained, the backend gracefully falls back to heuristic, URL, verification, and community report signals without fabricating metrics.

---

## 3. Frontend Web Dashboard Setup & Run

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

- Students can register at `/register`, log in at `/login`, and access `/dashboard`, `/scan-job`, `/message-analyzer`, `/url-checker`, `/pdf-inspector`, `/scan-history`, `/community-alerts`, `/report-scam`, `/safety-tips`, `/notifications`, and `/profile`.
- Admin users (`role === "admin"`) also see the **Admin Panel** (`/admin`, `/admin/pending-reports`, `/admin/alerts`, `/admin/model-performance`).

---

## 4. Chrome Extension Setup (`chrome-extension/`)

1. Ensure the FastAPI backend is running at `http://127.0.0.1:8000`.
2. Open Chrome and navigate to `chrome://extensions/`.
3. Enable **Developer mode** (top-right toggle).
4. Click **Load unpacked** and select the `chrome-extension/` directory.
5. To test immediately using `demo-job-site/index.html`:
   - Either serve `demo-job-site/` locally (`python -m http.server 5500` inside `demo-job-site/` and open `http://127.0.0.1:5500`), **or**
   - Open `demo-job-site/index.html` via `file:///` and enable **Allow access to file URLs** on the extension's Details page in Chrome.

---

## 5. Telegram Bot Setup (`telegram-bot/`)

1. Create a bot via `@BotFather` on Telegram and copy the bot token.
2. Create `telegram-bot/.env` from `telegram-bot/.env.example` and set:
   ```env
   TELEGRAM_BOT_TOKEN=your_bot_token_here
   API_BASE_URL=http://127.0.0.1:8000
   ```
   Also set `TELEGRAM_BOT_TOKEN` in `backend/.env` so the backend can broadcast alerts when an admin verifies a scam report.
3. Install dependencies and run the bot:
   ```powershell
   cd telegram-bot
   ..\backend\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ..\backend\.venv\Scripts\python.exe bot.py
   ```
4. Supported Telegram commands: `/start`, `/subscribe`, `/unsubscribe`, `/alerts`.

---

## 6. Running Automated Backend Tests

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -v
```
