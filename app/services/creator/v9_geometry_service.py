"""Parametric educational solids and explicit local artifact integrity checks.
No manufacturing instructions, arbitrary CAD scripts or external tool execution.
"""
from collections import Counter
import hashlib
import math
from pathlib import Path
from app.services.artifacts.artifact_manager_service import ArtifactManagerService

def mesh(shape,width,depth,height):
    if shape not in {"cuboid","pyramid","triangular_prism"} or any(type(n) is not int or not 1<=n<=30 for n in (width,depth,height)):
        raise ValueError("Choose a basic solid and dimensions from 1 to 30 abstract units")
    if shape=="cuboid":
        v=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
        f=[(4,3,2,1),(5,6,7,8),(1,2,6,5),(2,3,7,6),(3,4,8,7),(4,1,5,8)]
        volume=width*depth*height
    elif shape=="pyramid":
        v=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(.5,.5,1)]
        f=[(4,3,2,1),(1,2,5),(2,3,5),(3,4,5),(4,1,5)]
        volume=width*depth*height/3
    else:
        v=[(0,0,0),(1,0,0),(.5,1,0),(0,0,1),(1,0,1),(.5,1,1)]
        f=[(3,2,1),(4,5,6),(1,2,5,4),(2,3,6,5),(3,1,4,6)]
        volume=width*depth*height/2
    vertices=[[x*width,y*depth,z*height] for x,y,z in v]
    edges=Counter(tuple(sorted((a,b))) for face in f for a,b in zip(face,face[1:]+face[:1]))
    if any(n!=2 for n in edges.values()) or len(v)-len(edges)+len(f)!=2:
        raise ValueError("Mesh topology check failed")
    signed=0.0
    for face in f:
        a=vertices[face[0]-1]
        for i in range(1,len(face)-1):
            b,c=vertices[face[i]-1],vertices[face[i+1]-1]
            signed+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6
    if not math.isclose(signed,volume,rel_tol=1e-9):raise ValueError("Mesh volume check failed")
    return {"success":True,"shape":shape,"dimensions":[width,depth,height],"vertices":vertices,
            "faces":[list(x) for x in f],"volume":volume,"edges":len(edges),"closed_edge_check":True,
            "scope":"Educational geometry in abstract units; not a manufacturing or engineering certification."}

def export_mesh(shape,width,depth,height):
    result=mesh(shape,width,depth,height)
    content="# Lumira educational solid; abstract units\n"+"\n".join("v "+" ".join(format(x,".8g") for x in v) for v in result["vertices"])+"\n"+"\n".join("f "+" ".join(map(str,f)) for f in result["faces"])+"\n"
    artifact=ArtifactManagerService().create_artifact("exports",content,"v9_educational_solid","obj")
    return {**result,"artifact":artifact,"generated_sha256":hashlib.sha256(content.encode("utf-8")).hexdigest()}

def check_evidence(identifier):
    manager=ArtifactManagerService()
    record=manager.get_artifact(identifier)
    if not record or record.get("archived") or record.get("owner_id","local")!="local":
        raise KeyError("Active local artifact not found")
    path=manager.get_artifact_path(identifier)
    if path is None or not path.is_file():raise KeyError("Artifact content not found")
    if path.stat().st_size>25_000_000:raise ValueError("Artifact exceeds integrity check limit")
    digest=hashlib.sha256()
    size=0
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(65536),b""):
            size+=len(chunk)
            if size>25_000_000:raise ValueError("Artifact exceeds integrity check limit")
            digest.update(chunk)
    actual=digest.hexdigest()
    expected=record.get("content_sha256")
    expected_size=record.get("content_bytes")
    if not expected:status="no_recorded_digest"
    elif actual!=expected or (expected_size is not None and size!=expected_size):status="mismatch"
    else:status="matched"
    return {"success":True,"artifact_id":identifier,"type":record["type"],"source":record["source"],"timestamp":record["timestamp"],
            "actual_sha256":actual,"recorded_sha256":expected,"bytes":size,"integrity":status,
            "scope":"Local content checksum only; does not establish factual correctness, authorship or authenticity."}
