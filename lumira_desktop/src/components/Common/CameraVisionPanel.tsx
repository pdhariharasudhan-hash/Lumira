import { useCallback, useEffect, useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";
import { HandTracker } from "../../gesture/handTracker";

type CameraStatus = {
	success?: boolean;
	providers?: Record<string, { configured?: boolean; note?: string; endpoint?: string }>;
	camera?: { capture?: string; note?: string };
};

function asString(value: unknown): string {
	return typeof value === "string" ? value : "";
}

export function CameraVisionPanel() {
	const videoRef = useRef<HTMLVideoElement>(null);
	const streamRef = useRef<MediaStream | null>(null);
	const trackerRef = useRef<HandTracker | null>(null);
	const [gestureOn, setGestureOn] = useState(false);
	const [gestureStatus, setGestureStatus] = useState("");
	const [enabled, setEnabled] = useState(false);
	const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
	const [deviceId, setDeviceId] = useState("");
	const [status, setStatus] = useState<CameraStatus | null>(null);
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);
	const [analysis, setAnalysis] = useState("");
	const [componentResult, setComponentResult] = useState<JsonObject | null>(null);

	const stopStream = useCallback(() => {
		streamRef.current?.getTracks().forEach((t) => t.stop());
		streamRef.current = null;
		if (videoRef.current) videoRef.current.srcObject = null;
	}, []);

	const refreshDevices = useCallback(async () => {
		try {
			const all = await navigator.mediaDevices.enumerateDevices();
			setDevices(all.filter((d) => d.kind === "videoinput"));
		} catch {
			setDevices([]);
		}
	}, []);

	const start = useCallback(async (id?: string) => {
		setError("");
		try {
			if (!navigator.mediaDevices?.getUserMedia) {
				setError("Camera capture requires a secure context (HTTPS or localhost) with getUserMedia support.");
				return;
			}
			const stream = await navigator.mediaDevices.getUserMedia({
				video: id ? { deviceId: { exact: id } } : true,
				audio: false,
			});
			streamRef.current = stream;
			if (videoRef.current) {
				videoRef.current.srcObject = stream;
				await videoRef.current.play().catch(() => undefined);
			}
			setEnabled(true);
			void refreshDevices();
		} catch (exc) {
			setEnabled(false);
			setError(exc instanceof DOMException
				? `Camera permission denied or unavailable (${exc.name}). Check OS/browser camera privacy settings.`
				: "Camera could not be started.");
		}
	}, [refreshDevices]);

	const stop = useCallback(() => {
		trackerRef.current?.stop();
		setGestureOn(false);
		stopStream();
		setEnabled(false);
	}, [stopStream]);

	const toggleGestures = useCallback(async () => {
		const video = videoRef.current;
		if (!video) return;
		if (gestureOn) {
			trackerRef.current?.stop();
			setGestureOn(false);
			setGestureStatus("Hand tracking off");
			return;
		}
		setGestureStatus("Loading hand tracker…");
		try {
			const tracker = new HandTracker({
				onGesture: (ev) => {
					setGestureStatus(`${ev.gesture} (${Math.round(ev.confidence * 100)}%)`);
					window.dispatchEvent(new CustomEvent("lumira:gesture", { detail: ev }));
				},
			});
			await tracker.start(video);
			trackerRef.current = tracker;
			setGestureOn(true);
			setGestureStatus("Hand tracking on — pinch, open palm, fist, point");
		} catch (exc) {
			setGestureStatus("");
			setError(exc instanceof Error ? `Hand tracking unavailable: ${exc.message}` : "Hand tracking unavailable (model/WASM fetch failed)");
		}
	}, [gestureOn]);

	useEffect(() => {
		let cancelled = false;
		void api.visionStatus().then((data) => {
			if (!cancelled) setStatus(data as CameraStatus);
		}).catch(() => { if (!cancelled) setStatus(null); });
		return () => { cancelled = true; stopStream(); };
	}, [stopStream]);

	const capture = useCallback(async (mode: "analyze" | "identify") => {
		const video = videoRef.current;
		if (!video || !enabled || busy) return;
		setBusy(true);
		setError("");
		try {
			const canvas = document.createElement("canvas");
			canvas.width = video.videoWidth || 640;
			canvas.height = video.videoHeight || 480;
			const ctx = canvas.getContext("2d");
			if (!ctx) throw new Error("Canvas unavailable");
			ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
			const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
			const result = mode === "identify" ? await api.visionIdentify(dataUrl) : await api.visionAnalyze(dataUrl);
			if (mode === "identify") {
				setComponentResult(result);
			} else {
				setAnalysis(asString(result.description) || asString(result.error) || JSON.stringify(result));
			}
		} catch (exc) {
			setError(exc instanceof Error ? exc.message : "Vision request failed");
		} finally {
			setBusy(false);
		}
	}, [enabled, busy]);

	return (
		<section className="camera-vision-panel" aria-label="Camera vision">
			<div className="workspace-page-heading">
				<div>
					<span className="eyebrow">CAMERA VISION</span>
					<h2>Live camera analysis</h2>
					<p>{status?.camera?.note ?? "Frames are captured only when you press a button; nothing is recorded."}</p>
				</div>
				<button className="secondary-action" type="button" onClick={enabled ? stop : () => void start(deviceId || undefined)}>
					{enabled ? "Stop camera" : "Start camera"}
				</button>
			</div>
			{error && <p role="alert" className="form-error">{error}</p>}
			{enabled && devices.length > 1 && (
				<label>
					Camera
					<select value={deviceId} onChange={(e) => { setDeviceId(e.target.value); stop(); void start(e.target.value); }}>
						<option value="">Default camera</option>
						{devices.map((d, i) => <option key={d.deviceId} value={d.deviceId}>{d.label || `Camera ${i + 1}`}</option>)}
					</select>
				</label>
			)}
			<video ref={videoRef} autoPlay playsInline muted style={{ width: "100%", maxWidth: 640, background: "#000", display: enabled ? "block" : "none" }} />
			{enabled && (<>
				<div className="camera-vision-actions">
					<button type="button" disabled={busy} onClick={() => void capture("analyze")}>{busy ? "Analyzing…" : "Analyze frame"}</button>
					<button type="button" disabled={busy} onClick={() => void capture("identify")}>{busy ? "Identifying…" : "Identify component"}</button>
					<button type="button" onClick={() => void toggleGestures()}>{gestureOn ? "Stop gestures" : "Hand gestures"}</button>
				</div>
				{gestureStatus && <p role="status">{gestureStatus}</p>}
			</>)}
			{analysis && <pre className="camera-vision-result" aria-label="Image analysis">{analysis}</pre>}
			{componentResult && (
				<section aria-label="Component identification">
					<h3>Component identification</h3>
					<p>Provider: {asString(componentResult.provider)} · Confidence: {asString(componentResult.confidence) || "unspecified"}</p>
					<pre>{asString(componentResult.description)}</pre>
				</section>
			)}
			{status?.providers && (
				<details>
					<summary>Vision providers</summary>
					<ul>
						{Object.entries(status.providers).map(([name, p]) => (
							<li key={name}>{name}: {p.configured ? "configured" : "not configured"} — {p.note}</li>
						))}
					</ul>
				</details>
			)}
		</section>
	);
}
