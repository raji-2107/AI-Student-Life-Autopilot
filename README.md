# AI Student Life Autopilot

React/Vite frontend and FastAPI backend for student tasks, notice intake, reviewable actions, and activity tracking.

## Run locally (Windows PowerShell)

Terminal 1:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Terminal 2:

```powershell
cd frontend
npm.cmd install
Copy-Item .env.example .env
npm.cmd run dev
```

Open the URL printed by Vite (normally http://localhost:5173). Create the workspace account from **Get started**, then log in to open the dashboard. Later visits use **Log in**. API docs: http://localhost:8000/docs.

## Current functionality

- Task CRUD, search/filter, status updates, dashboard counts and activity log use a local SQLite database at `backend/autopilot.sqlite3`.
- Natural language task draft parsing runs local rules; if `OPENAI_API_KEY` is set, it attempts structured OpenAI extraction and falls back to rules on error. Drafts require user review.
- PDF upload validates size/type and extracts selectable text with PyMuPDF. Optional PaddleOCR support is in `backend/requirements-ocr.txt`. Extracted content is treated as untrusted and shown for review.
- Approval requests can be stored, edited, rejected, or approved. Task approvals save tasks; Calendar and Gmail operations execute only after approval and Google OAuth.
- Google OAuth uses signed state and encrypts the local token file. Gmail fetch/dedupe/classification, approved email send, Calendar event read/create/update/delete, and Sheets tasks/approvals/profile/activity sync are implemented behind Google credentials.
- Student profile is saved locally and synchronized to Sheets when configured.
- The public landing page, account registration, login, session check, and logout are implemented. Passwords use salted PBKDF2 hashes and authenticated sessions protect workspace API routes.

## Integration status and limitations

Google APIs require a configured OAuth client, consent screen, API enablement, an authorized callback, and an account connection. Without this setup, operations use local SQLite or return a setup message. Reminders are not scheduled automatically. This starter uses one local workspace owner because its existing task, profile, and Google integration data is global; additional registrations are disabled until data is separated per account. Set a strong `AUTH_SECRET` in backend `.env` for deployments; a local secret file is generated automatically for development.

Set backend `.env` values `AUTH_SECRET`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `GOOGLE_SHEETS_ID`, `TOKEN_ENCRYPTION_KEY`, and `OAUTH_STATE_SECRET` as needed. Generate the Fernet key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. In Google Cloud, enable Gmail API, Calendar API, and Sheets API; add `http://localhost:8000/api/oauth/callback` as an authorized redirect URI. Keep secrets in backend `.env`; never put them in `frontend/.env`.

Install scanned-PDF OCR separately with `cd backend; .\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt` (PaddlePaddle adds a large dependency).

## Backend checks

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

API tests cover task CRUD/dashboard behavior, natural language date parsing, PDF extraction/validation, and approval execution. Live Google API and LLM checks require credentials and are not included.
