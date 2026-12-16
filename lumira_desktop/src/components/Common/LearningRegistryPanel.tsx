import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { api, type JsonObject } from "../../api/client";

function records(value: unknown): JsonObject[] {
  return Array.isArray(value) ? value.filter((item): item is JsonObject => !!item && typeof item === "object" && !Array.isArray(item)) : [];
}
function label(value: unknown) {
  return typeof value === "string" ? value : "";
}
const statusLabels: Record<string, string> = {
  verified_memory_sources: "Verified memory references (not independent factual verification)",
  unverified_claim: "Unverified claim",
  source_changed_or_unavailable: "Source changed or unavailable",
};
const PAGE_SIZE = 20;

export function LearningRegistryPanel() {
  const [kind, setKind] = useState<"skill" | "knowledge">("skill");
  const [name, setName] = useState("");
  const [observation, setObservation] = useState("");
  const [source, setSource] = useState("");
  const [references, setReferences] = useState("");
  const [registry, setRegistry] = useState<JsonObject | null>(null);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef(false);
  const [knowledgeQuery, setKnowledgeQuery] = useState("");
  const [reviewed, setReviewed] = useState<JsonObject[] | null>(null);

  async function review(id: string, approved: boolean) {
    if (pending.current) return;
    pending.current = true; setSaving(true); setError(""); setNotice(""); setReviewed(null);
    try {
      const response = await api.reviewKnowledge(id, approved);
      if (response.success !== true) throw new Error("Knowledge review not confirmed.");
      setNotice(approved ? "Observation approved for evidence-linked retrieval." : "Knowledge approval withdrawn.");
      reload();
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Knowledge review failed."); }
    finally { pending.current = false; setSaving(false); }
  }
  async function searchReviewed() {
    if (pending.current || !knowledgeQuery.trim()) return;
    pending.current = true; setSaving(true); setError(""); setNotice(""); setReviewed(null);
    try {
      const result = await api.searchReviewedKnowledge(knowledgeQuery.trim());
      if (result.success !== true || !Array.isArray(result.items)) throw new Error("Reviewed knowledge search not confirmed.");
      setReviewed(records(result.items));
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Reviewed knowledge unavailable."); }
    finally { pending.current = false; setSaving(false); }
  }

  useEffect(() => {
    let cancelled = false;
    void api.learningRegistry(PAGE_SIZE, offset).then((response) => {
      if (response.success !== true) throw new Error("Learning registry was not confirmed.");
      if (!cancelled) setRegistry(response);
    }).catch((failure: unknown) => {
      if (!cancelled) {
        setRegistry(null);
        setLoadError(failure instanceof Error ? failure.message : "Registry unavailable.");
      }
    }).finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [offset, revision]);

  function reload(nextOffset = offset) {
    setLoading(true);
    setLoadError("");
    setOffset(nextOffset);
    setRevision((value) => value + 1);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending.current || !name.trim() || !observation.trim() || (kind === "knowledge" && !source.trim())) return;
    const ids = [...new Set(references.split(/[\n,]+/).map((id) => id.trim()).filter(Boolean))];
    if (ids.length > 20 || ids.some((id) => id.length > 128)) {
      setError("Enter at most 20 experience IDs, each at most 128 characters.");
      return;
    }
    pending.current = true;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = kind === "skill"
        ? await api.registerLearningSkill({ name: name.trim(), evidence: [observation.trim()], approved: false, source_experience_ids: ids })
        : await api.registerKnowledgeUpdate({ topic: name.trim(), observation: observation.trim(), source: source.trim(), approved: false, source_experience_ids: ids });
      if (result.success !== true) throw new Error("Proposal storage was not confirmed.");
      setNotice("Proposal saved for review. It does not activate an executable skill or change policy.");
      setName(""); setObservation(""); setSource(""); setReferences("");
      reload(0);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Proposal could not be saved.");
    } finally {
      pending.current = false;
      setSaving(false);
    }
  }

  const skills = records(registry?.skills);
  const knowledge = records(registry?.knowledge_updates);
  const totals = registry?.totals as JsonObject | undefined;
  const maximum = Math.max(Number(totals?.skills ?? 0), Number(totals?.knowledge_updates ?? 0));
  return <section className="goal-decomposition">
    <div className="workspace-page-heading"><div><h3>Learning evidence registry</h3><p>Save proposals and inspect evidence status. Registration does not execute a skill or verify a claim.</p></div>
      <button type="button" className="secondary-action" disabled={loading} onClick={() => reload()}>Refresh registry</button></div>
    {loadError && <p role="alert">{loadError}</p>}
    {loading ? <p>Loading learning registry...</p> : registry && <>
      <p>{Number(totals?.skills ?? 0)} skill proposals · {Number(totals?.knowledge_updates ?? 0)} knowledge proposals</p>
      {[...skills, ...knowledge].map((item) => <article className="memory-results" key={label(item.skill_id ?? item.update_id)}>
        <strong>{label(item.name ?? item.topic)}</strong>
        <p>{statusLabels[label(item.evidence_status)] ?? "Evidence status unavailable"}</p>
        <small>{item.approved === true ? "User-approved record" : "Pending review"} · No executable skill verified</small>
        {typeof item.update_id === "string" && <button type="button" disabled={saving || (item.approved !== true && item.evidence_status !== "verified_memory_sources")} onClick={() => void review(String(item.update_id), item.approved !== true)}>{item.approved === true ? "Withdraw approval: " : "Approve for retrieval: "}{label(item.topic)}</button>}
        <p>{label(item.observation) || (Array.isArray(item.evidence) ? item.evidence.filter((entry): entry is string => typeof entry === "string").join("; ") : "")}</p>
      </article>)}
      <div className="entity-actions"><button type="button" disabled={offset === 0} onClick={() => reload(Math.max(0, offset - PAGE_SIZE))}>Previous registry page</button><button type="button" disabled={offset + PAGE_SIZE >= maximum} onClick={() => reload(offset + PAGE_SIZE)}>Next registry page</button></div>
    </>}
    <form className="goal-form" onSubmit={(event) => void submit(event)}>
      <label>Proposal type<select value={kind} disabled={saving} onChange={(event) => { setKind(event.target.value as "skill" | "knowledge"); setObservation(""); setSource(""); setError(""); }}>
        <option value="skill">Skill proposal</option><option value="knowledge">Knowledge proposal</option>
      </select></label>
      <input aria-label="Proposal name or topic" required maxLength={200} value={name} disabled={saving} onChange={(event) => setName(event.target.value)} />
      <textarea aria-label="Proposal evidence or observation" required maxLength={kind === "skill" ? 2000 : 5000} value={observation} disabled={saving} onChange={(event) => setObservation(event.target.value)} />
      {kind === "knowledge" && <input aria-label="Knowledge source" required maxLength={1000} value={source} disabled={saving} onChange={(event) => setSource(event.target.value)} />}
      <textarea aria-label="Verified experience IDs" placeholder="Optional: one verified experience ID per line" maxLength={2600} value={references} disabled={saving} onChange={(event) => setReferences(event.target.value)} />
      <button className="primary-action" type="submit" disabled={saving || !name.trim() || !observation.trim() || (kind === "knowledge" && !source.trim())}>{saving ? "Saving proposal..." : "Save learning proposal"}</button>
    </form>
    <form className="goal-form" onSubmit={event => {event.preventDefault(); void searchReviewed();}}>
      <h4>Retrieve reviewed knowledge</h4><p>User-approved observations with current verified memory references only. Not independent factual verification.</p>
      <input aria-label="Reviewed knowledge query" required maxLength={500} value={knowledgeQuery} disabled={saving} onChange={event => {setKnowledgeQuery(event.target.value); setReviewed(null);}}/>
      <button type="submit" disabled={saving || !knowledgeQuery.trim()}>Search reviewed knowledge</button>
    </form>
    {reviewed && <div><p>Results at time of retrieval (up to 20). Refresh to recheck evidence.</p>{reviewed.length === 0 && <p>No eligible reviewed observations.</p>}{reviewed.map(item => <article key={label(item.update_id)} className="memory-results"><strong>{label(item.topic)}</strong><p>{label(item.observation)}</p><small>Source: {label(item.source)}</small></article>)}</div>}
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
  </section>;
}
