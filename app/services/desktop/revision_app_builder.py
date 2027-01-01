"""Bounded requirements-to-application development for an offline revision deck.

Trusted templates only; inputs are text, never code, paths, shell or markup.
"""
from __future__ import annotations
from collections import defaultdict
from html import escape
from html.parser import HTMLParser
from io import BytesIO
import hashlib
import json
from zipfile import ZipFile,ZIP_DEFLATED
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.sessions.session_manager_service import redact_sensitive_text

class DeckInspector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards=[]
        self.subjects=[]
        self.title=""
        self.target=None
        self.current=None
        self.subject=None
        self.bad=False
        self.stack=[]
        self.allowed={"html","head","meta","title","style","body","main","h1","section","h2","details","summary","p"}
    def handle_starttag(self,tag,attrs):
        if tag not in self.allowed or any(k not in {"lang","charset","name","content","class"} for k,v in attrs):
            self.bad=True
        if tag not in {"meta"}:self.stack.append(tag)
        if tag=="details":
            if self.current is not None:self.bad=True
            self.current={"question":"","answer":"","subject":self.subject}
        if tag in {"h1","h2","summary","p"}:self.target=tag
        if tag=="h2":self.subjects.append("")
    def handle_endtag(self,tag):
        if not self.stack or self.stack.pop()!=tag:self.bad=True
        if tag=="h2":self.subject=self.subjects[-1]
        if tag=="section":self.subject=None
        if tag=="details":
            if self.current is None:self.bad=True
            else:self.cards.append(self.current)
            self.current=None
        if self.target==tag:self.target=None
    def handle_data(self,data):
        if self.target=="h1":self.title+=data
        elif self.target=="h2":self.subjects[-1]+=data
        elif self.target in {"summary","p"}:
            if self.current is None:self.bad=True
            else:self.current["question" if self.target=="summary" else "answer"]+=data

