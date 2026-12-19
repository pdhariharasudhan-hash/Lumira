import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";
function rows(value: unknown): JsonObject[] {
  return Array.isArray(value) ? value.filter((x): x is JsonObject => !!x && typeof x === "object" && !Array.isArray(x)) : [];
}
export function ResearchAnalyticsPanel() {
  const [kind, setKind] = useState<"trends" | "graph">("trends");
  const [tag, setTag] = useState("");
  const [project, setProject] = useState("");
  const [limit, setLimit] = useState(50);
  const [result, setResult] = useState<JsonObject | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [node, setNode] = useState("");
  const [exported, setExported] = useState("");
  const pending = useRef(false);
  function reset() { setResult(null); setError(""); setNode(""); setExported(""); }
  async function load() {
    if (pending.current) return;
    pending.current = true; setBusy(true); reset();
    try {
      const response = await api.researchAnalytics(kind, { limit, ...(tag.trim() ? {tag: tag.trim()} : {}), ...(project.trim() ? {project_id: project.trim()} : {}) });
      const value = response[kind];
      if (response.success !== true || !value || typeof value !== "object" || Array.isArray(value)) throw new Error("Research analysis unavailable.");
      setResult(value as JsonObject);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Research analysis unavailable.");
    } finally { pending.current = false; setBusy(false); }
  }
  async function exportReport() {
    if (!result || pending.current) return;
    pending.current = true; setBusy(true); setError(""); setExported("");
    try {
      const content = JSON.stringify({type:kind, filters:{tag:tag.trim(),project_id:project.trim(),limit}, note:"Local saved research observations, not independent fact verification.", analysis:result}, null, 2);
      const response = await api.createArtifact({type:"reports", extension:"json", source:"research_analytics", content});
      if (response.success !== true) throw new Error("Report storage was not confirmed.");
      setExported("Research analysis saved to Artifact Manager.");
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not save research analysis.");
    } finally {pending.current=false;setBusy(false);}
  }
  const periods = rows(result?.periods);
  const nodes = rows(result?.nodes);
  const edges = rows(result?.edges);
  const maximum = Math.max(1, ...periods.map((item) => Number(item.record_count) || 0));
  const lookup = new Map(nodes.map((item) => [String(item.id), String(item.title ?? item.label ?? item.id)]));
  return <section className="goal-decomposition">
    <h3>Research library analytics</h3>
    <p>Explore saved research activity and explicit tag/project links. These are local library observations, not independently verified real-world trends or facts.</p>
    <form className="goal-form" onSubmit={(event) => { event.preventDefault(); void load(); }}>
      <label>Analysis<select value={kind} disabled={busy} onChange={(event) => { setKind(event.target.value as "trends" | "graph"); reset(); }}><option value="trends">Monthly research trends</option><option value="graph">Knowledge graph</option></select></label>
      <input aria-label="Research tag filter" placeholder="Optional tag" value={tag} maxLength={64} disabled={busy} onChange={(event) => {setTag(event.target.value); reset();}} />
      <input aria-label="Research project filter" placeholder="Optional project ID" value={project} maxLength={200} disabled={busy} onChange={(event) => {setProject(event.target.value); reset();}} />
      <label>Record limit<select value={limit} disabled={busy} onChange={(event) => {setLimit(Number(event.target.value)); reset();}}>{[10, 25, 50, 100].map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
      <button type="submit" disabled={busy}>{busy ? "Loading analysis..." : "Analyze saved research"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section className="memory-results">
      <p role="status">{Number(result.total_records ?? 0)} of {Number(result.matching_records ?? 0)} matching records analyzed.</p>
      <button type="button" disabled={busy || Boolean(exported)} onClick={()=>void exportReport()}>Save research analysis report</button>{exported&&<p>{exported}</p>}
      {result.truncated === true && <p>Only the latest matching records are included.</p>}
      {kind === "trends" ? <>
        <h4>Monthly activity (UTC)</h4>
        {periods.length === 0 ? <p>No matching research records.</p> : periods.map((item) => <div key={String(item.period)}><p>{String(item.period)}: {Number(item.record_count)} records</p><progress aria-label={String(item.period)} value={Number(item.record_count)} max={maximum}/><small>{rows(item.top_tags).map((t) => String(t.tag) + " (" + String(t.count) + ")").join(", ")}</small></div>)}
      </> : <>
        <h4>Explicit metadata relationships</h4>
        <p>{nodes.length} nodes · {edges.length} links</p>
        {nodes.length === 0 ? <p>No matching research records.</p> : <label>Explore node<select value={node} onChange={(event) => setNode(event.target.value)}><option value="">Select a node</option>{nodes.map((item) => <option key={String(item.id)} value={String(item.id)}>{String(item.type)}: {lookup.get(String(item.id))}</option>)}</select></label>}
        {node && <><strong>{lookup.get(node)}</strong><ul>{edges.filter((edge) => edge.from === node || edge.to === node).map((edge) => <li key={JSON.stringify(edge)}>{lookup.get(String(edge.from))} — {String(edge.relation).replaceAll("_", " ")} — {lookup.get(String(edge.to))}</li>)}</ul></>}
      </>}
    </section>}
  </section>;
}
