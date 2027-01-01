import {useState,useRef} from "react";
import {api,type JsonObject} from "../../api/client";
const arr=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
const obj=(v:unknown):JsonObject=>v&&typeof v==="object"&&!Array.isArray(v)?v as JsonObject:{};
export function V9SkillsPanel(){
 const [data,setData]=useState<JsonObject|null>(null),[name,setName]=useState(""),[operation,setOperation]=useState("grid"),[skill,setSkill]=useState(""),[board,setBoard]=useState("A#..\n...a\n...."),[shape,setShape]=useState("cuboid"),[width,setWidth]=useState(3),[depth,setDepth]=useState(4),[height,setHeight]=useState(5),[objective,setObjective]=useState(""),[result,setResult]=useState<JsonObject|null>(null);
 const [spaces,setSpaces]=useState<string[]>([]),[selected,setSelected]=useState<string[]>([]),[query,setQuery]=useState(""),[matches,setMatches]=useState<JsonObject[]>([]),[handoffs,setHandoffs]=useState<JsonObject[]>([]),[handoff,setHandoff]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const [feedback,setFeedback]=useState<JsonObject[]>([]);
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Local operation unavailable.");}finally{pending.current=false;setBusy(false);}}
 async function refresh(){setData(await api.v9Skills(""));}
 const active=arr(data?.skills).find(r=>r.id===skill);
 const contract=arr(data?.operations).find(r=>r.id===active?.operation);
 const payload=active?.operation==="grid"?{rows:board.split("\n")}:active?.operation==="geometry"?{shape,width,depth,height}:active?.operation==="study"?{objective}:{};
 return <section className="goal-decomposition"><h3>Reusable local skills and execution evidence</h3><p>Register a named reusable skill from four fixed operations. No arbitrary commands, external actions or hardware control. Each run requires confirmation and produces a local status receipt without storing input text.</p>
 <fieldset disabled={busy} style={{border:0,padding:0}}>
 <button onClick={()=>void run(refresh)}>Load local skills</button>
 <label>Skill name<input maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label>
 <label>Supported operation<select value={operation} onChange={e=>setOperation(e.target.value)}>{arr(data?.operations).map(r=><option key={String(r.id)} value={String(r.id)}>{String(r.description)}</option>)}</select></label>
 <button disabled={!data||!name.trim()||!arr(data.operations).some(r=>r.id===operation)} onClick={()=>{if(window.confirm("Register this reusable local operation?"))void run(async()=>{const r=await api.v9Skills("/register","POST",{name,operation,confirmed:true});setSkill(String(obj(r.skill).id));setName("");await refresh();});}}>Register local skill</button>
 <label>Registered skill<select value={skill} onChange={e=>{setSkill(e.target.value);setResult(null);}}><option value="">Choose a skill</option>{arr(data?.skills).map(r=><option key={String(r.id)} value={String(r.id)}>{String(r.name)}</option>)}</select></label>
 {active&&<><details><summary>Input and permission contract</summary><p>{String(contract?.permission)}</p><p>{String(contract?.error_handling)}</p><pre>{JSON.stringify(contract?.inputs,null,2)}</pre></details>
 {active.operation==="grid"&&<label>Fictional puzzle board<textarea maxLength={80} value={board} onChange={e=>setBoard(e.target.value)}/></label>}
 {active.operation==="geometry"&&<><label>Solid shape<select value={shape} onChange={e=>setShape(e.target.value)}><option value="cuboid">Cuboid</option><option value="pyramid">Pyramid</option><option value="triangular_prism">Triangular prism</option></select></label>
 <label>Width units<input type="number" min={1} max={30} value={width} onChange={e=>setWidth(Number(e.target.value))}/></label><label>Depth units<input type="number" min={1} max={30} value={depth} onChange={e=>setDepth(Number(e.target.value))}/></label><label>Height units<input type="number" min={1} max={30} value={height} onChange={e=>setHeight(Number(e.target.value))}/></label></>}
 {active.operation==="study"&&<label>Study objective<textarea maxLength={1000} value={objective} onChange={e=>setObjective(e.target.value)}/></label>}
 <button onClick={()=>void run(async()=>setFeedback(arr((await api.v9Insights("/feedback")).items)))}>Load reviewed improvements for this operation</button>
 {feedback.filter(r=>r.operation===active.operation&&r.evidence_available===true).map(r=><div key={String(r.id)}><p>Reviewed improvement: {String(r.note)}</p><ol>{Array.isArray(r.checklist)&&r.checklist.map((s,i)=><li key={i}>{String(s)}</li>)}</ol></div>)}
 <p>Plan: validate inputs; {String(contract?.description)}; validate output; save status receipt.</p>
 <button onClick={()=>{if(window.confirm("Run this fixed local skill with the displayed inputs?"))void run(async()=>{setResult(null);setResult(await api.v9Skills("/"+encodeURIComponent(skill)+"/run","POST",{inputs:payload,confirmed:true}));await refresh();});}}>Run confirmed skill</button>
 <button onClick={()=>{if(window.confirm("Remove this named skill? Existing status receipts are retained."))void run(async()=>{await api.v9Skills("/"+encodeURIComponent(skill)+"/remove","POST",{confirmed:true});setSkill("");setResult(null);await refresh();});}}>Remove named skill</button>
 </>}
 {busy&&<p role="status">Local request running; result not yet verified.</p>}
 {result&&<div role="status"><p>Run: {String(obj(result.receipt).state)}</p>{arr(result.steps).map((r,i)=><p key={i}>{String(r.operation)}: {String(r.status)}</p>)}<details><summary>Operation output</summary><pre style={{maxHeight:200,overflow:"auto"}}>{JSON.stringify(result.result,null,2)}</pre></details></div>}
 {arr(data?.receipts).slice(0,20).map(r=><p key={String(r.id)}>{String(r.operation)}: {String(r.state)} / {String(r.started_at)} / {r.duration_ms==null?"Not finished":String(r.duration_ms)+" ms"} {String(r.error??"")}</p>)}
 <h3>Authorized cross-project memory search</h3><p>Choose only the memory spaces you want to search. Results are local and historical labels are preserved.</p>
 <button onClick={()=>void run(async()=>{const r=await api.v9Skills("/project-spaces");setSpaces(Array.isArray(r.projects)?r.projects.map(String):[]);setSelected([]);setMatches([]);})}>Load project memory spaces</button>
 {spaces.map(p=><label key={p}><input type="checkbox" checked={selected.includes(p)} disabled={!selected.includes(p)&&selected.length>=10} onChange={e=>{setSelected(old=>e.target.checked?[...old,p]:old.filter(x=>x!==p));setMatches([]);}}/> {p}</label>)}
 <label>Cross-project query<input maxLength={500} value={query} onChange={e=>{setQuery(e.target.value);setMatches([]);}}/></label>
 <button disabled={!selected.length||!query.trim()} onClick={()=>{if(window.confirm("Search only the selected project memory spaces?"))void run(async()=>setMatches(arr((await api.v9Skills("/project-search","POST",{projects:selected,query,confirmed:true})).items)));}}>Search selected memory spaces</button>
 {matches.map(r=><article key={String(r.id)}><strong>{String(r.title)}</strong><p>{String(r.text)}</p><p>{String(r.project_id)} / {String(r.source)} / {r.historical===true?"Historical":"Reviewed current"}</p></article>)}
 <h3>Discover saved project handoffs</h3><button onClick={()=>void run(async()=>{setHandoffs(arr((await api.v9Skills("/handoffs")).items));setHandoff(null);})}>List saved project handoffs</button>
 {handoffs.map(r=><p key={String(r.project)}>{String(r.project)}: {String(r.stage)}, {String(r.remaining_count)} pending <button onClick={()=>void run(async()=>setHandoff(await api.projectWorkshop("/handoff?project="+encodeURIComponent(String(r.project)))))}>Resume {String(r.project)}</button></p>)}
 {handoff&&<div><p>Next recorded step: {String(handoff.next_step??"None")}</p><pre style={{whiteSpace:"pre-wrap",maxHeight:200,overflow:"auto"}}>{JSON.stringify(obj(handoff.checkpoint).state,null,2)}</pre></div>}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
