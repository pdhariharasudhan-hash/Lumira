import {useState,type ReactNode} from "react";
export function V9Workspaces({sections}:{sections:{name:string,content:ReactNode}[]}){
 const [active,setActive]=useState(sections[0]?.name??"");
 return <section><h2>V9 workspaces</h2><nav aria-label="V9 workspaces" style={{display:"flex",gap:8,flexWrap:"wrap"}}>{sections.map(s=><button key={s.name} aria-pressed={active===s.name} onClick={()=>setActive(s.name)}>{s.name}</button>)}</nav>
 {sections.map(s=><div key={s.name} hidden={active!==s.name} aria-label={s.name+" workspace"}>{s.content}</div>)}
 </section>;
}
