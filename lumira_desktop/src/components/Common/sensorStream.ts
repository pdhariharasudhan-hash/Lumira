// One measurement per UTF-8 line: sensor,value,unit. Never interpret device commands.
export type Channel = {name:string; unit:string; values:number[]; count:number};
export type Snapshot = {channels:Channel[]; rejected:number; received:number};
export function sensorStream(){
  const channels=new Map<string,Channel>();
  let pending="",overflow=false,rejected=0,received=0;
  const decoder=new TextDecoder();
  function line(){
    const text=pending.trim();
    pending="";
    if(overflow){overflow=false;rejected++;return;}
    if(!text)return;
    const parts=text.split(",").map(s=>s.trim());
    if(parts.length!==3){rejected++;return;}
    const [name,raw,unit]=parts;
    if(!/^[a-zA-Z][a-zA-Z0-9_. -]{0,39}$/.test(name)
       || !/^[a-zA-Z0-9%°µΩ./²³_-]{1,16}$/.test(unit)
       || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)
       || !Number.isFinite(Number(raw)) || Math.abs(Number(raw))>1e12){rejected++;return;}
    const key=name+","+unit;
    if(!channels.has(key)&&channels.size>=16){rejected++;return;}
    const item:Channel=channels.get(key)??{name,unit,values:[],count:0};
    item.count++;received++;
    item.values.push(Number(raw));
    if(item.values.length>120)item.values.shift();
    channels.set(key,item);
  }
  function consume(text:string){
    for(const ch of text){
      if(ch==="\n")line();
      else if(pending.length>=160)overflow=true;
      else pending+=ch;
    }
  }
  return {
    feed(chunk:Uint8Array){consume(decoder.decode(chunk,{stream:true}));},
    finish(){consume(decoder.decode());line();},
    snapshot():Snapshot{return {received,rejected,channels:Array.from(channels.values(),c=>({...c,values:c.values.slice()}))};}
  };
}
export function parseLog(bytes:Uint8Array){
  if(bytes.byteLength>1048576)throw new Error("Choose a log of 1 MiB or smaller.");
  const input=sensorStream();input.feed(bytes);input.finish();return input.snapshot();
}
export interface SensorPort {
  open(options:{baudRate:number}):Promise<void>;
  readonly readable:ReadableStream<Uint8Array>|null;
  close():Promise<void>;
}
export interface SensorPicker {requestPort():Promise<SensorPort>}
export async function listen(picker:SensorPicker,baudRate:number,signal:AbortSignal,
  publish:(data:Snapshot)=>void,connected:()=>void){
  if(![9600,19200,38400,57600,115200].includes(baudRate))throw new Error("Unsupported speed");
  if(signal.aborted)return;
  const port=await picker.requestPort();
  if(signal.aborted)return;
  await port.open({baudRate});
  const input=sensorStream();
  let reader:ReadableStreamDefaultReader<Uint8Array>|undefined;
  const cancel=()=>{void reader?.cancel().catch(()=>{});};
  try{
    if(signal.aborted)return;
    if(!port.readable)throw new Error("Stream unavailable");
    reader=port.readable.getReader();
    signal.addEventListener("abort",cancel,{once:true});
    connected();
    let last=-Infinity,total=0;
    while(!signal.aborted){
      const result=await reader.read();
      if(result.done||signal.aborted)break;
      total+=result.value.byteLength;
      if(total>4*1024*1024)throw new Error("Session limit reached");
      input.feed(result.value);
      const now=performance.now();
      if(now-last>=150){publish(input.snapshot());last=now;}
    }
    if(!signal.aborted){input.finish();publish(input.snapshot());}
  }finally{
    signal.removeEventListener("abort",cancel);
    try{
      if(reader){try{await reader.cancel();}finally{reader.releaseLock();}}
    }finally{await port.close();}
  }
}
