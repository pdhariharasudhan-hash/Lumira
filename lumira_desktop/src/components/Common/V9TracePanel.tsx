import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const arr=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
const obj=(v:unknown):JsonObject=>v&&typeof v==="object"&&!Array.isArray(v)?v as JsonObject:{};
export function V9TracePanel(){
 const [index,setIndex]=useState<JsonObject|null>(null),[path,setPath]=useState(""),[detail,setDetail]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Trace unavailable.");}finally{pending.current=false;setBusy(false);}}
 return <section className="goal-decomposition"><h3>Recorded execution timeline</h3><p>Read the planned steps, actual saved states, blockers, pending dependencies and local skill receipts. Refresh for current stored records. No execution is initiated here.</p>
 <button disabled={busy} onClick={()=>void run(async()=>{setIndex(await api.v9Trace(""));setPath("");setDetail(null);})}>Load execution records</button>
 {index&&<><label>Recorded operation<select value={path} disabled={busy} onChange={e=>{setPath(e.target.value);setDetail(null);}}><option value="">Choose a record</option>
 {arr(index.workflows).map(r=><option key={String(r.id)} value={"/workflow/"+encodeURIComponent(String(r.id))}>{String(r.title)} / {String(r.status)}</option>)}
 {arr(index.skills).map(r=><option key={String(r.id)} value={"/skill/"+encodeURIComponent(String(r.id))}>{String(r.operation)} / {String(r.state)} / {String(r.started_at)}</option>)}</select></label>
 <button disabled={!path||busy} onClick={()=>void run(async()=>setDetail(await api.v9Trace(path)))}>Refresh selected timeline</button></>}
 {detail&&<><p>{String(detail.title??obj(detail.receipt).operation)}: {String(detail.status??obj(detail.receipt).state)}</p>
 {arr(detail.steps).map((s,i)=><article key={String(s.id??i)}><h4>{String(s.title)}: {String(s.status)}</h4><p>Tool: {String(s.tool)}</p>
 {typeof s.blocker==="string"&&s.blocker&&<p>Recorded blocker: {String(s.blocker)}</p>}{Array.isArray(s.unmet_dependency_ids)&&s.unmet_dependency_ids.length>0&&<p>{s.unmet_dependency_ids.length} unmet dependencies</p>}
 {s.result_recorded===true&&<p>Result recorded (not independently verified)</p>}
 {arr(s.history).map((h,j)=><p key={j}>{String(h.at)}: {String(h.previous_status)} to {String(h.status)}</p>)}</article>)}
 <p>{String(detail.scope)}</p>{Boolean(obj(detail.receipt).error)&&<p>Recorded error: {String(obj(detail.receipt).error)}</p>}</>}
 {error&&<p role="alert">{error}</p>}</section>;
}
