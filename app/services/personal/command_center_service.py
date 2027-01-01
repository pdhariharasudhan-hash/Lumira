"""One read-only command center over existing Lumira services."""
from datetime import UTC,datetime
from app.services.sessions.session_manager_service import redact_sensitive_value
from app.services.personal.personal_os_service import PersonalMemory

class CommandCenter:
    def snapshot(self):
        from app.services.tasks.personal_todo_service import PersonalTodoService
        from app.services.projects.project_discovery_service import ProjectDiscoveryService
        from app.services.work_items.work_item_service import WorkItemService
        from app.services.multi_model.multi_model_orchestrator import MultiModelIntelligenceOrchestrator
        from app.services.providers.provider_registry import ProviderRegistry,PROVIDER_STATUS_NAMES
        from app.services.notifications.notification_service import NotificationService
        from app.services.system.core_event_log_service import CoreEventLogService
        from app.services.system.system_health_service import SystemHealthService
        from app.services.resources.resource_budget_service import ResourceBudgetService
        def probe(fn):
            try:
                value=fn()
                if isinstance(value,dict) and value.get("success") is False:
                    return {"status":"unavailable","data":None}
                return {"status":"available","data":redact_sensitive_value(value)}
            except Exception as exc:
                return {"status":"unavailable","data":None,"reason":type(exc).__name__}
        def tasks():
            return [{k:t.get(k) for k in ("task_id","title","status","due_at")} for t in PersonalTodoService().list() if t.get("status") not in {"completed","cancelled"}][:30]
        def projects():
            return [{k:p.get(k) for k in ("project","versions")} for p in ProjectDiscoveryService().get_projects()[:30]]
        def workflows():
            return [{"id":w["workflow_id"],"title":w["title"],"completed":sum(t["status"]=="completed" for t in w["tasks"]),"total":len(w["tasks"])} for w in WorkItemService().list_workflows(limit=30)]
        def providers():
            return [{"name":n,"registered":ProviderRegistry.get(n) is not None} for n in PROVIDER_STATUS_NAMES]
        def notifications():
            return [{k:n.get(k) for k in ("id","message","level","created_at")} for n in NotificationService().list(unread_only=True)["notifications"][:20]]
        def activity():
            return [{k:e.get(k) for k in ("event","source","timestamp")} for e in CoreEventLogService().recent(20)["events"] if isinstance(e,dict)]
        def memory():
            rows=PersonalMemory().list(limit=500)
            return {"count":len(rows),"project_spaces":sorted({r["project_id"] for r in rows if r.get("project_id")})}
        sections={k:probe(fn) for k,fn in (
            ("tasks",tasks),("projects",projects),("workflows",workflows),("models",lambda:MultiModelIntelligenceOrchestrator().available_models()),
            ("providers",providers),("notifications",notifications),("activity",activity),("memory",memory),
            ("health",SystemHealthService().snapshot),("resources",ResourceBudgetService().snapshot))}
        return {"success":True,"timestamp":datetime.now(UTC).isoformat(),"sections":sections,
                "scope":"Local recorded data; registered providers are not necessarily connected or healthy. No provider calls or actions initiated."}
