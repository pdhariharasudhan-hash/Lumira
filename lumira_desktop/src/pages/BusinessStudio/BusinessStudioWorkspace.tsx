import { useEffect, useState, type FormEvent } from "react";
import { api, type JsonObject } from "../../api/client";

type Method = { id: string; title: string; summary: string; approvals_required: string[]; providers_needed: string[]; reserved: boolean; implemented: boolean };
type Project = { project_id: string; method: string; method_title: string; title: string; status: string; created_at: string; approvals_required: string[]; approved_actions: { action: string }[]; deliverables: { name: string; format: string; artifact_id?: string; content?: string }[]; provider_notes?: string; disclosure?: string };

function obj(value: unknown): JsonObject { return value !== null && typeof value === "object" && !Array.isArray(value) ? value as JsonObject : {}; }

const EXTRA_FIELDS: Record<string, { key: string; label: string; kind: "text" | "number" }[]> = {
	clipping_studio: [{ key: "transcript", label: "Transcript (optional)", kind: "text" }],
	dubbing: [{ key: "transcript", label: "Transcript (optional)", kind: "text" }],
	ghostwriting: [{ key: "voice", label: "Brand voice (optional)", kind: "text" }],
	dropshipping: [
		{ key: "cost", label: "Unit cost", kind: "number" },
		{ key: "price", label: "Sale price", kind: "number" },
	],
};

