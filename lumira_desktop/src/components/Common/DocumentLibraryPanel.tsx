import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";

type OfficeFormat = "docx" | "xlsx" | "pptx";
type DownloadedDocument = { filename: string; download_url: string };

function officePayload(format: OfficeFormat, title: string, source: string): JsonObject {
  if (format === "docx") {
    const paragraphs = source.split(/\r?\n\s*\r?\n/).map(value => value.trim()).filter(Boolean);
    return { format, title, paragraphs };
  }
  if (format === "xlsx") {
    const rows = source.split(/\r?\n/).filter(line => line.length > 0).map(line =>
      line.split("\t").map(value => value.startsWith("=") ? { formula: value.trim() } : value)
    );
    return { format, title, sheets: [{ name: "Sheet1", rows }] };
  }
  const slides = source.split(/\r?\n\s*\r?\n/).map(block => {
    const lines = block.split(/\r?\n/).map(value => value.trim()).filter(Boolean);
    return { title: lines[0] ?? "", bullets: lines.slice(1) };
  }).filter(slide => slide.title);
  return { format, title, slides };
}

export function DocumentLibraryPanel() {
  const [file, setFile] = useState<File | null>(null);
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<JsonObject[] | null>(null);
  const [selected, setSelected] = useState<JsonObject | null>(null);
  const [compareId, setCompareId] = useState("");
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [officeFormat, setOfficeFormat] = useState<OfficeFormat>("docx");
  const [officeTitle, setOfficeTitle] = useState("Lumira document");
  const [officeText, setOfficeText] = useState("");
  const [downloaded, setDownloaded] = useState<DownloadedDocument | null>(null);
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
      setCompareId(old => next.some(item => item.item_id === old) ? old : "");
      const match = next.find(item => item.item_id === selected?.item_id);
      setSelected(match ?? null); setTitle(String(match?.title ?? ""));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Document library unavailable.");
      setItems(null); setSelected(null);
    } finally {pending.current = false; setBusy(false);}
  }

  async function createOfficeFile() {
    if (pending.current) return;
    if (!officeTitle.trim() || !officeText.trim()) {
      setError("Enter a title and document content before generating.");
      return;
    }
    let payload: JsonObject;
    try {
      payload = officePayload(officeFormat, officeTitle.trim(), officeText);
      if (officeFormat === "xlsx" && !(payload.sheets as Array<{rows: unknown[]}> | undefined)?.[0]?.rows.length) {
        throw new Error("Add tab-separated rows to create the spreadsheet.");
      }
      if (officeFormat === "pptx" && !(payload.slides as Array<{title: string}> | undefined)?.length) {
        throw new Error("Add a slide title and optional bullet lines.");
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Document content is invalid.");
      return;
    }
    pending.current = true; setBusy(true); setError(""); setNotice(""); setDownloaded(null);
    try {
      const response = await api.generateOfficeDocument(payload);
      const document = response.document && typeof response.document === "object"
        ? response.document as JsonObject
        : null;
      if (
        response.success !== true
        || !document
        || typeof document.filename !== "string"
        || typeof document.download_url !== "string"
        || !document.download_url.startsWith("/artifacts/")
      ) {
        throw new Error("The server did not confirm a stored document.");
      }
      setDownloaded({ filename: document.filename, download_url: document.download_url });
      setNotice("Document created and stored in Lumira artifacts.");
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Office document generation failed.");
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  const comparison = items?.find(item => item.item_id === compareId && item.item_id !== selected?.item_id);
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
      {items.map(item => <button type="button" disabled={busy} key={String(item.item_id)} onClick={() => {setSelected(item); setTitle(String(item.title)); setCompareId("");}}>{String(item.title)}</button>)}</>}
    {selected && <article className="memory-results"><h4>{String(selected.title)}</h4><pre style={{whiteSpace: "pre-wrap", overflowWrap: "anywhere", maxHeight: "24rem", overflow: "auto"}}>{String(selected.content)}</pre>
      <label>Compare with another document<select value={compareId} onChange={event=>setCompareId(event.target.value)}><option value="">No comparison</option>{items?.filter(item=>item.item_id!==selected.item_id).map(item=><option key={String(item.item_id)} value={String(item.item_id)}>{String(item.title)}</option>)}</select></label>
      {comparison&&<section className="memory-results"><h4>Comparison: {String(comparison.title)}</h4><p>{String(selected.content) === String(comparison.content) ? "Extracted texts are identical." : "Extracted texts differ."} {String(selected.content).length} vs {String(comparison.content).length} characters. This is a local text comparison, not AI analysis.</p><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",maxHeight:"24rem",overflow:"auto"}}>{String(comparison.content)}</pre></section>}
      <form className="goal-form" onSubmit={event => {event.preventDefault(); if(title.trim()) void action(() => api.renameDocument(String(selected.item_id), title.trim()), "Document title saved.");}}>
        <input aria-label="New document title" maxLength={300} value={title} disabled={busy} required onChange={event => setTitle(event.target.value)}/>
        <button type="submit" disabled={busy || !title.trim()}>Rename document</button>
      </form></article>}

    <hr />
    <h3>Create an office document</h3>
    <p>Generate a Word, Excel or PowerPoint file and save it to Lumira artifacts. Optional office libraries must be installed from <code>requirements-office-documents.txt</code>; no generated code is executed.</p>
    <div className="goal-form">
      <label htmlFor="office-format">Format</label>
      <select id="office-format" value={officeFormat} disabled={busy} onChange={event => setOfficeFormat(event.target.value as OfficeFormat)}>
        <option value="docx">Word (.docx)</option>
        <option value="xlsx">Excel (.xlsx)</option>
        <option value="pptx">PowerPoint (.pptx)</option>
      </select>
      <label htmlFor="office-title">Document title</label>
      <input id="office-title" value={officeTitle} maxLength={200} disabled={busy} onChange={event => setOfficeTitle(event.target.value)} />
      <label htmlFor="office-content">
        {officeFormat === "docx" ? "Paragraphs (separate paragraphs with a blank line)" : officeFormat === "xlsx" ? "Spreadsheet rows (tab-separated cells; supported formulas start with =)" : "Slides (blank line separates slides; first line is the slide title)"}
      </label>
      <textarea id="office-content" value={officeText} maxLength={100000} rows={8} disabled={busy} onChange={event => setOfficeText(event.target.value)} />
      <button type="button" disabled={busy || !officeTitle.trim() || !officeText.trim()} onClick={() => void createOfficeFile()}>
        {busy ? "Working…" : "Create office document"}
      </button>
      {downloaded && <p role="status"><a href={downloaded.download_url} download={downloaded.filename}>Download {downloaded.filename}</a></p>}
    </div>
  </section>;
}
