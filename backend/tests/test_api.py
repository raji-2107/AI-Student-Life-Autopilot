import tempfile
import pymupdf as fitz
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.services import store

def signed_in_client(monkeypatch,folder):
    monkeypatch.setattr(store,"DB_PATH",Path(folder)/"test.sqlite3")
    client=TestClient(app)
    result=client.post("/api/auth/register",json={"name":"Riya Student","email":"riya@example.edu","password":"securepass123","department":"Biology","college":"North College"})
    assert result.status_code==200,result.text
    login=client.post("/api/auth/login",json={"email":"riya@example.edu","password":"securepass123"})
    assert login.status_code==200,login.text
    client.headers.update({"Authorization":f"Bearer {login.json()['access_token']}"})
    return client

def test_auth_registration_login_protection_and_logout(monkeypatch):
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setattr(store,"DB_PATH",Path(folder)/"test.sqlite3")
        anon=TestClient(app)
        assert anon.get("/api/tasks/").status_code==401
        assert anon.post("/api/oauth/connect").status_code==401
        created=anon.post("/api/auth/register",json={"name":"Riya Student","email":"riya@example.edu","password":"securepass123","department":"Biology","college":"North College"})
        assert created.status_code==200
        assert created.json()["registered"] is True
        assert "password" not in created.json()
        assert anon.post("/api/auth/register",json={"name":"Other Student","email":"other@example.edu","password":"securepass123","department":"Biology","college":"North College"}).status_code==409
        assert anon.post("/api/auth/login",json={"email":"riya@example.edu","password":"wrongpass123"}).status_code==401
        by_name=anon.post("/api/auth/login",json={"email":"riya student","password":"securepass123"})
        assert by_name.status_code==200
        logged=anon.post("/api/auth/login",json={"email":"riya@example.edu","password":"securepass123","remember_me":True})
        assert logged.status_code==200
        anon.headers.update({"Authorization":f"Bearer {logged.json()['access_token']}"})
        assert anon.get("/api/auth/me").json()["user"]["email"]=="riya@example.edu"
        assert anon.post("/api/auth/logout").status_code==200
        assert anon.get("/api/auth/me").status_code==401

def test_task_lifecycle_and_dashboard(monkeypatch):
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setattr(store,"DB_PATH",Path(folder)/"test.sqlite3")
        client=signed_in_client(monkeypatch,folder)
        created=client.post("/api/tasks/",json={"title":"Submit lab","category":"College","priority":"High","deadline":"2030-01-20"})
        assert created.status_code==200
        ident=created.json()["id"]
        assert client.get("/api/tasks/dashboard").json()["total"]==1
        assert client.patch(f"/api/tasks/{ident}",json={"status":"Completed"}).json()["status"]=="Completed"
        assert client.delete(f"/api/tasks/{ident}").json()["deleted"] is True

def test_manual_parser_and_pdf_validation(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    with tempfile.TemporaryDirectory() as folder:
        client=signed_in_client(monkeypatch,folder)
        draft=client.post("/api/manual/parse",json={"text":"Prepare Java interview questions before 2030-12-15"})
        assert draft.status_code==200
        assert draft.json()["task"]["category"]=="Placement"
        assert draft.json()["task"]["deadline"]=="2030-12-15"
        invalid=client.post("/api/pdf/upload",files={"file":("bad.pdf",b"not a PDF","application/pdf")})
        assert invalid.status_code==400

def test_pdf_text_extraction_and_approval_execution(monkeypatch):
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setattr(store,"DB_PATH",Path(folder)/"test.sqlite3")
        client=signed_in_client(monkeypatch,folder)
        doc=fitz.open(); page=doc.new_page(); page.insert_text((72,72),"Assignment submission deadline 2030-06-10"); payload=doc.tobytes(); doc.close()
        extracted=client.post("/api/pdf/upload",files={"file":("notice.pdf",payload,"application/pdf")})
        assert extracted.status_code==200
        assert "Assignment submission" in extracted.json()["text"]
        approval=client.post("/api/approvals/",json={"action_type":"task.create","source":"test.pdf","proposed":{"title":"Review notice","category":"College","priority":"Normal"}})
        assert approval.status_code==200
        decision=client.post(f"/api/approvals/{approval.json()['id']}/approve")
        assert decision.json()["executed"] is True
        assert client.get("/api/tasks/").json()["items"][0]["title"]=="Review notice"

def test_oauth_state_and_status_routes_are_available(monkeypatch):
    with tempfile.TemporaryDirectory() as folder:
      client=signed_in_client(monkeypatch,folder)
      status=client.get("/api/oauth/status")
      assert status.status_code==200
      assert "configured" in status.json()
      assert client.get("/api/pdf/status").json()["text_extractor"]=="PyMuPDF"

def test_rejection_never_executes_and_duplicate_approval_is_blocked(monkeypatch):
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setattr(store,"DB_PATH",Path(folder)/"test.sqlite3")
        client=signed_in_client(monkeypatch,folder)
        request=client.post("/api/approvals/",json={"action_type":"task.create","proposed":{"title":"Must not save","category":"Personal"}}).json()
        rejected=client.post(f"/api/approvals/{request['id']}/reject")
        assert rejected.json()["executed"] is False
        assert client.get("/api/tasks/").json()["items"]==[]
        assert client.post(f"/api/approvals/{request['id']}/approve").status_code==409

def test_calendar_and_email_actions_wait_for_approval_and_report_missing_connection(monkeypatch):
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setattr(store,"DB_PATH",Path(folder)/"test.sqlite3")
        client=signed_in_client(monkeypatch,folder)
        event=client.post("/api/calendar/events",json={"summary":"Study group","start":"2030-01-02T16:00","end":"2030-01-02T17:00","time_zone":"UTC"})
        assert event.status_code==200 and event.json()["status"]=="Pending"
        result=client.post(f"/api/approvals/{event.json()['id']}/approve")
        assert result.status_code==200 and result.json()["executed"] is False
        assert result.json()["status"]=="Approved"
