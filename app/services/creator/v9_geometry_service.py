"""Parametric educational solids and explicit local artifact integrity checks.
No manufacturing instructions, arbitrary CAD scripts or external tool execution.
"""
from collections import Counter
import hashlib
import math
from pathlib import Path
from app.services.artifacts.artifact_manager_service import ArtifactManagerService

SHAPES = {"cuboid","pyramid","triangular_prism","cylinder","cone","sphere","torus"}
# Curved primitives are tessellated; their computed volume approaches but does
# not exactly equal the analytic value, so they use a documented tolerance.
CURVED_SHAPES = {"sphere", "torus"}
CURVED_VOLUME_TOLERANCE = 0.03
RADIAL_SEGMENTS = 24  # cylinder/cone polygon resolution
SPHERE_LAT, SPHERE_LON = 24, 32
TORUS_SEGMENTS, TORUS_TUBE = 40, 20


def _ring(radius, segments, z):
    return [
        (radius * math.cos(2 * math.pi * i / segments), radius * math.sin(2 * math.pi * i / segments), z)
        for i in range(segments)
    ]


def _cylinder_mesh(radius, height, segments=RADIAL_SEGMENTS):
    bottom = _ring(radius, segments, 0.0)
    top = _ring(radius, segments, height)
    vertices = bottom + top
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([i + 1, j + 1, segments + j + 1, segments + i + 1])
    faces.append(list(range(segments + 1, 2 * segments + 1)))
    faces.append(list(range(segments, 0, -1)))
    return vertices, faces


def _cone_mesh(radius, height, segments=RADIAL_SEGMENTS):
    base = _ring(radius, segments, 0.0)
    apex = (0.0, 0.0, height)
    vertices = base + [apex]
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([i + 1, j + 1, segments + 1])
    faces.append(list(range(segments, 0, -1)))
    return vertices, faces


def _sphere_mesh(radius, lat=SPHERE_LAT, lon=SPHERE_LON):
    vertices = [(0.0, 0.0, radius)]
    for i in range(1, lat):
        phi = math.pi * i / lat
        for j in range(lon):
            theta = 2 * math.pi * j / lon
            vertices.append((
                radius * math.sin(phi) * math.cos(theta),
                radius * math.sin(phi) * math.sin(theta),
                radius * math.cos(phi),
            ))
    vertices.append((0.0, 0.0, -radius))
    south = len(vertices)  # faces are 1-based
    faces = []
    for j in range(lon):
        jn = (j + 1) % lon
        faces.append([1, 1 + j + 1, 1 + jn + 1])
    for i in range(lat - 2):
        ring_a = 1 + i * lon
        ring_b = ring_a + lon
        for j in range(lon):
            jn = (j + 1) % lon
            faces.append([ring_a + j + 1, ring_b + j + 1, ring_b + jn + 1, ring_a + jn + 1])
    last_ring = 1 + (lat - 2) * lon
    for j in range(lon):
        jn = (j + 1) % lon
        faces.append([south, last_ring + jn + 1, last_ring + j + 1])
    return vertices, faces


def _torus_mesh(major, minor, minor_z=None, segments=TORUS_SEGMENTS, tube=TORUS_TUBE):
    if minor_z is None:
        minor_z = minor
    vertices = []
    for i in range(segments):
        u = 2 * math.pi * i / segments
        cu, su = math.cos(u), math.sin(u)
        for j in range(tube):
            v = 2 * math.pi * j / tube
            cv, sv = math.cos(v), math.sin(v)
            vertices.append((
                (major + minor * cv) * cu,
                (major + minor * cv) * su,
                minor_z * sv,
            ))
    faces = []
    for i in range(segments):
        i2 = (i + 1) % segments
        for j in range(tube):
            j2 = (j + 1) % tube
            a = i * tube + j + 1
            b = i * tube + j2 + 1
            c = i2 * tube + j2 + 1
            d = i2 * tube + j + 1
            faces.append([a, d, c, b])
    return vertices, faces


