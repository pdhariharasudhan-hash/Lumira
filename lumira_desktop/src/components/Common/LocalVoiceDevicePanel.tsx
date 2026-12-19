import {SensorMonitor} from "./SensorMonitor";
import {bindTalk} from "./voiceCapture";
import {useLocalFilePreview} from "./useLocalFilePreview";
import {useRef,useState,useEffect} from "react";
import {api,type JsonObject} from "../../api/client";
const object=(value:unknown):JsonObject=>value&&typeof value==="object"&&!Array.isArray(value)?value as JsonObject:{};
const rows=(value:unknown):JsonObject[]=>Array.isArray(value)?value.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
export function LocalVoiceDevicePanel(){
 const [language,setLanguage]=useState("en"),[recording,setRecording]=useState<File|null>(null),[result,setResult]=useState<JsonObject|null>(null);
 const [session,setSession]=useState<JsonObject|null>(null),[device,setDevice]=useState<JsonObject|null>(null),[threshold,setThreshold]=useState(80);
 const [shapeImage,setShapeImage]=useState<File|null>(null),[shapes,setShapes]=useState<JsonObject|null>(null);
 const [working,setBusy]=useState(false),[error,setError]=useState("");
 const [mic,setMic]=useState(false),[capturing,setCapturing]=useState(false),[notice,setNotice]=useState("");
 const talk=useRef<HTMLButtonElement>(null),picker=useRef<HTMLInputElement>(null);
 const busy=working||capturing;
 useEffect(()=>{
   if(!mic||!talk.current)return;
   return bindTalk(talk.current,file=>{
     if(picker.current)picker.current.value="";
     setRecording(file);setResult(null);
   },(message,active)=>{
     setNotice(message);setCapturing(active);
     if(active){setRecording(null);setResult(null);if(picker.current)picker.current.value="";}
   });
 },[mic]);
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Operation unavailable.");}finally{pending.current=false;setBusy(false);}}
 const id=typeof session?.id==="string"?session.id:"";
 const telemetry=object(device?.telemetry);
 const validFile=recording&&recording.size<=2_000_000&&recording.name.toLowerCase().endsWith(".wav");
 const playback=useLocalFilePreview(validFile?recording:null);
 return <section className="goal-decomposition"><h3>Local voice sessions and laptop bridge</h3>
 <p>Use a selected mono 16-bit PCM WAV at 16 kHz, up to 20 seconds. A cached multilingual tiny model is required. Microphone access is optional. Recognition requires confirmation. Recognized text never runs as a command.</p>
 <div className="entity-actions" aria-live="polite" aria-label="Voice activity"><span className="status-pill">{working?"Processing selected request":capturing?"Microphone session active":recording?"Recording selected":mic?"Push-to-talk ready":"Microphone disabled"}</span><span>{working?"Waiting for local recognition or device response.":capturing?notice:recording?"Review, recognize or discard.":"No background recording."}</span></div>
 <label>Speech language<select value={language} disabled={busy||!!id} onChange={e=>{setLanguage(e.target.value);setResult(null);}}><option value="en">English</option><option value="es">Spanish</option><option value="hi">Hindi</option><option value="ta">Tamil</option><option value="fr">French</option></select></label>
 <label><input type="checkbox" checked={mic} disabled={working} onChange={e=>{
   setMic(e.target.checked);setCapturing(false);setNotice("");setRecording(null);setResult(null);
   if(picker.current)picker.current.value="";
 }}/> Enable push-to-talk for this panel</label>
 {mic&&<div>
 <button ref={talk} type="button" disabled={working} style={{touchAction:"none",userSelect:"none"}}>Hold to talk</button>
 <p>Hold the button or focus it and hold Space. Release within 20 seconds. Escape cancels.</p>
 <p role="status">{notice}</p>
 </div>}
 {recording&&<button type="button" disabled={busy} onClick={()=>{
   setNotice("");setRecording(null);setResult(null);if(picker.current)picker.current.value="";
 }}>Discard {recording.name}</button>}
 <input ref={picker} aria-label="Local speech recording" type="file" accept=".wav,audio/wav" disabled={busy} onChange={e=>{setNotice("");setRecording(e.target.files?.[0]??null);setResult(null);}}/>
 {playback&&<div><p>Review your recording locally before recognition.</p><audio controls preload="none" src={playback} aria-label="Selected recording preview"/></div>}
 <button disabled={busy||!validFile} onClick={()=>{if(recording&&window.confirm("Analyze the selected recording locally?"))void run(async()=>setResult(await api.localSpeechRecording("/recognize",recording,language)));}}>Recognize selected speech</button>
 {result&&<div><p>{result.speech_present===true?"Estimated speech present":"No speech detected"}</p><p>{result.wake_detected===true?"Lumira greeting detected; no command executed.":"No Lumira greeting detected."}</p><pre>{String(result.text??"")}</pre></div>}
 <h4>Consecutive voice turns</h4>
 <button disabled={busy||!!id} onClick={()=>{if(window.confirm("Start a temporary local session of up to 12 selected recordings?"))void run(async()=>setSession(object((await api.localVoiceDevice("/sessions","POST",{language,confirmed:true})).session)));}}>Start local voice session</button>
 {id&&<><button disabled={busy||!validFile} onClick={()=>{if(recording&&window.confirm("Add the selected recording to this temporary session?"))void run(async()=>{const r=await api.localSpeechRecording("/sessions/"+encodeURIComponent(id)+"/turn",recording);setSession(object(r.session));});}}>Add selected voice turn</button>
 <button disabled={busy} onClick={()=>void run(async()=>setSession(object((await api.localVoiceDevice("/sessions/"+encodeURIComponent(id))).session)))}>Refresh voice turns</button>
 <button disabled={busy} onClick={()=>void run(async()=>{await api.localVoiceDevice("/sessions/"+encodeURIComponent(id)+"/stop","POST",{confirmed:true});setSession(null);setResult(null);setRecording(null);setNotice("");if(picker.current)picker.current.value="";})}>Stop and discard session</button>
 {rows(session?.turns).map(t=><div key={String(t.number)}><p>Turn {String(t.number)}: {String(t.text)}</p><p>{String(t.reply)}</p></div>)}</>}
 <h4>Authenticated same-laptop telemetry</h4><p>Read actual system memory via a temporary authenticated loopback connection. Only a software status indicator can change; no external hardware, device discovery, or physical actuator is involved.</p>
 <button disabled={busy} onClick={()=>{if(window.confirm("Read and save a local memory telemetry sample?"))void run(async()=>setDevice(await api.localVoiceDevice("/device/read","POST",{confirmed:true})));}}>Read laptop telemetry</button>
 <label>Memory alert threshold (%)<input type="number" min={1} max={100} value={threshold} onChange={e=>setThreshold(Number(e.target.value))}/></label>
 <button disabled={busy||!Number.isInteger(threshold)||threshold<1||threshold>100} onClick={()=>{if(window.confirm("Evaluate this one-time local memory rule?"))void run(async()=>setDevice(await api.localVoiceDevice("/device/rule","POST",{confirmed:true,threshold})));}}>Evaluate software indicator</button>
 {device&&<div><p>Memory used: {String(telemetry.memory_used_percent)}%</p><p>Indicator: {String(device.indicator)}</p><p>Transport: {String(device.transport)}; physical actuation: none</p></div>}
 <SensorMonitor/>
 <h4>Educational shape recognition</h4><p>Selected PNG, 16 to 512 pixels in each dimension, separate filled shapes on white. Not a camera or general object detector.</p>
 <input aria-label="Educational shape image" type="file" accept=".png,image/png" disabled={busy} onChange={e=>{setShapeImage(e.target.files?.[0]??null);setShapes(null);}}/>
 <button disabled={busy||!shapeImage||shapeImage.size>2_000_000||!shapeImage.name.toLowerCase().endsWith(".png")} onClick={()=>{if(shapeImage&&window.confirm("Analyze this selected educational image locally?"))void run(async()=>setShapes(await api.localShapeRecognition(shapeImage)));}}>Recognize educational shapes</button>
 {shapes&&<div><p>{rows(shapes.objects).length} detected components</p>{rows(shapes.objects).map((r,i)=>{const b=object(r.box);return <p key={i}>{String(r.kind)}: x={String(b.x)}, y={String(b.y)}, {String(b.width)} x {String(b.height)}</p>;})}</div>}
 {error&&<p role="alert">{error}</p>}
 </section>;
}
