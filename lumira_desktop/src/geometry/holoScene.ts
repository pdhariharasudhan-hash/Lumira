// Pure scene math for the Lumira Holo3D educational workspace.
// Software-rendered preview only: no WebGL, no external display dependency.

export type Vec3 = [number, number, number];

export interface HoloPart {
	id: string;
	label: string;
	// World-space vertices (1-based face indices, matching the backend mesh contract).
	vertices: Vec3[];
	faces: number[][];
	// Unit direction used by the exploded view.
	explodeDir: Vec3;
}

export interface HoloCamera {
	yaw: number; // degrees
	pitch: number; // degrees
	zoom: number; // percent
	panX: number; // pixels
	panY: number; // pixels
}

export interface ScreenPoint {
	x: number;
	y: number;
	depth: number;
}

export interface HoloPolygon {
	partId: string;
	faceIndex: number;
	points: string;
	depth: number;
}

export interface HoloScene {
	polygons: HoloPolygon[];
	vertexPoints: ScreenPoint[];
	partVertexOffsets: Record<string, number>;
}

const DEG = Math.PI / 180;

export function sub(a: Vec3, b: Vec3): Vec3 {
	return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
}

export function add(a: Vec3, b: Vec3): Vec3 {
	return [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
}

export function scale(a: Vec3, s: number): Vec3 {
	return [a[0] * s, a[1] * s, a[2] * s];
}

export function length(a: Vec3): number {
	return Math.hypot(a[0], a[1], a[2]);
}

export function normalize(a: Vec3): Vec3 {
	const l = length(a);
	return l > 0 ? scale(a, 1 / l) : [0, 0, 0];
}

export function centroid(vertices: Vec3[]): Vec3 {
	if (!vertices.length) return [0, 0, 0];
	const sum = vertices.reduce<Vec3>((acc, v) => add(acc, v), [0, 0, 0]);
	return scale(sum, 1 / vertices.length);
}

export function sceneCentroid(parts: HoloPart[]): Vec3 {
	return centroid(parts.flatMap((p) => p.vertices));
}

export function bounds(parts: HoloPart[]): { min: Vec3; max: Vec3 } {
	const all = parts.flatMap((p) => p.vertices);
	if (!all.length) return { min: [0, 0, 0], max: [0, 0, 0] };
	const min: Vec3 = [Infinity, Infinity, Infinity];
	const max: Vec3 = [-Infinity, -Infinity, -Infinity];
	for (const v of all) {
		for (let i = 0; i < 3; i++) {
			min[i] = Math.min(min[i], v[i]);
			max[i] = Math.max(max[i], v[i]);
		}
	}
	return { min, max };
}

export function boundingSize(parts: HoloPart[]): Vec3 {
	const { min, max } = bounds(parts);
	return [max[0] - min[0], max[1] - min[1], max[2] - min[2]];
}

// Explode each part's vertices along its explode direction. `amount` is in world
// units; callers scale it from the exploded slider and scene size.
export function explodeParts(parts: HoloPart[], amount: number): HoloPart[] {
	if (amount === 0) return parts;
	return parts.map((part) => {
		const center = centroid(part.vertices);
		const signed = part.explodeDir[0] < 0 || part.explodeDir[1] < 0 || part.explodeDir[2] < 0 ? -1 : 1;
		void signed;
		const offset = scale(part.explodeDir, amount);
		return {
			...part,
			vertices: part.vertices.map((v) => {
				// Radial component keeps single-part views readable; the stored
				// explodeDir supplies the assembly separation direction.
				const radial = normalize(sub(v, center));
				return add(v, add(scale(radial, amount * 0.15), offset));
			}),
		};
	});
}

export function rotateVec(v: Vec3, yawDeg: number, pitchDeg: number): Vec3 {
	const yaw = yawDeg * DEG;
	const pitch = pitchDeg * DEG;
	const cy = Math.cos(yaw);
	const sy = Math.sin(yaw);
	const x1 = v[0] * cy + v[2] * sy;
	const z1 = -v[0] * sy + v[2] * cy;
	const cp = Math.cos(pitch);
	const sp = Math.sin(pitch);
	const y2 = v[1] * cp - z1 * sp;
	const z2 = v[1] * sp + z1 * cp;
	return [x1, y2, z2];
}

export function projectScene(
	parts: HoloPart[],
	camera: HoloCamera,
	width: number,
	height: number,
): HoloScene {
	const center = sceneCentroid(parts);
	const scaleFactor = (Math.min(width, height) / 2) * (camera.zoom / 100) / Math.max(1, ...boundingSize(parts));
	const polygons: HoloPolygon[] = [];
	const vertexPoints: ScreenPoint[] = [];
	const partVertexOffsets: Record<string, number> = {};

	for (const part of parts) {
		const rotated = part.vertices.map((v) => rotateVec(sub(v, center), camera.yaw, camera.pitch));
		const points: ScreenPoint[] = rotated.map(([x, y, z]) => ({
			x: width / 2 + camera.panX + x * scaleFactor,
			y: height / 2 + camera.panY - y * scaleFactor,
			depth: z,
		}));
		vertexPoints.push(...points);
		partVertexOffsets[part.id] = points.reduce((s, p) => s + p.depth, 0) / Math.max(1, points.length);

		part.faces.forEach((face, faceIndex) => {
			const indices = face.map((i) => i - 1).filter((i) => i >= 0 && i < points.length);
			if (indices.length < 3) return;
			const depth = indices.reduce((s, i) => s + points[i].depth, 0) / indices.length;
			polygons.push({
				partId: part.id,
				faceIndex,
				points: indices.map((i) => `${points[i].x.toFixed(1)},${points[i].y.toFixed(1)}`).join(" "),
				depth,
			});
		});
	}

	// Painter's algorithm: farthest faces first.
	polygons.sort((a, b) => b.depth - a.depth);
	return { polygons, vertexPoints, partVertexOffsets };
}

export function edgeLengths(part: HoloPart): { a: number; b: number; length: number }[] {
	const seen = new Set<string>();
	const edges: { a: number; b: number; length: number }[] = [];
	for (const face of part.faces) {
		for (let i = 0; i < face.length; i++) {
			const a = face[i] - 1;
			const b = face[(i + 1) % face.length] - 1;
			if (a < 0 || b < 0 || a >= part.vertices.length || b >= part.vertices.length) continue;
			const key = a < b ? `${a}:${b}` : `${b}:${a}`;
			if (seen.has(key)) continue;
			seen.add(key);
			edges.push({ a, b, length: length(sub(part.vertices[a], part.vertices[b])) });
		}
	}
	return edges;
}

export function faceDetails(part: HoloPart, faceIndex: number) {
	const face = part.faces[faceIndex];
	if (!face) return null;
	const indices = face.map((i) => i - 1).filter((i) => i >= 0 && i < part.vertices.length);
	const vertices = indices.map((i) => part.vertices[i]);
	const edges: { a: Vec3; b: Vec3; length: number }[] = [];
	for (let i = 0; i < indices.length; i++) {
		const a = indices[i];
		const b = indices[(i + 1) % indices.length];
		edges.push({ a: part.vertices[a], b: part.vertices[b], length: length(sub(part.vertices[a], part.vertices[b])) });
	}
	return { faceIndex, vertexIndices: indices, vertices, edges, centroid: centroid(vertices) };
}
