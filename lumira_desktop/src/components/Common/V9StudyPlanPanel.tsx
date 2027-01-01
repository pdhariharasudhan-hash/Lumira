import {useState} from "react";
import {api,type JsonObject} from "../../api/client";
const rows=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
export function V9StudyPlanPanel(){
 const [days,setDays]=useState(7),[capacity,setCapacity]=useState(5),[data,setData]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 async function generate(){setBusy(true);setError("");setData(null);try{setData(await api.v9Insights("/study-plan?days="+days+"&cards_per_day="+capacity+"&offset_minutes="+(-new Date().getTimezoneOffset())));}catch(e){setError(e instanceof Error?e.message:"Review plan unavailable.");}finally{setBusy(false);}}
 return <section className="goal-decomposition"><h3>Revision planning</h3><p>Choose a manageable review plan based on your saved cards. The plan is a suggestion, not a required workload.</p>
 <fieldset disabled={busy}><label>Review horizon (days)<input type="number" min={1} max={14} value={days} onChange={e=>{setDays(Number(e.target.value));setData(null);}}/></label>
 <label>Maximum cards per day<input type="number" min={1} max={12} value={capacity} onChange={e=>{setCapacity(Number(e.target.value));setData(null);}}/></label>
 <button disabled={!Number.isInteger(days)||days<1||days>14||!Number.isInteger(capacity)||capacity<1||capacity>12} onClick={()=>void generate()}>Preview revision plan</button></fieldset>
 {data&&<><p>Deferred: {String(data.deferred)} | Due later: {String(data.later)}</p>{rows(data.days).map(d=><article key={String(d.date)}><h4>{String(d.date)}</h4>{rows(d.cards).length?rows(d.cards).map(c=><p key={String(c.id)}>{String(c.subject)}: {String(c.question)}</p>):<p>No cards scheduled.</p>}</article>)}<p>{String(data.scope)}</p></>}
 {error&&<p role="alert">{error}</p>}</section>;
}
