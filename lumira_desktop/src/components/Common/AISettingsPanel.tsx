import { useCallback, useEffect, useState } from "react";
import { api, type JsonObject } from "../../api/client";

type Role = "chat" | "coding" | "vision";
const ROLES: { id: Role; label: string; hint: string }[] = [
	{ id: "chat", label: "Chat model", hint: "Normal conversations and assistant replies" },
	{ id: "coding", label: "Coding model", hint: "Code and autonomous development tasks" },
	{ id: "vision", label: "Vision model", hint: "Image analysis and component identification" },
];

function obj(v: unknown): JsonObject { return v && typeof v === "object" ? (v as JsonObject) : {}; }
function str(v: unknown): string { return typeof v === "string" ? v : ""; }

export function AISettingsPanel() {
	const [status, setStatus] = useState<JsonObject | null>(null);
	const [picks, setPicks] = useState<Record<Role, string>>({ chat: "", coding: "", vision: "" });
	const [busy, setBusy] = useState(false);
	const [error, setError] = useState("");
	const [notice, setNotice] = useState("");
	const [testResults, setTestResults] = useState<Record<string, JsonObject>>({});

	const refresh = useCallback(async () => {
		const data = await api.aiSettingsStatus();
		setStatus(data);
		const roles = obj(data.roles);
		setPicks({
			chat: str(obj(roles.chat).saved_model) || "",
			coding: str(obj(roles.coding).saved_model) || "",
			vision: str(obj(roles.vision).saved_model) || "",
		});
	}, []);

	useEffect(() => { void refresh().catch((e) => setError(e instanceof Error ? e.message : "AI settings unavailable")); }, [refresh]);

	const installed = Array.isArray(status?.installed_models) ? (status.installed_models as string[]) : [];
	const ollama = obj(status?.ollama);
	const ram = obj(status?.ram);

	async function run(fn: () => Promise<void>) {
		if (busy) return;
		setBusy(true); setError(""); setNotice("");
		try { await fn(); } catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
		finally { setBusy(false); }
	}

	function save(role: Role) {
		const model = picks[role];
		if (!model) return;
		if (!window.confirm(`Use '${model}' as the ${role} model?`)) return;
		void run(async () => {
			await api.aiSettingsSelect(role, model);
			await refresh();
			setNotice(`${role} model saved: ${model}`);
		});
	}

	function clear(role: Role) {
		if (!window.confirm(`Reset ${role} to the built-in default?`)) return;
		void run(async () => {
			await api.aiSettingsClear(role);
			await refresh();
			setNotice(`${role} selection cleared`);
		});
	}

	function test(role: Role) {
		void run(async () => {
			const r = await api.aiSettingsTest(role);
			setTestResults((prev) => ({ ...prev, [role]: r }));
			setNotice(r.success === true ? `${role} connection OK` : `${role} test failed: ${str(r.error) || "model not listed"}`);
		});
	}

	return (
		<section className="settings-capability-status" aria-label="AI model settings">
			<h3>AI model settings</h3>
			<p>
				Local Ollama models only. Selections persist across restarts. RAM safety limits are unchanged —
				models load one role at a time through the existing inference gate.
			</p>
			<div className="metric-strip">
				<span>Ollama: {ollama.reachable === true ? "reachable" : "unreachable"}</span>
				<span>RAM: {ram.available_mb != null ? `${ram.available_mb} MB free of ${ram.total_mb} MB` : "unavailable"}</span>
				<span>{installed.length} models installed</span>
			</div>
			{installed.length > 0 && (
				<p><small>Installed: {installed.join(", ")}</small></p>
			)}
			{ROLES.map(({ id, label, hint }) => {
				const roleData = obj(obj(status?.roles)[id]);
				const effective = str(roleData.effective_model);
				const saved = str(roleData.saved_model);
				const tr = testResults[id];
				return (
					<div className="settings-list" key={id} style={{ borderTop: "1px solid #334155", paddingTop: 8, marginTop: 8 }}>
						<label>{label}
							<select aria-label={`${label} model`} value={picks[id]} disabled={busy || installed.length === 0}
								onChange={(e) => setPicks((p) => ({ ...p, [id]: e.target.value }))}>
								<option value="">— built-in default ({str(roleData.recommended_default)}) —</option>
								{installed.map((m) => <option key={m} value={m}>{m}</option>)}
							</select>
						</label>
						<p><small>{hint}. Active: <strong>{effective}</strong>{saved ? " (saved)" : " (default)"}{roleData.installed === false ? " — not installed!" : ""}</small></p>
						<div className="entity-actions">
							<button className="secondary-action" type="button" disabled={busy || !picks[id] || picks[id] === saved} onClick={() => save(id)}>Save</button>
							<button className="secondary-action" type="button" disabled={busy || !saved} onClick={() => clear(id)}>Reset</button>
							<button className="secondary-action" type="button" disabled={busy} onClick={() => test(id)}>Test connection</button>
						</div>
						{tr && (
							<p role="status"><small>
								{tr.success === true
									? `OK — ${str(tr.model)} listed${tr.inference_tested === true ? (tr.inference_ok === true ? ", inference verified" : ", inference failed") : ""}`
									: `Failed — ${str(tr.error) || "model not installed"}`}
							</small></p>
						)}
					</div>
				);
			})}
			{notice && <p role="status">{notice}</p>}
			{error && <p role="alert">{error}</p>}
			<button className="secondary-action" type="button" disabled={busy} onClick={() => void run(refresh)}>Refresh status</button>
		</section>
	);
}
