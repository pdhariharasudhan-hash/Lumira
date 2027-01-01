import {useEffect,useRef,useState} from "react";
import {centroid,motionTracker} from "./solidGestures";

export function SolidMotion({move}:{move:(dx:number,dy:number)=>void}){
  const [enabled,setEnabled]=useState(false);
  const [threshold,setThreshold]=useState(40);
  const [error,setError]=useState("");
  const video=useRef<HTMLVideoElement>(null);
  const callback=useRef(move);
  const sensitivity=useRef(threshold);
  useEffect(()=>{callback.current=move;},[move]);
  useEffect(()=>{sensitivity.current=threshold;},[threshold]);
  useEffect(()=>{
    const preview=video.current;
    if(!enabled||!preview)return;
    let done=false,stream:MediaStream|undefined, timer:number|undefined;
    const canvas=document.createElement("canvas");
    canvas.width=64;canvas.height=48;
    const ctx=canvas.getContext("2d",{willReadFrequently:true});
    const track=motionTracker();
    let prior:Uint8ClampedArray|undefined;
    const events=new AbortController();
    const opts={signal:events.signal};
    const observer=new MutationObserver(()=>{if(preview.closest("[hidden]"))stop();});
    function dispose(){
      done=true;
      observer.disconnect();
      events.abort();
      window.clearInterval(timer);
      stream?.getTracks().forEach(t=>t.stop());
      if(preview)preview.srcObject=null;
      prior=undefined;
      canvas.width=0;
    }
    function stop(reason=""){
      if(done)return;
      dispose();setEnabled(false);setError(reason);
    }
    const fail=()=>stop("Camera unavailable or interrupted. You can still drag or use the sliders.");
    observer.observe(document.body,{attributes:true,attributeFilter:["hidden"],subtree:true});
    document.addEventListener("visibilitychange",()=>{if(document.hidden)stop();},opts);
    window.addEventListener("blur",()=>stop(),opts);
    window.addEventListener("pagehide",()=>stop(),opts);
    window.addEventListener("keydown",e=>{if(e.key==="Escape")stop();},opts);
    async function openCamera(){
      if(!ctx||!preview||!navigator.mediaDevices||document.hidden||preview.closest("[hidden]"))return fail();
      const media=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:320},height:{ideal:240}},audio:false});
      if(done){media.getTracks().forEach(t=>t.stop());return;}
      stream=media;
      media.getVideoTracks().forEach(t=>t.addEventListener("ended",fail,opts));
      preview.srcObject=media;
      await preview.play();
      if(done)return;
      timer=window.setInterval(()=>{
        if(done||preview.readyState<2)return;
        try{
          ctx.drawImage(preview,0,0,64,48);
          const next=ctx.getImageData(0,0,64,48).data;
          const delta=track(prior?centroid(prior,next,sensitivity.current):null,performance.now());
          prior=next;
          if(delta)callback.current(delta.dx,delta.dy);
        }catch{fail();}
      },80);
    }
    void openCamera().catch(fail);
    return dispose;
  },[enabled]);
  return <div>
    <p>Optional camera motion rotates this preview only. Frames stay in memory. Any moving object can trigger a swipe.</p>
    <button type="button" aria-pressed={enabled} onClick={()=>{setError("");setEnabled(!enabled);}}>
      {enabled?"Stop camera":"Start camera motion controls"}
    </button>
    {enabled&&<>
      <video ref={video} muted playsInline aria-label="Mirrored camera preview" style={{display:"block",maxWidth:240,width:"100%",transform:"scaleX(-1)"}}/>
      <p>Move across the preview to rotate or up and down to tilt. Escape stops the camera.</p>
      <label>Motion threshold {threshold}<input type="range" min={20} max={100} value={threshold} onChange={e=>setThreshold(Number(e.target.value))}/></label>
    </>}
    {error&&<p role="alert">{error}</p>}
  </div>;
}
