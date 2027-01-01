import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const obj=(x:unknown):JsonObject=>x&&typeof x==="object"&&!Array.isArray(x)?x as JsonObject:{};
const arr=(x:unknown):JsonObject[]=>Array.isArray(x)?x.filter(v=>v&&typeof v==="object"&&!Array.isArray(v)):[];
const split=(x:string)=>x.split("\n").map(s=>s.trim()).filter(Boolean);
const join=(x:unknown)=>Array.isArray(x)?x.map(String).join("\n"):"";
export function ProjectWorkshopPanel(){
 const [objective,setObjective]=useState(""),[kind,setKind]=useState("coding"),[priority,setPriority]=useState("balanced"),[offline,setOffline]=useState(true),[tools,setTools]=useState(""),[comparison,setComparison]=useState<JsonObject|null>(null);
 const [name,setName]=useState(""),[model,setModel]=useState(""),[quantity,setQuantity]=useState(1),[spec,setSpec]=useState(""),[location,setLocation]=useState(""),[assignments,setAssignments]=useState(""),[components,setComponents]=useState<JsonObject[]>([]),[selected,setSelected]=useState<JsonObject|null>(null),[filter,setFilter]=useState(""),[projectFilter,setProjectFilter]=useState("");
 const [project,setProject]=useState(""),[goal,setGoal]=useState(""),[done,setDone]=useState(""),[remaining,setRemaining]=useState(""),[files,setFiles]=useState(""),[errors,setErrors]=useState(""),[decisions,setDecisions]=useState(""),[checkpoint,setCheckpoint]=useState<JsonObject|null>(null);
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[message,setMessage]=useState("");
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");setMessage("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Operation unavailable.");}finally{pending.current=false;setBusy(false);}}
 async function refresh(){const r=await api.projectWorkshop("/components?q="+encodeURIComponent(filter)+(projectFilter.trim()?"&project="+encodeURIComponent(projectFilter.trim()):""));setComponents(arr(r.items));}
 function clearComponent(){setSelected(null);setName("");setModel("");setQuantity(1);setSpec("");setLocation("");setAssignments("");}
 function pickComponent(r:JsonObject){setSelected(r);setName(String(r.name));setModel(String(r.model));setQuantity(Number(r.quantity));setSpec(String(r.specifications));setLocation(String(r.location));setAssignments(join(r.projects));}
 function loadCheckpoint(r:JsonObject){const cp=obj(r.checkpoint),state=obj(cp.state);setCheckpoint(cp);setGoal(String(state.objective??""));setDone(join(state.completed));setRemaining(join(state.remaining));setFiles(join(state.files));setErrors(join(state.errors));setDecisions(join(state.decisions));}
 function resetCheckpoint(p:string){setProject(p);setCheckpoint(null);setGoal("");setDone("");setRemaining("");setFiles("");setErrors("");setDecisions("");}
 const state=obj(checkpoint?.state);
 return <section className="goal-decomposition"><h2>Project workshop</h2>
 <fieldset disabled={busy} style={{border:0,padding:0}}>
 <h3>Intelligent task optimization</h3><p>Six planning strategies with heuristic tradeoffs, not measured costs or delivery times. No actions are executed.</p>
 <label>Task objective<textarea maxLength={1000} value={objective} onChange={e=>{setObjective(e.target.value);setComparison(null);}}/></label>
 <label>Task type<select value={kind} onChange={e=>{setKind(e.target.value);setComparison(null);}}>{["study","research","coding","project"].map(v=><option key={v}>{v}</option>)}</select></label>
 <label>Planning priority<select value={priority} onChange={e=>{setPriority(e.target.value);setComparison(null);}}>{["balanced","speed","efficiency","cost","quality","automation"].map(v=><option key={v}>{v}</option>)}</select></label>
 <label><input type="checkbox" checked={offline} onChange={e=>{setOffline(e.target.checked);setComparison(null);}}/>Offline only</label>
 <label>Available tools (one per line)<textarea value={tools} maxLength={1200} onChange={e=>{setTools(e.target.value);setComparison(null);}}/></label>
 <button disabled={!objective.trim()} onClick={()=>void run(async()=>setComparison(await api.projectWorkshop("/approaches","POST",{objective,task_kind:kind,priority,offline,tools:split(tools)})))}>Compare six approaches</button>
 {comparison&&<div><p>Recommended strategy: {String(arr(comparison.approaches).find(r=>r.id===comparison.recommendation)?.label??comparison.recommendation)}</p>{arr(comparison.approaches).map(r=><details key={String(r.id)} open={r.id===comparison.recommendation}><summary>{String(r.label)}</summary><p>{String(r.method)}</p><p>Advantages: {String(r.advantages)}</p><p>Disadvantages: {String(r.disadvantages)}</p><p>Tools: {join(r.required_tools)}</p><p>{String(r.limitations)}</p><p>{String(r.effort)}</p><ol>{Array.isArray(r.steps)&&r.steps.map((s,i)=><li key={i}>{String(s)}</li>)}</ol></details>)}</div>}
 <h3>Engineering component inventory</h3><p>Manually recorded stock only. Project assignments are labels, not confirmation that parts are reserved or electrically compatible.</p>
 <label>Component name<input value={name} maxLength={100} onChange={e=>setName(e.target.value)}/></label>
 <label>Component model<input value={model} maxLength={100} onChange={e=>setModel(e.target.value)}/></label>
 <label>Quantity<input type="number" min={0} max={10000} value={quantity} onChange={e=>setQuantity(Number(e.target.value))}/></label>
 <label>Specifications<textarea value={spec} maxLength={500} onChange={e=>setSpec(e.target.value)}/></label>
 <label>Storage location<input value={location} maxLength={120} onChange={e=>setLocation(e.target.value)}/></label>
 <label>Assigned projects (one per line)<textarea value={assignments} maxLength={2000} onChange={e=>setAssignments(e.target.value)}/></label>
 <button disabled={![name,model,spec,location].every(v=>v.trim())||!Number.isInteger(quantity)||quantity<0||quantity>10000} onClick={()=>{if(window.confirm("Save this manually reviewed inventory record?"))void run(async()=>{await api.projectWorkshop(selected?"/components/"+encodeURIComponent(String(selected.id))+"/update":"/components","POST",{name,model,quantity,specifications:spec,location,projects:split(assignments),revision:selected?selected.revision:null,confirmed:true});clearComponent();await refresh();setMessage("Component saved.");});}}>{selected?"Update component":"Add component"}</button>
 {selected&&<button onClick={clearComponent}>Cancel component edit</button>}
 <label>Component search<input maxLength={200} value={filter} onChange={e=>setFilter(e.target.value)}/></label><label>Filter by project<input maxLength={100} value={projectFilter} onChange={e=>setProjectFilter(e.target.value)}/></label>
 <button onClick={()=>void run(refresh)}>Refresh inventory</button>
 {components.map(r=><article key={String(r.id)}><h4>{String(r.name)} / {String(r.model)}</h4><p>Recorded quantity: {String(r.quantity)} | {String(r.availability)}</p><p>{String(r.specifications)} | {String(r.location)}</p><p>Projects: {join(r.projects)}</p><button onClick={()=>pickComponent(r)}>Edit component</button><button onClick={()=>{if(window.confirm("Remove this inventory record?"))void run(async()=>{await api.projectWorkshop("/components/"+encodeURIComponent(String(r.id))+"/remove","POST",{revision:r.revision,confirmed:true});if(selected?.id===r.id)clearComponent();await refresh();setMessage("Component removed.");});}}>Remove component</button></article>)}
 <h3>Resume a development project</h3><p>Save a reviewed handoff with completed and pending steps. File references are not opened or executed.</p>
 <label>Handoff project<input value={project} maxLength={100} onChange={e=>resetCheckpoint(e.target.value)}/></label>
 <button disabled={!project.trim()} onClick={()=>void run(async()=>loadCheckpoint(await api.projectWorkshop("/handoff?project="+encodeURIComponent(project))))}>Load project handoff</button>
 <label>Handoff objective<textarea value={goal} maxLength={1000} onChange={e=>setGoal(e.target.value)}/></label>
 <label>Completed steps (one per line)<textarea value={done} onChange={e=>setDone(e.target.value)} maxLength={9000}/></label>
 <label>Remaining steps (one per line)<textarea value={remaining} onChange={e=>setRemaining(e.target.value)} maxLength={9000}/></label>
 <label>Relevant file references (one per line)<textarea value={files} onChange={e=>setFiles(e.target.value)} maxLength={7200}/></label>
 <label>Previous errors (one per line)<textarea value={errors} onChange={e=>setErrors(e.target.value)} maxLength={7500}/></label>
 <label>Decisions (one per line)<textarea value={decisions} onChange={e=>setDecisions(e.target.value)} maxLength={7500}/></label>
 <button disabled={!project.trim()||!goal.trim()} onClick={()=>{if(window.confirm("Save this reviewed project handoff?"))void run(async()=>{const r=await api.projectWorkshop("/handoff","POST",{project,objective:goal,completed:split(done),remaining:split(remaining),files:split(files),errors:split(errors),decisions:split(decisions),revision:state.revision??null,confirmed:true});loadCheckpoint(r);setMessage("Project handoff saved.");});}}>{checkpoint?"Update project handoff":"Save project handoff"}</button>
 {checkpoint&&<p>Recorded revision {String(state.revision)}. Next saved step: {Array.isArray(state.remaining)&&state.remaining.length?String(state.remaining[0]):"No remaining steps recorded."}</p>}
 </fieldset>
 {message&&<p role="status">{message}</p>}{error&&<p role="alert">{error}</p>}
 </section>;
}
