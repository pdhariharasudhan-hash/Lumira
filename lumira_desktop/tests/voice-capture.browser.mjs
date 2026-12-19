// Run with Node 24, playwright-core and CHROMIUM_PATH. Uses synthetic audio only.
import {stripTypeScriptTypes} from "node:module";
import {readFileSync} from "node:fs";
import {createRequire} from "node:module";
import assert from "node:assert/strict";
import {test} from "node:test";
const {chromium}=createRequire(import.meta.url)("playwright-core");
const source=stripTypeScriptTypes(readFileSync(new URL("../src/components/Common/voiceCapture.ts",import.meta.url),"utf8"));
test("local microphone draft lifecycle",async t=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"]});
 t.after(()=>browser.close());
 const page=await browser.newPage();
 await page.route("**/*",r=>r.fulfill({contentType:"text/html",body:"<button>Talk</button>"}));
 await page.goto("https://localhost/");
 await page.addScriptTag({type:"module",content:source+`
 const button=document.querySelector("button");
 window.files=[];
 window.tracks=[];
 window.realGet=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
 navigator.mediaDevices.getUserMedia=async options=>{
   const stream=await realGet(options);
   tracks.push(...stream.getTracks());
   return stream;
 };
 window.dispose=bindTalk(button,file=>files.push(file),(msg,active)=>{window.message=msg;window.busy=active});
 window.wave=pcmWave;
 `});
 await page.waitForFunction(()=>window.dispose);
 const button=page.locator("button");
 const stopped=()=>page.evaluate(()=>tracks.every(t=>t.readyState==="ended"));
 await t.test("16 kHz mono WAV and hard sample limit",async()=>{
   const fields=await page.evaluate(async()=>{
     const wav=wave(new Float32Array(360000));
     const d=new DataView(await wav.arrayBuffer());
     return [wav.size,d.getUint16(22,true),d.getUint32(24,true),d.getUint16(34,true),d.getUint32(40,true)];
   });
   assert.deepEqual(fields,[640044,1,16000,16,640000]);
 });
 await t.test("press, record and release",async()=>{
   await button.hover();await page.mouse.down();
   await page.waitForFunction(()=>window.message?.startsWith("Recording locally"),null,{timeout:4000});
   await page.evaluate(()=>new Promise(resolve=>setTimeout(resolve,650)));
   await page.mouse.up();
   await page.waitForFunction(()=>!window.busy,null,{timeout:4000});
   assert.equal(await page.evaluate(()=>files.length),1,await page.evaluate(()=>window.message));
   assert.ok(await stopped());
 });
 for(const event of ["Escape","blur","dispose"]){
   await t.test(event+" cancels without another file",async()=>{
     await button.focus();await page.keyboard.down("Space");
     await page.waitForFunction(()=>window.message.startsWith("Recording locally"),null,{timeout:4000});
     if(event==="Escape")await page.keyboard.press("Escape");
     if(event==="blur")await page.evaluate(()=>window.dispatchEvent(new Event("blur")));
     if(event==="dispose")await page.evaluate(()=>dispose());
     await page.keyboard.up("Space");
     assert.ok(await stopped());
     assert.equal(await page.evaluate(()=>files.length),1);
   });
 }
});
