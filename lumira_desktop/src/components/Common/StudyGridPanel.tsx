import {useState} from "react";
import {api,type JsonObject} from "../../api/client";
type Frame=Record<string,[number,number]>;
export function StudyGridPanel(){
 const [board,setBoard]=useState("A..b\n....\nB..a");
 const [result,setResult]=useState<JsonObject|null>(null),[index,setIndex]=useState(0),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const rows=board.split("\n");
 const frames=Array.isArray(result?.frames)?result.frames as Frame[]:[];
 const frame=frames[index];
 async function solve(){
  setBusy(true);setError("");setResult(null);setIndex(0);
  try{setResult(await api.studyGrid(rows));}catch(e){setError(e instanceof Error?e.message:"Puzzle unavailable.");}
  finally{setBusy(false);}
 }
 return <section className="goal-decomposition">
 <h3>Grid puzzle lab (software only)</h3>
 <p>Practice pathfinding on a small fictional board. A and B are tokens, a and b their targets, # a wall, and . an empty cell. No real-world robot or device control.</p>
 <textarea aria-label="Puzzle board" rows={8} maxLength={80} value={board} disabled={busy} onChange={e=>{setBoard(e.target.value);setResult(null);setIndex(0);}}/>
 <button disabled={busy} onClick={()=>void solve()}>Solve board puzzle</button>
 {result&&<p role="status">{result.state==="solved"?"Solved in "+String(result.moves)+" turns.":result.state==="no_solution"?"No solution exists.":"Search limit reached."}</p>}
 {frame&&<><div role="grid" aria-label="Puzzle frame" style={{display:"grid",gridTemplateColumns:"repeat("+rows[0].length+", minmax(24px, 40px))",gap:3}}>
 {rows.flatMap((r,y)=>Array.from(r).map((c,x)=>{const token=Object.keys(frame).find(k=>frame[k][0]===y&&frame[k][1]===x);return <div role="gridcell" key={y+":"+x} style={{border:"1px solid currentColor",textAlign:"center",padding:4,opacity:c==="#"?.5:1}}>{token??(c==="#"?"#":c==="a"||c==="b"?c:".")}</div>;}))}
 </div><label>Turn {index} of {frames.length-1}<input type="range" min={0} max={frames.length-1} value={index} onChange={e=>setIndex(Number(e.target.value))}/></label>
 <button disabled={index===0} onClick={()=>setIndex(i=>i-1)}>Previous turn</button><button disabled={index===frames.length-1} onClick={()=>setIndex(i=>i+1)}>Next turn</button></>}
 {error&&<p role="alert">{error}</p>}
 </section>;
}
