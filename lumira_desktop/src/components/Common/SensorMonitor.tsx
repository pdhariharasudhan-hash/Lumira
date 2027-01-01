import {useEffect,useRef,useState} from "react";
import {listen,parseLog,type SensorPicker,type Snapshot,type Channel} from "./sensorStream";

function Chart({channel}:{channel:Channel}){
  const {name,unit,values,count}=channel;
  const low=Math.min(...values),high=Math.max(...values);
  const points=values.map((v,i)=>[4+292*i/Math.max(values.length-1,1),
    high===low?32:60-56*(v-low)/(high-low)]);
  const last=points[points.length-1];
  return <article>
    <strong>{name} · {values[values.length-1]} {unit}</strong>
    <svg role="img" aria-label={name+" trend over the last "+values.length+" samples"}
      width="100%" viewBox="0 0 300 64" style={{maxWidth:440,display:"block"}}>
      <polyline points={points.map(p=>p.join(",")).join(" ")} fill="none" stroke="currentColor" strokeWidth={1.8}/>
      <circle cx={last[0]} cy={last[1]} r={3} fill="currentColor"/>
    </svg>
    <small>{count} readings · Last {values.length} range {low} to {high} {unit}</small>
  </article>;
}
export function SensorMonitor(){
  const [data,setData]=useState<Snapshot|null>(null);
  const [message,setMessage]=useState("");
  const [busy,setBusy]=useState(false);
  const [speed,setSpeed]=useState(9600);
  const session=useRef<AbortController|null>(null);
  const root=useRef<HTMLDivElement>(null);
  const picker=(navigator as Navigator & {serial?:SensorPicker}).serial;
  function stop(){
    session.current?.abort();session.current=null;setBusy(false);setMessage("Stopped.");
  }
  useEffect(()=>{
    const host=root.current;
    const hide=()=>{if(session.current&&(document.hidden||host?.closest("[hidden]")))stop();};
    const observer=new MutationObserver(hide);
    observer.observe(document.body,{subtree:true,attributes:true,attributeFilter:["hidden"]});
    document.addEventListener("visibilitychange",hide);
    return ()=>{session.current?.abort();session.current=null;observer.disconnect();document.removeEventListener("visibilitychange",hide);};
  },[]);
  async function run(file?:File){
    if(session.current||document.hidden||root.current?.closest("[hidden]"))return;
    if(!file&&(!picker||!window.confirm("Read sensor data from the port you select? Opening a port may restart a board. Use a standalone sensor only.")))return;
    const controller=new AbortController();
    session.current=controller;
    const current=()=>session.current===controller&&!controller.signal.aborted;
    const publish=(value:Snapshot)=>{if(current())setData(value);};
    setBusy(true);setData(null);
    const timer=window.setTimeout(()=>{if(current()){stop();setMessage("Five-minute session ended.");}},300000);
    try{
      if(file){
        if(file.size>1048576){setMessage("Choose a file up to 1 MiB.");return;}
        setMessage("Reading local file…");
        const bytes=await file.arrayBuffer();
        if(current()){publish(parseLog(new Uint8Array(bytes)));setMessage("Local log processed.");}
      }else if(picker){
        setMessage("Select a serial port.");
        await listen(picker,speed,controller.signal,publish,()=>{if(current())setMessage("Reading sensor data…");});
        if(current())setMessage("Serial stream ended.");
      }
    }catch{
      if(current())setMessage(file?"Could not read the file.":"Port unavailable, cancelled, disconnected, or 4 MiB limit reached.");
    }finally{
      window.clearTimeout(timer);
      if(current()){session.current=null;setBusy(false);}
    }
  }
  return <div ref={root}>
    <h4>Sensor monitor</h4>
    <p>One reading per line, for example <code>temperature,24.5,°C</code>. Up to 16 channels. Data stays in this panel until cleared or closed.</p>
    <label>Open local log (up to 1 MiB)<input type="file" accept=".csv,.txt,.log" disabled={busy}
      onChange={e=>{const file=e.target.files?.[0];e.target.value="";if(file)void run(file);}}/></label>
    {picker?<><label>Baud rate<select value={speed} disabled={busy} onChange={e=>setSpeed(Number(e.target.value))}>
      {[9600,19200,38400,57600,115200].map(n=><option key={n}>{n}</option>)}</select></label>
      <button type="button" disabled={busy} onClick={()=>void run()}>Read serial port</button></>
      :<p>Live serial access is unavailable here. You can still view a saved sensor log.</p>}
    {busy&&<button type="button" onClick={stop}>Stop reading</button>}
    <button type="button" disabled={!data&&!busy} onClick={()=>{stop();setData(null);setMessage("Readings cleared.");}}>Clear readings</button>
    <p role="status">{message}</p>
    {data&&<><p>{data.received} accepted · {data.rejected} rejected</p>
      {data.channels.map(c=><Chart key={c.name+","+c.unit} channel={c}/>)}</>}
  </div>;
}
