import { useState, useRef } from "react";
import { api, type JsonObject } from "../../api/client";

const records = (x: unknown): JsonObject[] => Array.isArray(x) ? x.filter(r=>r && typeof r==="object") : [];
const obj = (x: unknown): JsonObject => x && typeof x==="object" && !Array.isArray(x) ? x as JsonObject : {};
function confirmedItems(value:unknown):JsonObject[]{
  if(!Array.isArray(value)||value.some(item=>typeof obj(item).id!=="string"))throw new Error("Local collection response not confirmed.");
  return value as JsonObject[];
}
function confirmedJob(value:unknown,expected?:string):JsonObject{
  const job=obj(value);
  if(typeof job.id!=="string"||(expected&&job.id!==expected)||typeof job.pid!=="number"||!["running","completed","failed","cancelled","timed_out","timeout"].includes(String(job.state))||((job.state==="completed"||job.result!=null)&&(obj(job.result).executed!==false||!Array.isArray(obj(job.result).findings))))throw new Error("Diagnostic result not confirmed as static analysis.");
  return job;
}
export function LocalWorkbenchPanel() {
  const [tab,setTab]=useState("diagnostics");
  const [source,setSource]=useState("");
  const [job,setJob]=useState<JsonObject|null>(null);
  const [mails,setMails]=useState<JsonObject[]>([]);
  const [query,setQuery]=useState("");
  const [recipient,setRecipient]=useState("");
  const [subject,setSubject]=useState("");
  const [body,setBody]=useState("");
  const [draftId,setDraftId]=useState("");
  const [raw,setRaw]=useState("");
  const [eml,setEml]=useState("");
  const [workflow,setWorkflow]=useState("");
  const [skillTitle,setSkillTitle]=useState("");
  const [skills,setSkills]=useState<JsonObject[]>([]);
  const [voices,setVoices]=useState<JsonObject[]>([]);
  const [notice,setNotice]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const pending=useRef(false);
  async function run(action:()=>Promise<void>) {
    if(pending.current)return;
    pending.current=true;setBusy(true);setError("");setNotice("");
    try{await action();}catch(e){setError(e instanceof Error?e.message:"Local workbench unavailable.");}
    finally{pending.current=false;setBusy(false);}
  }
  async function call(path:string,method="GET",data?:JsonObject) {
    const response=await api.localWorkbench(path,method,data);
    if(response.success!==true)throw new Error("Operation not confirmed.");
    return response;
  }
  async function loadMail(){setMails(confirmedItems((await call("/mail?q="+encodeURIComponent(query))).items));}
  async function loadSkills(){setSkills(confirmedItems((await call("/skills")).items));}
  async function loadVoice(){setVoices(confirmedItems((await call("/voice")).items));}
  return <section className="goal-decomposition"><h3>Local workbench</h3>
    <p>Local tools only: no email sending, microphone activation, arbitrary shell commands or automatic execution of learned procedures.</p>
    <label>Tool<select value={tab} onChange={e=>{setTab(e.target.value);setError("");setNotice("");}}><option value="diagnostics">Python debugging and process management</option><option value="mail">Email organizer</option><option value="skills">Reusable skills</option><option value="voice">Saved voice conversations</option></select></label>
    {tab==="diagnostics"&&<><form className="goal-form" onSubmit={e=>{e.preventDefault();void run(async()=>{setJob(confirmedJob((await call("/diagnostics","POST",{source})).job));});}}>
      <textarea aria-label="Python source" placeholder="Paste Python source for static review" required maxLength={24000} value={source} onChange={e=>setSource(e.target.value)}/>
      <button disabled={busy||job?.state==="running"}>Start diagnostic job</button></form>
      {job&&<><p>Job status: {String(job.state)} (owned process {String(job.pid)})</p>
      <button type="button" disabled={busy} onClick={()=>void run(async()=>setJob(confirmedJob((await call("/diagnostics/"+encodeURIComponent(String(job.id)))).job,String(job.id))))}>Refresh job</button>
      {job.state==="running"&&<button type="button" disabled={busy} onClick={()=>{if(window.confirm("Cancel this diagnostic job?"))void run(async()=>setJob(confirmedJob((await call("/diagnostics/"+encodeURIComponent(String(job.id))+"/cancel","POST",{confirmed:true})).job,String(job.id))));}}>Cancel diagnostic</button>}
      {job.result!=null&&<><p>Static analysis only; submitted code was not executed.</p>{records(obj(job.result).findings).length===0&&<p>No findings reported by the static checks; this is not proof of runtime correctness.</p>}{records(obj(job.result).findings).map((r,i)=><p key={i}>{String(r.kind)} / line {String(r.line??"?")}: {String(r.message)}</p>)}
      {typeof obj(job.result).proposed_source==="string"&&<details><summary>Review optional change preview</summary><pre>{String(obj(job.result).proposed_source)}</pre></details>}</>}
      </>}</>}
    {tab==="mail"&&<><p>Offline draft and plain-text email storage. No mailbox account is connected.</p>
      <form className="goal-form" onSubmit={e=>{e.preventDefault();void run(loadMail);}}><input aria-label="Search local mail" value={query} maxLength={500} onChange={e=>setQuery(e.target.value)}/><button disabled={busy}>Search local mail</button></form>
      <form className="goal-form" onSubmit={e=>{e.preventDefault();void run(async()=>{await call(draftId?"/mail/"+encodeURIComponent(draftId):"/mail/draft",draftId?"PATCH":"POST",{recipient,subject,body});setDraftId("");setRecipient("");setSubject("");setBody("");setNotice("Draft saved locally, not sent.");await loadMail();});}}>
        <input aria-label="Draft recipient" maxLength={320} value={recipient} onChange={e=>setRecipient(e.target.value)}/><input aria-label="Draft subject" maxLength={300} value={subject} onChange={e=>setSubject(e.target.value)}/><textarea aria-label="Draft body" maxLength={12000} value={body} onChange={e=>setBody(e.target.value)}/><button disabled={busy}>{draftId?"Update draft":"Save draft"}</button>{draftId&&<button type="button" disabled={busy} onClick={()=>{setDraftId("");setRecipient("");setSubject("");setBody("");}}>Stop editing draft</button>}</form>
      <form className="goal-form" onSubmit={e=>{e.preventDefault();void run(async()=>{await call("/mail/import","POST",{raw});setRaw("");await loadMail();setNotice("Plain-text email imported.");});}}><textarea aria-label="Plain-text email import" required maxLength={24000} value={raw} onChange={e=>setRaw(e.target.value)}/><button disabled={busy}>Import email text</button></form>
      {mails.map(r=><article className="memory-results" key={String(r.id)}><strong>{String(r.subject||"(No subject)")}</strong><p>{String(r.state)} / {String(r.from||r.to||"No address")}</p><p>{String(r.body)}</p>
      {r.state==="draft"&&<button type="button" onClick={()=>{setDraftId(String(r.id));setRecipient(String(r.to));setSubject(String(r.subject));setBody(String(r.body));}}>Edit draft</button>}
      {r.state!=="archived"&&<button type="button" disabled={busy} onClick={()=>{if(window.confirm("Archive this local email?"))void run(async()=>{await call("/mail/"+encodeURIComponent(String(r.id))+"/archive","POST",{confirmed:true});await loadMail();});}}>Archive</button>}
      <button type="button" disabled={busy} onClick={()=>void run(async()=>{const response=await call("/mail/"+encodeURIComponent(String(r.id))+"/export");if(typeof response.eml!=="string")throw new Error("Email export not confirmed.");setEml(response.eml);})}>Preview email export</button></article>)}
      {eml&&<details open><summary>EML text (not sent)</summary><pre>{eml}</pre><button type="button" onClick={()=>{if(!navigator.clipboard?.writeText){setError("Clipboard unavailable.");return;}void navigator.clipboard.writeText(eml).catch(()=>setError("Clipboard unavailable."));}}>Copy EML text</button></details>}</>}
    {tab==="skills"&&<><p>Learn a reusable checklist from a completed workflow with recorded results. Reuse creates a pending plan, never runs it.</p>
      <form className="goal-form" onSubmit={e=>{e.preventDefault();if(window.confirm("Save this completed workflow as a reusable checklist?"))void run(async()=>{await call("/skills","POST",{workflow_id:workflow,title:skillTitle,confirmed:true});setNotice("Reviewed skill saved.");await loadSkills();});}}>
      <input aria-label="Source workflow ID" required maxLength={128} value={workflow} onChange={e=>setWorkflow(e.target.value)}/><input aria-label="Skill title" required maxLength={200} value={skillTitle} onChange={e=>setSkillTitle(e.target.value)}/><button disabled={busy}>Acquire skill</button></form>
      <button disabled={busy} type="button" onClick={()=>void run(loadSkills)}>Refresh learned skills</button>
      {skills.map(r=><article className="memory-results" key={String(r.id)}><strong>{String(r.title)}</strong><p>{r.active===true?"Active":"Revoked"}</p><ol>{Array.isArray(r.steps)&&r.steps.map((s,i)=><li key={i}>{String(s)}</li>)}</ol>
      <button type="button" disabled={busy||r.active!==true} onClick={()=>{if(window.confirm("Create a pending workflow from this skill?"))void run(async()=>{const result=await call("/skills/"+encodeURIComponent(String(r.id))+"/reuse","POST",{confirmed:true});if(result.executed!==false||typeof obj(result.workflow).workflow_id!=="string")throw new Error("Pending workflow was not confirmed.");setNotice("Pending workflow created: "+String(obj(result.workflow).workflow_id));});}}>Reuse as workflow</button>
      <button type="button" disabled={busy||r.active!==true} onClick={()=>{if(window.confirm("Revoke future reuse of this skill?"))void run(async()=>{await call("/skills/"+encodeURIComponent(String(r.id))+"/revoke","POST",{confirmed:true});await loadSkills();});}}>Revoke skill</button></article>)}</>}
    {tab==="voice"&&<><p>Review saved voice turns, replay available audio and pause or resume the saved conversation. No recording starts here.</p><button disabled={busy} type="button" onClick={()=>void run(loadVoice)}>Load voice conversations</button>
      {voices.map(r=><article className="memory-results" key={String(r.id)}><strong>Conversation {String(r.id)}</strong><p>{String(r.status)}</p>
      {records(r.turns).map(t=><div key={String(t.id)}><p>{String(t.text)}</p>{t.audio_available===true&&typeof t.audio_artifact_id==="string"?<audio controls preload="none" src={api.artifactContentUrl(t.audio_artifact_id)}/>:<p>Audio unavailable.</p>}</div>)}
      {r.status!=="closed"&&<button type="button" disabled={busy} onClick={()=>void run(async()=>{const response=await call("/voice/"+encodeURIComponent(String(r.id))+"/"+(r.status==="paused"?"resume":"pause"),"POST",{confirmed:true});if(response.recording_started!==false)throw new Error("Voice state change was not confirmed as recording-free.");await loadVoice();})}>{r.status==="paused"?"Resume voice conversation":"Pause voice conversation"}</button>}</article>)}</>}
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
  </section>;
}
