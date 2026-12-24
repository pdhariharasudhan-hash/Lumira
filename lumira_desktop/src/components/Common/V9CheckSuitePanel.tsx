import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const records=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
type Step={id:string;title:string;kind:string;status:string;result?:JsonObject};
export function V9CheckSuitePanel(){
 const [steps,setSteps]=useState<Step[]>([]),[running,setRunning]=useState(false),[loading,setLoading]=useState(false),[stopping,setStopping]=useState(false),[error,setError]=useState("");
 const busy=useRef(false),stop=useRef(false);
 async function load(){if(busy.current)return;busy.current=true;setLoading(true);setError("");try{const data=await api.v9Assurance("/check-suite");setSteps(records(data.checks).map(x=>({id:String(x.id),title:String(x.title),kind:String(x.kind),status:"pending"})));}catch(e){setError(e instanceof Error?e.message:"Check list unavailable");}finally{busy.current=false;setLoading(false);}}
 async function run(){
  if(busy.current||!steps.length||!window.confirm("Run these fixed local checks using temporary fixtures?"))return;
  busy.current=true;stop.current=false;setRunning(true);setStopping(false);setError("");
  setSteps(old=>old.map(x=>({...x,status:"pending",result:undefined})));
  try{
   for(const step of steps){
    if(stop.current)break;
    setSteps(old=>old.map(x=>x.id===step.id?{...x,status:"running"}:x));
    try{
     const r=await api.v9Assurance("/check-suite/"+encodeURIComponent(step.id),"POST",{confirmed:true});
     const valid=r.id===step.id&&(r.status==="passed"||r.status==="failed");
     setSteps(old=>old.map(x=>x.id===step.id?{...x,status:valid?String(r.status):"unverified",result:valid?r:undefined}:x));
     if(!valid)break;
    }catch(e){setSteps(old=>old.map(x=>x.id===step.id?{...x,status:"unverified"}:x));setError(e instanceof Error?e.message:"Check request failed");break;}
   }
  }finally{setRunning(false);setStopping(false);busy.current=false;}
 }
 return <section className="goal-decomposition"><h3>Fixed local acceptance suite</h3><p>Inspect the plan, run trusted unit, integration and dependency checks, and review actual results. Stop prevents the next check; it does not interrupt a check in progress.</p>
 <button disabled={running||loading} onClick={()=>void load()}>Load fixed test plan</button>
 <button disabled={running||loading||!steps.length} onClick={()=>void run()}>Run reviewed test plan</button>
 {running&&<button disabled={stopping} onClick={()=>{stop.current=true;setStopping(true);}}>Stop after current check</button>}
 <p role="status">{steps.filter(s=>s.status==="passed").length} passed, {steps.filter(s=>s.status==="failed").length} failed, {steps.filter(s=>s.status==="pending").length} pending.</p>
 {steps.map(s=><article key={s.id}><h4>{s.title}: {s.status}</h4><p>Tool: built-in {s.kind} check{typeof s.result?.duration_ms==="number"?" | "+String(s.result.duration_ms)+" ms":""}</p>{records(s.result?.cases).map((c,i)=><p key={i}>{String(c.name)}: {c.passed===true?"passed":"failed"}{c.expected!==undefined?" (expected "+String(c.expected)+", installed "+String(c.actual??"unavailable")+")":""}</p>)}{typeof s.result?.error==="string"&&<p>Error: {s.result.error}</p>}</article>)}
 {error&&<p role="alert">{error}</p>}</section>;
}
