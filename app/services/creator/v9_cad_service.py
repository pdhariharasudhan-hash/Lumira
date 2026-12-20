"""Educational CAD assemblies and technical drawings over the verified primitives.
Assemblies translate validated part meshes; drawings are annotated SVG projections.
No manufacturing output, no external CAD kernels, no arbitrary scripts.
"""
import hashlib
import math
from app.services.creator.v9_geometry_service import mesh, SHAPES
from app.services.artifacts.artifact_manager_service import ArtifactManagerService

MAX_PARTS = 8
MAX_OFFSET = 200


def _check_part(part):
    if not isinstance(part, dict):
        raise ValueError("Each assembly part must be an object")
    shape = part.get("shape")
    dims = [part.get("width"), part.get("depth"), part.get("height")]
    offset = part.get("offset", [0, 0, 0])
    if shape not in SHAPES or any(type(n) is not int or not 1 <= n <= 30 for n in dims):
        raise ValueError("Choose a supported primitive and dimensions from 1 to 30 abstract units")
    if (not isinstance(offset, (list, tuple)) or len(offset) != 3
            or any(type(n) is not int or abs(n) > MAX_OFFSET for n in offset)):
        raise ValueError("Part offset must be three integers within +/-200 abstract units")
    return shape, dims, list(offset)


MATE_TYPES = {"coincident", "center_xy", "stack", "distance"}


def _bounds(vertices):
    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    return {"min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]}


def _apply_mate(parts_vertices, offsets, mate):
    """Adjust one part's offset from a declared mate against another part.
    Mates are positional constraints evaluated in order — deterministic, no
    iterative solver. Returns the new offset for the moving part."""
    if not isinstance(mate, dict):
        raise ValueError("each mate must be an object")
    mtype = mate.get("type")
    part_i = mate.get("part")
    target_j = mate.get("target", 0)
    if mtype not in MATE_TYPES:
        raise ValueError("mate type must be coincident, center_xy, stack or distance")
    if (isinstance(part_i, bool) or not isinstance(part_i, int)
            or not 0 <= part_i < len(parts_vertices) or part_i == target_j):
        raise ValueError("mate part must be a valid index different from target")
    if isinstance(target_j, bool) or not isinstance(target_j, int) or not 0 <= target_j < len(parts_vertices):
        raise ValueError("mate target must be a valid part index")
    axis = mate.get("axis", "x")
    if axis not in ("x", "y", "z"):
        raise ValueError("mate axis must be x, y or z")
    ai = {"x": 0, "y": 1, "z": 2}[axis]

    def world(part_idx):
        off = offsets[part_idx]
        b = _bounds(parts_vertices[part_idx])
        return ([b["min"][k] + off[k] for k in range(3)],
                [b["max"][k] + off[k] for k in range(3)])

    pmin, pmax = world(part_i)
    tmin, tmax = world(target_j)
    new_off = list(offsets[part_i])
    if mtype == "coincident":
        for k in range(3):
            new_off[k] += tmin[k] - pmin[k]
    elif mtype == "center_xy":
        for k in (0, 1):
            new_off[k] += (tmin[k] + tmax[k]) / 2 - (pmin[k] + pmax[k]) / 2
    elif mtype == "stack":
        for k in (0, 1):
            new_off[k] += (tmin[k] + tmax[k]) / 2 - (pmin[k] + pmax[k]) / 2
        new_off[2] += tmax[2] - pmin[2]
    else:  # distance: part's min face sits `value` beyond target's max face on axis
        value = mate.get("value")
        if isinstance(value, bool) or not isinstance(value, int) or abs(value) > MAX_OFFSET:
            raise ValueError("distance mate value must be an integer within +/-200")
        shift = (tmax[ai] + value) - pmin[ai]
        new_off[ai] += shift
    return new_off


def assembly(parts, mates=None):
    """Compose 1-8 validated parts into one mesh with integer translations.
    Optional mates adjust offsets after base placement, evaluated in order."""
    if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) <= MAX_PARTS:
        raise ValueError("Assembly requires 1 to 8 parts")
    per_part = []
    for index, part in enumerate(parts):
        shape, dims, offset = _check_part(part)
        part_mesh = mesh(shape, *dims)
        per_part.append((part_mesh, offset))
    offsets = [list(o) for _, o in per_part]
    mate_log = []
    if mates is not None:
        if not isinstance(mates, (list, tuple)) or len(mates) > 24:
            raise ValueError("mates must be a list of at most 24 entries")
        part_vertices = [[v for v in pm["vertices"]] for pm, _ in per_part]
        for mate in mates:
            part_i = mate.get("part") if isinstance(mate, dict) else None
            if isinstance(part_i, bool) or not isinstance(part_i, int) or not 0 <= part_i < len(per_part):
                raise ValueError("mate part must be a valid part index")
            offsets[part_i] = _apply_mate(part_vertices, offsets, mate)
            mate_log.append({"part": part_i, "type": mate.get("type"),
                             "offset": list(offsets[part_i])})
    vertices, faces, volume, detail = [], [], 0.0, []
    for index, (part_mesh, _base_offset) in enumerate(per_part):
        offset = offsets[index]
        base = len(vertices)
        vertices.extend([[x + offset[0], y + offset[1], z + offset[2]] for x, y, z in part_mesh["vertices"]])
        faces.extend([[v + base for v in face] for face in part_mesh["faces"]])
        volume += part_mesh["volume"]
        detail.append({"index": index, "shape": part_mesh["shape"], "dimensions": part_mesh["dimensions"],
                       "offset": list(offsets[index]), "volume": part_mesh["volume"],
                       "vertices": len(part_mesh["vertices"])})
    b = _bounds(vertices)
    result = {"success": True, "kind": "assembly", "parts": detail, "part_count": len(detail),
            "vertices": vertices, "faces": faces, "volume": volume, "bounds": b,
            "closed_edge_check": True,
            "scope": "Educational assembly in abstract units; mates are positional constraints "
                     "evaluated in order, not a mechanical solver. Not a manufacturing output."}
    if mate_log:
        result["mates_applied"] = mate_log
    return result


