# API overview

Base URL: `http://localhost:8000`; interactive OpenAPI docs: `/docs`.

- `GET /health` — process health.
- `GET/POST/PATCH/DELETE /api/tasks/` — task list, create, update, and delete. Dashboard summary: `GET /api/tasks/dashboard`.
- `POST /api/manual/parse` — create a reviewable task draft from natural language. `POST /api/manual/preview` validates a structured draft.
- `POST /api/pdf/upload` — validate and extract PDF text; scanned OCR is optional. `GET /api/pdf/status` reports OCR availability.
- `GET /api/approvals/`; `POST /api/approvals/{id}/approve|reject` — review and execute allowed operations. POST approve accepts optional edited JSON in its body.
- `GET /api/oauth/status`; `GET /api/oauth/connect`; `GET /api/oauth/callback`; `DELETE /api/oauth/disconnect` — Google OAuth lifecycle.
- `GET /api/email/status`, `GET /api/email/messages?q=...`, `POST /api/email/send-approval` — authorized Gmail fetch/classification and approval-gated send drafts.
- `GET /api/calendar/status`, `GET /api/calendar/events`, `POST /api/calendar/events/approval`, `POST /api/calendar/events/{id}/update-approval`, `POST /api/calendar/events/{id}/delete-approval` — Calendar reads and approval-gated writes.
- `GET/PUT /api/profile`; `GET /api/activity`; `GET /api/integrations` — profile, activity and provider status.

When Google is not connected, local tasks and profiles remain available in SQLite. Provider-backed endpoints return setup errors rather than simulated results.
