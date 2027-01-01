import { saveCalendarEvent } from "./calendarExchange";
import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";
function localTime(value: Date) {
  return new Date(value.getTime() - value.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}
export function CalendarPanel() {
  const [rangeStart, setRangeStart] = useState(() => localTime(new Date()));
  const [rangeEnd, setRangeEnd] = useState(() => localTime(new Date(Date.now() + 30 * 86400000)));
  const [title, setTitle] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [id, setId] = useState<string | undefined>();
  const [events, setEvents] = useState<JsonObject[] | null>(null);
  const [search, setSearch] = useState("");
  const [showCancelled, setShowCancelled] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef(false);
  const reset = () => {setId(undefined); setTitle(""); setStart(""); setEnd("");};
  async function action(operation?: () => Promise<JsonObject>, message = "") {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    let saved = false;
    try {
      const from = new Date(rangeStart), to = new Date(rangeEnd);
      if (!Number.isFinite(from.getTime()) || !Number.isFinite(to.getTime()) || to <= from || to.getTime() - from.getTime() > 366 * 86400000) throw new Error("Select a valid calendar range up to 366 days.");
      if (operation) {
        const response = await operation();
        if (response.success !== true) throw new Error("Event change not confirmed.");
        saved = true;
        setNotice(message + (Array.isArray(response.conflict_ids) && response.conflict_ids.length ? " Overlaps with " + response.conflict_ids.length + " scheduled event(s)." : ""));
        reset();
      }
      const response = await api.listCalendarEvents(from.toISOString(), to.toISOString());
      if (response.success !== true || !Array.isArray(response.events) || response.events.some(x => !x || typeof x.event_id !== "string" || typeof x.title !== "string" || typeof x.start_at !== "string" || typeof x.end_at !== "string" || !Number.isFinite(Date.parse(x.start_at)) || !Number.isFinite(Date.parse(x.end_at)) || Date.parse(x.end_at) <= Date.parse(x.start_at) || !["scheduled", "cancelled"].includes(String(x.status)))) throw new Error("Calendar response invalid.");
      setEvents(response.events as JsonObject[]);
    } catch (failure) {
      setError((saved ? "Event change recorded, but refresh failed: " : "") + (failure instanceof Error ? failure.message : "Calendar unavailable.")); setEvents(null);
    } finally {pending.current = false; setBusy(false);}
  }
  const visible=(events??[]).filter(item=>(showCancelled||item.status!=="cancelled")&&String(item.title).toLowerCase().includes(search.trim().toLowerCase())).sort((a,b)=>Date.parse(String(a.start_at))-Date.parse(String(b.start_at)));
  function quickRange(days:number){const from=new Date();from.setHours(0,0,0,0);const to=new Date(from);to.setDate(to.getDate()+days);setRangeStart(localTime(from));setRangeEnd(localTime(to));setEvents(null);}
  return <section className="goal-decomposition">
    <h3>Local calendar</h3><p>Manage local events in your computer's timezone. Overlaps are reported; no invitations or external synchronization occur.</p>
    <div className="entity-actions"><button type="button" disabled={busy} onClick={()=>quickRange(1)}>Today</button><button type="button" disabled={busy} onClick={()=>quickRange(7)}>Next 7 days</button><button type="button" disabled={busy} onClick={()=>quickRange(30)}>Next 30 days</button></div>
    <form className="goal-form" onSubmit={event => {event.preventDefault(); void action();}}>
      <label>Calendar range start<input type="datetime-local" required value={rangeStart} disabled={busy} onChange={event => {setRangeStart(event.target.value);setEvents(null);}}/></label>
      <label>Calendar range end<input type="datetime-local" required value={rangeEnd} disabled={busy} onChange={event => {setRangeEnd(event.target.value);setEvents(null);}}/></label>
      <button type="submit" disabled={busy}>Load calendar</button>
    </form>
    <form className="goal-form" onSubmit={event => {
      event.preventDefault();
      const s = new Date(start), e = new Date(end);
      if (!title.trim() || !Number.isFinite(s.getTime()) || !Number.isFinite(e.getTime()) || e <= s) {setError("Enter a title and an end time after the start."); return;}
      void action(() => api.saveCalendarEvent({title: title.trim(), start_at: s.toISOString(), end_at: e.toISOString()}, id), "Calendar event saved.");
    }}>
      <input aria-label="Calendar event title" required maxLength={300} value={title} disabled={busy} onChange={event => setTitle(event.target.value)}/>
      <label>Event start<input type="datetime-local" required value={start} disabled={busy} onChange={event => setStart(event.target.value)}/></label>
      <label>Event end<input type="datetime-local" required value={end} disabled={busy} onChange={event => setEnd(event.target.value)}/></label>
      <button type="submit" disabled={busy || !title.trim() || !start || !end}>{id ? "Save event changes" : "Create calendar event"}</button>
      {id && <button type="button" disabled={busy} onClick={reset}>Stop editing</button>}
    </form>
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {events && <><div className="entity-actions"><label>Search loaded events<input value={search} onChange={event=>setSearch(event.target.value)}/></label><label><input type="checkbox" checked={showCancelled} onChange={event=>setShowCancelled(event.target.checked)}/>Show cancelled events</label><span>{visible.length} of {events.length} events shown</span></div>{visible.length === 0 && <p>No matching events in the selected range.</p>}
      {visible.map(item => <article className="memory-results" key={String(item.event_id)}>
        <strong>{String(item.title)}</strong><p>{new Date(String(item.start_at)).toLocaleString()} – {new Date(String(item.end_at)).toLocaleString()} · {String(item.status)}</p>
        {item.status === "scheduled" && <><button type="button" disabled={busy} onClick={() => {setId(String(item.event_id)); setTitle(String(item.title)); setStart(localTime(new Date(String(item.start_at)))); setEnd(localTime(new Date(String(item.end_at))));}}>Edit event {String(item.title)}</button>
        <button type="button" disabled={busy} onClick={() => {
          setError(""); setNotice("");
          try { saveCalendarEvent(item); setNotice("Calendar file requested. Import the .ics file into your chosen calendar."); }
          catch { setError("Unable to export this event. Check the event dates and timezone."); }
        }}>Export .ics</button>
        <button type="button" disabled={busy} onClick={() => void action(() => api.cancelCalendarEvent(String(item.event_id)), "Calendar event cancelled.")}>Cancel event {String(item.title)}</button></>}
      </article>)}</>}
  </section>;
}
