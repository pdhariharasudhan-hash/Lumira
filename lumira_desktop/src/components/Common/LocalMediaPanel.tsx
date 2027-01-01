import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";

function record(value:unknown):JsonObject {return value && typeof value === "object" && !Array.isArray(value) ? value as JsonObject : {};}
function MeshPreview({model}:{model:JsonObject}) {
  const vertices = model.vertices, faces = model.faces;
  if (!Array.isArray(vertices) || !Array.isArray(faces) || vertices.length > 12 || faces.length > 12 ||
    vertices.some(v=>!Array.isArray(v)||v.length!==3||v.some(n=>typeof n!=="number"||!Number.isFinite(n)||n<0||n>10))) return null;
  const maximum = Math.max(1,...vertices.flat() as number[]);
  const points = vertices.map(([x,y,z])=>[120+(x-y)*65/maximum,140+(x+y)*26/maximum-z*90/maximum]);
  return <svg viewBox="0 0 240 210" width="240" role="img" aria-label="Wireframe preview of generated educational solid">
    {faces.filter(f=>Array.isArray(f)&&f.every(i=>Number.isInteger(i)&&i>=1&&i<=points.length)).map((face,i)=><polygon key={i} points={face.map((index:number)=>points[index-1].join(",")).join(" ")} fill="none" stroke="currentColor" strokeWidth="1.5"/>)}
  </svg>;
}
export function LocalMediaPanel() {
  const [kind,setKind]=useState("sound"),[sound,setSound]=useState("soft_chime"),[melody,setMelody]=useState("bright"),[shape,setShape]=useState("cube");
  const [speech,setSpeech]=useState("");
  const [duration,setDuration]=useState("2"),[tempo,setTempo]=useState("100"),[repeats,setRepeats]=useState("1"),[size,setSize]=useState("1");
  const [result,setResult]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
  const pending=useRef(false);
  async function generate() {
    if(pending.current)return;
    pending.current=true;setBusy(true);setError("");setResult(null);
    try {
      const response=await (kind==="speech"?api.playVoiceText(speech.trim(),"en"):kind==="sound"?api.localSound(sound,Number(duration)):kind==="music"?api.localMusic(melody,Number(tempo),Number(repeats)):api.localModel(shape,Number(size)));
      const artifact=record(response.artifact);
      const format=kind==="speech"?(artifact.extension ?? (typeof artifact.file==="string"?artifact.file.split(".").at(-1):undefined)):response.format;
      if(response.success!==true||typeof artifact.artifact_id!=="string"||(kind==="speech"?!["wav","mp3","m4a","ogg","webm"].includes(String(format)):format!==(kind==="model"?"obj":"wav")))throw new Error("Generated artifact not confirmed.");
      setResult({...response,format});
    }catch(failure){setError(failure instanceof Error?failure.message:"Local creation failed.");}
    finally{pending.current=false;setBusy(false);}
  }
  const artifact=record(result?.artifact);
  return <section className="goal-decomposition">
    <h3>Offline media workshop</h3><p>Create English speech through the configured, policy-authorized voice provider, or generate short offline sounds, original note patterns and educational 3D solids. Nothing plays automatically.</p>
    <form className="goal-form" onSubmit={event=>{event.preventDefault();void generate();}}>
      <label>Local media type<select disabled={busy} value={kind} onChange={event=>{setKind(event.target.value);setResult(null);}}><option value="speech">English speech</option><option value="sound">Sound effect</option><option value="music">Original melody</option><option value="model">Educational 3D model</option></select></label>
      {kind==="speech"&&<label>Speech text<textarea required maxLength={2000} value={speech} disabled={busy} onChange={event=>setSpeech(event.target.value)}/></label>}
      {kind==="sound"&&<><label>Sound style<select disabled={busy} value={sound} onChange={event=>setSound(event.target.value)}><option value="soft_chime">Soft chime</option><option value="gentle_bell">Gentle bell</option><option value="page_turn">Page cue</option></select></label><label>Sound duration<select disabled={busy} value={duration} onChange={event=>setDuration(event.target.value)}>{[1,2,3].map(n=><option key={n} value={n}>{n} seconds</option>)}</select></label></>}
      {kind==="music"&&<><label>Melody style<select disabled={busy} value={melody} onChange={event=>setMelody(event.target.value)}>{["bright","gentle","curious"].map(n=><option key={n}>{n}</option>)}</select></label><label>Tempo (BPM)<input type="number" min="60" max="140" step="1" required disabled={busy} value={tempo} onChange={event=>setTempo(event.target.value)}/></label><label>Melody repeats<select disabled={busy} value={repeats} onChange={event=>setRepeats(event.target.value)}>{[1,2,3].map(n=><option key={n}>{n}</option>)}</select></label></>}
      {kind==="model"&&<><label>Solid shape<select disabled={busy} value={shape} onChange={event=>setShape(event.target.value)}>{["cube","pyramid","triangular_prism"].map(n=><option key={n}>{n}</option>)}</select></label><label>Model size<input type="number" min="1" max="10" step="1" required value={size} disabled={busy} onChange={event=>setSize(event.target.value)}/></label></>}
      <button type="submit" disabled={busy||(kind==="speech"&&!speech.trim())}>Generate local media</button>
    </form>
    {error&&<p role="alert">{error}</p>}
    {result&&typeof artifact.artifact_id==="string"&&<article className="memory-results"><p role="status">Saved {String(result.format).toUpperCase()} artifact.</p>
      {result.format!=="obj"?<audio aria-label="Generated audio preview" controls preload="none" src={api.artifactContentUrl(artifact.artifact_id)}/>:<MeshPreview model={result}/>}
      <a href={api.artifactContentUrl(artifact.artifact_id)} download={"lumira-media."+String(result.format)}>Download generated media</a>
    </article>}
  </section>;
}
