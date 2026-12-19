import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../../api/client";

const fields = {
  goals: [{ key: "title", label: "Title", max: 500 }, { key: "objective", label: "Objective", max: 2000 }],
  decisions: [{ key: "decision", label: "Decision", max: 2000 }, { key: "reason", label: "Rationale", max: 5000 }],
  experiences: [{ key: "summary", label: "Summary", max: 4000 }, { key: "outcome", label: "Outcome", max: 5000 }],
  learning_records: [{ key: "observation", label: "Observation", max: 4000 }, { key: "outcome", label: "Outcome", max: 5000 }, { key: "lesson", label: "Lesson", max: 2000 }],
} as const;

type Collection = keyof typeof fields;

export function MemoryCorrectionForm({ disabled = false, onSaved }: { disabled?: boolean; onSaved: () => void }) {
  const [collection, setCollection] = useState<Collection>("experiences");
  const [fieldIndex, setFieldIndex] = useState(0);
  const [recordId, setRecordId] = useState("");
  const [value, setValue] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef(false);
  const field = fields[collection][fieldIndex] ?? fields[collection][0];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled || pending.current || !recordId.trim() || !value.trim() || value.length > field.max) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.evolveMemory({ collection, record_id: recordId.trim(), correction: { [field.key]: value.trim() }, reason: reason.trim() });
      if (result.status !== "ok") throw new Error("Memory correction was not confirmed.");
      setNotice("Correction saved. Previous content remains in audit history.");
      setValue("");
      setReason("");
      onSaved();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Memory correction failed.");
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return <section className="goal-decomposition">
    <h3>Correct memory record</h3>
    <p>Corrections retain the original in audit history. Corrected experiences require verification again; dependent learning is archived.</p>
    <form className="goal-form" onSubmit={(event) => void submit(event)}>
      <label>Memory collection to correct
        <select value={collection} disabled={busy || disabled} onChange={(event) => {
          const next = event.target.value as Collection;
          setCollection(next); setFieldIndex(0); setValue(""); setNotice(""); setError("");
        }}>
          <option value="goals">Goals</option>
          <option value="decisions">Decisions</option>
          <option value="experiences">Experiences</option>
          <option value="learning_records">Learning records</option>
        </select>
      </label>
      <input aria-label="Memory record ID to correct" required maxLength={128} value={recordId} disabled={busy || disabled} onChange={(event) => setRecordId(event.target.value)} placeholder="Record ID" />
      <label>Field to correct
        <select value={fieldIndex} disabled={busy || disabled} onChange={(event) => { setFieldIndex(Number(event.target.value)); setValue(""); }}>
          {fields[collection].map((entry, index) => <option key={entry.key} value={index}>{entry.label}</option>)}
        </select>
      </label>
      <textarea aria-label="Corrected value" required maxLength={field.max} rows={3} value={value} disabled={busy || disabled} onChange={(event) => setValue(event.target.value)} />
      <input aria-label="Correction reason" maxLength={500} value={reason} disabled={busy || disabled} onChange={(event) => setReason(event.target.value)} placeholder="Reason (optional)" />
      <button className="primary-action" type="submit" disabled={busy || disabled || !recordId.trim() || !value.trim()}>{busy ? "Saving correction..." : "Save correction"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
  </section>;
}
