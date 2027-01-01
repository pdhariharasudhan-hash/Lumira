import test from "node:test";
import assert from "node:assert/strict";
import {listen,parseLog,sensorStream} from "../src/components/Common/sensorStream.ts";
const encode=s=>new TextEncoder().encode(s);
test("partial UTF-8 and CRLF samples, no final newline",()=>{
 const stream=sensorStream();
 for(const byte of encode("temp,21.7,°C\r\ntemp,22,°C\ntemp,72,F"))stream.feed(Uint8Array.of(byte));
 stream.finish();
 assert.deepEqual(stream.snapshot().channels.map(c=>c.values),[[21.7,22],[72]]);
});
test("malformed input and overlong lines do not leak into next frame",()=>{
 const s=parseLog(encode(["x,NaN,V","x,Infinity,V","x,1e50,V","x,,V","x,0x20,V","x,1,V,2","a".repeat(2000),"ok,1,V"].join("\n")));
 assert.equal(s.rejected,7);assert.equal(s.received,1);
});
test("channel and series limits",()=>{
 const data=parseLog(encode(Array.from({length:17},(_,i)=>("sensor"+i+",2,V\n").repeat(125)).join("")));
 assert.equal(data.rejected,125);assert.equal(data.channels.length,16);
 assert.equal(data.channels[0].values.length,120);assert.equal(data.channels[0].count,125);
 assert.throws(()=>parseLog(new Uint8Array(1048577)));
});
function fixture(){
 let sink;
 const logs=[];
 const port={open:async opts=>logs.push(opts),close:async()=>logs.push("closed"),
   readable:new ReadableStream({start(c){sink=c},cancel(){logs.push("cancelled")}})};
 return {sink,logs,port,picker:{requestPort:async()=>port},controller:new AbortController()};
}
test("disconnect flushes final record and releases reader",async()=>{
 const f=fixture(),seen=[];
 f.sink.enqueue(encode("x,1,V\nx,2,V"));f.sink.close();
 await listen(f.picker,9600,f.controller.signal,s=>seen.push(s),()=>{});
 assert.equal(seen.at(-1).received,2);assert.equal(seen[0].received,1);
 assert.equal(f.port.readable.locked,false);assert.deepEqual(f.logs,[{baudRate:9600},"closed"]);
});
test("stop while waiting for a reading",async()=>{
 const f=fixture();
 await listen(f.picker,115200,f.controller.signal,assert.fail,()=>queueMicrotask(()=>f.controller.abort()));
 assert.equal(f.port.readable.locked,false);assert.equal(f.logs.at(-1),"closed");
});
test("stop while choosing device",async()=>{
 const f=fixture();const p=listen(f.picker,9600,f.controller.signal,assert.fail,assert.fail);
 f.controller.abort();await p;assert.deepEqual(f.logs,[]);
});
test("I/O error closes port",async()=>{
 const f=fixture();f.sink.error(new Error("unplugged"));
 await assert.rejects(listen(f.picker,9600,f.controller.signal,assert.fail,()=>{}),/unplugged/);
 assert.equal(f.logs.at(-1),"closed");
});
test("session byte limit stops runaway stream",async()=>{
 const f=fixture();f.sink.enqueue(new Uint8Array(4194305));
 await assert.rejects(listen(f.picker,9600,f.controller.signal,assert.fail,()=>{}),/limit/);
 assert.equal(f.logs.at(-1),"closed");
});
test("unapproved rate never opens a port",async()=>{
 const f=fixture();await assert.rejects(listen(f.picker,1,f.controller.signal,assert.fail,assert.fail));
 assert.deepEqual(f.logs,[]);
});
