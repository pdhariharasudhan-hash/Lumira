"""Explicit local laptop device bridge: read-only metrics and an in-app indicator.
No LAN scan, arbitrary endpoints, physical actuators, camera or microphone access.
"""
from __future__ import annotations
import hmac
import http.client
from http.server import BaseHTTPRequestHandler,HTTPServer
import json
import secrets
from threading import RLock,Thread
from uuid import uuid4
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.devices.device_gateway_service import DeviceGatewayService

class LaptopBridge:
    _lock=RLock()
    @staticmethod
    def sample():
        snap=ResourceBudgetService().snapshot()
        memory=snap["memory"]
        value=memory.get("used_percent")
        if type(value) not in (int,float) or not 0<=value<=100:
            raise ValueError("Local memory sensor unavailable")
        return {"memory_used_percent":float(value),"pressure":snap["resource_pressure"],"source":memory.get("source","unknown")}
    @classmethod
    def exchange(cls,threshold=None):
        if threshold is not None and (type(threshold) is not int or not 1<=threshold<=100):
            raise ValueError("Choose a memory threshold from 1 to 100")
        with cls._lock:
            device_id="lumira-local-laptop"
            secret=secrets.token_hex(32)
            request_id=str(uuid4())
            state={"indicator":"idle"}
            class Handler(BaseHTTPRequestHandler):
                def setup(self):
                    self.request.settimeout(2)
                    super().setup()
                def log_message(self,*args):pass
                def do_POST(self):
                    if self.path!="/exchange" or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+secret):
                        self.send_error(403);return
                    try:
                        size=int(self.headers.get("Content-Length","0"))
                        if not 1<=size<=1024:raise ValueError()
                        request=json.loads(self.rfile.read(size))
                        if request!={"id":request_id,"action":"read_memory","threshold":threshold}:raise ValueError()
                        telemetry=cls.sample()
                        if threshold is not None:
                            state["indicator"]="attention" if telemetry["memory_used_percent"]>=threshold else "normal"
                        result={"id":request_id,"device_id":device_id,"device_type":"laptop","telemetry":telemetry,
                                "indicator":state["indicator"],"physical_actuation":False}
                        output=json.dumps(result,allow_nan=False).encode("utf-8")
                        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(output)));self.end_headers();self.wfile.write(output)
                    except (ValueError,OSError,TypeError):
                        self.send_error(422)
            server=HTTPServer(("127.0.0.1",0),Handler)
            thread=Thread(target=server.serve_forever,kwargs={"poll_interval":.05},daemon=True)
            thread.start()
            connection=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
            try:
                connection.request("POST","/exchange",body=json.dumps({"id":request_id,"action":"read_memory","threshold":threshold}),headers={"Authorization":"Bearer "+secret,"Content-Type":"application/json"})
                response=connection.getresponse()
                content=response.read(8193)
                if response.status!=200 or len(content)>8192:raise ValueError("Device exchange unconfirmed")
                result=json.loads(content)
                if result.get("id")!=request_id or result.get("device_id")!=device_id or result.get("physical_actuation") is not False:
                    raise ValueError("Device response mismatch")
            finally:
                connection.close();server.shutdown();server.server_close();thread.join(5)
            # Persist the authenticated local telemetry through the existing gateway.
            event=DeviceGatewayService().receive({"device_id":device_id,"device_type":"laptop","message_id":request_id,
                "message_type":"telemetry","payload":{"telemetry":result["telemetry"],"indicator":result["indicator"],"scope":"local_software_only"}})
            return {"success":True,"transport":"authenticated_loopback_http","message_id":event["message"]["message_id"],**result,
                    "scope":"same laptop only; memory sensor and software status indicator; no external hardware connected"}
