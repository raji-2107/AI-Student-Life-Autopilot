# Backend

FastAPI API for local student task management.

From the repository root on Windows PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API docs are at `http://localhost:8000/docs`. Task, profile, approval, and activity data are persisted in `autopilot.sqlite3` in this directory. PDF text extraction uses PyMuPDF; optional PaddleOCR is in `requirements-ocr.txt`. Optional LLM parsing uses `OPENAI_API_KEY` and `OPENAI_MODEL`.

Google OAuth, Gmail fetch/send, Calendar read/event creation, and Sheets synchronization are implemented but require Google Cloud OAuth credentials and account consent. Set the backend environment values listed in the root README. Google OAuth tokens are stored encrypted in `.google_token.enc`. Sheets synchronization uses Tasks, Approvals, User_Profile, and Activity_Logs tabs. OCR requires `requirements-ocr.txt`.

To generate a token encryption key, run `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and place the output in `TOKEN_ENCRYPTION_KEY`. Set `OAUTH_STATE_SECRET` to a separate long random secret. Add `http://localhost:8000/api/oauth/callback` to the Google OAuth client's authorized redirect URIs and set `GOOGLE_SHEETS_ID` for Sheets sync.

There is no app login or per-user data isolation. Run this as a single-user local app only.

Run the backend tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest
```
