'use strict';
const http=require('node:http');
const assert=require('node:assert/strict');
const {createApiProxyHandler}=require('./electron-api-proxy.cjs');
async function main(){
 const handler=createApiProxyHandler(Number(process.argv[2]));
 const server=http.createServer((req,res)=>{if(!handler(req,res)){res.writeHead(404);res.end();}});
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
 const base='http://127.0.0.1:'+server.address().port;
 async function call(path,rows){
   const r=await fetch(base+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rows}),signal:AbortSignal.timeout(10000)});
   assert.equal(r.status,200);
   return r.json();
 }
 try{
   const rows=['A#..','...a','....'];
   const result=await call('/study-grid/solve',rows);
   assert.equal(result.state,'solved');assert.equal(result.moves,4);
   assert.deepEqual(result.frames.at(-1).A,[1,3]);
   assert.equal((await call('/study-grid/inspect',rows)).wall_count,1);
   assert.equal((await call('/study-grid/solve',['A#','#a'])).state,'no_solution');
   console.log('STUDY_GRID_PROXY_OK');
 }finally{server.closeAllConnections();await new Promise(resolve=>server.close(resolve));}
}
main().catch(err=>{console.error(err.message);process.exitCode=1;});
