"""Explicit localhost-only model listing probes and local call scheduling."""
import json
from http.client import HTTPConnection
from datetime import datetime,UTC,timedelta
from time import monotonic
from app.services.personal.calendar_service import CalendarService

ENDPOINTS={"ollama":(11434,"/api/tags","models","name"),"lm_studio":(1234,"/v1/models","data","id"),"llama_cpp":(8080,"/v1/models","data","id")}

def read_models(port,path):
    conn=HTTPConnection("127.0.0.1",port,timeout=2)
    try:
        conn.request("GET",path,headers={"Accept":"application/json","Connection":"close"})
        response=conn.getresponse()
        if response.status!=200:raise ValueError("Non-success response")
        data=response.read(262145)
        if len(data)>262144:raise ValueError("Response too large")
        return json.loads(data)
    finally:conn.close()

def model_readiness(provider,expected):
    if provider not in ENDPOINTS or not isinstance(expected,str) or not expected.strip() or len(expected)>160:
        raise ValueError("Select a supported local server and expected model")
    expected=expected.strip()
    port,path,key,field=ENDPOINTS[provider]
    start=monotonic()
    try:
        data=read_models(port,path)
        items=data[key]
        if not isinstance(items,list) or len(items)>1000:raise ValueError("Invalid model list")
        names={r[field] for r in items if isinstance(r,dict) and isinstance(r.get(field),str) and len(r[field])<=160}
        listed=expected in names or (provider=="ollama" and expected+":latest" in names)
        status="model_listed" if listed else "model_not_listed"
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError):
        status="unavailable_or_invalid_response"
        listed=False
    except Exception:
        status="unavailable_or_invalid_response"
        listed=False
    return {"provider":provider,"expected_model":expected,"status":status,"model_listed":listed,
        "duration_ms":round((monotonic()-start)*1000,2),"inference_verified":False,"credentials_sent":False}

def schedule_call(label,start_at,minutes):
    if not isinstance(label,str) or not label.strip() or len(label)>200 or type(minutes) is not int or not 5<=minutes<=120:
        raise ValueError("Enter a call label and 5 to 120 minutes")
    start=CalendarService._date(start_at)
    if start<=datetime.now(UTC):raise ValueError("Choose a future time")
    end=start+timedelta(minutes=minutes)
    result=CalendarService().save("Call: "+label.strip(),start.isoformat(),end.isoformat())
    return {**result,"call_started":False,"external_invitation_sent":False,"scope":"Local calendar event only; no automatic call or external notification."}


def schedule_call_alert(label,start_at):
    from app.services.reminders.reminder_service import ReminderService
    if not isinstance(label,str) or not label.strip() or len(label)>200:
        raise ValueError("Enter a call label")
    start=CalendarService._date(start_at)
    if start<=datetime.now(UTC):raise ValueError("Choose a future time")
    result=ReminderService().create("Call: "+label.strip(),start.isoformat())
    if result.get("success") is not True:raise ValueError("Local reminder could not be saved")
    return {"reminder":result["reminder"],"call_started":False,"external_invitation_sent":False,
            "scope":"Local inbox delivery on the existing reminder due check; no automatic call."}
