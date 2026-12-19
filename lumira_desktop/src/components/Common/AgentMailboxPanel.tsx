import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { api, type JsonObject } from "../../api/client";

const agents = ["planner_agent", "research_agent", "code_agent"];
function records(value: unknown): JsonObject[] {
  if (!Array.isArray(value)) throw new Error("Invalid inbox response.");
  if (value.some(item => !item || typeof item !== "object" || typeof item.id !== "string")) throw new Error("Invalid inbox record.");
  return value;
}

export function AgentMailboxPanel({ disabled = false }: { disabled?: boolean }) {
  const [sender, setSender] = useState(agents[0]);
  const [recipient, setRecipient] = useState(agents[1]);
  const [content, setContent] = useState("");
  const [inbox, setInbox] = useState(agents[1]);
  const [rows, setRows] = useState<JsonObject[]>([]);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const pending = useRef(false);

  async function run(action: () => Promise<void>) {
    if (disabled || pending.current) return;
    pending.current = true; setBusy(true); setError(""); setStatus("");
    try { await action(); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Mailbox request failed."); }
    finally { pending.current = false; setBusy(false); }
  }
  async function load(next = 0) {
    const response = await api.agentInbox(inbox, next);
    if (response.success !== true || response.executed !== false || response.recipient !== inbox || typeof response.total !== "number") throw new Error("Inbox unavailable.");
    setRows(records(response.messages)); setTotal(response.total); setOffset(next);
  }
  function send(event: FormEvent) {
    event.preventDefault();
    if (!content.trim()) return;
    void run(async () => {
      const response = await api.storeAgentMessages([{ sender, recipient, content: content.trim() }]);
      if (response.success !== true || response.delivery_status !== "stored_in_recipient_inbox" || response.executed !== false) throw new Error("Message was not confirmed stored.");
      setContent(""); setStatus("Message stored. No agent was executed.");
    });
  }
  return <section className="goal-decomposition">
    <h3>Agent mailbox</h3>
    <p>Store user-submitted messages for registered agents. Reading or acknowledging a message never runs an agent or grants permission.</p>
    <form onSubmit={send} className="goal-form">
      <fieldset disabled={disabled || busy}>
        <label>From <select aria-label="Mailbox sender" value={sender} onChange={e => setSender(e.target.value)}>{agents.map(a => <option key={a}>{a}</option>)}</select></label>
        <label>To <select aria-label="Mailbox recipient" value={recipient} onChange={e => setRecipient(e.target.value)}>{agents.map(a => <option key={a}>{a}</option>)}</select></label>
        <textarea aria-label="Mailbox message" value={content} onChange={e => setContent(e.target.value)} maxLength={5000} required />
        <button type="submit" disabled={!content.trim()}>Store message</button>
      </fieldset>
    </form>
    <label>Inbox <select aria-label="Agent inbox" disabled={busy || disabled} value={inbox} onChange={e => {setInbox(e.target.value); setRows([]); setTotal(0); setOffset(0);}}>{agents.map(a => <option key={a}>{a}</option>)}</select></label>
    <button type="button" disabled={busy || disabled} onClick={() => void run(() => load())}>Refresh inbox</button>
    <p>{total} stored messages</p>
    {rows.map(row => <article key={String(row.id)}><strong>{String(row.sender)}</strong><p>{String(row.content)}</p>
      <button type="button" disabled={busy || disabled || !!row.acknowledged_at} onClick={() => void run(async () => {
        const result = await api.acknowledgeAgentMessage(inbox, String(row.id));
        if (result.success !== true || result.executed !== false) throw new Error("Acknowledgment not confirmed.");
        await load(offset);
      })}>{row.acknowledged_at ? "Acknowledged" : "Acknowledge message"}</button></article>)}
    <button type="button" disabled={busy || disabled || offset === 0} onClick={() => void run(() => load(Math.max(0, offset - 50)))}>Previous messages</button>
    <button type="button" disabled={busy || disabled || offset + 50 >= total} onClick={() => void run(() => load(offset + 50))}>Next messages</button>
    {status && <p role="status">{status}</p>}{error && <p role="alert">{error}</p>}
  </section>;
}
