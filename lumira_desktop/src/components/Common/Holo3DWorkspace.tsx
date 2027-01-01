import { useEffect, useMemo, useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";
import {
	boundingSize,
	bounds,
	explodeParts,
	faceDetails,
	projectScene,
	type HoloCamera,
	type HoloPart,
	type Vec3,
} from "../../geometry/holoScene";

type Vertex = [number, number, number];

const PART_COLORS = ["#4d8aca", "#6ea8dc", "#89bddc", "#34699e", "#4c97a0", "#79b4b4"];
const DEFAULT_CAMERA: HoloCamera = { yaw: 35, pitch: 25, zoom: 100, panX: 0, panY: 0 };

function meshToPart(id: string, label: string, model: JsonObject, offset: Vec3, explodeDir: Vec3): HoloPart | null {
	const vertices = model.vertices;
	const faces = model.faces;
	if (!Array.isArray(vertices) || !Array.isArray(faces)) return null;
	const verts = (vertices as Vertex[]).map((v) => [v[0] + offset[0], v[1] + offset[1], v[2] + offset[2]] as Vec3);
	const normalizedFaces = (faces as number[][]).filter((f) => Array.isArray(f) && f.length >= 3);
	if (!verts.length || !normalizedFaces.length) return null;
	return { id, label, vertices: verts, faces: normalizedFaces, explodeDir };
}

export function Holo3DWorkspace() {
	const [shape, setShape] = useState("cuboid");
	const [width, setWidth] = useState(6);
	const [depth, setDepth] = useState(4);
	const [height, setHeight] = useState(5);
	const [assembly, setAssembly] = useState(false);
	const [assemblyShape, setAssemblyShape] = useState("pyramid");
	const [explode, setExplode] = useState(0);
	const [annotations, setAnnotations] = useState(false);
	const [displayMode, setDisplayMode] = useState<"standard" | "cinematic">("standard");
	const [camera, setCamera] = useState<HoloCamera>(DEFAULT_CAMERA);
	const [parts, setParts] = useState<HoloPart[]>([]);
	const [volume, setVolume] = useState<number | null>(null);
	const [selected, setSelected] = useState<{ partId: string; faceIndex: number } | null>(null);
	const [busy, setBusy] = useState(false);
	const [error, setError] = useState("");
	const [drawingUrl, setDrawingUrl] = useState("");
	const [importFormat, setImportFormat] = useState<"obj" | "stl">("obj");
	const [importText, setImportText] = useState("");
	const [voiceOn, setVoiceOn] = useState(false);
	const recognitionRef = useRef<{ stop: () => void } | null>(null);
	const drag = useRef<{ x: number; y: number; pan: boolean } | null>(null);
	const pointers = useRef(new Map<number, { x: number; y: number }>());
	const pinchDist = useRef<number | null>(null);

	useEffect(() => {
		function onKey(event: KeyboardEvent) {
			const target = event.target as HTMLElement | null;
			if (target && (target.tagName === "INPUT" || target.tagName === "SELECT" || target.tagName === "TEXTAREA")) return;
			setCamera((c) => {
				switch (event.key) {
					case "ArrowLeft": return { ...c, yaw: c.yaw - 10 };
					case "ArrowRight": return { ...c, yaw: c.yaw + 10 };
					case "ArrowUp": return { ...c, pitch: Math.min(85, c.pitch + 10) };
					case "ArrowDown": return { ...c, pitch: Math.max(-85, c.pitch - 10) };
					case "+": case "=": return { ...c, zoom: Math.min(220, c.zoom + 15) };
					case "-": case "_": return { ...c, zoom: Math.max(45, c.zoom - 15) };
					case "r": case "R": return DEFAULT_CAMERA;
					default: return c;
				}
			});
			if (event.key === "e" || event.key === "E") setExplode((v) => (v > 0 ? 0 : 60));
			if (event.key === "f" || event.key === "F") setDisplayMode((m) => (m === "cinematic" ? "standard" : "cinematic"));
		}
		window.addEventListener("keydown", onKey);
		return () => window.removeEventListener("keydown", onKey);
	}, []);

	useEffect(() => {
		function onGesture(event: Event) {
			const detail = (event as CustomEvent<{ gesture?: string }>).detail;
			const gesture = detail?.gesture;
			setCamera((c) => {
				switch (gesture) {
					case "pinch": return { ...c, zoom: Math.min(220, c.zoom + 12) };
					case "fist": return { ...c, zoom: Math.max(45, c.zoom - 12) };
					case "open_palm": return DEFAULT_CAMERA;
					default: return c;
				}
			});
			if (gesture === "point") setExplode((v) => (v > 0 ? 0 : 60));
		}
		window.addEventListener("lumira:gesture", onGesture);
		return () => window.removeEventListener("lumira:gesture", onGesture);
	}, []);

	const valid = [width, depth, height].every((v) => Number.isInteger(v) && v >= 1 && v <= 30);

	async function preview() {
		if (busy || !valid) return;
		setBusy(true);
		setError("");
		setSelected(null);
		try {
			const payload = { shape, width, depth, height };
			const primary = await api.v9Creation("/mesh", "POST", payload);
			const sceneParts: HoloPart[] = [];
			const first = meshToPart("primary", `${shape} ${width}x${depth}x${height}`, primary, [0, 0, 0], [0, 0, 1]);
			if (!first) throw new Error("Primary mesh was not returned.");
			sceneParts.push(first);
			setVolume(typeof primary.volume === "number" ? primary.volume : null);
			if (assembly) {
				const dims = Array.isArray(primary.dimensions) ? (primary.dimensions as number[]) : [width, depth, height];
				const gap = Math.max(1, dims[0] * 0.5);
				const offset: Vec3 = [dims[0] + gap, 0, 0];
				const secondPayload = { shape: assemblyShape, width, depth, height };
				const secondary = await api.v9Creation("/mesh", "POST", secondPayload);
				const second = meshToPart("secondary", `${assemblyShape} ${width}x${depth}x${height}`, secondary, offset, [1, 0, 0]);
				if (!second) throw new Error("Assembly part mesh was not returned.");
				sceneParts.push(second);
			}
			setParts(sceneParts);
		} catch (exc) {
			setError(exc instanceof Error ? exc.message : "Preview unavailable.");
		} finally {
			setBusy(false);
		}
	}

	async function exportDrawing() {
		if (busy || !valid) return;
		setBusy(true);
		setError("");
		try {
			const result = await api.v9Creation("/drawing", "POST", { shape, width, depth, height, view: "front", confirmed: true });
			const artifact = result.artifact as JsonObject | undefined;
			const id = artifact && typeof artifact.artifact_id === "string" ? artifact.artifact_id : "";
			setDrawingUrl(id ? api.artifactContentUrl(id) : "");
		} catch (exc) {
			setError(exc instanceof Error ? exc.message : "Drawing export unavailable.");
		} finally {
			setBusy(false);
		}
	}

	async function importModel() {
		if (busy || !importText.trim()) return;
		setBusy(true);
		setError("");
		setSelected(null);
		try {
			const result = await api.v9Creation("/import", "POST", { format: importFormat, content: importText });
			const part = meshToPart("imported", `imported ${importFormat.toUpperCase()}`, result, [0, 0, 0], [0, 0, 1]);
			if (!part) throw new Error("Imported mesh could not be rendered.");
			setParts([part]);
			setVolume(typeof result.volume === "number" ? result.volume : null);
		} catch (exc) {
			setError(exc instanceof Error ? exc.message : "Import failed.");
		} finally {
			setBusy(false);
		}
	}

	function toggleVoice() {
		const w = window as unknown as { SpeechRecognition?: new () => { lang: string; interimResults: boolean; onresult: ((e: { results: { [i: number]: { [j: number]: { transcript: string } } } }) => void) | null; onend: (() => void) | null; start: () => void; stop: () => void }; webkitSpeechRecognition?: new () => never };
		const Ctor = w.SpeechRecognition ?? (w.webkitSpeechRecognition as never);
		if (!Ctor) { setError("Voice recognition is not available in this environment."); return; }
		if (voiceOn) {
			recognitionRef.current?.stop();
			setVoiceOn(false);
			return;
		}
		const rec = new Ctor();
		rec.lang = "en-US";
		rec.interimResults = false;
		rec.onresult = (e) => {
			const text = e.results?.[0]?.[0]?.transcript?.toLowerCase() ?? "";
			setCamera((c) => {
				if (text.includes("left")) return { ...c, yaw: c.yaw - 15 };
				if (text.includes("right")) return { ...c, yaw: c.yaw + 15 };
				if (text.includes("up")) return { ...c, pitch: Math.min(85, c.pitch + 15) };
				if (text.includes("down")) return { ...c, pitch: Math.max(-85, c.pitch - 15) };
				if (text.includes("zoom in")) return { ...c, zoom: Math.min(220, c.zoom + 20) };
				if (text.includes("zoom out")) return { ...c, zoom: Math.max(45, c.zoom - 20) };
				return c;
			});
			if (text.includes("explode")) setExplode((v) => (v > 0 ? 0 : 60));
			if (text.includes("reset")) { setCamera(DEFAULT_CAMERA); setExplode(0); }
		};
		rec.onend = () => setVoiceOn(false);
		recognitionRef.current = rec;
		rec.start();
		setVoiceOn(true);
	}

	const size = useMemo(() => {
		const b = bounds(parts);
		return [b.max[0] - b.min[0], b.max[1] - b.min[1], b.max[2] - b.min[2]] as Vec3;
	}, [parts]);
	const maxDim = Math.max(1, ...boundingSize(parts));

	const exploded = useMemo(() => explodeParts(parts, (explode / 100) * maxDim * 0.8), [parts, explode, maxDim]);
	const scene = useMemo(() => projectScene(exploded, camera, 560, 380), [exploded, camera]);

	const selectedPart = parts.find((p) => p.id === selected?.partId) ?? null;
	const selectedDetails = selected && selectedPart ? faceDetails(selectedPart, selected.faceIndex) : null;
	const longestEdge = useMemo(() => {
		let best: { part: string; length: number } | null = null;
		for (const part of parts) {
			for (const face of part.faces) {
				for (let i = 0; i < face.length; i++) {
					const a = face[i] - 1;
					const b = face[(i + 1) % face.length] - 1;
					if (a < 0 || b < 0 || a >= part.vertices.length || b >= part.vertices.length) continue;
					const d = Math.hypot(
						part.vertices[a][0] - part.vertices[b][0],
						part.vertices[a][1] - part.vertices[b][1],
						part.vertices[a][2] - part.vertices[b][2],
					);
					if (!best || d > best.length) best = { part: part.label, length: d };
				}
			}
		}
		return best;
	}, [parts]);

	function pointerDistance() {
		const pts = [...pointers.current.values()];
		if (pts.length < 2) return null;
		return Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
	}

	function onPointerDown(event: React.PointerEvent<SVGSVGElement>) {
		pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
		if (pointers.current.size >= 2) {
			pinchDist.current = pointerDistance();
			drag.current = null;
			return;
		}
		if (busy || event.button !== 0) return;
		event.currentTarget.setPointerCapture(event.pointerId);
		drag.current = { x: event.clientX, y: event.clientY, pan: event.shiftKey };
	}

	function onPointerMove(event: React.PointerEvent<SVGSVGElement>) {
		if (pointers.current.has(event.pointerId)) {
			pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
		}
		if (pointers.current.size >= 2 && pinchDist.current != null) {
			const dist = pointerDistance();
			if (dist != null && dist > 0) {
				setCamera((c) => ({ ...c, zoom: Math.min(300, Math.max(40, (c.zoom * dist) / pinchDist.current!)) }));
			}
			pinchDist.current = dist;
			return;
		}
		const start = drag.current;
		if (!start) return;
		const dx = event.clientX - start.x;
		const dy = event.clientY - start.y;
		if (start.pan) {
			setCamera((c) => ({ ...c, panX: c.panX + dx, panY: c.panY + dy }));
		} else {
			setCamera((c) => ({
				...c,
				yaw: ((Math.round(c.yaw + dx * 0.65) % 360) + 360) % 360,
				pitch: Math.min(80, Math.max(0, Math.round(c.pitch + dy * 0.5))),
			}));
		}
		drag.current = { ...start, x: event.clientX, y: event.clientY };
	}

	function onPointerUp(event: React.PointerEvent<SVGSVGElement>) {
		pointers.current.delete(event.pointerId);
		if (pointers.current.size < 2) pinchDist.current = null;
		if (pointers.current.size === 0) drag.current = null;
	}

	const partIndex = (id: string) => parts.findIndex((p) => p.id === id);

	return (
		<section className="goal-decomposition" data-display-mode={displayMode}>
			<h3>Holo3D workspace</h3>
			<p>
				Interactive educational 3D preview: orbit, zoom, pan, exploded view, face inspection,
				annotations and measurements on verified local meshes. Software rendering only —
				not a manufacturing or engineering certification.
			</p>
			<fieldset disabled={busy} style={{ border: 0, padding: 0 }}>
				<label>Primitive<select value={shape} onChange={(e) => { setShape(e.target.value); setParts([]); setSelected(null); }}>
					<option value="cuboid">Cuboid</option>
					<option value="pyramid">Pyramid</option>
					<option value="triangular_prism">Triangular prism</option>
					<option value="cylinder">Cylinder</option>
					<option value="cone">Cone</option>
					<option value="sphere">Sphere</option>
					<option value="torus">Torus</option>
				</select></label>
				<label>Width<input type="number" min={1} max={30} value={width} onChange={(e) => { setWidth(Number(e.target.value)); setParts([]); }} /></label>
				<label>Depth<input type="number" min={1} max={30} value={depth} onChange={(e) => { setDepth(Number(e.target.value)); setParts([]); }} /></label>
				<label>Height<input type="number" min={1} max={30} value={height} onChange={(e) => { setHeight(Number(e.target.value)); setParts([]); }} /></label>
				<label><input type="checkbox" checked={assembly} onChange={(e) => { setAssembly(e.target.checked); setParts([]); }} /> Two-part assembly preview</label>
				{assembly && <label>Assembly part<select value={assemblyShape} onChange={(e) => { setAssemblyShape(e.target.value); setParts([]); }}>
					<option value="cuboid">Cuboid</option>
					<option value="pyramid">Pyramid</option>
					<option value="triangular_prism">Triangular prism</option>
					<option value="cylinder">Cylinder</option>
					<option value="cone">Cone</option>
					<option value="sphere">Sphere</option>
					<option value="torus">Torus</option>
				</select></label>}
				<button disabled={!valid} onClick={() => void preview()}>Build 3D preview</button>
				<button disabled={!valid} onClick={() => void exportDrawing()}>Export SVG technical drawing</button>
				{drawingUrl && <a href={drawingUrl} target="_blank" rel="noreferrer">Open drawing artifact</a>}
				<button onClick={toggleVoice}>{voiceOn ? "Stop voice commands" : "Voice commands"}</button>

				<details>
					<summary>Import OBJ / ASCII STL model</summary>
					<label>Format<select value={importFormat} onChange={(e) => setImportFormat(e.target.value as "obj" | "stl")}>
						<option value="obj">OBJ</option>
						<option value="stl">ASCII STL</option>
					</select></label>
					<label>Or load file<input type="file" accept=".obj,.stl" onChange={(e) => {
						const file = e.target.files?.[0];
						if (!file) return;
						if (file.name.toLowerCase().endsWith(".stl")) setImportFormat("stl");
						void file.text().then(setImportText).catch(() => setError("Could not read file."));
					}} /></label>
					<textarea
						aria-label="Model file content"
						rows={6}
						style={{ width: "100%" }}
						placeholder="Paste OBJ or ASCII STL content here"
						value={importText}
						onChange={(e) => setImportText(e.target.value)}
					/>
					<button disabled={busy || !importText.trim()} onClick={() => void importModel()}>Import and preview</button>
					<p role="note">Imported meshes are validated for closed oriented topology. Project-linked storage and revision history for imports are not yet implemented.</p>
				</details>

				{parts.length > 0 && <>
					<label>Display mode<select value={displayMode} onChange={(e) => setDisplayMode(e.target.value as "standard" | "cinematic")}>
						<option value="standard">Standard desktop 3D</option>
						<option value="cinematic">Full-screen cinematic</option>
					</select></label>
					<p role="note">AR/VR and external holographic-display adapters require dedicated hardware and are reported unavailable; the desktop preview works independently.</p>
					<p role="note">Keyboard: arrows orbit, +/- zoom, E explode view, F fullscreen mode, R reset.</p>

					<svg
						role="img"
						aria-label="Interactive Holo3D workspace preview"
						viewBox="0 0 560 380"
						width="100%"
						style={{ maxWidth: 720, background: "#0a1420", touchAction: "none", cursor: "grab" }}
						onPointerDown={onPointerDown}
						onPointerMove={onPointerMove}
						onPointerUp={onPointerUp}
						onPointerCancel={onPointerUp}
						onLostPointerCapture={onPointerUp}
						onWheel={(e) => setCamera((c) => ({ ...c, zoom: Math.min(300, Math.max(40, c.zoom * (e.deltaY > 0 ? 0.95 : 1.05))) }))}
					>
						{scene.polygons.map((poly) => {
							const color = PART_COLORS[partIndex(poly.partId) % PART_COLORS.length];
							const active = selected?.partId === poly.partId && selected.faceIndex === poly.faceIndex;
							return (
								<polygon
									key={`${poly.partId}-${poly.faceIndex}`}
									points={poly.points}
									fill={color}
									fillOpacity={active ? 0.95 : 0.75}
									stroke={active ? "#ffffff" : "#dce9f5"}
									strokeWidth={active ? 2 : 1}
									onClick={() => setSelected({ partId: poly.partId, faceIndex: poly.faceIndex })}
								/>
							);
						})}
						{annotations && (() => {
							// scene.vertexPoints is flattened in part order; slice per part for local indices.
							const labels: React.ReactNode[] = [];
							let cursor = 0;
							for (const part of exploded) {
								scene.vertexPoints.slice(cursor, cursor + part.vertices.length).forEach((point, i) => {
									labels.push(
										<text key={`${part.id}-v${i}`} x={point.x + 3} y={point.y - 3} fill="#eaf4ff" fontSize={9}>
											{i + 1}
										</text>,
									);
								});
								cursor += part.vertices.length;
							}
							return labels;
						})()}
					</svg>
					<p>Drag to orbit · Shift+drag to pan · Scroll, pinch or use zoom to scale · Click a face to inspect it.</p>

					<label>Yaw {camera.yaw}°<input type="range" min={0} max={360} value={camera.yaw} onChange={(e) => setCamera((c) => ({ ...c, yaw: Number(e.target.value) }))} /></label>
					<label>Pitch {camera.pitch}°<input type="range" min={0} max={80} value={camera.pitch} onChange={(e) => setCamera((c) => ({ ...c, pitch: Number(e.target.value) }))} /></label>
					<label>Zoom {camera.zoom}%<input type="range" min={40} max={300} value={camera.zoom} onChange={(e) => setCamera((c) => ({ ...c, zoom: Number(e.target.value) }))} /></label>
					<label>Pan X {camera.panX}px<input type="range" min={-200} max={200} value={camera.panX} onChange={(e) => setCamera((c) => ({ ...c, panX: Number(e.target.value) }))} /></label>
					<label>Pan Y {camera.panY}px<input type="range" min={-140} max={140} value={camera.panY} onChange={(e) => setCamera((c) => ({ ...c, panY: Number(e.target.value) }))} /></label>
					<button type="button" onClick={() => setCamera(DEFAULT_CAMERA)}>Reset camera</button>

					<label>Exploded view {explode}%<input type="range" min={0} max={100} value={explode} onChange={(e) => setExplode(Number(e.target.value))} /></label>
					<label><input type="checkbox" checked={annotations} onChange={(e) => setAnnotations(e.target.checked)} /> Vertex annotations</label>

					<div role="status">
						<p>
							Parts: {parts.length} · Bounding size: {size.map((v) => v.toFixed(1)).join(" × ")} units
							{volume !== null ? ` · Volume: ${volume.toFixed(2)} cubic units` : ""}
							{longestEdge ? ` · Longest edge: ${longestEdge.length.toFixed(2)} (${longestEdge.part})` : ""}
						</p>
					</div>

					{selected && selectedPart && selectedDetails && <section aria-label="Face inspection">
						<h4>Face inspection — {selectedPart.label}, face {selected.faceIndex + 1}</h4>
						<ul>
							{selectedDetails.vertices.map((v, i) => (
								<li key={i}>Vertex {selectedDetails.vertexIndices[i] + 1}: ({v.map((n) => n.toFixed(2)).join(", ")})</li>
							))}
							{selectedDetails.edges.map((edge, i) => (
								<li key={`e${i}`}>Edge {i + 1}: {edge.length.toFixed(2)} units</li>
							))}
						</ul>
						<button type="button" onClick={() => setSelected(null)}>Close inspection</button>
					</section>}
				</>}
			</fieldset>
			{error && <p role="alert">{error}</p>}
		</section>
	);
}
