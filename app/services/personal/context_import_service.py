"""Reviewed, project-scoped context import into the existing PersonalMemory store."""
from __future__ import annotations
import hashlib
import json
from datetime import UTC,datetime
from uuid import uuid4
from app.services.personal.personal_os_service import PersonalMemory

def project_key(value):
    return PersonalMemory.clean(value,100).casefold()

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()

class ContextImport:
    def __init__(self,memory=None):
        self.memory=memory or PersonalMemory()
    def candidates(self,project,source,records):
        project=project_key(project)
        source=PersonalMemory.clean(source,160)
        if not isinstance(records,list) or not 1<=len(records)<=30:
            raise ValueError("Provide 1 to 30 reviewed context records")
        output=[]
        for record in records:
            if not isinstance(record,dict) or set(record)!={"kind","title","text","historical"} or record["kind"] not in PersonalMemory.KINDS or type(record["historical"]) is not bool:
                raise ValueError("Invalid context record")
            output.append({"kind":record["kind"],"title":PersonalMemory.clean(record["title"],160),
                "text":PersonalMemory.clean(record["text"],2000),"project_id":project,"source":source,
                "historical":record["historical"],"recall":False})
        return output
    @staticmethod
    def review(candidates,rows):
        known={}
        content=set()
        def normalized(value):
            return " ".join(value.casefold().split())
        for row in rows:
            if row.get("project_id"):
                known.setdefault((row["project_id"],row["kind"],row["title"].casefold()),set()).add(normalized(row["text"]))
                content.add((row["project_id"],row["kind"],normalized(row["text"])))
        items=[]
        for index,candidate in enumerate(candidates):
            key=(candidate["project_id"],candidate["kind"],candidate["title"].casefold())
            old=known.setdefault(key,set())
            value=normalized(candidate["text"])
            content_key=(candidate["project_id"],candidate["kind"],value)
            status="duplicate" if value in old else "conflict" if old else "duplicate" if content_key in content else "ready"
            items.append({"index":index,**candidate,"status":status})
            old.add(value)
            content.add(content_key)
        return {"success":True,"items":items,"preview_token":fingerprint([candidates,items]),
                "scope":"Review only; no storage until selected records are explicitly confirmed. Historical records are not current facts."}
    def preview(self,project,source,records):
        candidates=self.candidates(project,source,records)
        return self.review(candidates,self.memory.validate(self.memory.store.read(self.memory.default())))
    def apply(self,project,source,records,preview_token,selected):
        candidates=self.candidates(project,source,records)
        if not isinstance(selected,list) or not selected or len(selected)>30 or any(type(i) is not int or not 0<=i<len(candidates) for i in selected) or len(set(selected))!=len(selected):
            raise ValueError("Select unique preview records")
        def commit(data):
            rows=self.memory.validate(data)
            review=self.review(candidates,rows)
            if review["preview_token"]!=preview_token:
                raise ValueError("Preview changed; review again")
            if any(review["items"][i]["status"]!="ready" for i in selected):
                raise ValueError("Conflicting or duplicate records require separate correction")
            if len(rows)+len(selected)>self.memory.LIMIT:
                raise ValueError("Memory capacity reached")
            added=[]
            for i in selected:
                row={**candidates[i],"id":str(uuid4()),"tags":[],"created_at":datetime.now(UTC).isoformat()}
                rows.append(row);added.append(row)
            self.memory.validate(data)
            return {"success":True,"items":added,"count":len(added)}
        return self.memory.store.update(commit,self.memory.default())
    def correct(self,identifier,title,text,historical):
        if type(historical) is not bool:raise ValueError("Invalid historical status")
        title=PersonalMemory.clean(title,160);text=PersonalMemory.clean(text,2000)
        def update(data):
            rows=self.memory.validate(data)
            row=next((r for r in rows if r["id"]==identifier and r.get("project_id")),None)
            if row is None:raise KeyError("Scoped memory not found")
            if any(r["id"]!=identifier and r.get("project_id")==row["project_id"] and r["kind"]==row["kind"] and r["title"].casefold()==title.casefold() for r in rows):
                raise ValueError("Correction conflicts with another record")
            row.update(title=title,text=text,historical=historical,recall=False,source="User correction of "+row["source"][:140])
            self.memory.validate(data)
            return {"success":True,"item":row}
        return self.memory.store.update(update,self.memory.default())
