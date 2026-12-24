"""STEP import/export via build123d (Open CASCADE kernel).

Real B-rep STEP (AP214) files — not mesh conversion. Supports all seven
LUMIRA primitives. Import tessellates the B-rep back into the existing
mesh/assembly pipeline. Requires `pip install build123d` (~100 MB with OCP).
"""
import io
import math
import tempfile
from pathlib import Path

MAX_DIM = 30


def _dims(params):
    out = []
    for k in ("width", "depth", "height"):
        v = params.get(k)
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_DIM:
            raise ValueError(f"{k} must be an integer 1-{MAX_DIM}")
        out.append(v)
    return out


def _solid(params):
    import build123d as b
    shape = params.get("shape")
    w, d, h = _dims(params)
    if shape == "cuboid":
        return b.Box(w, d, h)
    if shape == "cylinder":
        return b.Cylinder(radius=min(w, d) / 2, height=h)
    if shape == "cone":
        return b.Cone(bottom_radius=min(w, d) / 2, top_radius=0.001, height=h)
    if shape == "sphere":
        return b.Sphere(radius=min(w, d, h) / 2)
    if shape == "torus":
        minor = h / 2
        major = max(min(w, d) / 2 - minor, 0.5)
        return b.Torus(major_radius=major, minor_radius=minor)
    if shape == "pyramid":
        base = b.RegularPolygon(radius=min(w, d) / math.sqrt(2), side_count=4)
        top = b.RegularPolygon(radius=0.001, side_count=4)
        with b.BuildPart() as bp:
            b.loft([base, top.moved(b.Pos(0, 0, h))])
        return bp.part
    if shape == "triangular_prism":
        tri = b.Polygon((0, 0), (w, 0), (w / 2, d))
        with b.BuildPart() as bp:
            b.extrude(tri, amount=h)
        return bp.part
    raise ValueError(f"unsupported shape for STEP: {shape}")


def export_step(params):
    """Return STEP AP214 text for a primitive. Units: millimetres."""
    solid = _solid(params)
    buf = io.BytesIO()
    import build123d as b
    b.export_step(solid, buf, unit=b.Unit.MM)
    text = buf.getvalue().decode("utf-8")
    if "ISO-10303-21" not in text or "MANIFOLD_SOLID_BREP" not in text:
        raise RuntimeError("kernel produced invalid STEP output")
    return {"success": True, "format": "step", "schema": "AP214",
            "units": "mm", "content": text,
            "volume_mm3": round(float(solid.volume), 3),
            "note": "B-rep solid via Open CASCADE (build123d). Dimensions are "
                    "abstract LUMIRA units exported as mm."}


def import_step(content):
    """Import a STEP file -> tessellated mesh {vertices, faces} for the pipeline."""
    if not isinstance(content, str) or not content.strip():
        raise ValueError("STEP content is required")
    if len(content) > 50_000_000:
        raise ValueError("STEP file exceeds 50 MB limit")
    if "ISO-10303-21" not in content[:2000]:
        raise ValueError("not a STEP file (missing ISO-10303-21 header)")
    import build123d as b
    with tempfile.NamedTemporaryFile(suffix=".step", delete=False, mode="w", encoding="utf-8") as f:
        f.write(content)
        tmp = f.name
    try:
        shape = b.import_step(tmp)
    finally:
        Path(tmp).unlink(missing_ok=True)
    verts_raw, tris = shape.tessellate(0.05)
    verts = [[round(v.X, 6), round(v.Y, 6), round(v.Z, 6)] for v in verts_raw]
    faces = [[int(i) + 1 for i in tri] for tri in tris]
    if not verts or not faces:
        raise ValueError("STEP file contains no tessellatable geometry")
    return {"success": True, "format": "step", "vertices": verts, "faces": faces,
            "volume_mm3": round(float(shape.volume), 3),
            "note": "Tessellated B-rep at 0.05 tolerance; curved surfaces are "
                    "approximated by triangles."}


def export_assembly_step(parts):
    """Multi-body STEP assembly: list of {shape,width,depth,height,x,y,z}.
    Each part built parametrically then placed; exported as one AP214
    compound. Max 25 parts."""
    if not isinstance(parts, list) or not 1 <= len(parts) <= 25:
        raise ValueError("parts must be a list of 1-25 components")
    import build123d as b
    solids = []
    for i, p in enumerate(parts):
        if not isinstance(p, dict):
            raise ValueError(f"part {i} must be an object")
        dims = _dims({k: p.get(k) for k in ("width", "depth", "height")})
        shape = {"shape": p.get("shape"), "width": dims[0], "depth": dims[1], "height": dims[2]}
        solid = _solid(shape)
        pos = [p.get("x", 0), p.get("y", 0), p.get("z", 0)]
        for v in pos:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not -1e4 <= v <= 1e4:
                raise ValueError(f"part {i} position out of range")
        solids.append(solid.moved(b.Pos(*pos)))
    compound = b.Compound(children=solids) if len(solids) > 1 else solids[0]
    buf = io.BytesIO()
    b.export_step(compound, buf, unit=b.Unit.MM)
    text = buf.getvalue().decode("utf-8")
    if "ISO-10303-21" not in text:
        raise RuntimeError("kernel produced invalid STEP output")
    return {"success": True, "format": "step", "schema": "AP214", "units": "mm",
            "parts": len(solids), "content": text,
            "note": "Compound assembly of parametric solids; positions in mm."}
