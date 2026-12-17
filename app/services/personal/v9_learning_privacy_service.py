"""V9 study review, explicit memory privacy and inventory comparison."""
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
import unicodedata
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import project_key
from app.services.personal.project_workshop_service import ComponentInventory

def clean(value,limit):
    return PersonalMemory.clean(value,limit)

def normalize(value):
    return " ".join(unicodedata.normalize("NFKC",value).casefold().split())

class StudyReview:
    LIMIT=300
    def __init__(self,path="memory/study_review.json"):
        self.store=AtomicJsonStore(path)
    @staticmethod
    def default():
        return {"schema_version":1,"cards":[]}
    @classmethod
    def validate(cls,data):
        if not isinstance(data,dict) or set(data)!={"schema_version","cards"} or type(data["schema_version"]) is not int or data["schema_version"]!=1 or not isinstance(data["cards"],list) or len(data["cards"])>cls.LIMIT:
            raise PersistenceIntegrityError("Invalid study store")
        ids=set()
        for r in data["cards"]:
            try:
                if set(r)!={"id","subject","question","answer","attempts","correct","streak","due_at","revision"}:raise ValueError()
                if str(UUID(r["id"]))!=r["id"] or r["id"] in ids:raise ValueError()
                ids.add(r["id"])
                for k,n in (("subject",80),("question",300),("answer",500)):
                    if clean(r[k],n)!=r[k]:raise ValueError()
                for k in ("attempts","correct","streak","revision"):
                    if type(r[k]) is not int or r[k]<0:raise ValueError()
                if not 0<=r["streak"]<=r["correct"]<=r["attempts"] or r["revision"]!=r["attempts"]+1:raise ValueError()
                if datetime.fromisoformat(r["due_at"]).utcoffset() is None:raise ValueError()
            except (TypeError,ValueError,KeyError,AttributeError) as exc:raise PersistenceIntegrityError("Invalid study card") from exc
        return data["cards"]
    @staticmethod
    def public(row):
        return {k:v for k,v in row.items() if k!="answer"}
    def add(self,subject,question,answer):
        fields={"subject":clean(subject,80),"question":clean(question,300),"answer":clean(answer,500)}
        def mutate(data):
            rows=self.validate(data)
            if len(rows)>=self.LIMIT:raise ValueError("Study card capacity reached")
            if any(normalize(r["subject"])==normalize(fields["subject"]) and normalize(r["question"])==normalize(fields["question"]) for r in rows):raise ValueError("Duplicate question")
            row={"id":str(uuid4()),**fields,"attempts":0,"correct":0,"streak":0,"due_at":datetime.now(UTC).isoformat(),"revision":1}
            rows.append(row)
            self.validate(data)
            return self.public(row)
        return self.store.update(mutate,self.default())
    def list(self):
        rows=self.validate(self.store.read(self.default()))
        stamp=datetime.now(UTC)
        subjects={}
        for r in rows:
            item=subjects.setdefault(r["subject"],{"subject":r["subject"],"cards":0,"attempts":0,"correct":0,"due":0})
            item["cards"]+=1;item["attempts"]+=r["attempts"];item["correct"]+=r["correct"]
            item["due"]+=datetime.fromisoformat(r["due_at"])<=stamp
        return {"success":True,"cards":[self.public(r) for r in sorted(rows,key=lambda r:r["due_at"])],"subjects":list(subjects.values()),"scope":"Exact text matching against user-provided answers, not an assessment of mastery."}
    def attempt(self,identifier,revision,response):
        response=clean(response,500)
        def mutate(data):
            rows=self.validate(data)
            row=next((r for r in rows if r["id"]==identifier),None)
            if row is None:raise KeyError("Card not found")
            if type(revision) is not int or revision!=row["revision"]:raise ValueError("Card changed")
            result=self.grade_row(row,response)
            self.validate(data)
            return result
        return self.store.update(mutate,self.default())
    @classmethod
    def grade_row(cls,row,response):
        correct=normalize(response)==normalize(row["answer"])
        row["attempts"]+=1;row["correct"]+=int(correct);row["streak"]=row["streak"]+1 if correct else 0
        row["revision"]+=1
        row["due_at"]=(datetime.now(UTC)+timedelta(days=min(14,2**min(row["streak"]-1,4))) if correct else datetime.now(UTC)).isoformat()
        return {"success":True,"matched":correct,"reference_answer":row["answer"],"card":cls.public(row),
                "feedback":"Text matched the saved answer." if correct else "Compare your response with the saved answer. Equivalent wording may also be correct."}
    def remove(self,identifier,revision):
        def mutate(data):
            rows=self.validate(data)
            row=next((r for r in rows if r["id"]==identifier),None)
            if row is None:raise KeyError("Card not found")
            if type(revision) is not int or revision!=row["revision"]:raise ValueError("Card changed")
            rows.remove(row)
            return {"success":True}
        return self.store.update(mutate,self.default())