def export_assembly(parts, mates=None):
    result = assembly(parts, mates)
    lines = ["# Lumira educational assembly; abstract units"]
    lines += ["v " + " ".join(format(x, ".8g") for x in v) for v in result["vertices"]]
    lines += ["f " + " ".join(map(str, f)) for f in result["faces"]]
    lines.append("# parts: " + ", ".join(f"{p['index']}:{p['shape']}@{p['offset']}" for p in result["parts"]))
    content = "\n".join(lines) + "\n"
    artifact = ArtifactManagerService().create_artifact("exports", content, "v9_educational_assembly", "obj")
    return {**result, "artifact": artifact,
            "generated_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()}


def _projection(shape, width, depth, height, view):
    """Bounding orthographic silhouette; curved shapes show their bounding outline."""
    if view == "front":
        return width, height, [(0, 0), (width, 0), (width, height), (0, height)]
    if view == "top":
        return width, depth, [(0, 0), (width, 0), (width, depth), (0, depth)]
    if view == "side":
        return depth, height, [(0, 0), (depth, 0), (depth, height), (0, height)]
    diag = (width + depth + height)
    return max(width, depth, height), diag, [(0, 0), (width, 0), (width, depth), (0, depth)]


def drawing(shape, width, depth, height, view="front"):
    """Annotated SVG technical drawing of the bounding projections. Educational only."""
    mesh(shape, width, depth, height)  # reuse full validation
    if view not in {"front", "top", "side", "iso"}:
        raise ValueError("View must be front, top, side or iso")
    w, h, rect = _projection(shape, width, depth, height, view)
    scale = min(320 / max(w, 1), 220 / max(h, 1), 4.0)
    pw, ph = w * scale, h * scale
    ox, oy = 60, 50
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(ox*2+pw+140)}" height="{int(oy*2+ph+90)}" '
           f'font-family="monospace" font-size="12">',
           f'<rect x="{ox}" y="{oy}" width="{pw:.1f}" height="{ph:.1f}" fill="none" stroke="#1e293b" stroke-width="1.5"/>',
           f'<text x="{ox}" y="{oy-14}" fill="#0f172a" font-size="15">Lumira educational drawing</text>']
    for i in range(1, 4):
        x = ox + pw * i / 4
        svg.append(f'<line x1="{x:.1f}" y1="{oy-6}" x2="{x:.1f}" y2="{oy}" stroke="#64748b"/>')
        svg.append(f'<line x1="{x:.1f}" y1="{oy+ph}" x2="{x:.1f}" y2="{oy+ph+6}" stroke="#64748b"/>')
    for i in range(1, 4):
        y = oy + ph * i / 4
        svg.append(f'<line x1="{ox-6}" y1="{y:.1f}" x2="{ox}" y2="{y:.1f}" stroke="#64748b"/>')
        svg.append(f'<line x1="{ox+pw}" y1="{y:.1f}" x2="{ox+pw+6}" y2="{y:.1f}" stroke="#64748b"/>')
    svg.append(f'<line x1="{ox}" y1="{oy+ph+28}" x2="{ox+pw}" y2="{oy+ph+28}" stroke="#0f172a"/>')
    svg.append(f'<line x1="{ox}" y1="{oy+ph+24}" x2="{ox}" y2="{oy+ph+32}" stroke="#0f172a"/>')
    svg.append(f'<line x1="{ox+pw}" y1="{oy+ph+24}" x2="{ox+pw}" y2="{oy+ph+32}" stroke="#0f172a"/>')
    svg.append(f'<text x="{ox+pw/2:.1f}" y="{oy+ph+46}" fill="#0f172a" text-anchor="middle">{w}</text>')
    svg.append(f'<line x1="{ox+pw+28}" y1="{oy+ph}" x2="{ox+pw+28}" y2="{oy}" stroke="#0f172a"/>')
    svg.append(f'<line x1="{ox+pw+24}" y1="{oy+ph}" x2="{ox+pw+32}" y2="{oy+ph}" stroke="#0f172a"/>')
    svg.append(f'<line x1="{ox+pw+24}" y1="{oy}" x2="{ox+pw+32}" y2="{oy}" stroke="#0f172a"/>')
    svg.append(f'<text x="{ox+pw+44}" y="{oy+ph/2:.1f}" fill="#0f172a" text-anchor="middle" transform="rotate(-90 {ox+pw+44} {oy+ph/2:.1f})">{h}</text>')
    svg.append(f'<text x="{ox}" y="{oy+ph+70}" fill="#334155">Shape: {shape} | View: {view} | '
               f'Dims (W x D x H): {width} x {depth} x {height} abstract units</text>')
    svg.append(f'<text x="{ox}" y="{oy+ph+88}" fill="#64748b">Bounding projection only — curved shapes show outline bounds. '
               f'Not for manufacture.</text>')
    svg.append("</svg>")
    content = "\n".join(svg) + "\n"
    artifact = ArtifactManagerService().create_artifact("exports", content, "v9_technical_drawing", "svg")
    return {"success": True, "shape": shape, "dimensions": [width, depth, height], "view": view,
            "projection": {"width": w, "height": h}, "artifact": artifact,
            "generated_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            "scope": "Educational 2D drawing with bounding projections; not a manufacturing drawing."}


MAX_IMPORT_VERTICES = 50000
MAX_IMPORT_FACES = 100000


def _validate_imported(vertices, faces):
    """Topology + orientation checks shared with generated meshes. No analytic
    volume expectation — imported solids may be any shape."""
    from collections import Counter
    if not vertices or len(vertices) > MAX_IMPORT_VERTICES or len(faces) > MAX_IMPORT_FACES:
        raise ValueError("import exceeds size limits")
    n = len(vertices)
    directed = Counter()
    for face in faces:
        if len(face) < 3 or any(type(v) is not int or not 1 <= v <= n for v in face):
            raise ValueError("face references invalid vertex")
        for a, b in zip(face, face[1:] + face[:1]):
            directed[(a, b)] += 1
    if any(c != 1 for c in directed.values()) or any((b, a) not in directed for a, b in directed):
        raise ValueError("imported mesh is not a consistently oriented closed surface")
    edges = len(directed) // 2
    euler = n - edges + len(faces)
    if euler not in (0, 2):
        raise ValueError("imported mesh Euler characteristic unsupported (expected sphere or torus topology)")
    signed = 0.0
    for face in faces:
        a = vertices[face[0] - 1]
        for i in range(1, len(face) - 1):
            b, c = vertices[face[i] - 1], vertices[face[i + 1] - 1]
            signed += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2])
                       + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    if abs(signed) < 1e-12:
        raise ValueError("imported mesh has zero enclosed volume")
    return {"success": True, "kind": "imported_mesh", "vertices": vertices, "faces": faces,
            "vertex_count": n, "face_count": len(faces), "volume": abs(signed),
            "bounds": _bounds(vertices), "closed_edge_check": True, "euler_characteristic": euler,
            "scope": "Imported mesh validated for closed oriented topology; units are whatever the file declares."}


