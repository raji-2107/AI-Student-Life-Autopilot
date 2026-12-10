# Architecture

The React/Vite client in `frontend/` calls the FastAPI REST API in `backend/`. The API validates request payloads, stores operational data in SQLite, and can synchronize tasks, approvals, profile data, and activity logs to Google Sheets after OAuth and a spreadsheet ID are configured.

PDF notices are size/type checked, passed through PyMuPDF, optionally OCRed with PaddleOCR, and treated as untrusted input. OpenAI extraction is optional, schema validated, and produces drafts requiring student review.

Gmail and Calendar clients use Google OAuth credentials encrypted at rest. Sending emails and creating/updating/deleting Calendar events are routed through explicit approval records. API provider responses are recorded to approvals or activity logs.

This is currently a single-user local application. It has no application login, multi-user separation, or production authorization layer. Provider-backed flows require external credentials and have not been live-tested in this workspace.
