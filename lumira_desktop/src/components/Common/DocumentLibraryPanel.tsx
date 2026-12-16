import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";

export function DocumentLibraryPanel() {
  const [file, setFile] = useState<File | null>(null);
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<JsonObject[] | null>(null);
  const [selected, setSelected] = useState<JsonObject | null>(null);
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef(false);
  const input = useRef<HTMLInputElement>(null);
  async function action(operation?: () => Promise<JsonObject>, message = "") {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    try {
      if (operation) {
        const result = await operation();
        if (result.success !== true) throw new Error("Document change not confirmed.");
        setNotice(message);
        setFile(null); if (input.current) input.current.value = "";
      }
      const response = await api.listDocuments(query.trim());
      if (response.success !== true || !Array.isArray(response.items) || response.items.some(item => !item || typeof item.item_id !== "string" || typeof item.title !== "string" || typeof item.content !== "string")) throw new Error("Document list unavailable.");
      const next = response.items as JsonObject[];
      setItems(next);
      const match = next.find(item => item.item_id === selected?.item_id);
      setSelected(match ?? null); setTitle(String(match?.title ?? ""));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Document library unavailable.");
      setItems(null); setSelected(null);
    } finally {pending.current = false; setBusy(false);}
  }
  return <section className="goal-decomposition">
    <h3>Personal document library</h3>
    <p>Import text or PDF into the local extracted-text catalog (10 MB input, 100,000 characters). Original files are not modified or stored by this feature. Scanned PDFs need text extraction first.</p>
    <input ref={input} type="file" aria-label="Document to import" accept=".txt,.md,.markdown,.rst,.log,.py,.json,.csv,.html,.htm,.pdf" disabled={busy} onChange={event => setFile(event.target.files?.[0] ?? null)}/>
    <button type="button" disabled={busy || !file} onClick={() => {if (file && file.size <= 10 * 1024 * 1024) void action(() => api.uploadDocument(file), "Document imported."); else setError("Choose a document no larger than 10 MB.");}}>Import document</button>
    <form className="goal-form" onSubmit={event => {event.preventDefault(); void action();}}>
      <input aria-label="Search documents" value={query} maxLength={500} disabled={busy} onChange={event => setQuery(event.target.value)}/>
      <button type="submit" disabled={busy}>Load or search documents</button>
    </form>
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {items && <><p>Showing up to 20 matching documents.</p>{items.length === 0 && <p>No matching documents.</p>}
      {items.map(item => <button type="button" disabled={busy} key={String(item.item_id)} onClick={() => {setSelected(item); setTitle(String(item.title));}}>{String(item.title)}</button>)}</>}
    {selected && <article className="memory-results"><h4>{String(selected.title)}</h4><pre style={{whiteSpace: "pre-wrap", overflowWrap: "anywhere", maxHeight: "24rem", overflow: "auto"}}>{String(selected.content)}</pre>
      <form className="goal-form" onSubmit={event => {event.preventDefault(); if(title.trim()) void action(() => api.renameDocument(String(selected.item_id), title.trim()), "Document title saved.");}}>
        <input aria-label="New document title" maxLength={300} value={title} disabled={busy} required onChange={event => setTitle(event.target.value)}/>
        <button type="submit" disabled={busy || !title.trim()}>Rename document</button>
      </form></article>}
  </section>;
}