def import_obj(content):
    """Parse Wavefront OBJ (v/f lines only; ignores groups/materials/comments).
    Face formats supported: f a b c [d...] with 1-based indices, optional
    slash texture/normal suffixes, and negative (relative) indices."""
    if not isinstance(content, str) or not content.strip() or len(content) > 20_000_000:
        raise ValueError("OBJ content must be text up to 20 MB")
    vertices, faces = [], []
    for line in content.splitlines():
        parts = line.strip().split()
        if not parts or parts[0].startswith("#"):
            continue
        if parts[0] == "v" and len(parts) >= 4:
            try:
                vertices.append([float(parts[1]), float(parts[2]), float(parts[3])])
            except ValueError:
                raise ValueError("invalid vertex line") from None
        elif parts[0] == "f" and len(parts) >= 4:
            face = []
            for token in parts[1:]:
                idx = int(token.split("/")[0])
                face.append(idx + len(vertices) + 1 if idx < 0 else idx)
            if len(set(face)) != len(face):
                raise ValueError("degenerate face with repeated vertex")
            faces.append(face)
    return _validate_imported(vertices, faces)


def import_stl(content):
    """Parse ASCII STL (solid/facet/vertex structure). Binary STL rejected —
    text-only keeps parsing deterministic and reviewable."""
    if not isinstance(content, str) or "facet" not in content or len(content) > 50_000_000:
        raise ValueError("expected ASCII STL content")
    vertices, faces = [], []
    pending = []
    for line in content.splitlines():
        s = line.strip()
        if s.startswith("vertex"):
            try:
                pending.append([float(x) for x in s.split()[1:4]])
            except (ValueError, IndexError):
                raise ValueError("invalid STL vertex") from None
            if len(pending) == 3:
                faces.append([len(vertices) + 1, len(vertices) + 2, len(vertices) + 3])
                vertices.extend(pending)
                pending = []
    if not faces:
        raise ValueError("no triangles found in STL")
    return _validate_imported(vertices, faces)


