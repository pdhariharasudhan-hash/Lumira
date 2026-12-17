import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
export function V9PrivacyControlsPanel(){
 const [data,setData]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const pending=useRef(false);
 async function run(action:"view"|"restrict"|"revoke"){
  if(pending.current)return;
  if(action!=="view"&&(!data||!window.confirm(action==="restrict"?"Disable cloud provider consent and set Offline mode for future provider calls?":"Revoke existing autonomous permissions for future dispatch?")))return;
  pending.current=true;setBusy(true);setError("");setNotice("");
  try{
   if(action==="restrict"){const r=await api.v9Tools("/privacy-controls/restrict","POST",{review_token:data?.review_token,confirmed:true});if(r.external_access_revoked!==true)throw new Error("Cloud revocation not confirmed");setNotice("Cloud consent revoked; future provider calls use Offline policy.");}
   if(action==="revoke"){const r=await api.v9Tools("/privacy-controls/revoke-autonomy","POST",{confirmed:true});if(r.revoked!==true)throw new Error("Autonomy revocation not confirmed");setNotice("Autonomous permissions revoked for future dispatch.");}
   setData(await api.v9Tools("/privacy-controls"));
  }catch(e){setData(null);setError(e instanceof Error?e.message:"Privacy review unavailable");}finally{pending.current=false;setBusy(false);}
 }
 return <section className="goal-decomposition"><h3>Privacy and permission controls</h3><p>Inspect existing provider policy, known store metadata and autonomous permissions. Restrict access only; no permission grants, deletion or external calls.</p><button disabled={busy} onClick={()=>void run("view")}>Review privacy controls</button>{data&&<><pre>{JSON.stringify({mode:data.mode,autonomy:data.autonomy,inventory:data.inventory},null,2)}</pre><button disabled={busy} onClick={()=>void run("restrict")}>Disable cloud access</button><button disabled={busy} onClick={()=>void run("revoke")}>Revoke future autonomous permissions</button><p>{String(data.scope)}</p></>}{notice&&<p role="status">{notice} Already running work is not stopped.</p>}{error&&<p role="alert">{error}</p>}</section>;
}
export function V9ReviewTeamPanel(){
 const [roles,setRoles]=useState<string[]>([]),[data,setData]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const pending=useRef(false);
 async function run(){if(pending.current||!roles.length||!window.confirm("Run only the fixed checks for these selected roles?"))return;pending.current=true;setBusy(true);setData(null);setError("");try{setData(await api.v9Tools("/review-team","POST",{roles,confirmed:true}));}catch(e){setError(e instanceof Error?e.message:"Review unavailable");}finally{pending.current=false;setBusy(false);}}
 return <section className="goal-decomposition"><h3>Local review team</h3><p>Coordinate fixed checks by role, not independent model agents. Stops on first failed check.</p><fieldset disabled={busy}>{["engineering","knowledge","reliability"].map(r=><label key={r}><input type="checkbox" checked={roles.includes(r)} onChange={e=>{setRoles(old=>e.target.checked?[...old,r]:old.filter(x=>x!==r));setData(null);}}/>{r} reviewer</label>)}<button disabled={!roles.length} onClick={()=>void run()}>Run selected reviewers</button></fieldset>{data&&<><p role="status">{data.all_passed===true?"Selected checks passed":"Review incomplete or failed"}</p><pre>{JSON.stringify(data.reports,null,2)}</pre><p>{String(data.scope)}</p></>}{error&&<p role="alert">{error}</p>}</section>;
}
