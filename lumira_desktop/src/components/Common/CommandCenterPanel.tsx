import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
import {parseReviewedContextFile} from "./reviewedContextFile";
import {parseContextExcerpts,relevantExcerpts,reviewedExcerpts,type Excerpt} from "./contextExcerpts";
const obj=(x:unknown):JsonObject=>x&&typeof x==="object"&&!Array.isArray(x)?x as JsonObject:{};
const arr=(x:unknown):JsonObject[]=>Array.isArray(x)?x.filter(v=>v&&typeof v==="object"&&!Array.isArray(v)):[];
export function CommandCenterPanel(){
 const [snapshot,setSnapshot]=useState<JsonObject|null>(null),[project,setProject]=useState(""),[source,setSource]=useState("");
 const [kind,setKind]=useState("project"),[title,setTitle]=useState(""),[note,setNote]=useState(""),[historical,setHistorical]=useState(true);
 const [contextFile,setContextFile]=useState<File|null>(null);
 const [excerptFile,setExcerptFile]=useState<File|null>(null),[excerptFormat,setExcerptFormat]=useState<"notes"|"chat">("notes"),[excerpts,setExcerpts]=useState<Excerpt[]>([]),[excerptQuery,setExcerptQuery]=useState(""),[excerptSelection,setExcerptSelection]=useState<number[]>([]);
 const [preview,setPreview]=useState<JsonObject|null>(null),[reviewInput,setReviewInput]=useState<JsonObject|null>(null);
 const [selected,setSelected]=useState<number[]>([]),[memories,setMemories]=useState<JsonObject[]>([]),[query,setQuery]=useState("");
 const [loadedProject,setLoadedProject]=useState(""),[edit,setEdit]=useState<JsonObject|null>(null),[message,setMessage]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");setMessage("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Local operation unavailable.");}finally{pending.current=false;setBusy(false);}}
 function invalidate(){setPreview(null);setReviewInput(null);setSelected([]);}
 async function search(){const p=project.trim();if(!p)return;const r=await api.commandCenter("/memory?project="+encodeURIComponent(p)+"&q="+encodeURIComponent(query));setMemories(arr(r.items));setLoadedProject(p);setEdit(null);}
 const sections=obj(snapshot?.sections);
 return <section className="goal-decomposition"><h2>Universal command center</h2>
 <p>Local tasks, projects, model registration, recent activity and health in one view. Refresh to read current records; no external provider calls.</p>
 <button disabled={busy} onClick={()=>void run(async()=>setSnapshot(await api.commandCenter("")))}>Refresh command center</button>
 {snapshot&&<><p>Snapshot: {String(snapshot.timestamp)}</p><div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(230px,1fr))",gap:12}}>
 {Object.entries(sections).map(([name,value])=>{const section=obj(value);const data=section.data;const d=obj(data);return <details key={name} open={["tasks","projects","health"].includes(name)}><summary>{name}: {section.status==="available"?(Array.isArray(data)?data.length+" records":name==="health"?String(d.status):"available"):"unavailable"}</summary>
 {section.status==="available"?<pre style={{whiteSpace:"pre-wrap",maxHeight:220,overflow:"auto"}}>{JSON.stringify(data,null,2)}</pre>:<p>{String(section.reason??"Probe unavailable")}</p>}</details>;})}</div></>}
 <h3>Project context import and review</h3><p>Import only a summary or fact you choose to preserve. Historical details remain marked historical; project records never enter automatic conversation recall. The preview itself does not save anything.</p>
 <label>Project memory space<input maxLength={100} value={project} disabled={busy} onChange={e=>{setProject(e.target.value);invalidate();setMemories([]);setLoadedProject("");setEdit(null);}}/></label>
 <label>Source label<input maxLength={160} value={source} disabled={busy} onChange={e=>{setSource(e.target.value);invalidate();}} placeholder="e.g. approved project notes, December 2026"/></label>
 <label>Memory category<select value={kind} disabled={busy} onChange={e=>{setKind(e.target.value);invalidate();}}>{["conversation","goal","project","preference","habit","event","study"].map(k=><option key={k}>{k}</option>)}</select></label>
 <label>Memory title<input maxLength={160} value={title} disabled={busy} onChange={e=>{setTitle(e.target.value);invalidate();}}/></label>
 <label>Reviewed context<textarea maxLength={2000} rows={4} value={note} disabled={busy} onChange={e=>{setNote(e.target.value);invalidate();}}/></label>
 <label><input type="checkbox" checked={historical} disabled={busy} onChange={e=>{setHistorical(e.target.checked);invalidate();}}/>Historical information, not necessarily current</label>
 <button disabled={busy||![project,source,title,note].every(v=>v.trim())} onClick={()=>void run(async()=>{invalidate();const payload={project,source,records:[{kind,title,text:note,historical}]};const r=await api.commandCenter("/import/preview","POST",payload);setPreview(r);setReviewInput(payload);})}>Preview context import</button>
 <h4>Import a selected reviewed JSON file</h4><p>Select an exported memory JSON or an array of 1-30 reviewed summaries (kind, title, text), up to 256 KB. All imported records are treated as historical and never inherit automatic recall. Choose the destination project and source label above. Only reviewed selections are saved.</p>
 <input aria-label="Reviewed context JSON" type="file" accept=".json,application/json" disabled={busy} onChange={e=>{setContextFile(e.target.files?.[0]??null);invalidate();}}/>
 <button disabled={busy||!contextFile||contextFile.size>262144||!contextFile.name.toLowerCase().endsWith(".json")||!project.trim()||!source.trim()} onClick={()=>{if(contextFile)void run(async()=>{invalidate();const records=parseReviewedContextFile(await contextFile.text());const payload={project,source,records};const r=await api.commandCenter("/import/preview","POST",payload);setPreview(r);setReviewInput(payload);});}}>Preview selected JSON context</button>
 <h4>Extract selected notes or plain-text chat excerpts</h4><p>Local preview of TXT/Markdown notes or a simple JSON messages export. Filter and choose excerpts yourself; no automatic summary, storage or current-fact inference. Do not select sensitive content.</p>
 <label>Excerpt file type<select value={excerptFormat} disabled={busy} onChange={e=>{setExcerptFormat(e.target.value as "notes"|"chat");setExcerptFile(null);setExcerpts([]);setExcerptSelection([]);invalidate();}}><option value="notes">TXT or Markdown notes</option><option value="chat">Flat JSON messages export</option></select></label>
 <input key={excerptFormat} aria-label="Context excerpt file" type="file" accept={excerptFormat==="notes"?".txt,.md,.markdown":".json"} disabled={busy} onChange={e=>{setExcerptFile(e.target.files?.[0]??null);setExcerpts([]);setExcerptSelection([]);invalidate();}}/>
 <button disabled={busy||!excerptFile||excerptFile.size>262144} onClick={()=>{if(excerptFile)void run(async()=>{invalidate();setExcerpts([]);setExcerptSelection([]);setExcerpts(parseContextExcerpts(await excerptFile.text(),excerptFormat));});}}>Read selected excerpts locally</button>
 {excerpts.length>0&&<><label>Filter relevant excerpts<input value={excerptQuery} maxLength={200} disabled={busy} onChange={e=>setExcerptQuery(e.target.value)}/></label><p>{excerptSelection.length} selected (maximum 30)</p>
 {relevantExcerpts(excerpts,excerptQuery).map(r=><article key={r.position}><label><input type="checkbox" disabled={busy||(!excerptSelection.includes(r.position)&&excerptSelection.length>=30)} checked={excerptSelection.includes(r.position)} onChange={e=>{invalidate();setExcerptSelection(old=>e.target.checked?[...old,r.position]:old.filter(x=>x!==r.position));}}/> {r.title}</label><p style={{whiteSpace:"pre-wrap"}}>{r.text}</p></article>)}
 <button disabled={busy||!excerptSelection.length||!project.trim()||!source.trim()} onClick={()=>{if(window.confirm("Send only these selected excerpts to the local review service? Nothing is saved yet."))void run(async()=>{invalidate();const records=reviewedExcerpts(excerpts,excerptSelection);const payload={project,source,records};setPreview(await api.commandCenter("/import/preview","POST",payload));setReviewInput(payload);});}}>Preview selected excerpts for memory</button>
 <button disabled={busy} onClick={()=>{setExcerpts([]);setExcerptSelection([]);setExcerptFile(null);invalidate();}}>Clear excerpt preview</button></>}
 {preview&&<div><p>Review the exact text, project, source and status before saving.</p>{arr(preview.items).map(r=><div key={String(r.index)}><label><input type="checkbox" aria-label={String(r.title)+" - "+String(r.status)} disabled={busy||r.status!=="ready"} checked={selected.includes(Number(r.index))} onChange={e=>setSelected(old=>e.target.checked?[...old,Number(r.index)]:old.filter(i=>i!==Number(r.index)))}/> {String(r.title)} - {String(r.status)}</label><p>{String(r.text)}</p><p>{String(r.project_id)} / {String(r.source)} / {r.historical===true?"historical":"user-reviewed current"}</p></div>)}
 <button disabled={busy||!selected.length||!reviewInput} onClick={()=>{if(reviewInput&&window.confirm("Save only the selected reviewed context records?"))void run(async()=>{const r=await api.commandCenter("/import/apply","POST",{...reviewInput,preview_token:preview.preview_token,selected,confirmed:true});invalidate();setMessage("Saved "+String(r.count)+" reviewed record(s).");await search();});}}>Save selected context</button></div>}
 <h3>Search project memory</h3><label>Search memory<input value={query} disabled={busy} maxLength={500} onChange={e=>setQuery(e.target.value)}/></label>
 <button disabled={busy||!project.trim()} onClick={()=>void run(search)}>Search this project</button>
 {loadedProject&&<p>{memories.length} record(s) in {loadedProject}</p>}
 {memories.map(r=><article key={String(r.id)}><h4>{String(r.title)}</h4><p>{String(r.text)}</p><p>Source: {String(r.source)} ? {r.historical===true?"Historical":"Reviewed current"}</p>
 <button disabled={busy} onClick={()=>setEdit({...r})}>Correct record</button>
 <button disabled={busy} onClick={()=>{if(window.confirm("Delete this saved memory?"))void run(async()=>{await api.removeImportedMemory(String(r.id));await search();setMessage("Record removed.");});}}>Delete record</button></article>)}
 {edit&&<div><label>Corrected title<input maxLength={160} value={String(edit.title)} disabled={busy} onChange={e=>setEdit({...edit,title:e.target.value})}/></label><label>Corrected context<textarea maxLength={2000} value={String(edit.text)} disabled={busy} onChange={e=>setEdit({...edit,text:e.target.value})}/></label><label><input type="checkbox" checked={edit.historical===true} onChange={e=>setEdit({...edit,historical:e.target.checked})}/>Historical</label>
 <button disabled={busy} onClick={()=>{if(window.confirm("Save this correction?"))void run(async()=>{await api.commandCenter("/memory/"+encodeURIComponent(String(edit.id))+"/correct","POST",{title:edit.title,text:edit.text,historical:edit.historical,confirmed:true});await search();setMessage("Correction saved.");});}}>Save correction</button><button disabled={busy} onClick={()=>setEdit(null)}>Cancel correction</button></div>}
 {message&&<p role="status">{message}</p>}{error&&<p role="alert">{error}</p>}
 </section>;
}
