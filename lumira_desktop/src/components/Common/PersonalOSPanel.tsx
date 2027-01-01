import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { api, type JsonObject } from "../../api/client";

const kinds = ["conversation", "goal", "project", "preference", "habit", "event", "study"];
const rows = (value: unknown): JsonObject[] => Array.isArray(value) ? value.filter(x => x && typeof x === "object") : [];
const offset = () => -new Date().getTimezoneOffset();

export function DailyCheckIn() {
  useEffect(() => {
    let pending = false;
    let completedDay = "";
    const check = async () => {
      const day = new Date().toDateString();
      if (pending || day === completedDay || new Date().getHours() < 7 || window.localStorage.getItem("lumira.personal-os.check-in") === "paused") return;
      pending = true;
      try {
        const result = await api.personalCheckIn(offset());
        if (result.success === true && result.state === "available") completedDay = day;
      } catch { /* Retry while app is open. No new permissions requested. */ }
      finally { pending = false; }
    };
    void check();
    const timer = window.setInterval(() => void check(), 300000);
    return () => window.clearInterval(timer);
  }, []);
  return null;
}

export function PersonalOSPanel() {
  const [brief, setBrief] = useState<JsonObject | null>(null);
  const [paused, setPaused] = useState(()=>window.localStorage.getItem("lumira.personal-os.check-in")==="paused");
  const [memory, setMemory] = useState<JsonObject[]>([]);
  const [graph, setGraph] = useState<JsonObject | null>(null);
  const [kind, setKind] = useState("conversation");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [tags, setTags] = useState("");
  const [recall, setRecall] = useState(false);
  const [query, setQuery] = useState("");
  const [task, setTask] = useState("");
  const [deadline, setDeadline] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef(false);

  async function run(action: () => Promise<void>) {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : "Personal workspace unavailable."); }
    finally { pending.current = false; setBusy(false); }
  }
  async function refresh() {
    const [b, m, g] = await Promise.all([api.personalDailyBriefing(offset()), api.personalMemories(query), api.personalMemoryGraph()]);
    if (b.success !== true || m.success !== true || g.success !== true) throw new Error("Personal workspace unavailable.");
    setBrief(b); setMemory(rows(m.items)); setGraph(g);
  }
  function save(e: FormEvent) {
    e.preventDefault();
    void run(async () => {
      const r = await api.savePersonalMemory({kind,title,text:content,tags:tags.split(",").map(s=>s.trim()).filter(Boolean),recall});
      if (r.success !== true) throw new Error("Memory was not saved.");
      setTitle("");setContent("");setTags("");setRecall(false);
      setNotice("Memory saved locally.");
      await refresh();
    });
  }
  function saveDeadline(e: FormEvent) {
    e.preventDefault();
    void run(async () => {
      const r=await api.setPersonalDeadline(task,deadline||null);
      if(r.success!==true) throw new Error("Deadline was not saved.");
      setNotice("Deadline saved."); await refresh();
    });
  }
  return <section className="goal-decomposition">
    <h3>Personal OS ? memory, daily briefing & commitments</h3>
    <p>Memory records are saved locally. Recall is opt-in; if you enable cloud chat, recalled context may be sent to that provider. Daily check-ins run after 7 AM while Lumira is open.</p>
    <label><input type="checkbox" checked={!paused} onChange={e=>{const next=!e.target.checked;window.localStorage.setItem("lumira.personal-os.check-in",next?"paused":"enabled");setPaused(next);}} /> Automatic daily check-ins</label>
    <button type="button" disabled={busy} onClick={()=>void run(refresh)}>Refresh personal briefing</button>
    {brief && <><h4>Briefing for {String(brief.date)}</h4>
      {["calendar","due_today","overdue","projects","goals","study","reminders"].map(key=><section key={key}>
        <h4>{key.replaceAll("_"," ")} ({rows(brief[key]).length})</h4>
        {rows(brief[key]).map((r,i)=><article className="memory-results" key={i}>
          <strong>{String(r.title??r.topic??r.message??"Saved record")}</strong>
          <p>{[r.deadline??r.start_at??r.due_at,r.status,typeof r.percent==="number"?r.percent+"% recorded workflow progress":null,r.suggestion].filter(Boolean).map(String).join(" ? ")}</p>
        </article>)}
        {!rows(brief[key]).length&&<p>No records.</p>}
      </section>)}
      <p>{String(brief.project_scope)}</p>
      <form onSubmit={saveDeadline} className="goal-form"><label>Task deadline<select required aria-label="Commitment task" value={task} onChange={e=>setTask(e.target.value)}><option value="">Choose an existing task</option>{rows(brief.tasks).map(r=><option key={String(r.task_id)} value={String(r.task_id)}>{String(r.title)}</option>)}</select></label><input aria-label="Commitment date" type="date" value={deadline} onChange={e=>setDeadline(e.target.value)}/><button disabled={busy||!task}>Save deadline</button></form>
    </>}
    <h4>Long-term memory</h4>
    <form onSubmit={save} className="goal-form">
      <label>Memory kind<select value={kind} onChange={e=>setKind(e.target.value)}>{kinds.map(k=><option key={k}>{k}</option>)}</select></label>
      <input aria-label="Memory title" required maxLength={160} value={title} onChange={e=>setTitle(e.target.value)} />
      <textarea aria-label="Memory details" required maxLength={2000} value={content} onChange={e=>setContent(e.target.value)} />
      <input aria-label="Memory tags" placeholder="Tags, separated by commas" value={tags} onChange={e=>setTags(e.target.value)} />
      <label><input type="checkbox" checked={recall} onChange={e=>setRecall(e.target.checked)} /> Allow automatic recall in future chats</label>
      <button disabled={busy}>Save memory</button>
    </form>
    <form className="goal-form" onSubmit={e=>{e.preventDefault();void run(refresh);}}><input aria-label="Search personal memories" value={query} onChange={e=>setQuery(e.target.value)} maxLength={500}/><button disabled={busy}>Search memories</button></form>
    {memory.map(r=><article className="memory-results" key={String(r.id)}><strong>{String(r.title)}</strong><p>{String(r.text)}</p><small>{r.recall===true?"Recall enabled":"Local only"}</small><button type="button" disabled={busy} onClick={()=>{if(window.confirm("Remove this saved memory?"))void run(async()=>{const result=await api.removePersonalMemory(String(r.id));if(result.success!==true)throw new Error("Removal failed.");await refresh();});}}>Remove memory</button></article>)}
    {graph&&<details><summary>Personal knowledge graph ? {rows(graph.nodes).length} nodes, {rows(graph.edges).length} links</summary><p>Connections are based only on explicit tags.</p><pre>{JSON.stringify(graph,null,2)}</pre></details>}
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
  </section>;
}
