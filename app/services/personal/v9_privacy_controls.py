"""Local privacy review and restrictive, atomic cloud consent revocation."""
from app.services.modes.ai_mode_service import AIModeService
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
from app.services.personal.v9_memory_review import inventory
from app.services.personal.context_import_service import fingerprint

def privacy_snapshot():
    mode=AIModeService().get()
    autonomy=AutonomyPermissionService().status()["permissions"]
    flags={k:v["enabled"] for k,v in autonomy.items()}
    return {"mode":mode,"autonomy":flags,"inventory":inventory(),
            "review_token":fingerprint(mode),
            "scope":"Local metadata only. Existing provider policy controls future requests, not already running calls or external copies."}

def restrict_cloud(review_token):
    mode=AIModeService()
    def restrict(data):
        mode._validate_settings(data)
        current=mode.get_record(data.get("mode",mode.DEFAULT_MODE),data.get("cloud_enabled",False))
        if fingerprint(current)!=review_token:raise ValueError("Provider settings changed; review again")
        data.update(schema_version=1,mode="offline",cloud_enabled=False)
        return mode.get_record("offline",False)
    result=mode.store.update(restrict,mode._default_settings())
    return {"mode":result,"external_access_revoked":True,"scope":"Future provider calls only; no network adapter or already running task modified."}

def revoke_autonomy():
    service=AutonomyPermissionService()
    service.revoke_all()
    flags={k:v["enabled"] for k,v in service.status()["permissions"].items()}
    return {"autonomy":flags,"revoked":not any(flags.values()),"scope":"Future autonomous dispatch only; already running operations are not stopped."}
