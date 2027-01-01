"""Selected educational PNG diagram Q&A and typed specialist handoff."""
import base64
import binascii
from collections import Counter
from hashlib import sha256
from time import monotonic
from app.services.image.educational_shape_recognition_service import recognize_shapes
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService

KINDS=("square","rectangle","circle","ellipse","triangle","unknown")
QUESTIONS=("total",*KINDS)

def diagram_review(image_base64,question):
    if question not in QUESTIONS or not isinstance(image_base64,str) or not 1<=len(image_base64)<=2666668:
        raise ValueError("Select an educational PNG and supported question")
    try:content=base64.b64decode(image_base64,validate=True)
    except (binascii.Error,ValueError) as e:raise ValueError("Invalid PNG encoding") from e
    if len(content)>2000000:raise ValueError("PNG exceeds limit")
    result=recognize_shapes(content)
    objects=[{"id":f"S{i+1}",**r} for i,r in enumerate(result["objects"])]
    counts=Counter(r["kind"] for r in objects)
    count=len(objects) if question=="total" else counts[question]
    matching=[r["id"] for r in objects if question=="total" or r["kind"]==question]
    return {"width":result["width"],"height":result["height"],"objects":objects,
            "counts":{k:counts[k] for k in KINDS},"question":question,"answer":count,"evidence_ids":matching,
            "image_sha256":sha256(content).hexdigest(),"scope":"Counts detected separate filled educational shapes on white PNG; unknown components are not classified. Small marks may be omitted. Not general scene, circuit or identity analysis."}

def visual_lesson(image_base64,question):
    policy=AutonomyPermissionService()
    policy.require_local_level(4)
    start=monotonic()
    report=diagram_review(image_base64,question)
    roles=[{"role":"diagram specialist","status":"completed","output_sha256":report["image_sha256"],"detected":len(report["objects"])}]
    try:policy.require_local_level(4)
    except ValueError:
        roles.append({"role":"study specialist","status":"not_started"})
        return {"diagram":report,"roles":roles,"questions":[],"complete":False,"duration_ms":round((monotonic()-start)*1000,2)}
    # Typed handoff from the actual detector output only, never generated commands.
    known=[k for k in KINDS if k!="unknown" and report["counts"][k]]
    prompts=[("How many separate components were detected?",len(report["objects"]),"total")]
    prompts.extend((f"How many detected shapes are classified as {k}?",report["counts"][k],k) for k in known[:4])
    questions=[{"question":q,"answer":a,"evidence_ids":[r["id"] for r in report["objects"] if kind=="total" or r["kind"]==kind]} for q,a,kind in prompts]
    roles.append({"role":"study specialist","status":"completed","input_sha256":report["image_sha256"],"questions":len(questions)})
    return {"diagram":report,"roles":roles,"questions":questions,"complete":True,
            "duration_ms":round((monotonic()-start)*1000,2),"scope":"Deterministic local specialists with a typed handoff; no independent LLM agents, camera, image storage, or external transmission."}

def code_lesson(source,language):
    from app.services.personal.v9_static_review import inspect_source
    from app.services.personal.local_operations_service import inspect_python
    policy=AutonomyPermissionService()
    policy.require_local_level(4)
    start=monotonic()
    diagnostic=inspect_source(language,source)
    extra=inspect_python(source)["diagnostics"] if language=="python" and diagnostic["syntax_valid"] else []
    roles=[{"role":"coding specialist","status":"completed","syntax_valid":diagnostic["syntax_valid"]}]
    try:policy.require_local_level(4)
    except ValueError:return {"diagnostic":diagnostic,"roles":roles+[{"role":"study specialist","status":"not_started"}],"steps":[],"complete":False}
    steps=[]
    for r in diagnostic["findings"][:5]:
        steps.append({"task":"Review parser diagnostic"+(f" at line {r['line']}" if r["line"] else ""),"evidence":r["message"]})
    for r in extra[:5]:
        steps.append({"task":"Review static finding at line "+str(r["line"]),"evidence":r["message"]})
    if not steps:steps.append({"task":"Review expected behavior with small example inputs","evidence":"Parser accepted source; runtime correctness not verified."})
    roles.append({"role":"study specialist","status":"completed","steps":len(steps)})
    return {"diagnostic":diagnostic,"roles":roles,"steps":steps,"complete":True,"duration_ms":round((monotonic()-start)*1000,2),"scope":"Static analysis and deterministic study handoff only. Source is not executed or saved."}
