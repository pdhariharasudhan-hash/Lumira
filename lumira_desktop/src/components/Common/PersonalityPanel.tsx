import { useCallback, useEffect, useState } from "react";
import { api, type JsonObject } from "../../api/client";

function str(v: unknown): string { return typeof v === "string" ? v : ""; }

type ModeInfo = { id: string; label: string; description: string; approval_sensitive: boolean };

export function PersonalityPanel() {
	const [data, setData] = useState<JsonObject | null>(null);
	const [busy, setBusy] = useState(false);
	const [error, setError] = useState("");
	const [notice, setNotice] = useState("");

	const refresh = useCallback(async () => {
		setData(await api.getPersonality());
	}, []);

	useEffect(() => { void refresh().catch((e) => setError(e instanceof Error ? e.message : "Personality unavailable")); }, [refresh]);

	const modes: ModeInfo[] = Array.isArray(data?.available_modes)
		? (data.available_modes as ModeInfo[])
		: [];
	const current = str(data?.mode);

	async function select(mode: string) {
		if (busy || mode === current) return;
		const info = modes.find((m) => m.id === mode);
		if (info?.approval_sensitive && !window.confirm(`${info.label} mode is for strategic planning and requires approval for sensitive actions. Switch?`)) return;
		setBusy(true); setError(""); setNotice("");
		try {
			await api.setPersonality(mode);
			await refresh();
			setNotice(`Personality set to ${info?.label ?? mode}. Applies to new replies.`);
		} catch (e) { setError(e instanceof Error ? e.message : "Switch failed"); }
		finally { setBusy(false); }
	}

	return (
		<section className="settings-capability-status" aria-label="Assistant personality">
			<h3>Assistant personality</h3>
			<p>
				Changes Lumira's tone and style only — the same assistant, security gates, and honesty rules always apply.
				You can also switch by typing e.g. "switch to friday" or "use security mode" in chat.
			</p>
			<div className="settings-list">
				<label>Personality
					<select aria-label="Assistant personality" value={current} disabled={busy || modes.length === 0}
						onChange={(e) => void select(e.target.value)}>
						{modes.length === 0 && <option value="">—</option>}
						{modes.map((m) => <option key={m.id} value={m.id}>{m.label}{m.approval_sensitive ? " (approval-gated)" : ""}</option>)}
					</select>
				</label>
			</div>
			{data?.description != null && <p><small>{str(data.description)}</small></p>}
			{notice && <p role="status">{notice}</p>}
			{error && <p role="alert">{error}</p>}
			<button className="secondary-action" type="button" disabled={busy} onClick={() => void runRefresh()}>Refresh</button>
		</section>
	);

	async function runRefresh() {
		setBusy(true); setError("");
		try { await refresh(); } catch (e) { setError(e instanceof Error ? e.message : "Refresh failed"); }
		finally { setBusy(false); }
	}
}
