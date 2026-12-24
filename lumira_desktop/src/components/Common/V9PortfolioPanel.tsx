import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const rows=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
const obj=(v:unknown):JsonObject=>v&&typeof v==="object"&&!Array.isArray(v)?v as JsonObject:{};
export function V9PortfolioPanel(){
 const [project,setProject]=useState(""),[data,setData]=useState<JsonObject|null>(null),[editing,setEditing]=useState<JsonObject|null>(null);
 const [phase,setPhase]=useState("Review"),[title,setTitle]=useState(""),[acceptance,setAcceptance]=useState(""),[status,setStatus]=useState("planned"),[note,setNote]=useState(""),[receipt,setReceipt]=useState(""),[receipts,setReceipts]=useState<JsonObject[]>([]);
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Local project unavailable.");}finally{pending.current=false;setBusy(false);}}
 async function refresh(){setData(await api.v9Portfolio("?project="+encodeURIComponent(project)));}
 function clear(){setEditing(null);setPhase("Review");setTitle("");setAcceptance("");setStatus("planned");setNote("");setReceipt("");}
 function select(r:JsonObject){setEditing(r);setPhase(String(r.phase));setTitle(String(r.title));setAcceptance(String(r.acceptance));setStatus(String(r.status));setNote(String(r.note));setReceipt(String(r.receipt_id??""));}
 return <section className="goal-decomposition"><h3>Project milestones and evidence</h3><p>Local project board joining milestones, tasks, documents, research, components and saved handoffs. Reviewed milestone progress is not an automatic verification of the entire project.</p>
 <fieldset disabled={busy}>
 <label>Portfolio project<input maxLength={100} value={project} onChange={e=>{setProject(e.target.value);setData(null);clear();}}/></label>
 <button disabled={!project.trim()} onClick={()=>void run(refresh)}>Load project portfolio</button>
 {data&&<><p>Reviewed milestone progress: {data.reviewed_progress==null?"No milestones":String(data.reviewed_progress)+"%"}</p>
 {rows(data.milestones).map(r=><article key={String(r.id)}><h4>{String(r.phase)} / {String(r.title)}</h4><p>{String(r.status)} | {String(r.acceptance)}</p><p>{String(r.note)} | Receipt: {String(r.receipt_state)}</p><button onClick={()=>select(r)}>Edit milestone</button><button onClick={()=>{if(window.confirm("Remove this milestone record?"))void run(async()=>{await api.v9Portfolio("/milestones/"+encodeURIComponent(String(r.id))+"/remove","POST",{revision:r.revision,confirmed:true});clear();await refresh();});}}>Remove milestone</button></article>)}
 {["tasks","documents","research","components","project_versions"].map(k=><details key={k}><summary>{k.replace("_"," ")} ({rows(data[k]).length})</summary>{rows(data[k]).map((r,i)=><p key={i}>{String(r.title??r.name??r.project)} {String(r.status??r.source??r.quantity??r.versions??"")}</p>)}</details>)}
 <p>Next handoff step: {String(obj(data.handoff).next_step??"None recorded")}</p></>}
 <h4>{editing?"Edit reviewed milestone":"New milestone"}</h4><label>Project phase<input maxLength={80} value={phase} onChange={e=>setPhase(e.target.value)}/></label>
 <label>Milestone title<input maxLength={160} value={title} onChange={e=>setTitle(e.target.value)}/></label>
 <label>Acceptance criteria<textarea maxLength={500} value={acceptance} onChange={e=>setAcceptance(e.target.value)}/></label>
 <label>Milestone status<select value={status} onChange={e=>setStatus(e.target.value)}>{["planned","active","blocked","reviewed_complete"].map(x=><option key={x}>{x}</option>)}</select></label>
 <label>Review note or blocker<textarea maxLength={500} value={note} onChange={e=>setNote(e.target.value)}/></label>
 <button onClick={()=>void run(async()=>setReceipts(rows((await api.v9Skills("")).receipts).filter(x=>x.state==="passed"||x.state==="failed")))}>Load local test receipts</button>
 <label>Optional supporting receipt<select value={receipt} onChange={e=>setReceipt(e.target.value)}><option value="">None</option>{receipt&&!receipts.some(x=>x.id===receipt)&&<option value={receipt}>{receipt} (saved reference)</option>}{receipts.map(r=><option key={String(r.id)} value={String(r.id)}>{String(r.operation)} / {String(r.state)} / {String(r.started_at)}</option>)}</select></label>
 <button disabled={![project,phase,title,acceptance,note].every(x=>x.trim())} onClick={()=>{if(window.confirm("Save the reviewed milestone and its optional evidence link?"))void run(async()=>{await api.v9Portfolio(editing?"/milestones/"+encodeURIComponent(String(editing.id))+"/update":"/milestones","POST",{project,phase,title,acceptance,status,note,receipt_id:receipt||null,revision:editing?editing.revision:null,confirmed:true});clear();await refresh();});}}>{editing?"Update milestone":"Save milestone"}</button><button onClick={clear}>Clear milestone editor</button>
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
export function V9ResearchComparePanel(){
 const [reviews,setReviews]=useState<Record<string,{status:string;note:string}>>({}),[report,setReport]=useState<JsonObject|null>(null);
 const [docs,setDocs]=useState<JsonObject[]>([]),[selected,setSelected]=useState<string[]>([]),[query,setQuery]=useState(""),[result,setResult]=useState<JsonObject|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false),pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Source comparison unavailable.");}finally{pending.current=false;setBusy(false);}}
 return <section className="goal-decomposition"><h3>Selected-document evidence comparison</h3><p>Compare two to six local documents by topic. Exact stored excerpts have source labels and paragraph references, not independent factual validation.</p><fieldset disabled={busy}>
 <button onClick={()=>void run(async()=>{setDocs(rows((await api.v9Portfolio("/documents")).items));setSelected([]);setResult(null);})}>Load local document labels</button>
 {docs.map(d=><label key={String(d.id)}><input type="checkbox" checked={selected.includes(String(d.id))} disabled={!selected.includes(String(d.id))&&selected.length>=6} onChange={e=>{setSelected(old=>e.target.checked?[...old,String(d.id)]:old.filter(x=>x!==d.id));setResult(null);}}/> {String(d.title)}</label>)}
 <label>Research comparison topic<input maxLength={300} value={query} onChange={e=>{setQuery(e.target.value);setResult(null);}}/></label>
 <button disabled={selected.length<2||!query.trim()} onClick={()=>{if(window.confirm("Compare only the selected local documents?"))void run(async()=>{setReport(null);setReviews({});setResult(await api.v9Portfolio("/research","POST",{query,identifiers:selected,confirmed:true}));});}}>Compare selected sources</button>
 {rows(result?.sources).map(s=><article key={String(s.id)}><h4>[{String(s.citation)}] {String(s.title)}</h4><p>Source: {String(s.source)} | {String(s.matching_paragraphs)} matching paragraphs</p>{rows(s.excerpts).map(e=><blockquote key={String(e.paragraph)}><p>{String(e.text)}{e.truncated===true?" (excerpt)":""}</p><small>[{String(s.citation)}], paragraph {String(e.paragraph)}</small></blockquote>)}<details><summary>Content fingerprint</summary><code>{String(s.sha256)}</code></details><label>Review status for {String(s.citation)}<select value={reviews[String(s.id)]?.status??"needs_review"} onChange={e=>{setReport(null);setReviews(old=>({...old,[String(s.id)]:{status:e.target.value,note:old[String(s.id)]?.note??""}}));}}>{["needs_review","reviewed","not_reliable"].map(v=><option key={v}>{v}</option>)}</select></label>
 <label>Review note for {String(s.citation)}<textarea maxLength={500} value={reviews[String(s.id)]?.note??""} onChange={e=>{setReport(null);setReviews(old=>({...old,[String(s.id)]:{status:old[String(s.id)]?.status??"needs_review",note:e.target.value}}));}}/></label></article>)}{result&&<><p>{String(result.scope)}</p>
 <button disabled={!rows(result.sources).length||!rows(result.sources).every(s=>reviews[String(s.id)]?.note.trim())} onClick={()=>{if(window.confirm("Export your reviewed source references and notes as a local report?"))void run(async()=>setReport(await api.v9Portfolio("/research-report","POST",{query,reviews:rows(result.sources).map(s=>({id:s.id,sha256:s.sha256,...reviews[String(s.id)]})),confirmed:true})));}}>Export reviewed research report</button>
 {report&&typeof obj(report.artifact).artifact_id==="string"&&<a href={api.artifactContentUrl(String(obj(report.artifact).artifact_id))} download="reviewed-research-report.json">Save reviewed report</a>}</>}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
