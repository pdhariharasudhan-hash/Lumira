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
   const built=await fetch(base+'/revision-builder/develop',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:'Proxy revision',cards:[{subject:'Math',question:'Two plus two?',answer:'Four'}],grouped:true,confirmed:true}),signal:AbortSignal.timeout(10000)});
   assert.equal(built.status,200);
   const deck=await built.json();
   assert.equal(deck.state,'verified_local_app');
   assert.equal(deck.iterations.length,2);
   assert.ok(deck.iterations[1].passed);
   const artifact=await fetch(base+'/artifacts/'+deck.artifact.artifact_id+'/content');
   assert.ok(artifact.ok);
   assert.equal(Buffer.from(await artifact.arrayBuffer()).subarray(0,2).toString(),'PK');
   if(process.platform==='win32'){
     async function post(path,data){
       const response=await fetch(base+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:AbortSignal.timeout(20000)});
       assert.equal(response.status,200);return response.json();
     }
     const opened=await post('/desktop-tools/companion',{confirmed:true});
     const owned='/desktop-tools/companion/'+opened.session_id;
     try{
       const rule=await post(owned+'/battery-rule',{confirmed:true,threshold:100});
       assert.ok(rule.output_confirmed);
       assert.equal(rule.indicator,'attention');
       assert.equal(rule.physical_actuation,false);
       const observed=await fetch(base+owned);
       assert.equal((await observed.json()).view.power_indicator,'Battery rule: attention');
     }finally{assert.equal((await post(owned+'/close',{confirmed:true})).closed,true);}
   }
   const center=await fetch(base+'/command-center');
   assert.equal(center.status,200);
   assert.ok((await center.json()).sections.memory);
   const context={project:'Proxy study project',source:'test fixture',records:[{kind:'study',title:'Topic',text:'Fractions',historical:true}]};
   async function contextPost(path,data){
     const r=await fetch(base+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
     assert.equal(r.status,200);return r.json();
   }
   const reviewed=await contextPost('/command-center/import/preview',context);
   const imported=await contextPost('/command-center/import/apply',{...context,preview_token:reviewed.preview_token,selected:[0],confirmed:true});
   assert.equal(imported.count,1);
   const memory=await fetch(base+'/command-center/memory?project=Proxy%20study%20project');
   assert.equal((await memory.json()).items[0].text,'Fractions');
   const approaches=await contextPost('/project-workshop/approaches',{objective:'Study fractions',task_kind:'study',priority:'quality',offline:true,tools:['notes']});
   assert.equal(approaches.approaches.length,6);
   assert.equal(approaches.recommendation,'highest_quality');
   const component=await contextPost('/project-workshop/components',{name:'Resistor',model:'1k',quantity:2,specifications:'Recorded 1k',location:'Box',projects:['Proxy study project'],revision:null,confirmed:true});
   const stock=await fetch(base+'/project-workshop/components?project=Proxy%20study%20project');
   assert.equal((await stock.json()).items[0].id,component.item.id);
   const handoff=await contextPost('/project-workshop/handoff',{project:'Proxy study project',objective:'Review fractions',completed:['Read'],remaining:['Practice'],files:[],errors:[],decisions:[],revision:null,confirmed:true});
   assert.equal(handoff.checkpoint.state.revision,1);
   const restored=await fetch(base+'/project-workshop/handoff?project=Proxy%20study%20project');
   assert.equal((await restored.json()).next_step,'Practice');
   const practice=await contextPost('/v9-tools/study',{subject:'Math',question:'Three plus four?',answer:'7',confirmed:true});
   const checked=await contextPost('/v9-tools/study/'+practice.card.id+'/attempt',{revision:1,response:'7',confirmed:true});
   assert.equal(checked.matched,true);
   const review=await fetch(base+'/v9-tools/study');
   assert.equal((await review.json()).subjects[0].correct,1);
   const privacy=await fetch(base+'/v9-tools/privacy');
   const memoryRows=(await privacy.json()).items;
   assert.ok(memoryRows.some(x=>x.project_id==='proxy study project'));
   const exported=await contextPost('/v9-tools/privacy/export',{ids:[imported.items[0].id],confirmed:true});
   assert.equal(exported.items.length,1);
   assert.equal(exported.items[0].text,'Fractions');
   const stockIdeas=await contextPost('/v9-tools/idea-stock',{ideas:[{title:'Recorded quantities',requirements:[{component_id:component.item.id,quantity:3}]}]});
   assert.equal(stockIdeas.ideas[0].requirements[0].shortfall,1);
   const weekly=await fetch(base+'/v9-assurance/weekly-review');
   assert.equal(weekly.status,200);
   assert.ok(Array.isArray((await weekly.json()).suggestions));
   const selfCheck=await contextPost('/v9-assurance/self-check',{confirmed:true});
   assert.equal(selfCheck.success,true);
   assert.equal(selfCheck.checks.length,4);
   const geometry=await contextPost('/v9-creation/mesh',{shape:'cuboid',width:3,depth:4,height:5});
   assert.equal(geometry.volume,60);
   const exportedGeometry=await contextPost('/v9-creation/mesh/export',{shape:'cuboid',width:3,depth:4,height:5,confirmed:true});
   assert.ok(exportedGeometry.artifact.artifact_id);
   const geometryEvidence=await fetch(base+'/v9-creation/evidence/'+exportedGeometry.artifact.artifact_id);
   assert.equal(geometryEvidence.status,200);
   assert.ok(['matched','no_recorded_digest'].includes((await geometryEvidence.json()).integrity));
   const namedSkill=await contextPost('/v9-skills/register',{name:'Local geometry',operation:'geometry',confirmed:true});
   const skillRun=await contextPost('/v9-skills/'+namedSkill.skill.id+'/run',{inputs:{shape:'cuboid',width:3,depth:4,height:5},confirmed:true});
   assert.equal(skillRun.receipt.state,'passed');
   assert.equal(skillRun.result.volume,60);
   const selectedMemories=await contextPost('/v9-skills/project-search',{projects:['proxy study project'],query:'fractions',confirmed:true});
   assert.equal(selectedMemories.items[0].text,'Fractions');
   const handoffs=await fetch(base+'/v9-skills/handoffs');
   assert.equal((await handoffs.json()).items[0].project,'proxy study project');
   const practiceAdvice=await fetch(base+'/v9-insights/study?topic=fractions');
   assert.ok((await practiceAdvice.json()).exercise.answer);
   const insights=await fetch(base+'/v9-insights/productivity');
   assert.equal(insights.status,200);
   const savedFeedback=await contextPost('/v9-insights/feedback',{receipt_id:skillRun.receipt.id,note:'Review dimensions',checklist:['Check units'],confirmed:true});
   assert.equal(savedFeedback.item.operation,'geometry');
   const sourceEvidence=await contextPost('/v9-insights/evidence',{kind:'tool_result',reference:skillRun.receipt.id,confirmed:true});
   assert.equal(sourceEvidence.evidence.value.state,'passed');
   const ideas=await contextPost('/v9-insights/ideas',{interests:['coding'],skills:['logic'],budget:0,components:[],confirmed:true});
   assert.equal(ideas.ideas.length,6);
   const health=await fetch(base+'/v9-assurance/diagnostics');
   assert.equal(health.status,200);
   assert.equal((await health.json()).stores.length,9);
   const resources=await fetch(base+'/v9-assurance/resource-review');
   assert.equal(resources.status,200);
   assert.equal((await resources.json()).api_spending.status,'unavailable');
   const traceIndex=await fetch(base+'/v9-trace');
   assert.equal(traceIndex.status,200);
   assert.ok((await traceIndex.json()).skills.some(x=>x.id===skillRun.receipt.id));
   const trace=await fetch(base+'/v9-trace/skill/'+skillRun.receipt.id);
   assert.equal((await trace.json()).receipt.state,'passed');
   const milestone=await contextPost('/v9-portfolio/milestones',{project:'Proxy study project',phase:'Review',title:'Check fractions',acceptance:'Review notes',status:'planned',note:'Initial review',receipt_id:null,revision:null,confirmed:true});
   const portfolio=await fetch(base+'/v9-portfolio?project=Proxy%20study%20project');
   assert.equal(portfolio.status,200);
   assert.equal((await portfolio.json()).milestones[0].id,milestone.item.id);
   const studyPlan=await fetch(base+'/v9-insights/study-plan?days=3&cards_per_day=2');
   assert.equal(studyPlan.status,200);
   assert.equal((await studyPlan.json()).days.length,3);
   const suite=await fetch(base+'/v9-assurance/check-suite');
   assert.equal(suite.status,200);
   const check=await contextPost('/v9-assurance/check-suite/geometry',{confirmed:true});
   assert.equal(check.status,'passed');
   const primitive=await contextPost('/v9-creation/primitive',{instruction:'pyramid 3 x 4 x 6'});
   assert.equal(primitive.volume,24);
   const revision=await contextPost('/v9-creation/revisions',{shape:'pyramid',width:3,depth:4,height:6,name:'Proxy geometry',parent_id:null,confirmed:true});
   assert.equal(revision.revision.revision,1);
   const practicePreview=await fetch(base+'/v9-tools/practice?limit=2');
   assert.equal(practicePreview.status,200);
   assert.ok(Array.isArray((await practicePreview.json()).questions));
   console.log('STUDY_GRID_PROXY_OK');
 }finally{server.closeAllConnections();await new Promise(resolve=>server.close(resolve));}
}
main().catch(err=>{console.error(err.message);process.exitCode=1;});
