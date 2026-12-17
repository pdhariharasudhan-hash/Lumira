'use strict';
const {app,BrowserWindow}=require('electron');
const assert=require('node:assert/strict');
const http=require('node:http');
const {createApiProxyHandler}=require('./electron-api-proxy.cjs');
const path=require('node:path');
app.setPath('userData',path.resolve(process.argv[3]));
let server,win;
async function run(){
 const handler=createApiProxyHandler(Number(process.argv[2]));
 let previewPath='',previewRequested=false;
 server=http.createServer((req,res)=>{
   if(req.url==='/fixture'){
     res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
     res.end('<!doctype html><html><body><iframe id="deck" sandbox="" referrerpolicy="no-referrer" src="'+previewPath+'"></iframe></body></html>');
   }else{
     if(req.url===previewPath)previewRequested=true;
     if(!handler(req,res)){res.writeHead(404);res.end();}
   }
 });
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
 const base='http://127.0.0.1:'+server.address().port;
 const created=await fetch(base+'/revision-builder/develop',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:'Isolated deck',cards:[{subject:'Math',question:'Two plus two?',answer:'Four'}],grouped:true,confirmed:true})});
 assert.equal(created.status,200);
 const deck=await created.json();
 assert.equal(deck.success,true);
 previewPath='/revision-builder/'+deck.artifact.artifact_id+'/preview';
 const preview=await fetch(base+previewPath);
 assert.equal(preview.status,200);
 const csp=preview.headers.get('content-security-policy');
 assert.ok(csp.includes("default-src 'none'")&&csp.includes('sandbox;'));
 assert.equal(preview.headers.get('permissions-policy'),'camera=(), microphone=(), geolocation=()');
 assert.ok((await preview.text()).includes('Two plus two?'));
 previewRequested=false;
 win=new BrowserWindow({show:false,width:800,height:600,webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}});
 win.webContents.setWindowOpenHandler(()=>({action:'deny'}));
 await win.loadURL(base+'/fixture');
 const state=await win.webContents.executeJavaScript('({opaque:document.getElementById("deck").contentDocument===null,hasFrame:!!document.getElementById("deck").contentWindow,requireType:typeof require,processType:typeof process,sandbox:document.getElementById("deck").getAttribute("sandbox")})');
 assert.ok(previewRequested);
 assert.ok(state.hasFrame&&state.opaque);
 assert.equal(state.sandbox,'');
 assert.equal(state.requireType,'undefined');assert.equal(state.processType,'undefined');
 const children=win.webContents.mainFrame.frames;
 assert.equal(children.length,1);
 assert.equal(children[0].url,base+previewPath);
 console.log('REVISION_BROWSER_ISOLATION_OK');
}
app.whenReady().then(run).then(()=>app.exit(0)).catch(e=>{console.error(e.stack||e.message);app.exit(1);}).finally(()=>{if(win&&!win.isDestroyed())win.destroy();if(server)server.close();});
