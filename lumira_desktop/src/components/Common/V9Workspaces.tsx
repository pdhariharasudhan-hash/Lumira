import {Suspense,useState,useRef,type ReactNode} from "react";
import {V9WorkspaceImprovements,type WorkspaceSettings} from "./V9WorkspaceImprovements";
import {swipeDirection} from "./workspaceSwipe";
export function V9Workspaces({sections}:{sections:{name:string,content:ReactNode}[]}){
 const [active,setActive]=useState(sections[0]?.name??"");
 const [visited,setVisited]=useState<string[]>([sections[0]?.name??""]);
 const [light,setLight]=useState(false);
 const [width,setWidth]=useState(100);
 const [swipe,setSwipe]=useState(false),[threshold,setThreshold]=useState(80);
 const origin=useRef<{x:number;y:number;id:number}|null>(null);
 function open(name:string){setActive(name);setVisited(old=>old.includes(name)?old:[...old,name]);}
 function load(s:WorkspaceSettings){setWidth(s.width);setLight(s.lightweight);setSwipe(s.swipe);setThreshold(s.swipe_threshold);origin.current=null;}
 function move(direction:number){const i=sections.findIndex(s=>s.name===active);const next=sections[i+direction];if(next&&direction!==0)open(next.name);}

 return <section className={light?"v9-lightweight":undefined}><h2>V9 workspaces</h2>
 <label><input type="checkbox" checked={light} onChange={e=>setLight(e.target.checked)}/> Lightweight workspace visuals</label>
 <p>Workspaces load when first opened and retain their drafts. Lightweight visuals reduce decorative effects, not running operations.</p>
 {light&&<style>{".v9-lightweight * { animation: none !important; transition: none !important; backdrop-filter: none !important; box-shadow: none !important; }"}</style>}
 <nav aria-label="V9 workspaces" style={{display:"flex",gap:8,flexWrap:"wrap"}}>{sections.map(s=><button key={s.name} aria-pressed={active===s.name} onClick={()=>open(s.name)}>{s.name}</button>)}</nav>
 <label>Workspace width ({width}%)<input type="range" min={60} max={100} step={5} value={width} onChange={e=>setWidth(Number(e.target.value))}/></label>
 <label><input type="checkbox" checked={swipe} onChange={e=>{setSwipe(e.target.checked);origin.current=null;}}/> Enable workspace swipe pad</label>
 {swipe&&<><label>Swipe threshold ({threshold} pixels)<input type="range" min={60} max={160} step={20} value={threshold} onChange={e=>{setThreshold(Number(e.target.value));origin.current=null;}}/></label><div role="group" aria-label="Workspace swipe pad" style={{touchAction:"pan-y",userSelect:"none",padding:16,border:"1px solid currentColor"}} onPointerDown={e=>{if(e.button!==0||!e.isPrimary)return;origin.current={x:e.clientX,y:e.clientY,id:e.pointerId};e.currentTarget.setPointerCapture?.(e.pointerId);}} onPointerCancel={()=>{origin.current=null;}} onLostPointerCapture={()=>{origin.current=null;}} onPointerUp={e=>{const start=origin.current;origin.current=null;if(start?.id===e.pointerId)move(swipeDirection(e.clientX-start.x,e.clientY-start.y,threshold));}}>Swipe left or right on this pad only to change workspace. No camera or system gestures.</div><button onClick={()=>move(-1)} disabled={active===sections[0]?.name}>Previous workspace</button><button onClick={()=>move(1)} disabled={active===sections.at(-1)?.name}>Next workspace</button></>}
 <V9WorkspaceImprovements settings={{width,lightweight:light,swipe,swipe_threshold:threshold}} onLoad={load}/>
 {sections.map(s=><div key={s.name} hidden={active!==s.name} aria-label={s.name+" workspace"} style={{width:width+"%",maxWidth:"100%",marginInline:"auto"}}>{visited.includes(s.name)?<Suspense fallback={<p role="status">Loading workspace...</p>}>{s.content}</Suspense>:null}</div>)}
 </section>;
}
