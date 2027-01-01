import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
export type WorkspaceSettings={width:number;lightweight:boolean;swipe:boolean;swipe_threshold:number};
function validSettings(v:unknown):v is WorkspaceSettings {
 if(!v||typeof v!=="object")return false;
 const s=v as WorkspaceSettings;
 return Number.isInteger(s.width)&&s.width>=60&&s.width<=100&&s.width%5===0&&typeof s.lightweight==="boolean"&&typeof s.swipe==="boolean"&&Number.isInteger(s.swipe_threshold)&&s.swipe_threshold>=60&&s.swipe_threshold<=160&&s.swipe_threshold%20===0;
}
export function V9WorkspaceImprovements({settings,onLoad}:{settings:WorkspaceSettings,onLoad:(s:WorkspaceSettings)=>void}){
 const [history,setHistory]=useState<JsonObject[]>([]),[preview,setPreview]=useState<JsonObject|null>(null),[request,setRequest]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[message,setMessage]=useState(""),[error,setError]=useState("");
 const pending=useRef(false);
 async function run(action:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");setMessage("");try{await action();}catch(e){setError(e instanceof Error?e.message:"Workspace review unavailable");}finally{pending.current=false;setBusy(false);}}
 async function refresh(load:boolean){const r=await api.v9Tools("/workspace-improvements");setHistory(Array.isArray(r.history)?r.history:[]);if(load){const s=(r.current as JsonObject)?.settings;if(!validSettings(s))throw new Error("Invalid saved workspace");onLoad(s);setMessage("Saved workspace loaded.");}}
 function review(body:JsonObject){setPreview(null);setRequest(null);void run(async()=>{const r=await api.v9Tools("/workspace-improvements/preview","POST",body);setPreview(r);setRequest(body);});}
 function apply(){if(!request||!preview||preview.can_apply!==true||!window.confirm("Apply only the reviewed workspace display settings?"))return;void run(async()=>{const r=await api.v9Tools("/workspace-improvements/apply","POST",{...request,preview_token:preview.preview_token,confirmed:true});const s=(r.current as JsonObject)?.settings;if(r.applied!==true||!validSettings(s))throw new Error("Apply not confirmed");onLoad(s);setPreview(null);setRequest(null);await refresh(false);setMessage("Verified settings saved as a new revision.");});}
 return <details><summary>Reviewed workspace improvements</summary><p>Preview changes to built-in display preferences, validate and save a revision, or restore a prior revision. No source code changes.</p><button disabled={busy} onClick={()=>void run(async()=>{setPreview(null);setRequest(null);await refresh(true);})}>Load saved workspace</button><button disabled={busy} onClick={()=>review({settings})}>Preview current preferences</button>{history.length>0&&<div>{history.map(r=><p key={String(r.revision)}>Revision {String(r.revision)} ({String(r.kind)}) <button disabled={busy} onClick={()=>review({restore:r.revision})}>Preview restore revision {String(r.revision)}</button></p>)}</div>}{preview&&<><p>Reviewed base revision: {String(preview.base_revision)}</p><pre>{JSON.stringify({diff:preview.diff,checks:preview.checks},null,2)}</pre><button disabled={busy||preview.can_apply!==true} onClick={apply}>Apply reviewed settings</button></>}{message&&<p role="status">{message}</p>}{error&&<p role="alert">{error}</p>}</details>;
}
