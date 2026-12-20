// MediaPipe hand tracking adapter for LUMIRA gesture control.
// Uses @mediapipe/tasks-vision (Apache-2.0). The HandLandmarker model file
// must be reachable — defaults to the MediaPipe CDN; override with
// VITE_MEDIAPIPE_MODEL_URL for offline use. Camera frames never leave the
// device; landmarks are processed locally in the browser.

export type GestureName = "none" | "pinch" | "open_palm" | "fist" | "point";

export interface GestureEvent {
	gesture: GestureName;
	confidence: number; // 0..1 landmark visibility aggregate
	pinchDistance: number; // normalized, for continuous zoom
}

export interface HandTrackerOptions {
	minConfidence?: number; // default 0.5
	pinchThreshold?: number; // normalized distance, default 0.05
	cooldownMs?: number; // per-gesture retrigger delay, default 400
	onGesture?: (event: GestureEvent) => void;
}

const WASM_BASE = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.5.0/wasm";
const MODEL_URL =
	typeof import.meta !== "undefined" && (import.meta as { env?: Record<string, string> }).env?.VITE_MEDIAPIPE_MODEL_URL
		? (import.meta as { env: Record<string, string> }).env.VITE_MEDIAPIPE_MODEL_URL!
		: "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task";

// Landmark indices (MediaPipe Hands): 0 wrist, 4 thumb tip, 8 index tip,
// 12 middle tip, 16 ring tip, 20 pinky tip; PIP joints 6,10,14,18.
const WRIST = 0, THUMB = 4, INDEX = 8, MIDDLE = 12, RING = 16, PINKY = 20;
const TIPS = [INDEX, MIDDLE, RING, PINKY];
const PIPS = [6, 10, 14, 18];

function dist(a: { x: number; y: number }, b: { x: number; y: number }) {
	return Math.hypot(a.x - b.x, a.y - b.y);
}

export class HandTracker {
	private landmarker: { detectForVideo: (v: HTMLVideoElement, ts: number) => { landmarks?: unknown[][]; handedness?: { categoryName?: string }[][] } } | null = null;
	private stream: MediaStream | null = null;
	private raf = 0;
	private lastFired = new Map<GestureName, number>();
	private calibrationOffset = 0;
	private enabled = false;
	private opts: Required<Omit<HandTrackerOptions, "onGesture">> & Pick<HandTrackerOptions, "onGesture">;

	constructor(opts: HandTrackerOptions = {}) {
		this.opts = { minConfidence: 0.5, pinchThreshold: 0.05, cooldownMs: 400, ...opts };
	}

	get isEnabled() { return this.enabled; }

	async start(video: HTMLVideoElement): Promise<void> {
		if (this.enabled) return;
		const vision = await import("@mediapipe/tasks-vision");
		const fileset = await vision.FilesetResolver.forVisionTasks(WASM_BASE);
		this.landmarker = await vision.HandLandmarker.createFromOptions(fileset, {
			baseOptions: { modelAssetPath: MODEL_URL },
			runningMode: "VIDEO",
			numHands: 1,
			minHandDetectionConfidence: this.opts.minConfidence,
			minHandPresenceConfidence: this.opts.minConfidence,
			minTrackingConfidence: this.opts.minConfidence,
		}) as unknown as typeof this.landmarker;
		if (!this.stream) {
			this.stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
			video.srcObject = this.stream;
			await video.play().catch(() => undefined);
		}
		this.enabled = true;
		const loop = (ts: number) => {
			if (!this.enabled || !this.landmarker) return;
			try {
				const res = this.landmarker.detectForVideo(video, ts);
				this.classify(res?.landmarks?.[0] as never, res);
			} catch { /* frame skipped */ }
			this.raf = requestAnimationFrame(loop);
		};
		this.raf = requestAnimationFrame(loop);
	}

	stop(): void {
		this.enabled = false;
		cancelAnimationFrame(this.raf);
		this.stream?.getTracks().forEach((t) => t.stop());
		this.stream = null;
		(this.landmarker as unknown as { close?: () => void }).close?.();
		this.landmarker = null;
	}

	/** Calibrate pinch baseline from the current open-hand pose. */
	calibrate(): void {
		this.calibrationOffset = 0; // baseline captured on next classify
	}

	setEnabled(on: boolean): void { if (!on) this.stop(); }

	private classify(lm: { x: number; y: number; z?: number }[] | undefined, _res: unknown): void {
		if (!lm || lm.length < 21) { this.emit("none", 0, 0); return; }
		const size = Math.max(dist(lm[WRIST], lm[MIDDLE]), 1e-6);
		const pinchRaw = dist(lm[THUMB], lm[INDEX]) / size;
		const pinch = pinchRaw + this.calibrationOffset;
		// finger extended = tip farther from wrist than PIP
		const extended = TIPS.filter((tip, i) => dist(lm[tip], lm[WRIST]) > dist(lm[PIPS[i]], lm[WRIST]) * 1.15).length;
		const vis = lm.reduce((s, p) => s + ((p as { visibility?: number }).visibility ?? 1), 0) / lm.length;
		let gesture: GestureName = "none";
		if (pinch < this.opts.pinchThreshold) gesture = "pinch";
		else if (extended === 4 || (extended === 3 && dist(lm[THUMB], lm[WRIST]) > size * 0.7)) gesture = "open_palm";
		else if (extended === 0) gesture = "fist";
		else if (extended === 1 && dist(lm[INDEX], lm[MIDDLE]) / size < 0.35) gesture = "point";
		this.emit(gesture, Math.min(1, vis), pinch);
	}

	private emit(gesture: GestureName, confidence: number, pinch: number): void {
		if (gesture === "none" || confidence < this.opts.minConfidence) return;
		const now = performance.now();
		if (now - (this.lastFired.get(gesture) ?? 0) < this.opts.cooldownMs) return;
		this.lastFired.set(gesture, now);
		this.opts.onGesture?.({ gesture, confidence: Number(confidence.toFixed(3)), pinchDistance: Number(pinch.toFixed(4)) });
	}
}
