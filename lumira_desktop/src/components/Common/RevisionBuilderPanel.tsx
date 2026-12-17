import {useState} from "react";
import {api,type JsonObject} from "../../api/client";
export function RevisionBuilderPanel(){
 const [title,setTitle]=useState("Study revision"),[text,setText]=useState("Math | 6 x 7? | 42"),[grouped,setGrouped]=useState(true);
 const [result,setResult]=useState<JsonObject|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 async function build(){
  if(busy)return;
  setError("");setResult(null);
  const lines=text.split("\n").filter(line=>line.trim());
  const parts=lines.map(line=>line.split("|").map(x=>x.trim()));
  if(!parts.length||parts.length>30||parts.some(p=>p.length!==3||p.some(x=>!x))){setError("Enter one to thirty lines: subject | question | answer");return;}
  if(!window.confirm("Generate and validate a new offline revision app?"))return;
  setBusy(true);
  try{setResult(await api.buildRevisionApp({title,grouped,confirmed:true,cards:parts.map(([subject,question,answer])=>({subject,question,answer}))}));}
  catch(e){setError(e instanceof Error?e.message:"Development failed.");}finally{setBusy(false);}
 }
 const artifact=result?.artifact as JsonObject|undefined;
 const iterations=Array.isArray(result?.iterations)?result.iterations as JsonObject[]:[];
 return <section className="goal-decomposition"><h3>Autonomous revision app builder</h3>
 <p>Creates an offline study application from structured plain text, validates requirements, and automatically adapts the layout when required. No arbitrary code execution or remote deployment.</p>
 <label>Revision app title<input value={title} onChange={e=>setTitle(e.target.value)} maxLength={100} disabled={busy}/></label>
 <label>Study cards: subject | question | answer<textarea value={text} onChange={e=>setText(e.target.value)} rows={5} maxLength={42000} disabled={busy}/></label>
 <label><input type="checkbox" checked={grouped} onChange={e=>setGrouped(e.target.checked)} disabled={busy}/>Group by subject</label>
 <button disabled={busy||!title.trim()} onClick={()=>void build()}>Develop revision app</button>
 {result&&<div><p role="status">{result.success===true?"Verified local revision app generated.":"Validation failed; nothing published."}</p>{iterations.map((i,n)=><p key={n}>{String(i.layout)}: {i.passed===true?"passed":"requirements not met"}</p>)}
 {result.success===true&&typeof artifact?.artifact_id==="string"&&<><a href={api.artifactContentUrl(artifact.artifact_id)} download="revision-app.zip">Save revision app ZIP</a><details><summary>Open isolated revision preview</summary><iframe title="Isolated revision app" sandbox="" referrerPolicy="no-referrer" src={"/revision-builder/"+encodeURIComponent(artifact.artifact_id)+"/preview"} style={{width:"100%",minHeight:280}}/></details></>}</div>}
 {error&&<p role="alert">{error}</p>}
 </section>;
}
