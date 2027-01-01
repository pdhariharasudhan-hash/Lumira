import { useCallback, useEffect, useRef, useState } from "react";
import { FiCpu } from "react-icons/fi";

type OllamaStatus = {
	mode?: string;
	service?: string;
	ownership?: string;
	api?: string;
	process_running?: boolean;
	pid?: number | null;
	managed?: boolean;
	selected_model?: string;
	installed_models?: string[];
	loaded_models?: string[];
	inference_active?: boolean | null;
	ram_available_mb?: number;
	ram_total_mb?: number;
	last_error?: string | null;
	last_result?: { state?: string; at?: string; reason?: string } | null;
	checked_at?: string;
};

const POLL_MS = 5000;

async function ollamaFetch(path: string, body?: unknown): Promise<OllamaStatus & { success?: boolean; code?: string; detail?: string }> {
	const response = await fetch(path, body === undefined ? undefined : {
		method: "POST",
		headers: { "Content-Type": "application/json" },
		body: JSON.stringify(body),
	});
	return (await response.json().catch(() => ({}))) as OllamaStatus & { success?: boolean; code?: string; detail?: string };
}

function visualState(status: OllamaStatus | null): { tone: "green" | "yellow" | "red" | "gray"; label: string } {
	if (!status) return { tone: "gray", label: "Ollama Offline" };
	if (status.mode === "off") return { tone: "gray", label: "Ollama Disabled" };
	if (status.service === "starting") return { tone: "yellow", label: "Ollama Starting" };
	if (status.api === "connected" && status.service === "running") return { tone: "green", label: "Ollama Ready" };
	return { tone: "red", label: "Ollama Offline" };
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
	return (
		<div className="ollama-row">
			<span>{label}</span>
			<strong>{value}</strong>
		</div>
	);
}

export function OllamaStatusIndicator() {
	const [status, setStatus] = useState<OllamaStatus | null>(null);
	const [open, setOpen] = useState(false);
	const [busy, setBusy] = useState<string | null>(null);
	const [actionError, setActionError] = useState<string>("");
	const panelRef = useRef<HTMLDivElement | null>(null);
	const visual = visualState(status);

	const refresh = useCallback(async () => {
		try {
			const next = await ollamaFetch("/local-ollama/status");
			setStatus(next);
		} catch {
			setStatus((current) => current ?? { mode: "auto", service: "stopped", api: "disconnected" });
		}
	}, []);

	useEffect(() => {
		void refresh();
		const timer = window.setInterval(() => {
			if (!document.hidden) void refresh();
		}, POLL_MS);
		const onFocus = () => void refresh();
		window.addEventListener("focus", onFocus);
		return () => {
			window.clearInterval(timer);
			window.removeEventListener("focus", onFocus);
		};
	}, [refresh]);

	useEffect(() => {
		if (!open) return;
		const onPointerDown = (event: MouseEvent) => {
			if (panelRef.current && !panelRef.current.contains(event.target as Node)) setOpen(false);
		};
		document.addEventListener("mousedown", onPointerDown);
		return () => document.removeEventListener("mousedown", onPointerDown);
	}, [open]);

	async function act(name: string, run: () => Promise<Record<string, unknown>>) {
		setBusy(name);
		setActionError("");
		try {
			const result = await run();
			if (result && result.success === false) {
				setActionError(String(result.detail || result.code || "Action failed"));
			}
		} catch (error) {
			setActionError(error instanceof Error ? error.message : "Action failed");
		} finally {
			setBusy(null);
			void refresh();
		}
	}

	const mode = status?.mode ?? "auto";

	return (
		<div className="ollama-indicator" ref={panelRef}>
			<button
				type="button"
				className={`ollama-pill ollama-${visual.tone}`}
				aria-expanded={open}
				aria-label={`Ollama status: ${visual.label}`}
				title={visual.label}
				onClick={() => setOpen((value) => !value)}
			>
				<i className="ollama-dot" aria-hidden="true" />
				<span>{visual.label}</span>
			</button>
			{open && (
				<div className="ollama-panel" role="dialog" aria-label="Ollama control panel">
					<div className="ollama-panel-head">
						<FiCpu aria-hidden="true" />
						<strong>Ollama</strong>
						<button type="button" className="icon-button" aria-label="Close Ollama panel" onClick={() => setOpen(false)}>×</button>
					</div>
					<Row label="Service" value={status ? String(status.service ?? "unknown").replace(/^./, c => c.toUpperCase()) : "Checking…"} />
					<Row label="Control mode" value={mode === "auto" ? "Auto" : mode === "manual" ? "Manual" : "Off"} />
					<Row label="Ownership" value={status?.ownership === "lumira" ? "LUMIRA" : status?.ownership === "external" ? "External" : "None"} />
					<Row label="API" value={status?.api === "connected" ? "Connected" : "Disconnected"} />
					<Row label="Selected model" value={status?.selected_model ?? "—"} />
					<Row label="Loaded model" value={status?.loaded_models?.length ? status.loaded_models.join(", ") : "None"} />
					<Row label="RAM available" value={status?.ram_available_mb != null ? `${status.ram_available_mb} MB / ${status.ram_total_mb ?? "?"} MB` : "—"} />
					<Row label="Last error" value={status?.last_error || "None"} />
					{actionError && <p className="ollama-error">{actionError}</p>}
					<div className="ollama-modes" role="group" aria-label="Ollama control mode">
						{(["auto", "manual", "off"] as const).map((candidate) => (
							<button
								key={candidate}
								type="button"
								className={`secondary-action ${mode === candidate ? "active" : ""}`}
								disabled={busy !== null}
								onClick={() => void act("mode", () => ollamaFetch("/local-ollama/mode", { mode: candidate }))}
							>
								{candidate === "auto" ? "Auto" : candidate === "manual" ? "Manual" : "Off"}
							</button>
						))}
					</div>
					<div className="ollama-actions">
						<button type="button" className="secondary-action" disabled={busy !== null || mode === "off"} onClick={() => void act("start", () => ollamaFetch("/local-ollama/start", {}))}>
							{busy === "start" ? "Starting…" : "Start"}
						</button>
						<button
							type="button"
							className="secondary-action"
							disabled={busy !== null}
							onClick={() => {
								if (window.confirm("Stop the Ollama service? This interrupts local AI inference.")) {
									void act("stop", () => ollamaFetch("/local-ollama/stop", { confirmed: true }));
								}
							}}
						>
							{busy === "stop" ? "Stopping…" : "Stop"}
						</button>
						<button
							type="button"
							className="secondary-action"
							disabled={busy !== null || mode === "off"}
							onClick={() => {
								if (window.confirm("Restart the Ollama service?")) {
									void act("restart", () => ollamaFetch("/local-ollama/restart", { confirmed: true }));
								}
							}}
						>
							{busy === "restart" ? "Restarting…" : "Restart"}
						</button>
						{visual.tone === "red" && (
							<button type="button" className="secondary-action" disabled={busy !== null} onClick={() => void act("retry", () => ollamaFetch("/local-ollama/retry", {}))}>
								{busy === "retry" ? "Retrying…" : "Retry"}
							</button>
						)}
					</div>
				</div>
			)}
		</div>
	);
}
