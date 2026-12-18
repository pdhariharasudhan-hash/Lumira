// Run with the installed Electron binary. Only the packaged game is loaded.
const {app,BrowserWindow}=require("electron");
const assert=require("node:assert/strict");
const path=require("node:path");
const timer=setTimeout(()=>{console.error("Game preview timed out");app.exit(1)},20000);
app.whenReady().then(async()=>{
 const win=new BrowserWindow({show:false,width:960,height:740,webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}});
 const js=code=>win.webContents.executeJavaScript(code);
 await win.loadFile(path.join(__dirname,"../src/game/road.html"));
 assert.equal(await js('document.querySelector("canvas").getContext("2d").getImageData(10,20,1,1).data[3]'),255);
 assert.equal(await js('document.querySelector("#go").click();state.phase'),"play");
 assert.equal(await js('window.dispatchEvent(new KeyboardEvent("keydown",{code:"ArrowLeft"}));tick(.05);state.x<0'),true);
 assert.equal(await js('document.querySelector("#pause").click();state.phase'),"paused");
 assert.equal(await js('start();state.items=[{kind:"ring",x:state.x,m:state.m}];tick(.01);state.rings'),1);
 assert.equal(await js('state.items=[{kind:"car",x:state.x,m:state.m}];tick(.01);state.lives'),2);
 assert.equal(await js('state.m=config.distance-.01;tick(.05);state.phase'),"won");
 assert.equal(await js('start();state.lives=1;state.items=[{kind:"car",x:0,m:0}];tick(.01);state.phase'),"lost");
 assert.equal(await js('start();state.lives===3 && state.m===0'),true);
 console.log("PASS: render, start, steering, pause, pickup, collision, win, loss, restart");
 clearTimeout(timer);win.destroy();app.exit(0);
}).catch(e=>{console.error(e);app.exit(1)});
