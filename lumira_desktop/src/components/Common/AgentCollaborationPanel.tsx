import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { api, type JsonObject } from "../../api/client";
import { AgentMailboxPanel } from "./AgentMailboxPanel";

const agents = ["planner_agent", "research_agent", "code_agent"] as const;
type Task = { agent: string; task: string };

function outcomeRecords(value: unknown): JsonObject[] {
  return Array.isArray(value) ? value.filter((item): item is JsonObject => !!item && typeof item === "object" && !Array.isArray(item)) : [];
}

export function AgentCollaborationPanel({ disabled = false }: { disabled?: boolean }) {
  const [tasks, setTasks] = useState<Task[]>([{ agent: agents[0], task: "" }]);
  const [result, setResult] = useState<JsonObject | null>(null);
  const [review, setReview] = useState<JsonObject | null>(null);
  const [runtimeReview, setRuntimeReview] = useState<JsonObject | null>(null);
  async function loadRuntimeReview() {
    if (disabled || pending.current) return;
    pending.current = true; setBusy(true); setError(""); setRuntimeReview(null);
    try {
      const response = await api.actualAgentOutcomeReview();
      if (response.success !== true || response.policy_changed !== false || !Number.isInteger(response.total) || !Array.isArray(response.recent) || !Array.isArray(response.recommendations)) throw new Error("Runtime outcome review unavailable.");
      setRuntimeReview(response);
    } catch (failure) {setError(failure instanceof Error ? failure.message : "Runtime review failed.");}
    finally {pending.current = false; setBusy(false);}
  }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);

  function update(index: number, values: Partial<Task>) {
    setTasks((previous) => previous.map((item, position) => position === index ? { ...item, ...values } : item));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled || pending.current || tasks.some((task) => !task.task.trim())) return;
    const normalized = tasks.map((task) => ({ ...task, task: task.task.trim() }));
    if (new Set(normalized.map((task) => JSON.stringify(task))).size !== normalized.length) {
      setError("Duplicate agent tasks are not allowed.");
      return;
    }
    pending.current = true;
    setBusy(true); setError(""); setResult(null); setReview(null);
    try {
      const response = await api.collaborateAgents(normalized);
      if (typeof response.success !== "boolean") throw new Error("The collaboration response was invalid.");
      setResult(response);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Agent collaboration failed.");
    } finally {
      pending.current = false; setBusy(false);
    }
  }

  async function inspect() {
    const results = outcomeRecords(result?.results);
    if (disabled || pending.current || !results.length) return;
    pending.current = true;
    setBusy(true); setError(""); setReview(null);
    try {
      const [evaluation, optimization] = await Promise.all([api.evaluateAgentOutcomes(results), api.optimizeAgentOutcomes(results)]);
      setReview({ evaluation, optimization });
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Outcome review failed.");
    } finally {
      pending.current = false; setBusy(false);
    }
  }

  return <section className="goal-decomposition">
    <h3>Sequential agent collaboration</h3>
    <p>Submit up to three explicit tasks. Main Brain validates each before dispatch. Tasks run sequentially and stop on failure. Agent outputs are not automatically executed as instructions.</p>
    <form className="goal-form" onSubmit={(event) => void submit(event)}>
      {tasks.map((task, index) => <fieldset key={index} disabled={busy || disabled}>
        <legend>Task {index + 1}</legend>
        <select aria-label={`Collaboration agent ${index + 1}`} value={task.agent} onChange={(event) => update(index, { agent: event.target.value })}>
          {agents.map((agent) => <option key={agent} value={agent}>{agent === "planner_agent" ? "Planner agent" : agent === "research_agent" ? "Research agent" : "Code agent"}</option>)}
        </select>
        <textarea aria-label={`Collaboration task ${index + 1}`} required maxLength={10000} rows={3} value={task.task} onChange={(event) => update(index, { task: event.target.value })} />
        {tasks.length > 1 && <button type="button" onClick={() => setTasks((previous) => previous.filter((_, position) => position !== index))}>Remove task {index + 1}</button>}
      </fieldset>)}
      <button type="button" disabled={busy || disabled || tasks.length >= 3} onClick={() => setTasks((previous) => [...previous, { agent: agents[Math.min(previous.length, 2)], task: "" }])}>Add collaboration task</button>
      <button className="primary-action" type="submit" disabled={busy || disabled || tasks.some((task) => !task.task.trim())}>{busy ? "Working..." : "Run collaboration"}</button>
    </form>
    <button type="button" disabled={busy || disabled} onClick={() => void loadRuntimeReview()}>Review recorded agent outcomes</button>
    {runtimeReview && <section className="memory-results">
      <h4>Recorded dispatcher outcomes</h4>
      <p>{String(runtimeReview.total)} recorded attempts. Runtime acceptance does not establish factual accuracy. Recommendations are advisory only.</p>
      {outcomeRecords(runtimeReview.recommendations).map(item => <article key={String(item.agent)}><strong>{String(item.agent)}</strong><p>{String(item.sample_count)} attempts · {Math.round(Number(item.acceptance_rate) * 100)}% accepted · {String(item.recommendation).replaceAll("_", " ")}</p></article>)}
      <p>No allocation policy changed.</p>
    </section>}
    {error && <p role="alert">{error}</p>}
    {result && <section className="memory-results">
      <h4>Collaboration outcome</h4>
      <p role="status">{result.success === true ? "All submitted tasks reported success." : "Collaboration stopped without complete success."}</p>
      {typeof result.remaining_tasks === "number" && <p>{result.remaining_tasks} tasks not run.</p>}
      <pre>{JSON.stringify(result, null, 2)}</pre>
      <button type="button" disabled={busy || disabled || !outcomeRecords(result.results).length} onClick={() => void inspect()}>Review agent outcomes</button>
    </section>}
    <AgentMailboxPanel disabled={busy || disabled} />
    {review && <section className="memory-results"><h4>Advisory outcome review</h4><p>Reported outcomes are not independently verified. No allocation policy is changed.</p><pre>{JSON.stringify(review, null, 2)}</pre></section>}
  </section>;
}
