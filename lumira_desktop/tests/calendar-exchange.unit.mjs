import test from "node:test";
import assert from "node:assert/strict";
import {calendarText} from "../src/components/Common/calendarExchange.ts";
const event={status:"scheduled",event_id:"evt-7",title:"Meet",start_at:"2026-12-18T00:30:00+05:30",end_at:"2026-12-18T01:00:00+05:30"};
test("UTC conversion across midnight",()=>{
 const s=calendarText(event);
 assert.ok(s.includes("DTSTART:20261217T190000Z\r\nDTEND:20261217T193000Z"));
 assert.ok(s.endsWith("END:VCALENDAR\r\n"));
});
test("Unicode folding and field injection",()=>{
 const title="தமிழ்,;".repeat(22)+"\r\nATTENDEE:other";
 const s=calendarText({...event,title});
 assert.ok(s.split("\r\n").every(l=>Buffer.byteLength(l)<=75));
 assert.ok(!s.includes("\r\nATTENDEE:"));
 assert.ok(s.replaceAll("\r\n ","").includes("தமிழ்\\,\\;".repeat(22)));
});
test("invalid events rejected",()=>{
 for(const change of [{status:"cancelled"},{event_id:"a\nb"},{start_at:event.end_at},{start_at:"2025-02-30T10:00:00Z"},{end_at:"2026-12-19T00:00:00"}])
   assert.throws(()=>calendarText({...event,...change}));
});
