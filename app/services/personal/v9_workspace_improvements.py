"""Reviewed reversible improvements to built-in workspace presentation only."""
from datetime import UTC,datetime
from copy import deepcopy
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.context_import_service import fingerprint

DEFAULT={"width":100,"lightweight":False,"swipe":False,"swipe_threshold":80}
class WorkspaceImprovements:
    LIMIT=40
    def __init__(self,path="memory/v9_workspace_improvements.json"):
        self.store=AtomicJsonStore(path)
    @staticmethod
    def default():return {"schema_version":1,"revisions":[{"revision":1,"settings":DEFAULT.copy(),"kind":"initial","restored_from":None,"at":None}]}
    @staticmethod
    def settings(value):
        if not isinstance(value,dict) or set(value)!=set(DEFAULT):raise ValueError("Invalid workspace settings")
        if type(value["width"]) is not int or value["width"] not in range(60,101,5):raise ValueError("Choose a width from 60 to 100 in steps of 5")
        if any(type(value[k]) is not bool for k in ("lightweight","swipe")):raise ValueError("Invalid visual toggle")
        if type(value["swipe_threshold"]) is not int or value["swipe_threshold"] not in range(60,161,20):raise ValueError("Choose a swipe threshold from 60 to 160")
        return value.copy()
    @classmethod
    def validate(cls,d):
        if not isinstance(d,dict) or set(d)!={"schema_version","revisions"} or type(d["schema_version"]) is not int or d["schema_version"]!=1 or not isinstance(d["revisions"],list) or not 1<=len(d["revisions"])<=cls.LIMIT:raise PersistenceIntegrityError("Invalid improvement store")
        try:
            for i,r in enumerate(d["revisions"],1):
                if set(r)!={"revision","settings","kind","restored_from","at"} or type(r["revision"]) is not int or r["revision"]!=i:raise ValueError()
                cls.settings(r["settings"])
                if i==1:
                    if r!={"revision":1,"settings":DEFAULT,"kind":"initial","restored_from":None,"at":None}:raise ValueError()
                else:
                    if datetime.fromisoformat(r["at"]).utcoffset() is None:raise ValueError()
                    if r["kind"]=="apply":
                        if r["restored_from"] is not None:raise ValueError()
                    elif r["kind"]=="rollback":
                        n=r["restored_from"]
                        if type(n) is not int or not 1<=n<i or r["settings"]!=d["revisions"][n-1]["settings"]:raise ValueError()
                    else:raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError) as e:raise PersistenceIntegrityError("Invalid improvement revision") from e
        return d["revisions"]
    def review(self):
        rows=self.validate(self.store.read(self.default()))
        return {"current":rows[-1],"history":rows,"scope":"Built-in workspace display settings only; no arbitrary code, security policy changes, or source-file modification."}
    def _preview(self,rows,settings,restore=None):
        settings=self.settings(settings)
        current=rows[-1]
        diff=[{"field":k,"before":current["settings"][k],"after":settings[k]} for k in DEFAULT if current["settings"][k]!=settings[k]]
        checks={"allowed_fields":set(settings)==set(DEFAULT),"width_bounds":60<=settings["width"]<=100,"gesture_opt_in":type(settings["swipe"]) is bool,"safe_threshold":60<=settings["swipe_threshold"]<=160}
        return {"base_revision":current["revision"],"proposed":settings,"diff":diff,"checks":checks,"can_apply":bool(diff) and all(checks.values()) and len(rows)<self.LIMIT,
                "preview_token":fingerprint([current,settings,restore]),"restored_from":restore,"persisted":False}
    def preview(self,settings=None,restore=None):
        rows=self.validate(self.store.read(self.default()))
        if restore is not None:
            if settings is not None or type(restore) is not int or not 1<=restore<=len(rows):raise ValueError("Invalid rollback revision")
            settings=rows[restore-1]["settings"]
        return self._preview(rows,settings,restore)
    def apply(self,settings,restore,token):
        def commit(data):
            rows=self.validate(data)
            proposed=settings
            if restore is not None:
                if settings is not None or type(restore) is not int or not 1<=restore<=len(rows):raise ValueError("Invalid rollback")
                proposed=rows[restore-1]["settings"]
            review=self._preview(rows,proposed,restore)
            if review["preview_token"]!=token or not review["can_apply"]:raise ValueError("Review is stale or no valid change")
            row={"revision":len(rows)+1,"settings":review["proposed"],"kind":"rollback" if restore is not None else "apply","restored_from":restore,"at":datetime.now(UTC).isoformat()}
            rows.append(row);self.validate(data)
            return {"current":deepcopy(row),"checks":review["checks"],"applied":True}
        return self.store.update(commit,self.default())
