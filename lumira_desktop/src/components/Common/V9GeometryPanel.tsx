import {SolidMotion} from "./SolidMotion";
import {adjust,transform,type Point,type View} from "./solidGestures";
import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
type Vertex=[number,number,number];
export function V9GeometryPanel(){
 const [shape,setShape]=useState("cuboid"),[width,setWidth]=useState(6),[depth,setDepth]=useState(4),[height,setHeight]=useState(5),[angle,setAngle]=useState(35),[tilt,setTilt]=useState(25);
 const [model,setModel]=useState<JsonObject|null>(null),[evidenceId,setEvidenceId]=useState(""),[evidence,setEvidence]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const [instruction,setInstruction]=useState(""),[designName,setDesignName]=useState(""),[parent,setParent]=useState<string|null>(null),[revisions,setRevisions]=useState<JsonObject[]>([]),[saved,setSaved]=useState<JsonObject|null>(null),[stl,setStl]=useState<JsonObject|null>(null);
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Operation unavailable.");}finally{pending.current=false;setBusy(false);}}
 const valid=[width,depth,height].every(v=>Number.isInteger(v)&&v>=1&&v<=30);
 const payload={shape,width,depth,height};
 const vertices=Array.isArray(model?.vertices)?model.vertices as Vertex[]:[];
 const faces=Array.isArray(model?.faces)?model.faces as number[][]:[];
 const dims=Array.isArray(model?.dimensions)?model.dimensions as number[]:[1,1,1];
 const [zoom,setZoom]=useState(100);
 const scale=zoom/Math.max(1,...dims);
 const pointers=useRef(new Map<number,Point>());
 const origin=useRef<{view:View;points:Point[]} | null>(null);
 function applyView(view:View){setAngle(view.angle);setTilt(view.tilt);setZoom(view.zoom);}
 function restart(){
   origin.current={view:{angle,tilt,zoom},points:[...pointers.current.values()]};
 }
 function release(id:number){if(pointers.current.delete(id))restart();}
 function clearDrag(){pointers.current.clear();origin.current=null;}
 const a=angle*Math.PI/180,b=tilt*Math.PI/180;
 const points=vertices.map(([x,y,z])=>{const u=x-dims[0]/2,v=y-dims[1]/2,w=z-dims[2]/2;const px=u*Math.cos(a)-v*Math.sin(a),py=u*Math.sin(a)+v*Math.cos(a);return [160+scale*px,110+scale*(py*Math.sin(b)-w*Math.cos(b)),py*Math.cos(b)+w*Math.sin(b)];});
 const polygons=faces.map((f,i)=>({i,depth:f.reduce((s,j)=>s+points[j-1][2],0)/f.length,points:f.map(j=>points[j-1].slice(0,2).join(",")).join(" ")})).sort((x,y)=>x.depth-y.depth);
 const artifact=model?.artifact as JsonObject|undefined;
 function change(fn:()=>void){clearDrag();fn();setModel(null);setStl(null);}
 function applyModel(r:JsonObject){clearDrag();const d=r.dimensions as number[];setShape(String(r.shape));setWidth(d[0]);setDepth(d[1]);setHeight(d[2]);setModel(r);setStl(null);}
 async function refreshRevisions(){const r=await api.v9Creation("/revisions");setRevisions(Array.isArray(r.items)?r.items as JsonObject[]:[]);}
 return <section className="goal-decomposition"><h3>Parametric educational 3D solids</h3><p>Choose a geometric solid and abstract dimensions. Preview the closed mesh, rotate the view and export an OBJ for geometry study. Not a manufacturing design.</p>
 <fieldset disabled={busy} style={{border:0,padding:0}}>
 <label>Primitive description<input value={instruction} maxLength={100} placeholder="cuboid 6 x 4 x 5" onChange={e=>setInstruction(e.target.value)}/></label>
 <button disabled={!instruction.trim()} onClick={()=>void run(async()=>applyModel(await api.v9Creation("/primitive","POST",{instruction})))}>Preview text primitive</button>
 <label>Solid<select value={shape} onChange={e=>change(()=>setShape(e.target.value))}><option value="cuboid">Cuboid</option><option value="pyramid">Pyramid</option><option value="triangular_prism">Triangular prism</option></select></label>
 <label>Width<input type="number" min={1} max={30} value={width} onChange={e=>change(()=>setWidth(Number(e.target.value)))}/></label>
 <label>Depth<input type="number" min={1} max={30} value={depth} onChange={e=>change(()=>setDepth(Number(e.target.value)))}/></label>
 <label>Height<input type="number" min={1} max={30} value={height} onChange={e=>change(()=>setHeight(Number(e.target.value)))}/></label>
 <button disabled={!valid} onClick={()=>void run(async()=>setModel(await api.v9Creation("/mesh","POST",payload)))}>Preview solid</button>
 <button disabled={!valid} onClick={()=>{if(window.confirm("Save this educational solid as an OBJ artifact?"))void run(async()=>setModel(await api.v9Creation("/mesh/export","POST",{...payload,confirmed:true})));}}>Export solid OBJ</button>
 <button disabled={!valid} onClick={()=>{if(window.confirm("Export this abstract educational solid as STL?"))void run(async()=>setStl(await api.v9Creation("/mesh/stl","POST",{...payload,confirmed:true})));}}>Export educational STL</button>
 {stl&&typeof (stl.artifact as JsonObject)?.artifact_id==="string"&&<a href={api.artifactContentUrl(String((stl.artifact as JsonObject).artifact_id))} download="educational-solid.stl">Save STL</a>}
 <h4>Design revisions</h4><p>Save successive parameter sets under a design name; earlier versions remain available.</p>
 <label>Design name<input maxLength={100} value={designName} onChange={e=>{setDesignName(e.target.value);setParent(null);setSaved(null);}}/></label>
 <button onClick={()=>void run(refreshRevisions)}>List design revisions</button>
 {revisions.map(r=><p key={String(r.id)}>{String(r.name)} / revision {String(r.revision)} <button onClick={()=>void run(async()=>{const loaded=await api.v9Creation("/revisions/"+encodeURIComponent(String(r.id)));const rev=loaded.revision as JsonObject;setDesignName(String(rev.name));setParent(String(rev.id));setSaved(null);applyModel(loaded.model as JsonObject);})}>Load revision {String(r.revision)}</button></p>)}
 <button disabled={!valid||!designName.trim()} onClick={()=>{if(window.confirm("Save this reviewed geometry parameter revision?"))void run(async()=>{const r=await api.v9Creation("/revisions","POST",{...payload,name:designName,parent_id:parent,confirmed:true});const rev=r.revision as JsonObject;setSaved(rev);setParent(String(rev.id));await refreshRevisions();});}}>Save design revision</button>
 {saved&&<p role="status">Saved revision {String(saved.revision)}</p>}
 {model&&<><svg role="img" aria-label="Rotatable educational solid preview" viewBox="0 0 320 220" width="100%" style={{maxWidth:480,background:"#101c2c",touchAction:"none",cursor:"grab"}}
 onPointerDown={e=>{
   if(busy||e.button!==0||pointers.current.size>=2)return;
   e.currentTarget.setPointerCapture(e.pointerId);
   pointers.current.set(e.pointerId,{x:e.clientX,y:e.clientY});restart();
 }}
 onPointerMove={e=>{
   if(busy||!pointers.current.has(e.pointerId)||!origin.current)return;
   pointers.current.set(e.pointerId,{x:e.clientX,y:e.clientY});
   applyView(transform(origin.current.view,origin.current.points,[...pointers.current.values()]));
 }}
 onPointerUp={e=>release(e.pointerId)} onPointerCancel={clearDrag}
 onLostPointerCapture={e=>release(e.pointerId)}>{polygons.map(p=><polygon key={p.i} points={p.points} fill={["#4d8aca","#6ea8dc","#89bddc","#34699e","#4c97a0","#79b4b4"][p.i%6]} stroke="#dce9f5" strokeWidth={1.2}/>)}</svg>
 <p>Drag to rotate or pinch to zoom. These controls only change the preview.</p>
 <label>Zoom {zoom}%<input type="range" min={40} max={300} value={zoom} onChange={e=>setZoom(Number(e.target.value))}/></label>
 <button type="button" onClick={()=>{clearDrag();applyView({angle:35,tilt:25,zoom:100});}}>Reset view</button>
 {!busy&&<SolidMotion move={(dx,dy)=>{if(!pointers.current.size)applyView(adjust({angle,tilt,zoom},dx,dy));}}/>}
 <label>Rotate view<input type="range" min={0} max={360} value={angle} onChange={e=>setAngle(Number(e.target.value))}/></label><label>Tilt view<input type="range" min={0} max={80} value={tilt} onChange={e=>setTilt(Number(e.target.value))}/></label>
 <p>Volume: {Number(model.volume).toFixed(2)} cubic units. {vertices.length} vertices, {faces.length} faces, {String(model.edges)} edges.</p>
 {artifact&&typeof artifact.artifact_id==="string"&&<><a href={api.artifactContentUrl(artifact.artifact_id)} download="educational-solid.obj">Save OBJ</a><button onClick={()=>{setEvidenceId(String(artifact.artifact_id));setEvidence(null);}}>Select exported artifact for evidence check</button></>}
 </>}
 <h3>Local artifact evidence</h3><p>Compare a selected local artifact with its recorded checksum. This does not verify the truth of its content or its authorship.</p>
 <label>Artifact ID<input value={evidenceId} maxLength={128} onChange={e=>{setEvidenceId(e.target.value);setEvidence(null);}}/></label>
 <button disabled={!/^[a-zA-Z0-9_-]{1,128}$/.test(evidenceId)} onClick={()=>void run(async()=>{setEvidence(null);setEvidence(await api.v9Creation("/evidence/"+encodeURIComponent(evidenceId)));})}>Check artifact evidence</button>
 {evidence&&<div role="status"><p>Integrity: {String(evidence.integrity)}</p><p>Source: {String(evidence.source)} / {String(evidence.type)}</p><p>SHA-256: <code>{String(evidence.actual_sha256)}</code></p><p>Recorded at: {String(evidence.timestamp)}</p><p>{String(evidence.scope)}</p></div>}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
