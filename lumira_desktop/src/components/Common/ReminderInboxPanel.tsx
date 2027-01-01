import { useEffect, useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";
import { FocusTimer } from "./FocusTimer";

function list(response: JsonObject, key: string): JsonObject[] {
  const value = response[key];
  if (response.success !== true || !Array.isArray(value) || value.some((row) => !row || typeof row.id !== "string" || typeof row.message !== "string" || typeof row.status !== "string")) {
    throw new Error("Inbox response was not confirmed.");
  }
  return value as JsonObject[];
}

export function ReminderInboxPanel() {
  const [reminders, setReminders] = useState<JsonObject[] | null>(null);
  const [notifications, setNotifications] = useState<JsonObject[] | null>(null);
  const [message, setMessage] = useState("");
  const [date, setDate] = useState("");
  const [auto, setAuto] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const pending = useRef(false);
  const refresh = async () => {
    const [r, n] = await Promise.all([api.listReminders(), api.listNotifications()]);
    setReminders(list(r, "reminders")); setNotifications(list(n, "notifications"));
  };
  async function action(operation?: () => Promise<JsonObject>, success = "", onSaved?: () => void, due = false) {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    let saved = false;
    try {
      if (operation) {
        const result = await operation();
        if (due) {
          if (typeof result.pending_delivery !== "number" || !Array.isArray(result.reminders)) throw new Error("Due check was not confirmed.");
          if (result.pending_delivery > 0) setError(`${result.pending_delivery} due reminders still await delivery. Retry later.`);
          else if (result.success !== true) throw new Error("Due check failed.");
          setNotice(`${result.reminders.length} reminders delivered to inbox.`);
        } else {
          if (result.success !== true) throw new Error(String(result.error ?? "Change not confirmed."));
          setNotice(success); onSaved?.();
        }
        saved = true;
      }
      await refresh();
    } catch (failure) {
      setError((saved ? "Change recorded, but refresh failed: " : "") + (failure instanceof Error ? failure.message : "Inbox unavailable."));
      setReminders(null); setNotifications(null);
    } finally { pending.current = false; setBusy(false); }
  }
  // Opt-in, only while this workspace is open. No operating-system alarm.
  const tick = useRef(() => void action(api.checkDueReminders, "", undefined, true));
  tick.current = () => void action(api.checkDueReminders, "", undefined, true);
  useEffect(() => {
    if (!auto) return;
    const timer = setInterval(() => tick.current(), 30000);
    return () => clearInterval(timer);
  }, [auto]);
  return <section className="goal-decomposition">
    <h3>Reminders and notification inbox</h3>
    <FocusTimer />
    <p>Times are entered in your computer's local timezone. Notifications appear inside Lumira; delivery when the app is closed is not supported.</p>
    <form className="goal-form" onSubmit={(event) => {
      event.preventDefault();
      const parsed = new Date(date);
      if (!message.trim() || !Number.isFinite(parsed.getTime())) { setError("Enter a valid local date and time."); return; }
      void action(() => api.createReminder(message.trim(), parsed.toISOString()), "Reminder saved.", () => {setMessage(""); setDate("");});
    }}>
      <input aria-label="Reminder message" maxLength={2000} required value={message} disabled={busy} onChange={(event) => setMessage(event.target.value)}/>
      <label>Reminder due time<input type="datetime-local" required value={date} disabled={busy} onChange={(event) => setDate(event.target.value)}/></label>
      <button type="submit" disabled={busy || !message.trim() || !date}>Save reminder</button>
    </form>
    <button type="button" disabled={busy} onClick={() => void action()}>Refresh inbox</button>
    <button type="button" disabled={busy} onClick={() => void action(api.checkDueReminders, "", undefined, true)}>Check due reminders</button>
    <label><input type="checkbox" checked={auto} onChange={(event) => setAuto(event.target.checked)}/>Check every 30 seconds while this workspace is open</label>
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {reminders && <section><h4>Saved reminders</h4>{!reminders.length && <p>No saved reminders.</p>}
      {reminders.map((item) => <article key={String(item.id)}><strong>{String(item.message)}</strong><p>{String(item.status)} · {new Date(String(item.due_at)).toLocaleString()}</p>
        {item.status === "pending" && <button type="button" disabled={busy} onClick={() => void action(() => api.cancelReminder(String(item.id)), "Reminder cancelled.")}>Cancel reminder {String(item.message)}</button>}
      </article>)}
    </section>}
    {notifications && <section><h4>Notifications ({notifications.filter((item) => item.status === "unread").length} unread)</h4>
      <button type="button" disabled={busy || !notifications.some((item) => item.status === "unread")} onClick={() => void action(api.markAllNotificationsRead, "Notifications marked read.")}>Mark all notifications read</button>
      {!notifications.length && <p>No notifications.</p>}
      {[...notifications].reverse().map((item) => <article key={String(item.id)}><strong>{String(item.message)}</strong><p>{String(item.level)} · {String(item.status)}</p>
        {item.status === "unread" && <button type="button" disabled={busy} onClick={() => void action(() => api.markNotificationRead(String(item.id)), "Notification marked read.")}>Mark read: {String(item.message)}</button>}
      </article>)}
    </section>}
  </section>;
}
