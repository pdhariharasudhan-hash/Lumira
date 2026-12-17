import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const rows=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
export function V9AssurancePanel(){
 const [review,setReview]=useState<JsonObject|null>(null),[checks,setChecks]=useState<JsonObject|null>(null),[file,setFile]=useState<File|null>(null),[drill,setDrill]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Operation unavailable.");}finally{pending.current=false;setBusy(false);}}
 return <section className="goal-decomposition"><h3>Weekly review and local assurance</h3>
 <fieldset disabled={busy} style={{border:0,padding:0}}>
 <p>Review current saved task deadlines and optional study suggestions, without tracking your activity.</p>
 <button onClick={()=>void run(async()=>setReview(await api.v9Assurance("/weekly-review?offset_minutes="+(-new Date().getTimezoneOffset()))))}>Review next seven days</button>
 {review&&<><p>From {String(review.start)} through {String(review.end_exclusive)} (exclusive)</p><p>{String(review.due_count)} due, {String(review.overdue_count)} overdue</p><p>Current task counts: {JSON.stringify(review.current_status_counts)}</p>
 {rows(review.due_next_seven_days).map(t=><p key={String(t.id)}>{String(t.title)} - {String(t.due_at)}</p>)}
 {rows(review.overdue).map(t=><p key={String(t.id)}>Overdue: {String(t.title)} - {String(t.due_at)}</p>)}
 {Array.isArray(review.suggestions)&&review.suggestions.map((s,i)=><p key={i}>{String(s)}</p>)}
 <p>{String(review.scope)}</p></>}
 <h4>Fixed local self-checks</h4><p>Runs four small built-in checks; no shell, network or project modification. These do not replace the complete test suite.</p>
 <button onClick={()=>{if(window.confirm("Run the four fixed local smoke checks?"))void run(async()=>setChecks(await api.v9Assurance("/self-check","POST",{confirmed:true})));}}>Run local self-checks</button>
 {checks&&<div role="status"><p>{checks.success===true?"All fixed checks passed.":"One or more fixed checks failed."}</p>{rows(checks.checks).map(c=><p key={String(c.name)}>{String(c.name)}: {String(c.status)}</p>)}</div>}
 <h4>Backup recovery rehearsal</h4><p>Validate an explicitly selected Lumira ZIP backup up to 5 MB by restoring it in temporary local storage. Live memory is not replaced. Recognized top-level application schemas are checked; other files receive syntax and integrity checks only.</p>
 <input aria-label="Backup ZIP for rehearsal" type="file" accept=".zip,application/zip" onChange={e=>{setFile(e.target.files?.[0]??null);setDrill(null);}}/>
 <button disabled={!file||file.size>5*1024*1024||!file.name.toLowerCase().endsWith(".zip")} onClick={()=>{if(file&&window.confirm("Rehearse recovery of this selected backup without modifying live data?"))void run(async()=>{setDrill(null);setDrill(await api.v9BackupRehearsal(file));});}}>Rehearse backup recovery</button>
 {drill&&<div role="status"><p>{String(drill.file_count)} files restored in temporary storage and checked.</p><p>Known schemas checked: {String(drill.schema_checked??"Not reported")}; unknown schemas: {String(drill.unknown_schema_count??"Not reported")}</p><p>Live data modified: {drill.live_data_modified===false?"No":"Unknown"}</p><p>{String(drill.scope)}</p></div>}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
