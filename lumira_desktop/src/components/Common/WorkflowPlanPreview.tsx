import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { api, type JsonObject } from "../../api/client";

const allowed = ["validate", "builder", "execute", "code", "save_project", "search", "generate_image", "save_artifact"];

export function WorkflowPlanPreview() {
  const [steps, setSteps] = useState<string[]>(["validate", "builder", "execute", "code", "save_project"]);
  const [next, setNext] = useState("search");
  const [result, setResult] = useState<JsonObject | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);

  function change(updated: string[]) {
    setSteps(updated);
    setResult(null);
    setError("");
  }
  function move(index: number, delta: number) {
    const target = index + delta;
    if (target < 0 || target >= steps.length) return;
    const updated = [...steps];
    [updated[index], updated[target]] = [updated[target], updated[index]];
    change(updated);
  }
  async function preview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!steps.length || pending.current) return;
    pending.current = true;
    setBusy(true); setResult(null); setError("");
    try {
      const response = await api.previewWorkflowPlan(steps);
      if (response.success !== true || response.mode !== "preview_only" || !Array.isArray(response.steps)) {
        throw new Error("Workflow preview was not confirmed.");
      }
      setResult(response);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Workflow preview failed.");
    } finally {
      pending.current = false; setBusy(false);
    }
  }

  return <section className="goal-decomposition">
    <h3>Preview stage dependencies</h3>
    <p>Reorder a proposed execution plan and check its dependencies. Previewing never runs or saves a workflow and does not authorize execution.</p>
    <form className="goal-form" onSubmit={(event) => void preview(event)}>
      <ol>{steps.map((step, index) => <li key={step}>
        <span>{step}</span>{" "}
        <button type="button" aria-label={`Move ${step} up`} disabled={busy || index === 0} onClick={() => move(index, -1)}>Up</button>
        <button type="button" aria-label={`Move ${step} down`} disabled={busy || index === steps.length - 1} onClick={() => move(index, 1)}>Down</button>
        <button type="button" aria-label={`Remove ${step}`} disabled={busy} onClick={() => change(steps.filter((item) => item !== step))}>Remove</button>
      </li>)}</ol>
      <select aria-label="Stage to add" value={next} disabled={busy} onChange={(event) => setNext(event.target.value)}>
        {allowed.map((step) => <option key={step} value={step} disabled={steps.includes(step)}>{step}</option>)}
      </select>
      <button type="button" disabled={busy || steps.includes(next)} onClick={() => change([...steps, next])}>Add stage</button>
      <button className="primary-action" type="submit" disabled={busy || steps.length === 0}>{busy ? "Checking..." : "Preview optimized plan"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section className="memory-results">
      <h4>Proposed stage order</h4>
      <p role="status">{result.dependency_ready === true ? "No missing prerequisites detected in this preview." : "Missing prerequisites detected. Review before execution."}</p>
      <p>{(result.steps as string[]).join(" → ")}</p>
      <pre>{JSON.stringify(result.missing_prerequisites ?? {}, null, 2)}</pre>
      <p>No stages have been run.</p>
    </section>}
  </section>;
}