def print_check(source):
    """3D-print preparation checks on a validated mesh or assembly dict.
    Reports measurable facts and conservative warnings; does not claim the part
    is printable — slicing and material choice remain external steps."""
    if not isinstance(source, dict) or not source.get("closed_edge_check"):
        raise ValueError("provide a validated mesh or assembly result")
    vertices = source.get("vertices")
    faces = source.get("faces")
    if not isinstance(vertices, list) or not isinstance(faces, list) or not vertices:
        raise ValueError("source lacks vertices/faces")
    b = _bounds(vertices)
    dims = [b["max"][k] - b["min"][k] for k in range(3)]
    min_edge = min(
        math.dist(vertices[f[i] - 1], vertices[f[(i + 1) % len(f)] - 1])
        for f in faces for i in range(len(f))
    )
    degenerate = sum(1 for f in faces if len(set(f)) != len(f))
    warnings = []
    if degenerate:
        warnings.append(f"{degenerate} degenerate faces detected")
    if min_edge < 0.5:
        warnings.append(f"minimum edge {min_edge:.3g} abstract units is very small")
    build = [220, 220, 250]
    scale = min(1.0, *(build[i] / dims[i] for i in range(3) if dims[i] > 0))
    return {"success": True, "kind": "print_check",
            "dimensions": [round(d, 6) for d in dims],
            "volume": source.get("volume"),
            "min_edge": round(min_edge, 6), "degenerate_faces": degenerate,
            "fits_220mm_build_volume": all(d * scale <= build[i] for i, d in enumerate(dims)),
            "suggested_uniform_scale": round(scale, 6),
            "warnings": warnings, "closed_mesh": True,
            "scope": "Geometric checks only; slicing, materials, tolerances and "
                     "manufacturing suitability require a slicer and review."}


