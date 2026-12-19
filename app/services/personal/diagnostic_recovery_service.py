"""Durable bounded diagnostic checkpoints; recovery requires resubmission and consent."""
from hashlib import sha256
from datetime import UTC,datetime
from uuid import uuid4
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.local_workbench_service import DiagnosticJobs

class DiagnosticRecovery:
    def __init__(self,path="memory/diagnostic_checkpoints.json"):
        self.store=AtomicJsonStore(path)
    @staticmethod
    def validate(data):
        if not isinstance(data,list) or len(data)>100:
            raise PersistenceIntegrityError("Invalid checkpoint collection")
        seen=set()
        for row in data:
            if (not isinstance(row,dict) or set(row)!={"id","digest","job_id","state","attempts","created_at"}
                or not isinstance(row["id"],str) or row["id"] in seen
                or not isinstance(row["digest"],str) or len(row["digest"])!=64
                or row["state"] not in {"pending","running","interrupted","failed","cancelled","timed_out","completed"}
                or type(row["attempts"]) is not int or not 0<=row["attempts"]<=3
                or not (row["job_id"] is None or isinstance(row["job_id"],str))):
                raise PersistenceIntegrityError("Invalid checkpoint")
            seen.add(row["id"])
        return data
    @staticmethod
    def digest(source):
        if not isinstance(source,str) or not source.strip() or len(source)>24000:
            raise ValueError("Invalid source")
        return sha256(source.encode("utf-8")).hexdigest()
    def create(self,source):
        row={"id":str(uuid4()),"digest":self.digest(source),"job_id":None,"state":"pending","attempts":0,"created_at":datetime.now(UTC).isoformat()}
        def append(data):
            self.validate(data)
            if len(data)>=100: raise ValueError("Checkpoint capacity reached")
            data.append(row)
            return dict(row)
        return self.store.update(append,[])
    @staticmethod
    def refresh(row):
        if row["state"]=="running":
            try: job=DiagnosticJobs.get(row["job_id"])
            except KeyError:
                row["state"]="interrupted"
            else:
                row["state"]=job["state"]
                return job
        return None
    def list(self):
        def update(data):
            for row in self.validate(data): self.refresh(row)
            return [dict(r) for r in reversed(data)]
        return self.store.update(update,[])
    def run(self,identifier,source):
        digest=self.digest(source)
        launched=[]
        def update(data):
            row=next((r for r in self.validate(data) if r["id"]==identifier),None)
            if row is None: raise KeyError("Checkpoint not found")
            self.refresh(row)
            if row["digest"]!=digest: raise ValueError("Source differs from checkpoint")
            if row["state"] not in {"pending","interrupted","failed","cancelled","timed_out"} or row["attempts"]>=3:
                raise ValueError("Checkpoint cannot be retried")
            job=DiagnosticJobs.start(source)
            launched.append(job["id"])
            row.update(job_id=job["id"],state="running",attempts=row["attempts"]+1)
            return {"checkpoint":dict(row),"job":job}
        try:
            return self.store.update(update,[])
        except (OSError, PersistenceIntegrityError):
            # A failed checkpoint commit must not leave a newly started job
            # detached from its durable checkpoint. Cancel only that job.
            for job_id in launched:
                try:
                    DiagnosticJobs.cancel(job_id)
                except KeyError:
                    pass
            raise
    def status(self,identifier):
        def update(data):
            row=next((r for r in self.validate(data) if r["id"]==identifier),None)
            if row is None: raise KeyError("Checkpoint not found")
            job=self.refresh(row)
            if job is None and row["job_id"]:
                try: job=DiagnosticJobs.get(row["job_id"])
                except KeyError: pass
            return {"checkpoint":dict(row),"job":job}
        return self.store.update(update,[])
