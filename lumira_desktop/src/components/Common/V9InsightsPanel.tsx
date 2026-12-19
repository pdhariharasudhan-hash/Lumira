import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const arr=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
const obj=(v:unknown):JsonObject=>v&&typeof v==="object"&&!Array.isArray(v)?v as JsonObject:{};
const split=(v:string)=>v.split("\n").map(x=>x.trim()).filter(Boolean);
function useReview(){
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Review unavailable.");}finally{pending.current=false;setBusy(false);}}
 return {busy,error,run};
}
export function AdaptiveStudyPanel(){
 const {busy,error,run}=useReview();
 const [topic,setTopic]=useState(""),[review,setReview]=useState<JsonObject|null>(null),[revealed,setRevealed]=useState(false),[message,setMessage]=useState("");
 const exercise=obj(review?.exercise);
 return <section className="goal-decomposition"><h3>Personalized mathematics and science practice</h3><p>Uses only your saved practice-card results or your selected topic. Exact text matches are not a mastery score.</p><fieldset disabled={busy}>
 <label>Practice topic<select value={topic} onChange={e=>{setTopic(e.target.value);setReview(null);setRevealed(false);}}><option value="">Suggest from recorded practice</option>{["arithmetic","fractions","linear equations","quadratic equations","physics: average speed","chemistry: atomic numbers"].map(t=><option key={t}>{t}</option>)}</select></label>
 <button onClick={()=>void run(async()=>{setReview(await api.v9Insights("/study"+(topic?"?topic="+encodeURIComponent(topic):"")));setRevealed(false);setMessage("");})}>Generate reviewed practice</button>
 {review&&<><p>Suggested topic: {String(review.suggested_topic)}</p>{arr(review.areas).map(r=><p key={String(r.subject)}>{String(r.subject)}: {String(r.completed_attempts)} recorded attempts, {String(r.repeated_nonmatches)} cards with repeated nonmatches, {String(r.due)} due.</p>)}<p>{String(exercise.question)}</p>
 <button onClick={()=>setRevealed(v=>!v)}>{revealed?"Hide explanation":"Reveal answer and explanation"}</button>
 {revealed&&<><p>Answer: {String(exercise.answer)}</p><p>{String(exercise.explanation)}</p><button onClick={()=>{if(window.confirm("Save this reviewed generated exercise to your practice cards?"))void run(async()=>{await api.v9Tools("/study","POST",{subject:exercise.subject,question:exercise.question,answer:exercise.answer,confirmed:true});setMessage("Practice card saved.");});}}>Save reviewed exercise</button></>}
 <p>{String(review.basis)}</p></>}
 </fieldset>{message&&<p role="status">{message}</p>}{error&&<p role="alert">{error}</p>}</section>;
}
export function ProductivityInsightPanel(){
 const {busy,error,run}=useReview();const [data,setData]=useState<JsonObject|null>(null);
 return <section className="goal-decomposition"><h3>Task history insights</h3><p>Opt-in analysis of saved workflow history, priorities and review needs. No passive monitoring.</p>
 <button disabled={busy} onClick={()=>void run(async()=>setData(await api.v9Insights("/productivity")))}>Analyze saved task history</button>
 {data&&<><p>{String(data.workflow_records_scanned)} workflow records reviewed; status events in past {String(data.history_days)} days: {JSON.stringify(data.recorded_status_events)}</p>
 <h4>Dependency-ready steps</h4>{arr(data.ready_steps).map(r=><p key={String(r.task_id)}>{String(r.title)}</p>)}
 <h4>Repeated recorded steps</h4>{arr(data.repeated_steps).map(r=><p key={String(r.step)}>{String(r.step)}: {String(r.recorded_completions)} recorded completions</p>)}
 <h4>Suggested task order</h4>{arr(data.suggested_task_order).map(r=><p key={String(r.task_id)}>{String(r.title)} ({String(r.priority)})</p>)}
 <p>Pending by project: {JSON.stringify(data.project_pending_counts)}</p>{Array.isArray(data.suggestions)&&data.suggestions.map((s,i)=><p key={i}>{String(s)}</p>)}<p>{String(data.scope)}</p></>}
 {error&&<p role="alert">{error}</p>}</section>;
}
export function WorkflowFeedbackPanel(){
 const {busy,error,run}=useReview();const [receipts,setReceipts]=useState<JsonObject[]>([]),[records,setRecords]=useState<JsonObject[]>([]),[receipt,setReceipt]=useState(""),[note,setNote]=useState(""),[steps,setSteps]=useState("");
 async function refresh(){const [skills,feedback]=await Promise.all([api.v9Skills(""),api.v9Insights("/feedback")]);setReceipts(arr(skills.receipts).filter(r=>r.state==="passed"||r.state==="failed"));setRecords(arr(feedback.items));}
 return <section className="goal-decomposition"><h3>Reviewed workflow improvement</h3><p>Link a reusable checklist to a real completed local skill receipt. User feedback is a reviewed suggestion, not an automatically verified improvement. No workflow runs automatically.</p><fieldset disabled={busy}>
 <button onClick={()=>void run(refresh)}>Load execution feedback sources</button>
 <label>Execution receipt<select value={receipt} onChange={e=>setReceipt(e.target.value)}><option value="">Choose completed receipt</option>{receipts.map(r=><option key={String(r.id)} value={String(r.id)}>{String(r.operation)} / {String(r.state)} / {String(r.started_at)}</option>)}</select></label>
 <label>What should be improved?<textarea maxLength={500} value={note} onChange={e=>setNote(e.target.value)}/></label>
 <label>Reviewed checklist (one step per line)<textarea maxLength={1600} value={steps} onChange={e=>setSteps(e.target.value)}/></label>
 <button disabled={!receipt||!note.trim()||!split(steps).length||split(steps).length>8} onClick={()=>{if(window.confirm("Save this reviewed checklist with its local execution receipt?"))void run(async()=>{await api.v9Insights("/feedback","POST",{receipt_id:receipt,note,checklist:split(steps),confirmed:true});setNote("");setSteps("");await refresh();});}}>Save reviewed workflow improvement</button>
 {records.map(r=><article key={String(r.id)}><strong>{String(r.operation)} / {String(r.receipt_state)}</strong><p>{String(r.note)}</p><p>{r.evidence_available===true?"Source receipt available":"Source receipt unavailable; do not rely on this as evidence."}</p><ol>{Array.isArray(r.checklist)&&r.checklist.map((s,i)=><li key={i}>{String(s)}</li>)}</ol><button onClick={()=>{if(window.confirm("Remove this saved improvement?"))void run(async()=>{await api.v9Insights("/feedback/"+encodeURIComponent(String(r.id))+"/remove","POST",{confirmed:true});await refresh();});}}>Remove improvement</button></article>)}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
export function EvidenceTypePanel(){
 const {busy,error,run}=useReview();const [kind,setKind]=useState("verified_fact"),[reference,setReference]=useState(""),[sources,setSources]=useState<JsonObject[]>([]),[claim,setClaim]=useState(""),[a,setA]=useState(3),[b,setB]=useState(4),[result,setResult]=useState<JsonObject|null>(null);
 const manual=kind==="model_suggestion"||kind==="unverified_assumption",calculated=kind==="verified_fact";
 return <section className="goal-decomposition"><h3>Source and evidence categories</h3><p>Inspect selected local source records. User-provided claims and document text are not treated as independently verified facts.</p><fieldset disabled={busy}>
 <label>Evidence category<select value={kind} onChange={e=>{setKind(e.target.value);setResult(null);setReference("");setSources([]);}}>{["verified_fact","model_suggestion","personal_memory","retrieved_document","tool_result","unverified_assumption"].map(k=><option key={k}>{k}</option>)}</select></label>
 {calculated?<><label>First integer<input type="number" min={-10000} max={10000} value={a} onChange={e=>setA(Number(e.target.value))}/></label><label>Second integer<input type="number" min={-10000} max={10000} value={b} onChange={e=>setB(Number(e.target.value))}/></label></>:manual?<label>Unverified claim<textarea maxLength={2000} value={claim} onChange={e=>setClaim(e.target.value)}/></label>:<><button onClick={()=>{if(window.confirm("List local source labels for this category?"))void run(async()=>{setSources(arr((await api.v9Insights("/sources?kind="+encodeURIComponent(kind))).items));setReference("");});}}>Load source labels</button><label>Source record<select value={reference} onChange={e=>setReference(e.target.value)}><option value="">Choose source</option>{sources.map(r=><option key={String(r.id)} value={String(r.id)}>{String(r.label)}</option>)}</select></label></>}
 <button disabled={calculated?![a,b].every(x=>Number.isInteger(x)&&Math.abs(x)<=10000):manual?!claim.trim():!reference} onClick={()=>{if(window.confirm("Inspect this selected evidence locally?"))void run(async()=>{setResult(null);const r=await api.v9Insights("/evidence","POST",{kind,confirmed:true,...(calculated?{a,b}:manual?{claim}:{reference})});setResult(obj(r.evidence));});}}>Inspect selected evidence</button>
 {result&&<div role="status"><p>Category: {String(result.kind)}</p><p>Verification: {String(result.verification)}</p><p>Source: {String(result.source)} {String(result.reference??"")}</p><pre style={{whiteSpace:"pre-wrap",maxHeight:220,overflow:"auto"}}>{typeof result.value==="string"?result.value:JSON.stringify(result.value,null,2)}</pre></div>}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
export function ProjectIdeaPanel(){
 const {busy,error,run}=useReview();const [interests,setInterests]=useState<string[]>(["coding"]),[skills,setSkills]=useState<string[]>([]),[budget,setBudget]=useState(0),[stock,setStock]=useState<JsonObject[]>([]),[selected,setSelected]=useState<string[]>([]),[result,setResult]=useState<JsonObject|null>(null);
 const toggle=(list:string[],value:string,checked:boolean)=>checked?[...list,value]:list.filter(x=>x!==value);
 return <section className="goal-decomposition"><h3>Local project idea engine</h3><p>Six software-only educational alternatives ranked by your explicit preferences, existing tools and recorded component data. No spending or hardware construction.</p><fieldset disabled={busy}>
 <h4>Interests</h4>{["education","coding","geometry","research","electronics"].map(v=><label key={v}><input type="checkbox" checked={interests.includes(v)} onChange={e=>{setInterests(old=>toggle(old,v,e.target.checked));setResult(null);}}/>{v}</label>)}
 <h4>Skills you want to use</h4>{["writing","logic","design","organization"].map(v=><label key={v}><input type="checkbox" checked={skills.includes(v)} onChange={e=>{setSkills(old=>toggle(old,v,e.target.checked));setResult(null);}}/>{v}</label>)}
 <label>Budget (INR)<input type="number" min={0} max={100000} value={budget} onChange={e=>{setBudget(Number(e.target.value));setResult(null);}}/></label>
 <button onClick={()=>void run(async()=>{setStock(arr((await api.projectWorkshop("/components")).items));setSelected([]);setResult(null);})}>Choose recorded components</button>
 {stock.map(r=><label key={String(r.id)}><input type="checkbox" checked={selected.includes(String(r.id))} disabled={!selected.includes(String(r.id))&&selected.length>=20} onChange={e=>{setSelected(old=>toggle(old,String(r.id),e.target.checked));setResult(null);}}/>{String(r.name)} / {String(r.quantity)}</label>)}
 <button disabled={!interests.length||!Number.isInteger(budget)||budget<0||budget>100000} onClick={()=>{if(window.confirm("Compare six local project ideas using these selected preferences?"))void run(async()=>setResult(await api.v9Insights("/ideas","POST",{interests,skills,budget,components:selected,confirmed:true})));}}>Generate six local project ideas</button>
 {arr(result?.ideas).map((r,i)=><article key={i}><h4>{String(r.title)}</h4><p>{String(r.method)}</p><p>Tool: {String(r.tool)}; {String(r.complexity)}; {String(r.educational_value)}</p><p>{r.interest_match===true?"Matches selected interest. ":""}{r.skill_match===true?"Matches selected skill.":""} No new spending assumed.</p>{arr(r.component_records).map(x=><p key={String(x.id)}>{String(x.name)}: {String(x.recorded_quantity)} recorded</p>)}<p>{String(r.limitations)}</p></article>)}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
