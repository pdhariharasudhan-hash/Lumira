import {useState,type ReactNode} from "react";
export function V9Workspaces({sections}:{sections:{name:string,content:ReactNode}[]}){
 const [active,setActive]=useState(sections[0]?.name??"");
 const [visited,setVisited]=useState<string[]>([sections[0]?.name??""]);
 const [light,setLight]=useState(false);
 return <section className={light?"v9-lightweight":undefined}><h2>V9 workspaces</h2>
 <label><input type="checkbox" checked={light} onChange={e=>setLight(e.target.checked)}/> Lightweight workspace visuals</label>
 <p>Workspaces load when first opened and retain their drafts. Lightweight visuals reduce decorative effects, not running operations.</p>
 {light&&<style>{".v9-lightweight * { animation: none !important; transition: none !important; backdrop-filter: none !important; box-shadow: none !important; }"}</style>}
 <nav aria-label="V9 workspaces" style={{display:"flex",gap:8,flexWrap:"wrap"}}>{sections.map(s=><button key={s.name} aria-pressed={active===s.name} onClick={()=>{setActive(s.name);setVisited(old=>old.includes(s.name)?old:[...old,s.name]);}}>{s.name}</button>)}</nav>
 {sections.map(s=><div key={s.name} hidden={active!==s.name} aria-label={s.name+" workspace"}>{visited.includes(s.name)?s.content:null}</div>)}
 </section>;
}
