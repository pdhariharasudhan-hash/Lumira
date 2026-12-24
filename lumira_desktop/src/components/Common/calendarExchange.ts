// Export one reviewed local event. Never embed contacts, invitations or remote links.
function utc(value: Date) {
  if (!Number.isFinite(value.getTime()) || value.getUTCFullYear() < 1000 || value.getUTCFullYear() > 9999)
    throw new Error("Invalid calendar date.");
  return value.toISOString().slice(0,19).replace(/[-:]/g, "") + "Z";
}
function fold(line: string) {
  const encoder = new TextEncoder();
  let bytes = 0, out = "";
  for (const ch of line) {
    const size = encoder.encode(ch).length;
    if (bytes + size > 75) { out += "\r\n "; bytes = 1; }
    out += ch;
    bytes += size;
  }
  return out;
}
export function calendarText(item: Record<string, unknown>, now = new Date()) {
  const {event_id, title, start_at, end_at, status} = item;
  if (status !== "scheduled" || typeof event_id !== "string" || !/^[a-zA-Z0-9_-]{1,128}$/.test(event_id)
      || typeof title !== "string" || !title.trim() || title.length > 1000)
    throw new Error("Select a valid scheduled event.");
  function parse(value: unknown) {
    if (typeof value !== "string" || !/^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$/.test(value)
        || new Date(value.slice(0,10)+"T00:00:00Z").toISOString().slice(0,10)!==value.slice(0,10))
      throw new Error("Expected an event with a timezone.");
    return utc(new Date(value));
  }
  const start = parse(start_at), end = parse(end_at);
  if (end <= start) throw new Error("Event must end after its start.");
  const summary = Array.from(title, character => {
    const code = character.codePointAt(0) ?? 0;
    return code <= 0x1f || code === 0x7f || code === 0x2028 || code === 0x2029 ? " " : character;
  }).join("").replace(/[\\,;]/g, c => "\\" + c);
  return ["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Lumira//Local Calendar//EN",
    "BEGIN:VEVENT","UID:"+event_id+"@lumira.local","DTSTAMP:"+utc(now),
    "DTSTART:"+start,"DTEND:"+end,"SUMMARY:"+summary,"END:VEVENT","END:VCALENDAR",""]
    .map(fold).join("\r\n");
}
export function saveCalendarEvent(item: Record<string, unknown>) {
  const data = calendarText(item);
  const url = URL.createObjectURL(new Blob([data], {type:"text/calendar;charset=utf-8"}));
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = "lumira-event.ics";
    link.click();
  } finally { window.setTimeout(() => URL.revokeObjectURL(url), 30000); }
}
