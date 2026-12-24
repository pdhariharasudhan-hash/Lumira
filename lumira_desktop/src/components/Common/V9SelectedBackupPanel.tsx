import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const rows=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
export function V9SelectedBackupPanel(){
 const [items,setItems]=useState<JsonObject[]>([]),[selected,setSelected]=useState<string[]>([]),[busy,setBusy]=useState(false),[notice,setNotice]=useState(""),[error,setError]=useState("");
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setNotice("");setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Backup unavailable.");}finally{pending.current=false;setBusy(false);}}
 return <section className="goal-decomposition"><h3>Selected local data backup</h3><p>Choose recognized healthy stores. The archive is built and restored into temporary storage for verification before download. It may contain personal data; keep it private. No live data is replaced.</p><fieldset disabled={busy}>
 <button onClick={()=>void run(async()=>{setItems(rows((await api.v9Assurance("/selected-backup")).items));setSelected([]);})}>List recognized backup stores</button>
 {items.map(r=><label key={String(r.store)}><input type="checkbox" disabled={r.status!=="healthy"} checked={selected.includes(String(r.store))} onChange={e=>setSelected(old=>e.target.checked?[...old,String(r.store)]:old.filter(v=>v!==r.store))}/>{String(r.store)} / {String(r.status)}</label>)}
 <button disabled={!selected.length} onClick={()=>{if(window.confirm("Export and rehearse a backup of only these selected stores?"))void run(async()=>{const blob=await api.v9SelectedBackup(selected);const url=URL.createObjectURL(blob);try{const a=document.createElement("a");a.href=url;a.download="lumira-selected-backup.zip";a.click();setNotice("Verified archive prepared for download.");}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}});}}>Export rehearsed backup</button>
 </fieldset>{notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}</section>;
}
