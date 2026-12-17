import {useState,useRef} from "react";
import {api,type JsonObject} from "../../api/client";
const profiles=[["fastest","Fastest"],["efficient","Most efficient"],["lowest_cost","Lowest cost"],["highest_quality","Highest quality"],["most_automated","Most automated"],["balanced","Best overall"]];
type Candidate={id:string;method:string;minutes:string;cost:string;quality:string;reusability:string;automation:string;complexity:string;tools:string};
const fresh=():Candidate[]=>profiles.map(([id])=>({id,method:"",minutes:"",cost:"",quality:"",reusability:"",automation:"",complexity:"",tools:""}));
const split=(s:string)=>s.split(",").map(x=>x.trim()).filter(Boolean);
const number=(s:string,low:number,high:number)=>s.trim()!==""&&Number.isInteger(Number(s))&&Number(s)>=low&&Number(s)<=high;
export function V9ApproachRankPanel(){
 const [objective,setObjective]=useState(""),[priority,setPriority]=useState("balanced"),[minutes,setMinutes]=useState("60"),[cost,setCost]=useState("0"),[tools,setTools]=useState(""),[candidates,setCandidates]=useState(fresh),[result,setResult]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const pending=useRef(false);
 function update(i:number,k:keyof Candidate,v:string){setCandidates(old=>old.map((r,j)=>j===i?{...r,[k]:v}:r));setResult(null);}
 const valid=objective.trim()&&number(minutes,1,1440)&&number(cost,0,100000)&&candidates.every(r=>r.method.trim()&&number(r.minutes,1,1440)&&number(r.cost,0,100000)&&(["quality","reusability","automation","complexity"] as const).every(k=>number(r[k],1,5)));
 async function run(){if(pending.current||!valid||!window.confirm("Compare these reviewed estimates and tool constraints? No action will be run."))return;pending.current=true;setBusy(true);setError("");setResult(null);try{setResult(await api.v9Tools("/rank-approaches","POST",{objective,priority,available_tools:split(tools),max_minutes:Number(minutes),max_cost:Number(cost),candidates:candidates.map(r=>({...r,minutes:Number(r.minutes),cost:Number(r.cost),quality:Number(r.quality),reusability:Number(r.reusability),automation:Number(r.automation),complexity:Number(r.complexity),tools:split(r.tools)})),confirmed:true}));}catch(e){setError(e instanceof Error?e.message:"Comparison unavailable.");}finally{pending.current=false;setBusy(false);}}
 return <section className="goal-decomposition"><h3>Review six approaches against constraints</h3><p>Enter your own estimates and ratings (1 low, 5 high). Required tools must match your confirmed available tools. This compares plans, not measured performance or executable permissions.</p>
 <fieldset disabled={busy}><label>Comparison objective<textarea maxLength={1000} value={objective} onChange={e=>{setObjective(e.target.value);setResult(null);}}/></label>
 <label>Comparison priority<select value={priority} onChange={e=>{setPriority(e.target.value);setResult(null);}}>{["balanced","speed","efficiency","cost","quality","automation"].map(p=><option key={p}>{p}</option>)}</select></label>
 <label>Available minutes<input type="number" min={1} max={1440} value={minutes} onChange={e=>{setMinutes(e.target.value);setResult(null);}}/></label>
 <label>Cost limit (INR)<input type="number" min={0} max={100000} value={cost} onChange={e=>{setCost(e.target.value);setResult(null);}}/></label>
 <label>Confirmed tools (comma separated)<input maxLength={1000} value={tools} onChange={e=>{setTools(e.target.value);setResult(null);}}/></label>
 {candidates.map((r,i)=><details key={r.id}><summary>{profiles[i][1]}</summary><label>{profiles[i][1]} method<textarea maxLength={500} value={r.method} onChange={e=>update(i,"method",e.target.value)}/></label>
 {(["minutes","cost","quality","reusability","automation","complexity"] as const).map(k=><label key={k}>{profiles[i][1]} {k}<input type="number" min={k==="cost"?0:1} max={k==="minutes"?1440:k==="cost"?100000:5} value={r[k]} onChange={e=>update(i,k,e.target.value)}/></label>)}
 <label>{profiles[i][1]} required tools<input maxLength={1000} value={r.tools} onChange={e=>update(i,"tools",e.target.value)}/></label></details>)}
 <button disabled={!valid} onClick={()=>void run()}>Rank reviewed approaches</button></fieldset>
 {result&&<><p role="status">Recommended approach: {String(result.recommendation??"None within constraints")}</p>{Array.isArray(result.approaches)&&result.approaches.map((r:JsonObject)=><article key={String(r.id)}><strong>{String(r.label)}</strong><p>{r.eligible===true?"Within entered constraints":"Excluded"} | {String(r.minutes)} minutes | INR {String(r.cost)}</p>{Array.isArray(r.limitations)&&r.limitations.map((s,i)=><p key={i}>{String(s)}</p>)}</article>)}<p>{String(result.scope)}</p></>}
 {error&&<p role="alert">{error}</p>}</section>;
}
