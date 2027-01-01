import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const rows=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
function useOperation(){
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Operation unavailable.");}finally{pending.current=false;setBusy(false);}}
 return {busy,error,run};
}
export function StudyReviewPanel(){
 const {busy,error,run}=useOperation();
 const [data,setData]=useState<JsonObject|null>(null),[subject,setSubject]=useState(""),[question,setQuestion]=useState(""),[answer,setAnswer]=useState(""),[selected,setSelected]=useState<JsonObject|null>(null),[response,setResponse]=useState(""),[feedback,setFeedback]=useState<JsonObject|null>(null);
 async function refresh(){setData(await api.v9Tools("/study"));}
 return <section className="goal-decomposition"><h3>Personal learning review</h3><p>Save your own verified answers, practice exact-text recall and review due cards. These records measure matches, not mastery. No passive activity tracking.</p>
 <fieldset disabled={busy} style={{border:0,padding:0}}>
 <label>Subject<input maxLength={80} value={subject} onChange={e=>setSubject(e.target.value)}/></label>
 <label>Practice question<input maxLength={300} value={question} onChange={e=>setQuestion(e.target.value)}/></label>
 <label>Reference answer<textarea maxLength={500} value={answer} onChange={e=>setAnswer(e.target.value)}/></label>
 <button disabled={![subject,question,answer].every(x=>x.trim())} onClick={()=>{if(window.confirm("Save this study card locally?"))void run(async()=>{await api.v9Tools("/study","POST",{subject,question,answer,confirmed:true});setQuestion("");setAnswer("");await refresh();});}}>Add study card</button>
 <button onClick={()=>void run(refresh)}>Refresh study review</button>
 {rows(data?.subjects).map(r=><p key={String(r.subject)}>{String(r.subject)}: {String(r.correct)} exact matches in {String(r.attempts)} attempts; {String(r.due)} due.</p>)}
 {rows(data?.cards).map(r=><article key={String(r.id)}><strong>{String(r.subject)}: {String(r.question)}</strong><p>Next review: {String(r.due_at)}</p><button onClick={()=>{setSelected(r);setResponse("");setFeedback(null);}}>Practice this card</button><button onClick={()=>{if(window.confirm("Remove this card and its review history?"))void run(async()=>{await api.v9Tools("/study/"+encodeURIComponent(String(r.id))+"/remove","POST",{revision:r.revision,confirmed:true});setSelected(null);setFeedback(null);await refresh();});}}>Remove study card</button></article>)}
 {selected&&<div><p>{String(selected.question)}</p><label>Your response<input maxLength={500} value={response} onChange={e=>setResponse(e.target.value)}/></label><button disabled={!response.trim()} onClick={()=>void run(async()=>{const r=await api.v9Tools("/study/"+encodeURIComponent(String(selected.id))+"/attempt","POST",{revision:selected.revision,response,confirmed:true});setFeedback(r);setSelected(null);setResponse("");await refresh();})}>Check and save attempt</button></div>}
 {feedback&&<div role="status"><p>{String(feedback.feedback)}</p><p>Saved answer: {String(feedback.reference_answer)}</p></div>}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
export function MemoryPrivacyPanel(){
 const {busy,error,run}=useOperation();
 const [items,setItems]=useState<JsonObject[]>([]),[selected,setSelected]=useState<string[]>([]),[message,setMessage]=useState("");
 async function refresh(){const r=await api.v9Tools("/privacy");setItems(rows(r.items));setSelected([]);}
 return <section className="goal-decomposition"><h3>Memory privacy control</h3><p>Review saved PersonalMemory records, revoke automatic recall, or explicitly export selected records. Project imports remain excluded from automatic recall. Other memory stores and provider settings are separate.</p>
 <fieldset disabled={busy} style={{border:0,padding:0}}>
 <button onClick={()=>void run(refresh)}>Review memory privacy</button>
 {items.map(r=><article key={String(r.id)}><label><input type="checkbox" checked={selected.includes(String(r.id))} onChange={e=>setSelected(old=>e.target.checked?[...old,String(r.id)]:old.filter(x=>x!==r.id))}/> {String(r.title)}</label><p>{String(r.kind)} / {r.project_id?String(r.project_id):"General"} / {r.recall===true?"Recall enabled":"Recall disabled"}</p>
 <button disabled={r.recall!==true&&!!r.project_id} onClick={()=>{if(window.confirm("Change automatic recall for this saved record?"))void run(async()=>{await api.v9Tools("/privacy/"+encodeURIComponent(String(r.id))+"/recall","POST",{enabled:r.recall!==true,confirmed:true});await refresh();setMessage("Recall preference updated.");});}}>{r.recall===true?"Disable recall":"Enable recall"}</button>
 <button onClick={()=>{if(window.confirm("Remove this memory from the local PersonalMemory store? Existing exports or backups are not changed."))void run(async()=>{await api.removeImportedMemory(String(r.id));await refresh();setMessage("Local record removed.");});}}>Delete memory</button></article>)}
 <button disabled={!selected.length||selected.length>100} onClick={()=>{if(window.confirm("Export selected records to a personal-data JSON file on this device?"))void run(async()=>{const data=await api.v9Tools("/privacy/export","POST",{ids:selected,confirmed:true});const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));try{const a=document.createElement("a");a.href=url;a.download="selected-memories.json";a.click();setMessage("Export prepared.");}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}});}}>Export selected memories</button>
 </fieldset>{message&&<p role="status">{message}</p>}{error&&<p role="alert">{error}</p>}</section>;
}
export function IdeaStockPanel(){
 const {busy,error,run}=useOperation();
 const [stock,setStock]=useState<JsonObject[]>([]),[title,setTitle]=useState(""),[part,setPart]=useState(""),[quantity,setQuantity]=useState(1),[needs,setNeeds]=useState<{component_id:string,quantity:number}[]>([]),[ideas,setIdeas]=useState<JsonObject[]>([]),[result,setResult]=useState<JsonObject|null>(null);
 return <section className="goal-decomposition"><h3>Recorded inventory idea comparison</h3><p>Compare your reviewed project ideas against recorded stock. This is not a safety, suitability or feasibility assessment.</p><fieldset disabled={busy} style={{border:0,padding:0}}>
 <button onClick={()=>void run(async()=>{setStock(rows((await api.projectWorkshop("/components")).items));setPart("");setResult(null);})}>Load recorded components</button>
 <label>Idea name<input maxLength={160} value={title} onChange={e=>setTitle(e.target.value)}/></label><label>Recorded component<select value={part} onChange={e=>setPart(e.target.value)}><option value="">Choose component</option>{stock.map(r=><option key={String(r.id)} value={String(r.id)}>{String(r.name)} / {String(r.model)}</option>)}</select></label>
 <label>Needed quantity<input type="number" min={1} max={10000} value={quantity} onChange={e=>setQuantity(Number(e.target.value))}/></label>
 <button disabled={!part||!Number.isInteger(quantity)||quantity<1||quantity>10000||needs.length>=20} onClick={()=>setNeeds(old=>[...old,{component_id:part,quantity}])}>Add requirement</button><p>{needs.length} requirement(s)</p>
 <button onClick={()=>setNeeds([])}>Clear requirements</button>
 <button disabled={!title.trim()||!needs.length||ideas.length>=10} onClick={()=>{setIdeas(old=>[...old,{title,requirements:needs}]);setTitle("");setNeeds([]);setResult(null);}}>Add idea to comparison</button>
 {ideas.map((r,i)=><p key={i}>{String(r.title)}</p>)}<button onClick={()=>{setIdeas([]);setResult(null);}}>Clear ideas</button>
 <button disabled={!ideas.length} onClick={()=>void run(async()=>setResult(await api.v9Tools("/idea-stock","POST",{ideas})))}>Compare recorded stock</button>
 {rows(result?.ideas).map((r,i)=><article key={i}><strong>{String(r.title)}: {r.stock_match===true?"Recorded quantity matches":"Recorded shortage"}</strong>{rows(r.requirements).map(x=><p key={String(x.component_id)}>{String(x.name)}: need {String(x.needed)}, recorded {String(x.recorded)}, shortfall {String(x.shortfall)}</p>)}</article>)}</fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