export default function BusinessStudioWorkspace() {
	const [methods, setMethods] = useState<Method[]>([]);
	const [projects, setProjects] = useState<Project[]>([]);
	const [selected, setSelected] = useState<Method | null>(null);
	const [title, setTitle] = useState("");
	const [audience, setAudience] = useState("General");
	const [brief, setBrief] = useState("");
	const [extras, setExtras] = useState<Record<string, string>>({});
	const [project, setProject] = useState<Project | null>(null);
	const [evalIdea, setEvalIdea] = useState("");
	const [evalResult, setEvalResult] = useState<JsonObject | null>(null);
	const [error, setError] = useState("");
	const [notice, setNotice] = useState("");
	const [busy, setBusy] = useState(false);

	async function refresh() {
		try {
			const [m, p] = await Promise.all([api.businessMethods(), api.businessProjects()]);
			setMethods((m.methods as Method[]) ?? []);
			setProjects((p.projects as Project[]) ?? []);
		} catch (e) { setError(e instanceof Error ? e.message : "Failed to load business studio."); }
	}
	useEffect(() => { void refresh(); }, []);

	function pick(method: Method) {
		if (!method.implemented) return;
		setSelected(method); setProject(null); setError(""); setExtras({});
	}

	async function submit(event: FormEvent) {
		event.preventDefault();
		if (!selected || busy) return;
		setBusy(true); setError(""); setNotice(""); setProject(null); setEvalResult(null);
		try {
			const extra: Record<string, unknown> = {};
			for (const [k, v] of Object.entries(extras)) {
				if (k === "cost" || k === "price") { if (v.trim()) extra[k] = Number(v); }
				else if (v.trim()) extra[k] = v;
			}
			const result = await api.businessGenerate({ method: selected.id, title, brief, audience, ...(Object.keys(extra).length ? { extra } : {}) });
			setProject(obj(result.project) as unknown as Project);
			setNotice("Deliverables generated and saved to Artifact Library. Review before approving any external action.");
			await refresh();
		} catch (e) { setError(e instanceof Error ? e.message : "Generation failed."); }
		finally { setBusy(false); }
	}

	async function approve(action: string) {
		if (!project) return;
		setBusy(true); setError("");
		try {
			const result = await api.businessApprove(project.project_id, { action, confirmed: true });
			setProject(obj(result.project) as unknown as Project);
			setNotice(`Approval recorded for "${action}". Lumira does not publish, send or spend on your behalf — complete that step through the owning service.`);
			await refresh();
		} catch (e) { setError(e instanceof Error ? e.message : "Approval failed."); }
		finally { setBusy(false); }
	}

	async function evaluate(event: FormEvent) {
		event.preventDefault();
		if (!evalIdea.trim() || busy) return;
		setBusy(true); setError("");
		try { setEvalResult(await api.businessEvaluate({ idea: evalIdea })); }
		catch (e) { setError(e instanceof Error ? e.message : "Evaluation failed."); }
		finally { setBusy(false); }
	}

	const active = project ?? null;
	const approved = new Set(active?.approved_actions?.map((a) => a.action) ?? []);
	const check = evalResult ? obj(evalResult.triple_check) : null;

	return <div className="workspace-page">
		<div className="workspace-page-heading"><div><span className="eyebrow">AI BUSINESS EMPIRE</span><h2>Business Studio</h2><p>16 disclosed AI business methods plus a reserved undisclosed slot. Every run creates real persisted deliverables; publishing, sending and spending always require your approval.</p></div></div>
		<div className="metric-strip"><span>16 methods</span><span>Method 17 reserved</span><span>Approval-gated actions</span><span>Artifacts persisted</span></div>

		<section className="goal-decomposition"><h3>Business idea evaluator</h3>
			<p>Triple-check: existing customer demand · whether AI improves speed or cost · upfront financial risk. Shows evidence and uncertainty — never guarantees profitability.</p>
			<form className="goal-form" onSubmit={evaluate}>
				<label>Business idea<input value={evalIdea} onChange={(e) => setEvalIdea(e.target.value)} maxLength={2000} placeholder="Describe the idea in one or two sentences"/></label>
				<button className="secondary-action" type="submit" disabled={busy || !evalIdea.trim()}>Evaluate idea</button>
			</form>
			{check && <section className="memory-results"><h3>Evaluation: {String(evalResult?.verdict)}</h3>
				<p>Demand: {String(check.existing_demand)} · AI advantage: {String(check.ai_advantage)} · Upfront risk: {String(check.upfront_risk)}</p>
				<ul>{(evalResult?.evidence as string[] ?? []).map((line, i) => <li key={i}>{line}</li>)}</ul>
				<p><small>{String(evalResult?.uncertainty)} {String(evalResult?.disclaimer)}</small></p>
			</section>}
		</section>

		<h3>Choose a method</h3>
		<div className="entity-list">
			{methods.map((m) => <article className="entity-row" key={m.id}>
				<div className="entity-symbol">{m.reserved ? "?" : m.implemented ? "◆" : "—"}</div>
				<div className="entity-copy"><strong>{m.title}</strong><span>{m.summary}</span><small>{m.reserved ? "Reserved slot — no capabilities implemented or claimed" : `${m.approvals_required.length} approval gate(s) · ${m.providers_needed.length} provider(s) checked`}</small></div>
				{m.implemented && <button className="secondary-action" type="button" onClick={() => pick(m)}>Open</button>}
			</article>)}
		</div>

		{selected && <section className="goal-decomposition"><h3>{selected.title}</h3>
			<p>{selected.summary}</p>
			<form className="goal-form" onSubmit={submit}>
				<label>Project title<input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={160} required/></label>
				<label>Audience<input value={audience} onChange={(e) => setAudience(e.target.value)} maxLength={160}/></label>
				<label>Brief<textarea rows={6} value={brief} onChange={(e) => setBrief(e.target.value)} maxLength={12000} required placeholder="Describe the business, offer, audience and constraints"/></label>
				{(EXTRA_FIELDS[selected.id] ?? []).map((f) => f.kind === "number"
					? <label key={f.key}>{f.label}<input type="number" min="0" step="0.01" value={extras[f.key] ?? ""} onChange={(e) => setExtras({ ...extras, [f.key]: e.target.value })}/></label>
					: <label key={f.key}>{f.label}<textarea rows={4} value={extras[f.key] ?? ""} onChange={(e) => setExtras({ ...extras, [f.key]: e.target.value })} maxLength={20000}/></label>)}
				<button className="primary-action" type="submit" disabled={busy || !title.trim() || !brief.trim()}>{busy ? "Generating…" : "Generate deliverables"}</button>
			</form>
		</section>}

		{active && <section className="memory-results"><h3>Project: {active.title}</h3>
			<p>Status: {active.status} · Method: {active.method_title} · Created: {active.created_at}</p>
			<p><small>{active.provider_notes}</small></p>
			<div className="entity-list">{active.deliverables.map((d, i) => <article className="entity-row" key={i}>
				<div className="entity-symbol">{d.format.toUpperCase()}</div>
				<div className="entity-copy"><strong>{d.name}</strong><small>{d.format}{d.artifact_id ? " · saved to Artifact Library" : ""}</small></div>
				{d.artifact_id && <a className="text-link" href={api.artifactContentUrl(d.artifact_id)} target="_blank" rel="noreferrer">Open</a>}
			</article>)}</div>
			<h4>Approval gates</h4>
			<div className="entity-list">{active.approvals_required.map((a) => <article className="entity-row" key={a}>
				<div className="entity-copy"><strong>{a.replaceAll("_", " ")}</strong><small>{approved.has(a) ? "approved — recorded" : "requires your confirmation"}</small></div>
				{!approved.has(a) && <button className="secondary-action" type="button" disabled={busy} onClick={() => void approve(a)}>Approve</button>}
			</article>)}</div>
			<button className="secondary-action" type="button" disabled={busy} onClick={async () => { setBusy(true); try { await api.businessExport(active.project_id); setNotice("Project bundle exported to Artifact Library."); await refresh(); } catch (e) { setError(e instanceof Error ? e.message : "Export failed."); } finally { setBusy(false); } }}>Export project bundle</button>
			<p><small>{active.disclosure}</small></p>
		</section>}

		{projects.length > 0 && <section className="goal-decomposition"><h3>Saved projects ({projects.length})</h3>
			<div className="entity-list">{projects.slice(0, 20).map((p) => <article className="entity-row" key={p.project_id}>
				<div className="entity-copy"><strong>{p.title}</strong><small>{p.method_title} · {p.status} · {p.created_at.slice(0, 10)}</small></div>
				<button className="secondary-action" type="button" onClick={async () => { setBusy(true); try { const r = await api.businessProject(p.project_id); setProject(r.project as unknown as Project); } catch (e) { setError(e instanceof Error ? e.message : "Load failed."); } finally { setBusy(false); } }}>Open</button>
			</article>)}</div>
		</section>}

		{notice && <div className="workspace-alert" role="status">{notice}</div>}
		{error && <div className="workspace-alert error" role="alert">{error}</div>}
	</div>;
}
