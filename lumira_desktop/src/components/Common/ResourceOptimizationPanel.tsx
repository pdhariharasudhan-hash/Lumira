import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";
function object(value: unknown): JsonObject {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? value as JsonObject : {};
}
export function ResourceOptimizationPanel() {
  const [data, setData] = useState<JsonObject | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [samples, setSamples] = useState<{at: number; gib: number; pressure:string}[]>([]);
  const pending = useRef(false);
  async function load() {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setData(null);
    try {
      const result = await api.resourceRuntime();
      if (!["normal", "constrained", "critical", "unknown"].includes(String(result.resource_pressure)) || !Number.isInteger(object(result.local_inference).sample_count)) throw new Error("Resource measurements not confirmed.");
      setData(result);
      const mem = object(result.memory);
      if (mem.available === true && typeof mem.available_gib === "number" && Number.isFinite(mem.available_gib) && mem.available_gib >= 0) {
        const sample = {at:Date.now(),gib:mem.available_gib,pressure:String(result.resource_pressure)};
        setSamples(previous => [...previous,sample].slice(-12));
      }
    } catch (failure) {setError(failure instanceof Error ? failure.message : "Resource measurements unavailable.");}
    finally {pending.current = false; setBusy(false);}
  }
  const gate = object(data?.local_inference), memory = object(data?.memory), counts = object(gate.outcome_counts);
  const sampleMax = Math.max(1,...samples.map(sample=>sample.gib));
  return <section className="goal-decomposition">
    <h3>Local resource optimization</h3>
    <p>Local inference uses a single request slot and defers work when measured memory headroom is insufficient. No processes are terminated.</p>
    <button type="button" disabled={busy} onClick={() => void load()}>{busy ? "Checking resources..." : "Check optimization metrics"}</button>
    {error && <p role="alert">{error}</p>}
    {data && <><p role="status">Memory pressure: {String(data.resource_pressure)} · {memory.available === true ? String(memory.available_gib ?? "Unknown") + " GiB available" : "Measurements unavailable"}</p>
      <p>Local request slots: {String(gate.active)} / {String(gate.max_concurrent)} active.</p>
      <p>Last {String(gate.sample_count)} in-process inference events: {String(counts.completed ?? 0)} completed, {String(counts.failed ?? 0)} failed, {String(counts.deferred ?? 0)} deferred.</p>
      <p>Occupied-slot deferrals: {String(gate.occupied_slot_deferrals ?? 0)} · Median completed duration: {typeof gate.median_completed_ms === "number" ? String(gate.median_completed_ms) + " ms" : "No completed samples"}</p>
      <small>Rolling runtime samples only, not a before-and-after speed benchmark. Other process limits may be advisory.</small></>}
    {samples.length>0&&<section className="memory-results"><h4>Session memory headroom history</h4><p>Last {samples.length} confirmed manual samples; no background resource polling.</p>{samples.map((sample,index)=><div key={index}><span>{new Date(sample.at).toLocaleTimeString()} · {sample.gib.toFixed(2)} GiB · {sample.pressure}</span><progress aria-label={"Available memory sample "+(index+1)} value={sample.gib} max={sampleMax}/></div>)}<button type="button" onClick={()=>setSamples([])}>Clear memory sample history</button></section>}
  </section>;
}