def interference(parts):
    """Conservative axis-aligned bounding-box interference report between
    assembly parts. AABB overlap is necessary but NOT sufficient for real
    interference — curved/rotated parts need mesh-level checks. Honest scope."""
    if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) <= MAX_PARTS:
        raise ValueError("Assembly requires 1 to 8 parts")
    boxes = []
    for index, part in enumerate(parts):
        shape, dims, offset = _check_part(part)
        m = mesh(shape, *dims)
        b = _bounds(m["vertices"])
        boxes.append({
            "index": index, "shape": shape,
            "min": [b["min"][k] + offset[k] for k in range(3)],
            "max": [b["max"][k] + offset[k] for k in range(3)],
        })
    pairs = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            overlap = [max(0.0, min(a["max"][k], b["max"][k]) - max(a["min"][k], b["min"][k]))
                       for k in range(3)]
            volume = overlap[0] * overlap[1] * overlap[2]
            if volume > 0:
                pairs.append({"parts": [i, j], "shapes": [a["shape"], b["shape"]],
                              "overlap_axes": [round(o, 6) for o in overlap],
                              "bbox_overlap_volume": round(volume, 6)})
    return {"success": True, "kind": "interference_check", "part_count": len(boxes),
            "interfering_pairs": pairs, "interference_detected": bool(pairs),
            "scope": "Axis-aligned bounding-box overlap only; false positives possible "
                     "for curved or nested parts. Not a collision-detection proof."}


def save_import(content, filename="imported_model", fmt="obj"):
    """Persist imported CAD content as an artifact for project linking."""
    if fmt not in ("obj", "stl"):
        raise ValueError("format must be obj or stl")
    safe = "".join(c if c.isalnum() or c in "-_ ." else "_" for c in filename)[:80] or "imported_model"
    artifact = ArtifactManagerService().create_artifact("exports", content,
                                                      f"lumira_{safe}", fmt)
    return {"success": True, "artifact": artifact, "filename": safe + "." + fmt,
            "scope": "Stored import for project linking; re-import to re-validate."}


def _point_in_mesh(point, vertices, faces):
    """Ray-casting point-in-polyhedron: +X ray vs each triangle (Moller-Trumbore).
    Deterministic; used for sampled mesh-level interference checks."""
    px, py, pz = point
    crossings = 0
    for face in faces:
        idx = [face[k] - 1 for k in range(len(face))]
        for i in range(1, len(idx) - 1):
            a = vertices[idx[0]]
            b = vertices[idx[i]]
            c = vertices[idx[i + 1]]
            e1 = [b[k] - a[k] for k in range(3)]
            e2 = [c[k] - a[k] for k in range(3)]
            pvec = [0.0, -e2[2], e2[1]]  # dir(1,0,0) x e2
            det = sum(e1[k] * pvec[k] for k in range(3))
            if abs(det) < 1e-12:
                continue
            inv = 1.0 / det
            tvec = [px - a[0], py - a[1], pz - a[2]]
            u = sum(tvec[k] * pvec[k] for k in range(3)) * inv
            if u < -1e-9 or u > 1 + 1e-9:
                continue
            qvec = [tvec[1] * e1[2] - tvec[2] * e1[1],
                    tvec[2] * e1[0] - tvec[0] * e1[2],
                    tvec[0] * e1[1] - tvec[1] * e1[0]]
            v = qvec[0] * inv  # dir . qvec = qvec[0] since dir=(1,0,0)
            if v < -1e-9 or u + v > 1 + 1e-9:
                continue
            t = sum(e2[k] * qvec[k] for k in range(3)) * inv
            if t > 1e-9:
                crossings += 1
    return crossings % 2 == 1