class MemoryPrivacy:
    def __init__(self):
        self.memory=PersonalMemory()
    def rows(self):
        return self.memory.validate(self.memory.store.read(self.memory.default()))
    def overview(self):
        return {"success":True,"items":[{k:r[k] for k in ("id","kind","title","recall","created_at")} | {"project_id":r.get("project_id"),"historical":r.get("historical")} for r in self.rows()],
                "scope":"PersonalMemory records only. Other stores and provider policies are not modified."}
    def recall(self,identifier,enabled):
        if type(enabled) is not bool:raise ValueError("Invalid recall preference")
        def mutate(data):
            rows=self.memory.validate(data)
            r=next((r for r in rows if r["id"]==identifier),None)
            if r is None:raise KeyError("Memory not found")
            if enabled and r.get("project_id"):raise ValueError("Project imports cannot enter automatic recall")
            r["recall"]=enabled
            self.memory.validate(data)
            return {"success":True,"id":identifier,"recall":enabled}
        return self.memory.store.update(mutate,self.memory.default())
    def export(self,ids):
        if not isinstance(ids,list) or not 1<=len(ids)<=100 or len(set(ids))!=len(ids):raise ValueError("Select unique records")
        rows={r["id"]:r for r in self.rows()}
        if any(i not in rows for i in ids):raise KeyError("Record no longer exists")
        return {"schema_version":1,"scope":"selected PersonalMemory records; contains personal data","items":[rows[i] for i in ids]}

def compare_inventory(ideas):
    """Match reviewed component IDs and quantities only; no purchasing or assembly advice."""
    if not isinstance(ideas,list) or not 1<=len(ideas)<=10:raise ValueError("Provide one to ten ideas")
    stock={r["id"]:r for r in ComponentInventory().list()}
    result=[]
    for idea in ideas:
        if not isinstance(idea,dict) or set(idea)!={"title","requirements"}:raise ValueError("Invalid idea")
        req=idea["requirements"]
        if not isinstance(req,list) or not 1<=len(req)<=20:raise ValueError("Invalid requirements")
        needs={}
        for row in req:
            if not isinstance(row,dict) or set(row)!={"component_id","quantity"} or row["component_id"] not in stock or type(row["quantity"]) is not int or not 1<=row["quantity"]<=10000:raise ValueError("Invalid recorded component requirement")
            key=row["component_id"];needs[key]=needs.get(key,0)+row["quantity"]
        checks=[{"component_id":k,"name":stock[k]["name"],"needed":v,"recorded":stock[k]["quantity"],"shortfall":max(0,v-stock[k]["quantity"])} for k,v in needs.items()]
        result.append({"title":clean(idea["title"],160),"stock_match":all(x["shortfall"]==0 for x in checks),"requirements":checks})
    return {"success":True,"ideas":result,"scope":"Manual recorded stock comparison only. Does not verify suitability, availability in reality, electrical safety or reserve stock."}
