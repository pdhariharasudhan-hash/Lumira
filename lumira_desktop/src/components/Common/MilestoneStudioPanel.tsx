import { useRef,useState } from "react";
import { api,type JsonObject } from "../../api/client";
const obj=(x:unknown):JsonObject=>x&&typeof x==="object"&&!Array.isArray(x)?x as JsonObject:{};
const rows=(x:unknown):JsonObject[]=>Array.isArray(x)?x.filter(y=>y&&typeof y==="object"&&!Array.isArray(y)):[];
export function MilestoneStudioPanel(){
  const [scene,setScene]=useState("orbit"),[palette,setPalette]=useState("ocean"),[seconds,setSeconds]=useState(2);
  const [media,setMedia]=useState<JsonObject|null>(null),[audio,setAudio]=useState<File|null>(null),[activity,setActivity]=useState<JsonObject|null>(null);
  const [source,setSource]=useState(""),[checkpoints,setCheckpoints]=useState<JsonObject[]>([]),[checkpoint,setCheckpoint]=useState<JsonObject|null>(null),[job,setJob]=useState<JsonObject|null>(null);
  const [tasks,setTasks]=useState([{agent:"planner_agent",task:""},{agent:"research_agent",task:""}]);
  const [independent,setIndependent]=useState(false),[plan,setPlan]=useState<JsonObject|null>(null),[execution,setExecution]=useState<JsonObject|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  const pending=useRef(false);
  async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Operation unavailable.");}finally{pending.current=false;setBusy(false);}}
  async function refresh(){setCheckpoints(rows((await api.milestoneStudio("/checkpoints")).items));}
  async function getCheckpoint(id:string){const r=await api.milestoneStudio("/checkpoints/"+encodeURIComponent(id));setCheckpoint(obj(r.checkpoint));setJob(r.job?obj(r.job):null);await refresh();}
  function changeTask(index:number,key:"agent"|"task",value:string){setTasks(old=>old.map((t,i)=>i===index?{...t,[key]:value}:t));setPlan(null);setExecution(null);}
  const artifact=obj(media?.artifact),url=typeof artifact.artifact_id==="string"?api.artifactContentUrl(artifact.artifact_id):"";
  return <section className="goal-decomposition"><h3>Local creation and recovery studio</h3>
  <h4>Original geometric image and animation</h4>
  <label>Scene<select value={scene} onChange={e=>setScene(e.target.value)}><option value="orbit">Orbit</option><option value="waves">Waves</option><option value="geometric">Geometric</option></select></label>
  <label>Palette<select value={palette} onChange={e=>setPalette(e.target.value)}><option value="ocean">Ocean</option><option value="sunset">Sunset</option><option value="forest">Forest</option></select></label>
  <label>Animation seconds<select value={seconds} onChange={e=>setSeconds(Number(e.target.value))}>{[1,2,3].map(n=><option key={n}>{n}</option>)}</select></label>
  <button disabled={busy} onClick={()=>void run(async()=>setMedia(await api.milestoneStudio("/image","POST",{scene,palette})))}>Generate PNG</button>
  <button disabled={busy} onClick={()=>void run(async()=>setMedia(await api.milestoneStudio("/video","POST",{scene,palette,seconds})))}>Generate MP4</button>
  {url&&<div>{media?.format==="mp4"?<video controls preload="metadata" width="320" src={url}/>:<img alt="Generated geometric art" width="320" src={url}/>}<a href={url} download={media?.format==="mp4"?"lumira-animation.mp4":"lumira-art.png"}>Save artifact</a></div>}
  <h4>Speech activity from a selected recording</h4><p>Mono 16-bit PCM WAV at 8, 16, 32 or 48 kHz. Analysis is local and does not identify a speaker, transcribe, record or retain the file.</p>
  <input aria-label="Selected WAV" type="file" accept=".wav,audio/wav" onChange={e=>{setAudio(e.target.files?.[0]??null);setActivity(null);}}/>
  <button disabled={busy||!audio} onClick={()=>void run(async()=>{if(audio)setActivity(await api.voiceActivity(audio));})}>Analyze speech activity</button>
  {activity&&<div><p>{String(activity.speech_candidate_ms)} ms of estimated speech activity</p>{rows(activity.speech_candidate_segments).map((r,i)=><p key={i}>{String(r.start_ms)} to {String(r.end_ms)} ms</p>)}</div>}
  <h4>Recover an interrupted local diagnostic</h4><p>Only a source fingerprint is saved. Re-enter the exact original Python to retry a pending or interrupted diagnostic; source is never executed.</p>
  <textarea aria-label="Diagnostic checkpoint source" maxLength={24000} value={source} onChange={e=>setSource(e.target.value)}/>
  <button disabled={busy||!source.trim()} onClick={()=>void run(async()=>{const r=await api.milestoneStudio("/checkpoints","POST",{source});setCheckpoint(obj(r.checkpoint));setJob(null);await refresh();})}>Create checkpoint</button>
  <button disabled={busy} onClick={()=>void run(refresh)}>Load checkpoints</button>
  {checkpoints.map(r=><button key={String(r.id)} disabled={busy} onClick={()=>void run(()=>getCheckpoint(String(r.id)))}>{String(r.created_at)} / {String(r.state)}</button>)}
  {checkpoint&&<div><p>Checkpoint: {String(checkpoint.state)} / {String(checkpoint.attempts)} attempts</p>
    <button disabled={busy||!source.trim()||!["pending","interrupted","failed","cancelled","timed_out"].includes(String(checkpoint.state))||Number(checkpoint.attempts)>=3} onClick={()=>{if(window.confirm("Run this saved static diagnostic?"))void run(async()=>{const r=await api.milestoneStudio("/checkpoints/"+encodeURIComponent(String(checkpoint.id))+"/run","POST",{source,confirmed:true});setCheckpoint(obj(r.checkpoint));setJob(obj(r.job));await refresh();});}}>Run or retry checkpoint</button>
    <button disabled={busy} onClick={()=>void run(()=>getCheckpoint(String(checkpoint.id)))}>Refresh checkpoint</button>
    {job?.result!=null&&<pre>{JSON.stringify(job.result,null,2)}</pre>}</div>}
  <h4>Optimize independent agent tasks</h4><p>Preview a sequential order using recent accepted runtime samples. Only explicitly independent tasks can be reordered.</p>
  {tasks.map((t,i)=><fieldset key={i} disabled={busy}><select aria-label={"Optimized agent "+(i+1)} value={t.agent} onChange={e=>changeTask(i,"agent",e.target.value)}>{["planner_agent","research_agent","code_agent"].map(a=><option key={a}>{a}</option>)}</select><textarea aria-label={"Independent task "+(i+1)} maxLength={10000} value={t.task} onChange={e=>changeTask(i,"task",e.target.value)}/></fieldset>)}
  <label><input type="checkbox" checked={independent} onChange={e=>{setIndependent(e.target.checked);setPlan(null);setExecution(null);}}/>Tasks are independent</label>
  <button disabled={busy||!independent||tasks.some(t=>!t.task.trim())} onClick={()=>void run(async()=>{setExecution(null);setPlan(await api.agentPlan({tasks,independent:true}));})}>Preview optimized order</button>
  {plan&&<div><p>{plan.state==="preview"?"Proposed order: "+(Array.isArray(plan.order)?plan.order.map(i=>Number(i)+1).join(", "):""):"Not enough accepted runtime evidence."}</p>
    {plan.state==="preview"&&<><p>Estimated average completion: {String(plan.baseline_mean_completion_ms)} ms to {String(plan.proposed_mean_completion_ms)} ms (not measured savings).</p><button disabled={busy} onClick={()=>{if(window.confirm("Run this reviewed independent task order?"))void run(async()=>{setExecution(await api.agentPlan({tasks,independent:true,confirmed:true,order:plan.order},true));setPlan(null);});}}>Execute reviewed order</button></>}</div>}
  {execution&&<div><p role="status">{execution.success===true?"Optimized batch completed.":"Batch stopped."}</p><pre>{JSON.stringify(execution.results,null,2)}</pre></div>}
  {error&&<p role="alert">{error}</p>}
  </section>;
}
