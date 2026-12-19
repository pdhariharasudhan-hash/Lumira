import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";

type Todo = {task_id: string; title: string; priority: string; status: string; progress: number; blocker?: string | null};
function parseTasks(response: JsonObject): Todo[] {
  if (response.success !== true || !Array.isArray(response.tasks) || response.tasks.some((item) =>
    !item || typeof item.task_id !== "string" || typeof item.title !== "string" ||
    typeof item.priority !== "string" || typeof item.status !== "string" ||
    !Number.isInteger(item.progress) || item.progress < 0 || item.progress > 100)) {
    throw new Error("Task list could not be validated.");
  }
  return response.tasks as Todo[];
}
export function PersonalTodoPanel() {
  const [tasks, setTasks] = useState<Todo[] | null>(null);
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState("saved");
  const [preferred, setPreferred] = useState("medium");
  const [confirmedPreference, setConfirmedPreference] = useState<string | null>(null);
  async function preference(action: "load" | "save" | "clear") {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    try {
      if (action !== "load") {
        const result = action === "save" ? await api.setTaskPriorityPreference(preferred) : await api.clearTaskPriorityPreference();
        if (result.success !== true) throw new Error("Preference change not confirmed.");
        setNotice(action === "save" ? "Default priority saved." : "Default priority reset.");
      }
      const response = await api.getTaskPriorityPreference();
      if (response.success !== true || !["low", "medium", "high", "critical"].includes(String(response.priority))) throw new Error("Preference not confirmed.");
      setConfirmedPreference(String(response.priority)); setPreferred(String(response.priority));
    } catch (failure) { setConfirmedPreference(null); setError(failure instanceof Error ? failure.message : "Preference unavailable."); }
    finally { pending.current = false; setBusy(false); }
  }
  const [blocker, setBlocker] = useState("");
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [order, setOrder] = useState("original");
  const [progress, setProgress] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef(false);
  async function action(operation?: () => Promise<JsonObject>, message = "", onConfirmed?: () => void) {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    let saved = false;
    try {
      if (operation) {
        const response = await operation();
        if (response.success !== true) throw new Error("Task change was not confirmed.");
        saved = true; setNotice(message); onConfirmed?.();
      }
      setTasks(parseTasks(await api.listTodos()));
      setProgress({});
    } catch (failure) {
      setTasks(null);
      setError((saved ? "Change saved, but refresh failed: " : "") + (failure instanceof Error ? failure.message : "Task store unavailable."));
    } finally { pending.current = false; setBusy(false); }
  }
  const rank: Record<string, number> = {critical:0, high:1, medium:2, low:3};
  const visible = (tasks ?? []).filter(item => (filter === "all" || item.status === filter) && (item.title + " " + (item.blocker ?? "")).toLowerCase().includes(search.trim().toLowerCase()));
  if (order === "priority") visible.sort((a,b)=>(rank[a.priority]??4)-(rank[b.priority]??4));
  if (order === "title") visible.sort((a,b)=>a.title.localeCompare(b.title));
  return <section className="goal-decomposition">
    <h3>Personal task list</h3>
    <p>Create tasks, record progress, and resolve blockers explicitly. Tasks do not run automatically.</p>
    <button type="button" disabled={busy} onClick={() => void action()}>Load personal tasks</button>
    <div className="goal-form">
      <label>Preferred task priority<select value={preferred} disabled={busy} onChange={(event) => setPreferred(event.target.value)}>{["low", "medium", "high", "critical"].map(value => <option key={value}>{value}</option>)}</select></label>
      <button type="button" disabled={busy} onClick={() => void preference("load")}>Load saved priority</button>
      <button type="button" disabled={busy} onClick={() => void preference("save")}>Save default priority</button>
      <button type="button" disabled={busy} onClick={() => void preference("clear")}>Reset default priority</button>
      <p>{confirmedPreference === null ? "Saved priority not loaded." : "Current default: " + confirmedPreference}</p>
    </div>
    <form className="goal-form" onSubmit={(event) => {event.preventDefault(); if (title.trim()) void action(() => api.createTodo({title: title.trim(), ...(priority === "saved" ? {} : {priority}), ...(blocker.trim() ? {blocker: blocker.trim()} : {})}), "Task saved.", () => {setTitle(""); setBlocker("");});}}>
      <input aria-label="Personal task title" required maxLength={500} value={title} disabled={busy} onChange={(event) => setTitle(event.target.value)} />
      <label>Task priority<select value={priority} disabled={busy} onChange={(event) => setPriority(event.target.value)}><option value="saved">Use saved default</option>{["low", "medium", "high", "critical"].map((value) => <option key={value}>{value}</option>)}</select></label>
      <input aria-label="Personal task blocker" maxLength={1000} value={blocker} disabled={busy} onChange={(event) => setBlocker(event.target.value)} placeholder="Optional blocker" />
      <button type="submit" disabled={busy || !title.trim()}>Add personal task</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {tasks && <><p>{tasks.filter(item=>item.status==="completed").length} completed of {tasks.length} tasks · {visible.length} shown</p><label>Search tasks<input value={search} onChange={event=>setSearch(event.target.value)} placeholder="Title or blocker"/></label><label>Sort tasks<select value={order} onChange={event=>setOrder(event.target.value)}><option value="original">Original order</option><option value="priority">Priority</option><option value="title">Title</option></select></label><label>Task status filter<select value={filter} onChange={(event) => setFilter(event.target.value)}>{["all", "pending", "in_progress", "blocked", "completed", "paused"].map((value) => <option key={value}>{value}</option>)}</select></label>
      {visible.map((item) => <article className="memory-results" key={item.task_id}>
        <strong>{item.title}</strong><p>{item.status} · {item.priority} priority · {item.progress}%</p>
        {item.blocker && <><p>Blocker: {item.blocker}</p><button type="button" disabled={busy} onClick={() => void action(() => api.resolveTodoBlocker(item.task_id), "Blocker resolved.")}>Resolve blocker for {item.title}</button></>}
        <label>Progress for {item.title}<input type="number" min={0} max={100} value={progress[item.task_id] ?? item.progress} disabled={busy} onChange={(event) => setProgress((old) => ({...old, [item.task_id]: Number(event.target.value)}))}/></label>
        <button type="button" disabled={busy || !Number.isInteger(progress[item.task_id] ?? item.progress) || (progress[item.task_id] ?? item.progress) < 0 || (progress[item.task_id] ?? item.progress) > 100 || (!!item.blocker && (progress[item.task_id] ?? item.progress) === 100)} onClick={() => void action(() => api.updateTodoProgress(item.task_id, progress[item.task_id] ?? item.progress), "Progress saved.")}>Save progress for {item.title}</button>
      </article>)}
      {visible.length === 0 && <p>No matching personal tasks.</p>}
    </>}
  </section>;
}