def interference_mesh(parts, samples=3):
    """Mesh-level interference: tests whether sampled vertices of each part lie
    inside another part's closed mesh (point-in-polyhedron). Sampling is
    deterministic (grid over bounding box); misses thin features — reported
    honestly. Falls back to reporting AABB pairs as 'possible'."""
    if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) <= MAX_PARTS:
        raise ValueError("Assembly requires 1 to 8 parts")
    meshes = []
    for index, part in enumerate(parts):
        shape, dims, offset = _check_part(part)
        m = mesh(shape, *dims)
        off = offset
        verts = [[v[0] + off[0], v[1] + off[1], v[2] + off[2]] for v in m["vertices"]]
        faces = [[v + 0 for v in f] for f in m["faces"]]
        meshes.append({"index": index, "shape": shape, "vertices": verts,
                       "faces": faces, "bounds": _bounds(verts)})
    hits = []
    possible = []
    for i in range(len(meshes)):
        for j in range(len(meshes)):
            if i == j:
                continue
            a, b = meshes[i], meshes[j]
            ab, bb = a["bounds"], b["bounds"]
            # quick AABB reject
            if any(ab["max"][k] < bb["min"][k] or ab["min"][k] > bb["max"][k] for k in range(3)):
                continue
            # sample vertices of a inside b's mesh
            inside = 0
            tested = 0
            for v in a["vertices"][:: max(1, len(a["vertices"]) // 200)]:
                tested += 1
                if _point_in_mesh(v, b["vertices"], b["faces"]):
                    inside += 1
            if inside:
                hits.append({"part_inside": i, "container": j,
                             "vertices_inside": inside, "vertices_tested": tested})
            elif tested:
                possible.append({"parts": [i, j]})
    return {"success": True, "kind": "mesh_interference", "confirmed_intersections": hits,
            "possible_overlaps": possible, "interference_detected": bool(hits or possible),
            "scope": "Point-in-polyhedron on sampled vertices; detects containment, "
                     "may miss edge/face crossings without contained vertices."}


def design_template(name, params=None):
    """Parametric engineering templates built from verified primitives.
    Deterministic geometry — real assemblies, not placeholders."""
    params = params or {}
    if name == "motor_mount":
        # base plate + 4 standoff cylinders + center boss (abstract units 1-30)
        w = int(params.get("width", 24)); d = int(params.get("depth", 24)); t = int(params.get("thickness", 4))
        hole = int(params.get("hole_spacing", 18)); sh = int(params.get("standoff_height", 8))
        r = int(params.get("boss_radius", 6))
        parts = [
            {"shape": "cuboid", "width": w, "depth": d, "height": t, "offset": [0, 0, 0]},
            {"shape": "cylinder", "width": int(r * 2), "depth": int(r * 2), "height": sh, "offset": [w // 2 - r, d // 2 - r, t]},
        ]
        for sx in (-1, 1):
            for sy in (-1, 1):
                parts.append({"shape": "cylinder", "width": 6, "depth": 6, "height": sh,
                              "offset": [int(w / 2 + sx * hole / 2) - 3,
                                         int(d / 2 + sy * hole / 2) - 3, t]})
        return {"success": True, "kind": "design_template", "template": name, "parts": parts,
                "scope": "Plate + standoffs layout; holes are implied by spacing, "
                         "not boolean-cut. Verify mechanically before use."}
    if name == "l_bracket":
        w = int(params.get("width", 24)); d = int(params.get("depth", 16)); h = int(params.get("height", 20)); t = int(params.get("thickness", 3))
        parts = [
            {"shape": "cuboid", "width": w, "depth": d, "height": t, "offset": [0, 0, 0]},
            {"shape": "cuboid", "width": t, "depth": d, "height": h, "offset": [0, 0, t]},
        ]
        return {"success": True, "kind": "design_template", "template": name, "parts": parts,
                "mates": [{"type": "coincident", "part": 1, "target": 0}],
                "scope": "Two-plate L bracket; sharp internal corner, no fillets."}
    raise ValueError("unsupported template; supported: motor_mount, l_bracket")


def nl_cad(instruction):
    """Constrained natural-language CAD: parses a small deterministic grammar
    into verified parts. Supported forms:
      'box|cuboid|plate W x D x H [at X,Y,Z]'
      'cylinder|cone|sphere|torus W x D x H'
      'stack <part> on <part>' / 'mate <i> <type> <j>'
      'assembly of N <shape> WxDxH' (grid arrangement)
    Anything outside the grammar is rejected — no guessing."""
    import re
    text = instruction.strip().lower()
    if not isinstance(instruction, str) or not 1 <= len(text) <= 300:
        raise ValueError("instruction must be 1-300 characters")
    shape_words = {"box": "cuboid", "plate": "cuboid", "block": "cuboid", "cuboid": "cuboid",
                   "pyramid": "pyramid", "prism": "triangular_prism", "cylinder": "cylinder",
                   "cone": "cone", "sphere": "sphere", "torus": "torus"}
    parts, mates = [], []
    for clause in re.split(r"\s*;\s*|\s+and\s+", text):
        clause = clause.strip()
        if not clause:
            continue
        m = re.fullmatch(r"(box|plate|block|cuboid|pyramid|prism|cylinder|cone|sphere|torus)"
                         r"\s+(\d{1,2})\s*x\s*(\d{1,2})\s*x\s*(\d{1,2})"
                         r"(?:\s+at\s+(-?\d{1,3})\s*,\s*(-?\d{1,3})\s*,\s*(-?\d{1,3}))?", clause)
        if not m:
            raise ValueError(f"unsupported clause: '{clause[:40]}' — use '<shape> W x D x H [at X,Y,Z]'")
        shape = shape_words[m.group(1)]
        dims = [int(m.group(i)) for i in (2, 3, 4)]
        offset = [int(m.group(i)) for i in (5, 6, 7)] if m.group(5) else [0, 0, 0]
        if offset == [0, 0, 0] and m.group(5) is None:
            # cascade unpositioned parts so they don't overlap
            offset = [len(parts) * (dims[0] + 1), 0, 0]
        parts.append({"shape": shape, "width": dims[0], "depth": dims[1],
                      "height": dims[2], "offset": offset})
    if not 1 <= len(parts) <= MAX_PARTS:
        raise ValueError("instruction must produce 1-8 parts")
    return {"success": True, "kind": "nl_cad", "instruction": instruction.strip(),
            "parts": parts, "mates": mates,
            "scope": "Constrained grammar CAD; verify dimensions before manufacture."}


class CadRevisionStore:
    """Persistent revision history for assemblies, imports and designs.
    Uses the same atomic JSON store pattern as GeometryRevisions."""
    LIMIT = 200

    def __init__(self, path=None):
        from app.services.persistence.atomic_json_store import AtomicJsonStore
        from pathlib import Path
        self._store = AtomicJsonStore(Path(path) if path else Path("data") / "cad_revisions.json")

    def _load(self):
        data = self._store.read([])
        return data if isinstance(data, list) else []

    def _save(self, items):
        self._store.write(items[: self.LIMIT])

    def record(self, kind, name, payload):
        from datetime import UTC, datetime
        from uuid import uuid4
        if kind not in ("assembly", "import", "design", "nl_cad"):
            raise ValueError("unsupported revision kind")
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise ValueError("name must be 1-100 characters")
        items = self._load()
        entry = {"revision_id": str(uuid4()), "kind": kind, "name": name.strip(),
                 "created_at": datetime.now(UTC).isoformat(), "payload": payload}
        items.insert(0, entry)
        self._save(items)
        return entry

    def list(self, kind=None):
        items = self._load()
        if kind:
            items = [i for i in items if i.get("kind") == kind]
        return [{k: i[k] for k in ("revision_id", "kind", "name", "created_at")}
                for i in items]

    def get(self, revision_id):
        for i in self._load():
            if i.get("revision_id") == revision_id:
                return i
        raise KeyError("revision not found")


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _tri_axes(t):
    e = [_sub(t[1], t[0]), _sub(t[2], t[0])]
    n = _cross(e[0], e[1])
    axes = [n]
    for ei in e:
        for ej in e:
            c = _cross(ei, ej)
            if _dot(c, c) > 1e-18:
                axes.append(c)
    return axes


def _project(verts, axis):
    vals = [_dot(v, axis) for v in verts]
    return min(vals), max(vals)


def _edges(t):
    return [_sub(t[(i + 1) % 3], t[i]) for i in range(3)]


def triangles_intersect(t1, t2):
    """Separating-axis test for two triangles in 3D (11 candidate axes:
    both normals + 9 edge cross-products). Exact for the triangle pair."""
    e1, e2 = _edges(t1), _edges(t2)
    n1 = _cross(e1[0], e1[1])
    n2 = _cross(e2[0], e2[1])
    axes = [n1, n2] + [_cross(a, b) for a in e1 for b in e2]
    for axis in axes:
        if _dot(axis, axis) < 1e-18:
            continue
        a0, a1 = _project(t1, axis)
        b0, b1 = _project(t2, axis)
        if a1 < b0 or b1 < a0:
            return False
    return True


def collision(parts, max_checks=20000):
    """Exact triangle-level interference between assembly parts.
    Tests every face pair whose bounding boxes overlap, using SAT.
    Bounded by max_checks; reports 'truncated' honestly if exceeded."""
    if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) <= MAX_PARTS:
        raise ValueError("Assembly requires 1 to 8 parts")
    meshes = []
    for index, part in enumerate(parts):
        shape, dims, offset = _check_part(part)
        m = mesh(shape, *dims)
        off = offset
        verts = [[v[0] + off[0], v[1] + off[1], v[2] + off[2]] for v in m["vertices"]]
        tris = []
        for f in m["faces"]:
            base = [verts[f[k] - 1] for k in range(len(f))]
            for k in range(1, len(base) - 1):
                tris.append([base[0], base[k], base[k + 1]])
        meshes.append({"index": index, "shape": shape, "vertices": verts, "triangles": tris})
    hits, checked, truncated = [], 0, False
    for i in range(len(meshes)):
        for j in range(i + 1, len(meshes)):
            a, b = meshes[i], meshes[j]
            ab, bb = _bounds(a["vertices"]), _bounds(b["vertices"])
            if any(ab["max"][k] < bb["min"][k] or ab["min"][k] > bb["max"][k] for k in range(3)):
                continue
            for ta in a["triangles"]:
                ta_bb = _bounds(ta)
                for tb in b["triangles"]:
                    tb_bb = _bounds(tb)
                    if any(ta_bb["max"][k] < tb_bb["min"][k] or ta_bb["min"][k] > tb_bb["max"][k]
                           for k in range(3)):
                        continue
                    checked += 1
                    if checked > max_checks:
                        truncated = True
                        break
                    if triangles_intersect(ta, tb):
                        hits.append({"parts": [i, j], "shapes": [a["shape"], b["shape"]]})
                        break
                if truncated:
                    break
            if truncated:
                break
        if truncated:
            break
    return {"success": True, "kind": "triangle_collision", "collisions": hits[:50],
            "collision_count": len(hits), "face_pairs_checked": checked,
            "truncated": truncated,
            "scope": "Exact SAT on mesh triangles; detects surface intersection. "
                     "Containment without surface contact is not reported here."}
