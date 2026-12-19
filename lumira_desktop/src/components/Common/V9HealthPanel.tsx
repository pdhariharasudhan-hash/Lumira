import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const obj=(v:unknown):JsonObject=>v&&typeof v==="object"&&!Array.isArray(v)?v as JsonObject:{};
const rows=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
const value=(v:unknown,suffix="")=>typeof v==="number"?String(v)+suffix:"Unavailable";
export function V9HealthPanel(){
 const [data,setData]=useState<JsonObject|null>(null),[resources,setResources]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Local diagnostic unavailable.");}finally{pending.current=false;setBusy(false);}}
 const r=resources??obj(data?.resources),cpu=obj(r.cpu),memory=obj(r.memory),outcomes=obj(r.automation_outcomes);
 return <section className="goal-decomposition"><h3>Local diagnostics and resource review</h3><p>Read-only local checks. Missing or unchecked data is not treated as healthy.</p>
 <button disabled={busy} onClick={()=>void run(async()=>{setData(await api.v9Assurance("/diagnostics"));setResources(null);})}>Run local diagnostics</button>
 <button disabled={busy} onClick={()=>void run(async()=>setResources(await api.v9Assurance("/resource-review")))}>Measure resources</button>
 {data&&<><p role="status">Local status: {String(data.status)}</p><h4>Application stores</h4>{rows(data.stores).map(x=><p key={String(x.store)}>{String(x.store)}: {String(x.status)}</p>)}
 <h4>Core checks</h4>{Object.entries(obj(obj(data.core).checks)).map(([name,check])=><details key={name}><summary>{name}: {String(obj(check).status)}</summary><pre>{JSON.stringify(check,null,2)}</pre></details>)}
 <h4>Provider registration</h4>{rows(data.providers).map(x=><p key={String(x.name)}>{String(x.name)}: {String(x.status)}</p>)}
 <p>{String(data.scope)}</p></>}
 {(resources||data)&&<><h4>Measured resource usage</h4><p>System CPU: {value(cpu.system_percent,"%")} ({String(cpu.source??"unavailable")})</p><p>Process CPU during sample: {value(cpu.process_cpu_percent_one_core,"% of one core")}</p><p>Available RAM: {value(memory.available_gib," GiB")} | Pressure: {String(r.pressure??"unknown")}</p>
 <p>GPU: {String(obj(r.gpu).status??"unavailable")}; API spending: {String(obj(r.api_spending).status??"unavailable")}; token usage: {String(obj(r.token_usage).status??"unavailable")}</p><p>Recorded core failures: {value(outcomes.failures)} / {value(outcomes.outcomes)} recorded outcomes</p>
 {Array.isArray(r.recommendations)&&r.recommendations.map((x,i)=><p key={i}>{String(x)}</p>)}<p>{String(r.scope)}</p></>}
 {error&&<p role="alert">{error}</p>}</section>;
}