class RevisionAppBuilder:
    @staticmethod
    def clean(text,limit):
        if not isinstance(text,str) or not 1<=len(text.strip())<=limit or "\x00" in text:
            raise ValueError("Invalid study text")
        return redact_sensitive_text(text.strip())
    def normalize(self,title,cards,grouped):
        title=self.clean(title,100)
        if type(grouped) is not bool or not isinstance(cards,list) or not 1<=len(cards)<=30:
            raise ValueError("Choose one to thirty study cards")
        result=[]
        seen=set()
        for card in cards:
            if not isinstance(card,dict) or set(card)!={"subject","question","answer"}:
                raise ValueError("Each card needs subject, question and answer")
            item={k:self.clean(card[k],limit) for k,limit in (("subject",60),("question",300),("answer",1000))}
            key=(item["subject"].casefold(),item["question"].casefold())
            if key in seen:raise ValueError("Duplicate study question")
            seen.add(key);result.append(item)
        return title,result,grouped
    @staticmethod
    def render(title,cards,grouped):
        def card_markup(card):
            return "<details><summary>"+escape(card["question"])+"</summary><p>"+escape(card["answer"])+"</p></details>"
        if grouped:
            groups=defaultdict(list)
            for card in cards:groups[card["subject"]].append(card)
            content="".join("<section><h2>"+escape(subject)+"</h2>"+"".join(card_markup(card) for card in group)+"</section>" for subject,group in groups.items())
        else:
            content="".join(card_markup(card) for card in cards)
        return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'
                +escape(title)+'</title><style>body{font:16px system-ui;background:#f5f7fb;color:#17243a;margin:0}main{max-width:760px;margin:auto;padding:24px}details{background:white;border:1px solid #ccd4e0;border-radius:10px;padding:16px;margin:12px 0}summary{cursor:pointer;font-weight:600}p{white-space:pre-wrap;line-height:1.6}h2{margin-top:28px}</style></head><body><main><h1>'
                +escape(title)+'</h1>'+content+'</main></body></html>')
    @staticmethod
    def verify(markup,title,cards,grouped):
        parser=DeckInspector()
        parser.feed(markup);parser.close()
        expected=[{"question":c["question"],"answer":c["answer"],"subject":c["subject"] if grouped else None} for c in cards]
        # Grouping may change order, but no study content may be lost or duplicated.
        order=lambda c:(c["question"],c["answer"],c["subject"] or "")
        subjects=list(dict.fromkeys(c["subject"] for c in cards))
        return {"safe_static_markup":not parser.bad and not parser.stack,
                "title_roundtrip":parser.title==title,
                "all_cards_preserved":sorted(parser.cards,key=order)==sorted(expected,key=order),
                "subject_sections":parser.subjects==subjects if grouped else not parser.subjects}
    def develop(self,title,cards,grouped):
        title,cards,grouped=self.normalize(title,cards,grouped)
        plan=["Validate structured study requirements","Generate compact offline revision application","Run independent markup and content checks"]
        if grouped:plan.append("Adapt layout to subject sections if required")
        plan.append("Publish only a verified local artifact")
        history=[]
        markup=None
        for layout in ([False,True] if grouped else [False]):
            candidate=self.render(title,cards,layout)
            checks=self.verify(candidate,title,cards,grouped)
            history.append({"layout":"subject_groups" if layout else "compact","checks":checks,"passed":all(checks.values())})
            if all(checks.values()):
                markup=candidate;break
        if markup is None:
            return {"success":False,"state":"validation_failed","plan":plan,"iterations":history,"artifact":None}
        content=markup.encode("utf-8")
        manifest={"scope":"trusted offline revision app only","plan":plan,"iterations":history,
                  "sha256":hashlib.sha256(content).hexdigest(),"cards":len(cards),"grouped":grouped}
        output=BytesIO()
        with ZipFile(output,"w",ZIP_DEFLATED) as archive:
            archive.writestr("index.html",content)
            archive.writestr("requirements.json",json.dumps({"title":title,"cards":cards,"grouped":grouped},ensure_ascii=False,indent=2))
            archive.writestr("development-report.json",json.dumps(manifest,indent=2))
        data=output.getvalue()
        with ZipFile(BytesIO(data)) as archive:
            if archive.testzip() is not None or archive.read("index.html")!=content:
                raise ValueError("Artifact validation failed")
        artifact=ArtifactManagerService().create_binary_artifact("generated_files",data,"local_revision_app","zip")
        return {"success":True,"state":"verified_local_app","plan":plan,"iterations":history,"artifact":artifact,"manifest":manifest,
                "arbitrary_code_executed":False,"remote_deployed":False}


    def preview(self,identifier):
        manager=ArtifactManagerService()
        record=manager.get_artifact(identifier)
        if not record or record.get("type")!="generated_files" or record.get("source")!="local_revision_app" or record.get("archived"):
            raise KeyError("Revision app not found")
        path=manager.get_artifact_path(identifier)
        if path is None or not path.is_file() or path.stat().st_size>2_000_000:
            raise ValueError("Revision archive unavailable")
        from zipfile import BadZipFile
        try:
            with ZipFile(path) as archive:
                expected={"index.html","requirements.json","development-report.json"}
                if len(archive.namelist())!=3 or set(archive.namelist())!=expected:
                    raise ValueError("Unexpected archive entries")
                if any(archive.getinfo(n).file_size>262144 for n in expected):
                    raise ValueError("Archive exceeds preview limits")
                requirements=json.loads(archive.read("requirements.json"))
                report=json.loads(archive.read("development-report.json"))
                if not isinstance(requirements,dict) or set(requirements)!={"title","cards","grouped"} or not isinstance(report,dict):
                    raise ValueError("Invalid revision archive")
                title,cards,grouped=self.normalize(**requirements)
                markup=self.render(title,cards,grouped)
                encoded=markup.encode("utf-8")
                if (archive.read("index.html")!=encoded or report.get("sha256")!=hashlib.sha256(encoded).hexdigest()
                    or not all(self.verify(markup,title,cards,grouped).values())):
                    raise ValueError("Revision integrity check failed")
                return markup
        except (KeyError,UnicodeError,BadZipFile) as exc:
            raise ValueError("Invalid revision archive") from exc
