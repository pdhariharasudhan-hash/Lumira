import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";

export function AgentRuntimeReviewPanel() {
  const [review, setReview] = useState<JsonObject | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);
  async function refresh() {
    if (pending.current) return;
    pending.current = true; setBusy(true); setReview(null); setError("");
    try {
      const result = await api.actualAgentOutcomeReview();
      if (result.success !== true || result.policy_changed !== false || !Number.isSafeInteger(result.total) ||
          !Array.isArray(result.recommendations) || !Array.isArray(result.recent)) throw new Error("Runtime evidence unavailable.");
      setReview(result);
    } catch (failure) {setError(failure instanceof Error ? failure.message : "Runtime review unavailable.");}
    finally {pending.current = false; setBusy(false);}
  }
  const recent = (review?.recent ?? []) as JsonObject[];
  const advice = (review?.recommendations ?? []) as JsonObject[];
  return <section className="goal-decomposition">
    <h3>Recorded agent runtime review</h3>
    <p>Uses actual local dispatcher outcomes, not submitted success claims. Acceptance describes runtime status, not factual correctness. Review advice never changes permissions or allocation automatically.</p>
    <button type="button" disabled={busy} onClick={() => void refresh()}>Load recorded agent outcomes</button>
    {error && <p role="alert">{error}</p>}
    {review && <><p role="status">{String(review.total)} recorded attempts. Policy unchanged.</p>
      {advice.map(item => <article key={String(item.agent)}><strong>{String(item.agent)}</strong><p>{String(item.sample_count)} samples · {Math.round(Number(item.acceptance_rate) * 100)}% runtime accepted</p>
        <p>{item.recommendation === "review_nonaccepted_outcomes" ? "Review nonaccepted outcomes before changing allocation." : item.recommendation === "retain_current_allocation" ? "Retain current allocation." : "Insufficient samples."}</p></article>)}
      {recent.length === 0 && <p>No runtime outcomes recorded.</p>}
      {recent.map(item => <div key={String(item.id)}>{String(item.agent)} · {String(item.assessment).replaceAll("_"," ")} · {typeof item.duration_ms === "number" ? String(item.duration_ms) + " ms" : "Duration unavailable"}</div>)}
    </>}
  </section>;
}
