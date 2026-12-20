"""Versioned educational geometry. Only supported abstract primitives are allowed."""
from datetime import UTC,datetime
from uuid import UUID,uuid4
import math,re
from app.services.creator.v9_geometry_service import mesh
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.personal_os_service import PersonalMemory

def parse_primitive(instruction):
    if not isinstance(instruction,str) or len(instruction)>100:
        raise ValueError("Use shape W x D x H")
    match=re.fullmatch(r"(cuboid|pyramid|triangular[ _]prism|cylinder|cone|sphere|torus)\s+(\d{1,2})\s*x\s*(\d{1,2})\s*x\s*(\d{1,2})",instruction.strip().lower())
    if not match:raise ValueError("Use a supported primitive and three abstract dimensions")
    shape=match[1].replace(" ","_")
    width,depth,height=map(int,match.groups()[1:])
    return mesh(shape,width,depth,height)

class GeometryRevisions:
    LIMIT=150
    def __init__(self,path="memory/v9_geometry_revisions.json"):self.store=AtomicJsonStore(path)
    @staticmethod
    def default():return {"schema_version":1,"items":[]}
    @classmethod
    def validate(cls,data):
        if not isinstance(data,dict) or set(data)!={"schema_version","items"} or type(data["schema_version"]) is not int or data["schema_version"]!=1 or not isinstance(data["items"],list) or len(data["items"])>cls.LIMIT:raise PersistenceIntegrityError("Invalid geometry revision store")
        latest={};seen=set()
        try:
            for row in data["items"]:
                if set(row)!={"id","name","parent_id","revision","parameters","created_at"} or str(UUID(row["id"]))!=row["id"] or row["id"] in seen:raise ValueError()
                name=PersonalMemory.clean(row["name"],100)
                if name!=row["name"] or type(row["revision"]) is not int:raise ValueError()
                previous=latest.get(name.casefold())
                if row["parent_id"]!=(previous["id"] if previous else None) or row["revision"]!=(previous["revision"]+1 if previous else 1):raise ValueError()
                mesh(**row["parameters"])
                if datetime.fromisoformat(row["created_at"]).utcoffset() is None:raise ValueError()
                seen.add(row["id"]);latest[name.casefold()]=row
        except (ValueError,TypeError,KeyError,AttributeError) as exc:raise PersistenceIntegrityError("Invalid geometry revision") from exc
        return data["items"]
    def list(self):return self.validate(self.store.read(self.default()))
    def save(self,name,parent_id,parameters):
        name=PersonalMemory.clean(name,100)
        mesh(**parameters)
        def mutate(data):
            rows=self.validate(data)
            if len(rows)>=self.LIMIT:raise ValueError("Revision capacity reached")
            previous=next((r for r in reversed(rows) if r["name"].casefold()==name.casefold()),None)
            if parent_id!=(previous["id"] if previous else None):raise ValueError("Load latest revision before saving")
            row={"id":str(uuid4()),"name":name,"parent_id":parent_id,"revision":previous["revision"]+1 if previous else 1,"parameters":parameters,"created_at":datetime.now(UTC).isoformat()}
            rows.append(row);self.validate(data);return row
        return self.store.update(mutate,self.default())
    def get(self,identifier):
        row=next((r for r in self.list() if r["id"]==identifier),None)
        if not row:raise KeyError("Revision not found")
        return {"success":True,"revision":row,"model":mesh(**row["parameters"])}

def export_stl(shape,width,depth,height):
    model=mesh(shape,width,depth,height)
    vertices=model["vertices"];triangles=[]
    for f in model["faces"]:
        for i in range(1,len(f)-1):
            triangles.append((vertices[f[0]-1],vertices[f[i]-1],vertices[f[i+1]-1]))
    lines=["solid educational_primitive"]
    fmt=lambda v:" ".join(format(x,".9g") for x in v)
    for a,b,c in triangles:
        u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
        normal=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        length=math.sqrt(sum(n*n for n in normal))
        if length<=0:raise ValueError("Degenerate triangle")
        lines.extend(["facet normal "+fmt([x/length for x in normal]),"  outer loop",*["    vertex "+fmt(p) for p in (a,b,c)],"  endloop","endfacet"])
    lines.append("endsolid educational_primitive")
    content="\n".join(lines)+"\n"
    artifact=ArtifactManagerService().create_artifact("exports",content,"v9_educational_solid_stl","stl")
    return {"success":True,"artifact":artifact,"triangles":len(triangles),"scope":"Abstract educational geometry, not a manufacturing design."}
