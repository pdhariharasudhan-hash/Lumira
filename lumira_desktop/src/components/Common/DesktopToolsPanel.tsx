import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const object=(value:unknown):JsonObject=>value&&typeof value==="object"&&!Array.isArray(value)?value as JsonObject:{};
const rows=(value:unknown):JsonObject[]=>Array.isArray(value)?value.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
export function DesktopToolsPanel(){
  const [session,setSession]=useState(""),[view,setView]=useState<JsonObject|null>(null);
  const [notes,setNotes]=useState(""),[extra,setExtra]=useState(""),[expected,setExpected]=useState(0);
  const [batteryThreshold,setBatteryThreshold]=useState(25),[batteryResult,setBatteryResult]=useState<JsonObject|null>(null);
  const [automation,setAutomation]=useState<JsonObject|null>(null);
  const [title,setTitle]=useState(""),[releaseNotes,setReleaseNotes]=useState(""),[release,setRelease]=useState<JsonObject|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  const pending=useRef(false);
  async function run(action:()=>Promise<void>){
    if(pending.current)return;pending.current=true;setBusy(true);setError("");
    try{await action();}catch(e){setError(e instanceof Error?e.message:"Operation unavailable.");}
    finally{pending.current=false;setBusy(false);}
  }
  async function connect(start:boolean){
    const result=await api.desktopTools("/companion",start?"POST":"GET",start?{confirmed:true}:undefined);
    if(result.success!==true)throw new Error("Companion unavailable.");
    setSession(typeof result.session_id==="string"?result.session_id:"");
    setView(result.view?object(result.view):null);setAutomation(null);setBatteryResult(null);
  }
  const path="/companion/"+encodeURIComponent(session);
  function confirmedView(result:JsonObject){
    if(result.success!==true||typeof object(result.view).visible!=="boolean")throw new Error("Companion state was not confirmed.");
    return object(result.view);
  }
  async function interact(action:string,text?:string){
    const result=await api.desktopTools(path+"/interact","POST",{action,confirmed:true,...(text===undefined?{}:{text})});
    setView(confirmedView(result));setAutomation(null);
  }
  const steps=[{action:"set",text:notes},{action:"append",text:extra},{action:"count"},{action:"assert_word_count",expected}];
  const artifact=object(release?.artifact);
  return <section className="goal-decomposition"><h3>Windows notes companion and local release</h3>
    <p>Only Lumira's own visible scratchpad window can be controlled or inspected. No other apps, desktop screenshots, credentials, or background monitoring.</p>
    <button disabled={busy||!!session} onClick={()=>{if(window.confirm("Open a visible Lumira notes companion?"))void run(()=>connect(true));}}>Open notes companion</button>
    <button disabled={busy} onClick={()=>void run(()=>connect(false))}>Reconnect to owned companion</button>
    {session&&<><button disabled={busy} onClick={()=>void run(async()=>{setView(confirmedView(await api.desktopTools(path)));})}>Inspect visible companion</button>
    <button disabled={busy} onClick={()=>{if(window.confirm("Close the scratchpad and discard its transient notes?"))void run(async()=>{const response=await api.desktopTools(path+"/close","POST",{confirmed:true});if(response.success!==true||response.closed!==true)throw new Error("Companion closure was not confirmed.");setSession("");setView(null);setAutomation(null);});}}>Close companion</button>
    <textarea aria-label="Companion notes" maxLength={8000} value={notes} onChange={e=>setNotes(e.target.value)}/>
    <button disabled={busy} onClick={()=>{if(window.confirm("Replace notes in the owned scratchpad?"))void run(()=>interact("set",notes));}}>Replace companion notes</button>
    <button disabled={busy} onClick={()=>void run(()=>interact("count"))}>Click count words</button>
    <h4>Local battery indicator</h4><p>Read the laptop battery once and update the owned scratchpad indicator. This cannot change charging, power settings or external devices.</p>
    <label>Low battery threshold (%)<input type="number" min={1} max={100} value={batteryThreshold} onChange={e=>setBatteryThreshold(Number(e.target.value))}/></label>
    <button disabled={busy||!Number.isInteger(batteryThreshold)||batteryThreshold<1||batteryThreshold>100} onClick={()=>{if(window.confirm("Read battery status and update only this window indicator?"))void run(async()=>{const response=await api.desktopTools(path+"/battery-rule","POST",{confirmed:true,threshold:batteryThreshold});if(response.success!==true||response.output_confirmed!==true||response.physical_actuation!==false||typeof object(response.telemetry).percent!=="number")throw new Error("Battery indicator update was not confirmed.");setBatteryResult(response);setView(confirmedView(await api.desktopTools(path)));});}}>Evaluate battery indicator</button>
    {batteryResult&&<p role="status">Battery: {String(object(batteryResult.telemetry).percent)}%; {String(batteryResult.displayed_indicator)}</p>}
    <h4>Review and run a bounded desktop sequence</h4><p>Replace notes, append the text below, invoke the word count button, and verify your expected word count. Stops on failed assertion.</p>
    <textarea aria-label="Append text" maxLength={8000} value={extra} onChange={e=>setExtra(e.target.value)}/>
    <label>Expected word count<input type="number" min={0} max={8000} value={expected} onChange={e=>setExpected(Number(e.target.value))}/></label>
    <button disabled={busy||notes.length+extra.length>8000||!Number.isInteger(expected)||expected<0||expected>8000} onClick={()=>{if(window.confirm("Run the four reviewed steps in Lumira's owned notes window?"))void run(async()=>{const r=await api.desktopTools(path+"/automate","POST",{steps,confirmed:true});if(r.success!==true&&r.state!=="assertion_failed")throw new Error("Desktop sequence outcome was not confirmed.");if(typeof object(r.view).visible!=="boolean")throw new Error("Desktop sequence view was not confirmed.");setAutomation(r);setView(object(r.view));});}}>Run reviewed notes sequence</button>
    {automation&&<p role="status">{automation.success===true?"Sequence completed.":"Sequence stopped at a failed assertion."}</p>}
    </>}
    {view&&<div className="memory-results"><h4>Observed scratchpad state</h4><p>{String(view.title)} / {view.visible===true?"Visible":"Not visible"}</p><p>{String(view.displayed_status)}</p><pre>{String(view.text??"")}</pre>{rows(view.widgets).map(w=><p key={String(w.id)}>{String(w.role)}: {w.visible===true?"visible":"not visible"}, {w.enabled===true?"enabled":"disabled"}</p>)}</div>}
    <h4>Local Git build and release pipeline</h4><p>Build a fixed static study page from plain text, verify it, commit it in a temporary Git repository, and publish a ZIP with restorable Git history and a safe local preview. No remote push or arbitrary code execution.</p>
    <input aria-label="Study page title" maxLength={120} value={title} onChange={e=>setTitle(e.target.value)}/>
    <textarea aria-label="Study page notes" maxLength={8000} value={releaseNotes} onChange={e=>setReleaseNotes(e.target.value)}/>
    <button disabled={busy||!title.trim()||!releaseNotes.trim()} onClick={()=>{if(window.confirm("Build, validate, commit and save this local study page?"))void run(async()=>{const response=await api.desktopTools("/release","POST",{title,notes:releaseNotes,confirmed:true});if(response.success!==true||typeof response.release_commit!=="string"||typeof response.tests_passed!=="number"||typeof object(response.artifact).artifact_id!=="string")throw new Error("Local release was not validated.");setRelease(response);});}}>Build local study release</button>
    {release?.success===true&&<div><p role="status">Local release validated: {String(release.tests_passed)} checks passed.</p><p>Release commit: {String(release.release_commit)}</p>{typeof artifact.artifact_id==="string"&&<><a href={api.artifactContentUrl(artifact.artifact_id)} download="study-release.zip">Save release ZIP</a><details><summary>Open local page preview</summary><iframe title="Local study page preview" sandbox="" src={"/desktop-tools/release/"+encodeURIComponent(artifact.artifact_id)+"/preview"}/></details></>}</div>}
    {error&&<p role="alert">{error}</p>}
  </section>;
}
