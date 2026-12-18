import {useState} from "react";
import {api, type JsonObject} from "../api/client";
import {compileRoad} from "./roadCompiler";

type Build={track:JsonObject; html:string};
type Variant={name:string;track:JsonObject};
type Version=Variant & {id:string;at:string};
const make=(track:JsonObject):Build=>({track,html:compileRoad(track)});

export function GameStudio(){
  const [name,setName]=useState("Tideway");
  const [brief,setBrief]=useState("Make a red car race on the coast at sunset, 1200 m");
  const [ai,setAI]=useState(false);
  const [busy,setBusy]=useState(false);
  const [build,setBuild]=useState(()=>make({world:"coast",time:"sunset",weather:"clear",traffic:true,car:"red",difficulty:"normal",distance:1200,seed:17}));
  const [variants,setVariants]=useState<Variant[]>([]);
  const [history,setHistory]=useState<Version[]>([]);
  const [parent,setParent]=useState<string|null>(null);
  const [run,setRun]=useState(0);
  const [status,setStatus]=useState("Sample ready");
  const [error,setError]=useState("");
  async function work(task:()=>Promise<void>){
    if(busy)return;
    setBusy(true);setError("");
    try{await task()}catch(e){setError(e instanceof Error?e.message:"Build failed.");setStatus("Last working preview retained.")}
    finally{setBusy(false)}
  }
  function preview(track:JsonObject,message:string){
    setBuild(make(track));setRun(n=>n+1);setStatus(message);setError("");
  }
  async function design(){
    if(ai&&!window.confirm("Send this brief and current track settings to the selected local model?"))return;
    const result=await api.v9Creation("/games/design","POST",{instruction:brief,base:build.track,use_model:ai});
    if(!Array.isArray(result.options))throw new Error("Invalid design response.");
    const options=result.options as Variant[];
    options.forEach(v=>compileRoad(v.track));
    preview(result.track as JsonObject,"Built with "+String(result.source));
    setVariants(options);setBrief("");
  }
  async function load(){
    const response=await api.v9Creation("/games");
    if(!Array.isArray(response.items))throw new Error("Unable to read projects.");
    setHistory((response.items as Version[]).slice().reverse());
    setStatus(response.items.length+" saved revisions");
  }
  async function save(){
    if(!window.confirm("Save the name and track settings in local project history?"))return;
    const r=await api.v9Creation("/games","POST",{name:name.trim(),track:build.track,parent,confirmed:true});
    const item=r.item as Version;
    if(!item?.id)throw new Error("Save was not confirmed.");
    setParent(item.id);setHistory(h=>[item,...h]);setStatus("Revision saved locally.");
  }
  function download(){
    const url=URL.createObjectURL(new Blob([build.html],{type:"text/html;charset=utf-8"}));
    const link=document.createElement("a");link.href=url;
    link.download=(name.replace(/[^A-Za-z0-9_-]/g,"_")||"Race")+".html";
    link.click();window.setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  return <section className="goal-decomposition">
    <h3>Game studio</h3>
    <p>Build a 2D road race. Try “snowy forest at night, blue car, 800 m” or “remove traffic”.</p>
    <fieldset disabled={busy} style={{border:0,padding:0,display:"grid",gap:10,minWidth:0}}>
      <label>Project name <input maxLength={60} value={name} onChange={e=>setName(e.target.value)}/></label>
      <textarea aria-label="Game instructions" rows={3} maxLength={600} value={brief} onChange={e=>setBrief(e.target.value)} placeholder="Describe the next change…"/>
      <label><input type="checkbox" checked={ai} onChange={e=>setAI(e.target.checked)}/> Use selected local AI model</label>
      <div><button disabled={!brief.trim()} onClick={()=>void work(design)}>Build preview</button>
        <button onClick={()=>setRun(n=>n+1)}>Restart preview</button>
        <button onClick={download}>Export playable HTML</button></div>
      <details>
        <summary>Manual track editor (offline)</summary>
        <div className="goal-form">
          {Object.entries({world:["coast","city","forest"],time:["day","sunset","night"],weather:["clear","rain","snow"],car:["red","blue","mint","yellow"],difficulty:["easy","normal","hard"]}).map(([key,options])=>
            <label key={key}>{key[0].toUpperCase()+key.slice(1)}<select value={String(build.track[key])} onChange={e=>preview({...build.track,[key]:e.target.value},"Custom track ready (offline).")}>{options.map(option=><option key={option}>{option}</option>)}</select></label>)}
          <label>Course length (m)<select value={String(build.track.distance)} onChange={e=>preview({...build.track,distance:Number(e.target.value)},"Custom track ready (offline).")}>{[...new Set([300,800,1200,2000,5000,Number(build.track.distance)])].sort((a,b)=>a-b).map(distance=><option key={distance}>{distance}</option>)}</select></label>
          <label><input type="checkbox" checked={build.track.traffic===true} onChange={e=>preview({...build.track,traffic:e.target.checked},"Custom track ready (offline).")}/> Traffic enabled</label>
          <button type="button" onClick={()=>preview({...build.track,seed:Number(build.track.seed)%99999+1},"New track variation ready (offline).")}>New track variation</button>
        </div>
      </details>
      {variants.length>0&&<div>{variants.map(v=><button key={v.name} onClick={()=>preview(v.track,v.name)}>{v.name}</button>)}</div>}
    </fieldset>
    <p role="status">{busy?"Working…":status}</p>
    {error&&<p role="alert">{error}</p>}
    <iframe key={run} title="Playable game" sandbox="allow-scripts" srcDoc={build.html}
      style={{width:"100%",height:"clamp(420px,65vh,760px)",border:0,borderRadius:16}}/>
    <details><summary>Build settings</summary><pre>{JSON.stringify(build.track,null,2)}</pre></details>
    <button disabled={busy||!name.trim()} onClick={()=>void work(save)}>Save revision</button>
    <button disabled={busy} onClick={()=>void work(load)}>Load projects</button>
    {history.map(v=><div key={v.id}><button disabled={busy} onClick={()=>void work(async()=>{
      preview(v.track,"Restored local revision");setName(v.name);setParent(v.id);setVariants([]);setBrief("");
    })}>{v.name} · {new Date(v.at).toLocaleString()}</button></div>)}
  </section>;
}
