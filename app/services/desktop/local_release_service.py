"""Fixed static study-page release pipeline; never executes supplied text or commands."""
from __future__ import annotations
import hashlib
import html
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.sessions.session_manager_service import redact_sensitive_text

class StudyPageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_title=False
        self.in_article=False
        self.titles=[]
        self.notes=[]
        self.forbidden=False
    def handle_starttag(self,tag,attrs):
        if tag in {"script","iframe","object","embed","link","form"} or any(k.startswith("on") or k in {"src","href"} for k,v in attrs):
            self.forbidden=True
        if tag=="h1": self.in_title=True
        if tag=="article": self.in_article=True
    def handle_endtag(self,tag):
        if tag=="h1": self.in_title=False
        if tag=="article": self.in_article=False
    def handle_data(self,data):
        if self.in_title: self.titles.append(data)
        if self.in_article: self.notes.append(data)

class LocalRelease:
    @staticmethod
    def markup(title,notes):
        return '<!doctype html><html lang="en"><meta charset="utf-8"><title>'+html.escape(title)+'</title><body><main><h1>'+html.escape(title)+'</h1><article style="white-space:pre-wrap">'+html.escape(notes)+'</article></main></body></html>'
    @staticmethod
    def git(executable,root,env,*args):
        result=subprocess.run([executable,"-c","core.hooksPath="+str(root/"no-hooks"),"-c","core.fsmonitor=false",
            "-c","commit.gpgsign=false","-c","user.name=Lumira","-c","user.email=lumira@localhost",*args],
            cwd=root,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=20,shell=False)
        if result.returncode: raise ValueError("Local Git stage failed")
        return result.stdout.strip()
    def build(self,title,notes):
        if not isinstance(title,str) or not 1<=len(title.strip())<=120 or not isinstance(notes,str) or not 1<=len(notes.strip())<=8000:
            raise ValueError("Provide a title and bounded notes")
        title,notes=redact_sensitive_text(title.strip()),redact_sensitive_text(notes.strip())
        git=shutil.which("git")
        if not git: raise ValueError("Local Git is unavailable")
        # Private scratch repository, no global Git configuration, network, hooks, or user-selected paths.
        with tempfile.TemporaryDirectory(prefix="lumira_release_") as directory:
            root=Path(directory)
            (root/"no-hooks").mkdir()
            (root/"empty-template").mkdir()
            env={k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
            env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
            self.git(git,root,env,"init","--template="+str(root/"empty-template"),"-b","main")
            source=json.dumps({"title":title,"notes":notes},ensure_ascii=False,indent=2)+"\n"
            (root/"source.json").write_text(source,encoding="utf-8")
            self.git(git,root,env,"add","--","source.json")
            self.git(git,root,env,"commit","-m","Add reviewed study page source")
            source_commit=self.git(git,root,env,"rev-parse","HEAD")
            # Fixed template with escaped plain text. No user code or template evaluation.
            markup=self.markup(title,notes)
            encoded=markup.encode("utf-8")
            (root/"index.html").write_bytes(encoded)
            parser=StudyPageParser()
            parser.feed(markup)
            parser.close()
            if parser.forbidden or "".join(parser.titles)!=title or "".join(parser.notes)!=notes:
                raise ValueError("Built page failed safety or roundtrip validation")
            self.git(git,root,env,"add","--","index.html")
            self.git(git,root,env,"commit","-m","Build and validate static study release")
            commit=self.git(git,root,env,"rev-parse","HEAD")
            if self.git(git,root,env,"status","--porcelain","--untracked-files=no"):
                raise ValueError("Release repository is not clean")
            self.git(git,root,env,"bundle","create","history.bundle","main")
            self.git(git,root,env,"bundle","verify","history.bundle")
            bundle=(root/"history.bundle").read_bytes()
            if len(bundle)>1000000: raise ValueError("History bundle exceeds limit")
            # Deploy a verified immutable ZIP to Lumira's local artifact store.
            manifest={"source_commit":source_commit,"release_commit":commit,"sha256":hashlib.sha256(encoded).hexdigest(),
                      "tests":["escaped HTML text roundtrip","no active content or external links","clean Git release commit","restorable Git history bundle"]}
            output=io.BytesIO()
            with ZipFile(output,"w",ZIP_DEFLATED) as archive:
                archive.writestr("index.html",encoded)
                archive.writestr("source.json",source)
                archive.writestr("release.json",json.dumps(manifest,indent=2))
                archive.writestr("history.bundle",bundle)
            content=output.getvalue()
            with ZipFile(io.BytesIO(content)) as archive:
                if archive.testzip() is not None or archive.read("index.html")!=encoded:
                    raise ValueError("Release archive integrity check failed")
            artifact=ArtifactManagerService().create_binary_artifact("generated_files",content,"local_static_study_release","zip")
            return {"success":True,"source_commit":source_commit,"release_commit":commit,"tests_passed":4,
                    "deployment":"local_artifact_and_preview","artifact":artifact,"manifest":manifest,"remote_pushed":False}


    def preview(self,identifier):
        manager=ArtifactManagerService()
        record=manager.get_artifact(identifier)
        if not record or record.get("type")!="generated_files" or record.get("source")!="local_static_study_release" or record.get("archived"):
            raise KeyError("Release not found")
        path=manager.get_artifact_path(identifier)
        if path is None or path.stat().st_size>2_000_000:
            raise ValueError("Release unavailable")
        try:
            with ZipFile(path) as archive:
                if set(archive.namelist())!={"index.html","source.json","release.json","history.bundle"} or len(archive.namelist())!=4:
                    raise ValueError("Invalid release contents")
                if any(archive.getinfo(name).file_size>100000 for name in ("index.html","source.json","release.json")):
                    raise ValueError("Release contents too large")
                source=json.loads(archive.read("source.json"))
                manifest=json.loads(archive.read("release.json"))
                if not isinstance(source,dict) or set(source)!={"title","notes"} or not isinstance(manifest,dict):
                    raise ValueError("Invalid release manifest")
                title,notes=source["title"],source["notes"]
                if not isinstance(title,str) or not isinstance(notes,str) or not 1<=len(title)<=120 or not 1<=len(notes)<=8000:
                    raise ValueError("Invalid release text")
                markup=self.markup(title,notes)
                encoded=markup.encode("utf-8")
                if archive.read("index.html")!=encoded or manifest.get("sha256")!=hashlib.sha256(encoded).hexdigest():
                    raise ValueError("Release integrity check failed")
                return markup
        except (KeyError,UnicodeError,__import__("zipfile").BadZipFile) as exc:
            raise ValueError("Invalid release archive") from exc
