"""SQLite cache and local persistence layer for the single-user application."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "autopilot.sqlite3"


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript("""
      CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT DEFAULT '',category TEXT NOT NULL,priority TEXT NOT NULL,deadline TEXT,status TEXT NOT NULL DEFAULT 'Pending',notes TEXT DEFAULT '',source TEXT DEFAULT 'manual',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY,action_type TEXT NOT NULL,source TEXT,proposed TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Pending',result TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS activities(id TEXT PRIMARY KEY,source TEXT,decision TEXT,action_type TEXT,status TEXT,details TEXT,created_at TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY CHECK(id=1),data TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS processed_emails(id TEXT PRIMARY KEY,subject TEXT,sender TEXT,received TEXT,category TEXT,snippet TEXT,processed_at TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS calendar_events(id TEXT PRIMARY KEY,summary TEXT,start TEXT,end TEXT,created_at TEXT NOT NULL);
    """)
    db.commit()
    return db


def log(db, source, decision, action_type, status, details=""):
    now = datetime.now(timezone.utc).isoformat()
    ident=__import__('uuid').uuid4().hex
    db.execute("INSERT INTO activities VALUES(?,?,?,?,?,?,?)", (ident, source, decision, action_type, status, details[:2000], now))
    import os
    if os.getenv("GOOGLE_SHEETS_ID"):
        try:
            from app.services import sheets_service
            if sheets_service.configured():sheets_service.sync_activity({"id":ident,"source":source,"decision":decision,"action_type":action_type,"status":status,"details":details[:2000],"created_at":now})
        except Exception as exc:
            db.execute("UPDATE activities SET details=? WHERE id=?",(f"{details[:1500]} | Sheets activity sync failed: {str(exc)[:300]}",ident))


def as_dict(row):
    return dict(row) if row else None


def json_value(value):
    return json.dumps(value, ensure_ascii=False, default=str)
