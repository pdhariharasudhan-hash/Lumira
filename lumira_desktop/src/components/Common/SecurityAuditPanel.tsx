import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";

export function SecurityAuditPanel() {
  const [result, setResult] = useState<JsonObject | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);
  const [instruction, setInstruction] = useState("");
  const [outcome, setOutcome] = useState("all");
  const [preflight, setPreflight] = useState<JsonObject | null>(null);
  async function check() {
    if (pending.current || !instruction.trim()) return;
    pending.current = true; setBusy(true); setError(""); setPreflight(null);
    try {
      const response = await api.securityPreflight(instruction.trim());
      if (response.success !== true || typeof response.allowed !== "boolean" || !Array.isArray(response.findings)) throw new Error("Preflight not confirmed.");
      setPreflight(response);
    } catch (failure) {setError(failure instanceof Error ? failure.message : "Preflight unavailable.");}
    finally {pending.current = false; setBusy(false);}
  }
  async function load() {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setResult(null);
    try {
      const response = await api.securityAuditSummary();
      if (response.success !== true || response.integrity_valid !== true || typeof response.event_count !== "number" || !Number.isSafeInteger(response.event_count) || response.event_count < 0 || !Array.isArray(response.events) || response.events.length > response.event_count || response.events.some(event => !event || typeof event !== "object" || !Number.isSafeInteger(event.sequence) || event.sequence < 1 || typeof event.event_type !== "string" || typeof event.action !== "string" || typeof event.outcome !== "string" || typeof event.actor !== "string")) throw new Error("Audit integrity or availability could not be confirmed.");
      setOutcome("all");
      setResult(response);
    } catch (failure) {setError(failure instanceof Error ? failure.message : "Audit unavailable.");}
    finally {pending.current = false; setBusy(false);}
  }
  const events = Array.isArray(result?.events) ? result.events as JsonObject[] : [];
  const outcomes=[...new Set(events.map(event=>String(event.outcome)))].sort();
  const visible=events.filter(event=>outcome==="all"||String(event.outcome)===outcome);
  return <section className="goal-decomposition">
    <h3>Security audit monitor</h3><p>Read recorded security events and verify the local hash chain. This does not prove the computer is secure or detect a fully rewritten log.</p>
    <button type="button" disabled={busy} onClick={() => void load()}>{busy ? "Checking audit..." : "Check audit integrity"}</button>
    <form className="goal-form" onSubmit={event => {event.preventDefault(); void check();}}>
      <label>Review proposed instruction<textarea maxLength={10000} required value={instruction} disabled={busy} onChange={event => {setInstruction(event.target.value); setPreflight(null);}}/></label>
      <button type="submit" disabled={busy || !instruction.trim()}>Review instruction safety</button>
    </form>
    {preflight && <p role="status">{preflight.allowed === true ? "No configured rule triggered. This is not a safety guarantee or execution authorization." : "Blocked by configured safety rules. Nothing executed."}</p>}
    {error && <p role="alert">{error}</p>}
    {result && <><p role="status">{Number(result.event_count) === 0 ? "Empty local audit chain; no recorded events." : "Local audit chain valid: " + String(result.event_count) + " recorded events."}</p>
      {events.length > 0 && <p>Latest {events.length} events (metadata only)</p>}
      {events.length>0&&<label>Audit outcome filter<select value={outcome} onChange={event=>setOutcome(event.target.value)}><option value="all">All outcomes</option>{outcomes.map(value=><option key={value}>{value}</option>)}</select></label>}
      {visible.length===0&&events.length>0&&<p>No matching audit events.</p>}
      {visible.map((event, i) => <article key={String(event.sequence ?? i)} className="memory-results"><strong>{String(event.event_type)} · {String(event.outcome)}</strong><p>{String(event.action)} · {String(event.actor)}</p><small>{String(event.timestamp)}</small></article>)}
    </>}
  </section>;
}