def mesh(shape,width,depth,height):
    if shape not in SHAPES or any(type(n) is not int or not 1<=n<=30 for n in (width,depth,height)):
        raise ValueError("Choose a supported primitive and dimensions from 1 to 30 abstract units")
    if shape=="cuboid":
        v=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
        f=[(4,3,2,1),(5,6,7,8),(1,2,6,5),(2,3,7,6),(3,4,8,7),(4,1,5,8)]
        volume=width*depth*height
        vertices=[[x*width,y*depth,z*height] for x,y,z in v]
    elif shape=="pyramid":
        v=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(.5,.5,1)]
        f=[(4,3,2,1),(1,2,5),(2,3,5),(3,4,5),(4,1,5)]
        volume=width*depth*height/3
        vertices=[[x*width,y*depth,z*height] for x,y,z in v]
    elif shape=="triangular_prism":
        v=[(0,0,0),(1,0,0),(.5,1,0),(0,0,1),(1,0,1),(.5,1,1)]
        f=[(3,2,1),(4,5,6),(1,2,5,4),(2,3,6,5),(3,1,4,6)]
        volume=width*depth*height/2
        vertices=[[x*width,y*depth,z*height] for x,y,z in v]
    elif shape=="cylinder":
        radius=min(width,depth)/2
        vertices,f=_cylinder_mesh(radius,height)
        cx,cy=width/2,depth/2
        vertices=[[x+cx,y+cy,z] for x,y,z in vertices]
        volume=math.pi*radius*radius*height
    elif shape=="cone":
        radius=min(width,depth)/2
        vertices,f=_cone_mesh(radius,height)
        cx,cy=width/2,depth/2
        vertices=[[x+cx,y+cy,z] for x,y,z in vertices]
        volume=math.pi*radius*radius*height/3
    elif shape=="sphere":
        radius=min(width,depth,height)/2
        vertices,f=_sphere_mesh(radius)
        cx,cy,cz=width/2,depth/2,height/2
        vertices=[[x+cx,y+cy,z+cz] for x,y,z in vertices]
        volume=4/3*math.pi*radius**3
        f=[list(x) for x in f]
    else:
        major=max(width,depth)/2
        minor=min(width,depth)/4
        minor_z=height/4
        vertices,f=_torus_mesh(major,minor,minor_z)
        cx,cy=width/2,depth/2
        vertices=[[x+cx,y+cy,z+minor_z] for x,y,z in vertices]
        volume=2*math.pi**2*major*minor*minor_z  # elliptical tube: pi*r*rz cross-section
        f=[list(x) for x in f]
    directed=Counter((a,b) for face in f for a,b in zip(face,face[1:]+face[:1]))
    # Oriented closed mesh: every directed edge appears once and its reverse once.
    if (any(n!=1 for n in directed.values())
            or any((b,a) not in directed for a,b in directed)):
        raise ValueError("Mesh topology check failed")
    edges=len(directed)//2
    expected_euler=0 if shape=="torus" else 2  # torus has genus 1
    if len(vertices)-edges+len(f)!=expected_euler:
        raise ValueError("Mesh topology check failed")
    signed=0.0
    for face in f:
        a=vertices[face[0]-1]
        for i in range(1,len(face)-1):
            b,c=vertices[face[i]-1],vertices[face[i+1]-1]
            signed+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6
    if shape in ("cylinder", "cone"):
        # Tessellated solids are polygonal prisms/cones; expected volume uses the
        # exact N-gon area 0.5*N*r^2*sin(2*pi/N), not the smooth analytic value.
        radius = min(width, depth) / 2
        expected = 0.5 * RADIAL_SEGMENTS * radius * radius * math.sin(2 * math.pi / RADIAL_SEGMENTS) * height
        if shape == "cone":
            expected /= 3
        valid = math.isclose(signed, expected, rel_tol=1e-6)
    elif shape in CURVED_SHAPES:
        valid = math.isclose(signed, volume, rel_tol=CURVED_VOLUME_TOLERANCE)
    else:
        valid = math.isclose(signed, volume, rel_tol=1e-9)
    if not valid:raise ValueError("Mesh volume check failed")
    return {"success":True,"shape":shape,"dimensions":[width,depth,height],"vertices":vertices,
            "faces":[list(x) for x in f],"volume":volume,"edges":edges,"closed_edge_check":True,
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
