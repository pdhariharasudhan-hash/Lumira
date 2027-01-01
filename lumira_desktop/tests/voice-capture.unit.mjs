import {test} from "node:test";
import assert from "node:assert/strict";
import {bindTalk,pcmWave} from "../src/components/Common/voiceCapture.ts";

test("WAV header, clipping and hard limit",async()=>{
 const samples=new Float32Array(400000);
 samples.set([-2,0,2]);
 const file=pcmWave(samples);
 const v=new DataView(await file.arrayBuffer());
 assert.equal(file.size,640044);
 assert.equal(v.getUint32(24,true),16000);
 assert.equal(v.getUint16(22,true),1);
 assert.equal(v.getUint16(34,true),16);
 assert.equal(v.getUint32(40,true),640000);
 assert.equal(v.getInt16(44,true),-32768);
 assert.equal(v.getInt16(48,true),32767);
 assert.throws(()=>pcmWave(new Float32Array()));
});
function setup(t){
 const files=[],button=new EventTarget(),track={stopped:false,stop(){this.stopped=true}};
 button.setPointerCapture=()=>{};
 const stream={getTracks:()=>[track]};
 const state={files,stream,track,button};
 globalThis.window=new EventTarget();
 globalThis.document=new EventTarget();
 globalThis.IntersectionObserver=class{observe(){} disconnect(){}};
 window.setTimeout=(fn,ms)=>{state.timeout=fn;state.delay=ms;return 1};
 window.clearTimeout=()=>{state.timeout=null};
 Object.defineProperty(navigator,"mediaDevices",{configurable:true,value:{getUserMedia:async()=>stream}});
 globalThis.MediaRecorder=class{
   constructor(s){this.stream=s}
   start(){this.state="recording"}
   stop(){this.state="inactive";queueMicrotask(()=>{
     this.ondataavailable({data:new Blob(["blob"])});
     this.onstop();
   })}
 };
 globalThis.OfflineAudioContext=class{
   async decodeAudioData(){return {length:2,numberOfChannels:2,getChannelData:c=>c?[1,1]:[-1,1]}}
 };
 state.dispose=bindTalk(button,file=>files.push(file),(msg,busy)=>Object.assign(state,{msg,busy}));
 t.after(state.dispose);
 return state;
}
function fire(target,type,fields={}){
 target.dispatchEvent(Object.assign(new Event(type),{isPrimary:true,button:0,pointerId:1,code:"Space"},fields));
}
const tick=()=>new Promise(resolve=>setImmediate(resolve));
for(const event of ["pointerup","timeout","keyup","Escape","blur","pointercancel","lostpointercapture","dispose","pagehide"]){
 test(event,async t=>{
   const s=setup(t);
   fire(s.button,event==="keyup"?"keydown":"pointerdown");
   await tick();
   assert.equal(s.delay,20000);
   assert.ok(s.busy);
   if(event==="timeout")s.timeout();
   else if(event==="Escape")fire(window,"keydown",{key:event});
   else if(event==="dispose")s.dispose();
   else fire(event==="pagehide"?window:s.button,event);
   await tick();
   assert.ok(s.track.stopped);
   assert.equal(s.timeout,null);
   const saved=["pointerup","keyup","timeout"].includes(event);
   assert.equal(s.files.length,saved?1:0);
   if(saved){
     const v=new DataView(await s.files[0].arrayBuffer());
     assert.equal(v.getInt16(44,true),0);
     assert.equal(v.getInt16(46,true),32767);
   }
 });
}
test("late permission closes stream without recording",async t=>{
 const s=setup(t);
 fire(s.button,"pointerdown");fire(s.button,"pointerup");await tick();
 assert.ok(s.track.stopped);assert.equal(s.files.length,0);assert.equal(s.busy,false);
});
test("permission denial",async t=>{
 const s=setup(t);
 navigator.mediaDevices.getUserMedia=async()=>{throw new Error("Denied")};
 fire(s.button,"pointerdown");await tick();
 assert.match(s.msg,/unavailable/);assert.equal(s.busy,false);
});
test("cancellation while decoding",async t=>{
 const s=setup(t);
 const gate=Promise.withResolvers();
 OfflineAudioContext.prototype.decodeAudioData=()=>gate.promise;
 fire(s.button,"pointerdown");await tick();fire(s.button,"pointerup");await tick();
 fire(window,"keydown",{key:"Escape"});gate.resolve({length:2,numberOfChannels:0});await tick();
 assert.equal(s.files.length,0);assert.equal(s.busy,false);
});
