"""Google Sheets Tasks tab adapter. It activates only after ID and OAuth are available."""
import os
from fastapi import HTTPException
from app.services.google_auth import get_credentials
HEADERS=["id","title","description","category","priority","deadline","status","notes","source","created_at","updated_at"]
TAB_HEADERS={"Tasks":HEADERS,"Approvals":["id","action_type","source","proposed","status","result","created_at","updated_at"],"User_Profile":["id","data","updated_at"],"Activity_Logs":["id","source","decision","action_type","status","details","created_at"]}
def configured():return bool(os.getenv("GOOGLE_SHEETS_ID")) and get_credentials() is not None
def _service():
 if not os.getenv("GOOGLE_SHEETS_ID"):raise HTTPException(503,"Set GOOGLE_SHEETS_ID to enable Sheets storage.")
 creds=get_credentials()
 if not creds:raise HTTPException(503,"Connect Google OAuth to enable Sheets storage.")
 from googleapiclient.discovery import build
 return build("sheets","v4",credentials=creds,cache_discovery=False).spreadsheets()
def _ensure(service):
 sid=os.environ["GOOGLE_SHEETS_ID"]; meta=service.get(spreadsheetId=sid,fields="sheets.properties.title").execute(); names={s['properties']['title'] for s in meta.get('sheets',[])}
 if "Tasks" not in names:service.batchUpdate(spreadsheetId=sid,body={"requests":[{"addSheet":{"properties":{"title":"Tasks"}}}]}).execute(); names.add("Tasks")
 for tab in TAB_HEADERS:
  if tab not in names:service.batchUpdate(spreadsheetId=sid,body={"requests":[{"addSheet":{"properties":{"title":tab}}}]}).execute()
 for tab,headers in TAB_HEADERS.items():
  values=service.values().get(spreadsheetId=sid,range=f"'{tab}'!A1:{chr(64+len(headers))}1").execute().get("values",[])
  if not values:service.values().update(spreadsheetId=sid,range=f"'{tab}'!A1",valueInputOption="RAW",body={"values":[headers]}).execute()
 return sid
def get_tasks():
 service=_service();sid=_ensure(service); rows=service.values().get(spreadsheetId=sid,range="Tasks!A1:K").execute().get("values",[])
 return [dict(zip(HEADERS,row+([""]*(len(HEADERS)-len(row))))) for row in rows[1:]]
def upsert_task(task):
 service=_service();sid=_ensure(service); values=service.values().get(spreadsheetId=sid,range="Tasks!A1:K").execute().get("values",[]); row_num=next((i+1 for i,row in enumerate(values[1:],start=1) if row and row[0]==task['id']),None); vals=[task.get(h,"") or "" for h in HEADERS]
 if row_num:service.values().update(spreadsheetId=sid,range=f"Tasks!A{row_num}:K{row_num}",valueInputOption="RAW",body={"values":[vals]}).execute()
 else:service.values().append(spreadsheetId=sid,range="Tasks!A:K",valueInputOption="RAW",insertDataOption="INSERT_ROWS",body={"values":[vals]}).execute()
 confirmed=service.values().get(spreadsheetId=sid,range="Tasks!A:A").execute().get("values",[])
 if not any(row and row[0]==task["id"] for row in confirmed[1:]):raise RuntimeError("Sheets did not confirm the task row")
def delete_task(task_id):
 service=_service();sid=_ensure(service); rows=service.values().get(spreadsheetId=sid,range="Tasks!A1:K").execute().get("values",[]); idx=next((i for i,row in enumerate(rows[1:],start=1) if row and row[0]==task_id),None)
 if idx is not None:
  meta=service.get(spreadsheetId=sid,fields="sheets.properties(sheetId,title)").execute(); sheet_id=next(s['properties']['sheetId'] for s in meta['sheets'] if s['properties']['title']=="Tasks"); service.batchUpdate(spreadsheetId=sid,body={"requests":[{"deleteDimension":{"range":{"sheetId":sheet_id,"dimension":"ROWS","startIndex":idx,"endIndex":idx+1}}}]}).execute()
  confirmed=service.values().get(spreadsheetId=sid,range="Tasks!A:A").execute().get("values",[])
  if any(row and row[0]==task_id for row in confirmed[1:]):raise RuntimeError("Sheets did not confirm task deletion")

def _upsert(tab,record,key):
 service=_service();sid=_ensure(service); headers=TAB_HEADERS[tab]; end=chr(64+len(headers)); rows=service.values().get(spreadsheetId=sid,range=f"'{tab}'!A1:{end}").execute().get("values",[]); idx=next((i for i,row in enumerate(rows[1:],start=2) if row and row[0]==key),None); vals=[record.get(h,"") or "" for h in headers]
 if idx:service.values().update(spreadsheetId=sid,range=f"'{tab}'!A{idx}:{end}{idx}",valueInputOption="RAW",body={"values":[vals]}).execute()
 else:service.values().append(spreadsheetId=sid,range=f"'{tab}'!A:{end}",valueInputOption="RAW",insertDataOption="INSERT_ROWS",body={"values":[vals]}).execute()
 confirmed=service.values().get(spreadsheetId=sid,range=f"'{tab}'!A:A").execute().get("values",[])
 if not any(row and row[0]==key for row in confirmed[1:]):raise RuntimeError(f"Sheets did not confirm the {tab} row")
def sync_approval(record):_upsert("Approvals",record,record["id"])
def sync_profile(data):
 from datetime import datetime,timezone
 import json
 _upsert("User_Profile",{"id":"profile","data":json.dumps(data,ensure_ascii=False),"updated_at":datetime.now(timezone.utc).isoformat()},"profile")
def sync_activity(record):_upsert("Activity_Logs",record,record["id"])
