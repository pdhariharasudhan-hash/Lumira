// Acceptance probe: use the actual desktop proxy and a disposable local backend.
'use strict';
const http = require('node:http');
const assert = require('node:assert/strict');
const {createApiProxyHandler} = require('./electron-api-proxy.cjs');

async function main() {
  const backendPort = Number(process.argv[2]);
  assert.ok(Number.isInteger(backendPort) && backendPort > 0);
  const handler = createApiProxyHandler(backendPort);
  const server = http.createServer((req, res) => {
    if (!handler(req, res)) {res.writeHead(404); res.end();}
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const base = 'http://127.0.0.1:' + server.address().port;
  async function call(path, method = 'GET', value) {
    const init = {method, signal: AbortSignal.timeout(45000)};
    if (value instanceof FormData) init.body = value;
    else if (value !== undefined) {
      init.headers = {'Content-Type': 'application/json'};
      init.body = JSON.stringify(value);
    }
    const response = await fetch(base + path, init).catch(error => {throw new Error(path + ": " + error.message);});
    if (!response.ok) throw new Error(path + ': HTTP ' + response.status + ' ' + (await response.text()).slice(0,300));
    return response.json();
  }
  try {
    const event = await call('/calendar', 'POST', {title: 'HTTP study event', start_at: '2026-12-16T10:00:00Z', end_at: '2026-12-16T11:00:00Z'});
    assert.equal(event.success, true);
    const list = await call('/calendar?start_at=2026-12-16T00%3A00%3A00Z&end_at=2026-12-17T00%3A00%3A00Z');
    assert.ok(list.events.some(row => row.event_id === event.event.event_id));
    const form = new FormData();
    form.append('file', new Blob(['probeanchor stored document'], {type: 'text/plain'}), 'probe.txt');
    const document = await call('/knowledge/documents', 'POST', form);
    assert.equal(document.success, true);
    const results = await call('/personal-library/search?item_type=document&q=probeanchor');
    assert.equal(results.items[0].item_id, document.document.item_id);
    const renamed = await call('/personal-library/' + encodeURIComponent(document.document.item_id), 'PATCH', {title: 'Imported study note'});
    assert.equal(renamed.item.title, 'Imported study note');
    const audit = await call('/security/audit/summary?limit=10');
    assert.equal(audit.integrity_valid, true);
    assert.ok(audit.events.some(row => row.event_type === 'acceptance_probe'));
    const reviewed = await call('/system/learning/knowledge/reviewed?q=probeanchor');
    assert.equal(reviewed.items[0].evidence_status, 'verified_memory_sources');
    const runtime = await call('/resources/runtime');
    assert.equal(runtime.memory.available, true);
    assert.ok(Number.isInteger(runtime.local_inference.sample_count));
    const budget = await call('/personal-budget', 'POST', {kind:'expense',amount_minor:1205,category:'education',day:'2026-12-16',note:'Study supplies'});
    assert.equal(budget.success,true);
    const totals = await call('/personal-budget?month=2026-12');
    assert.equal(totals.budget.expense_minor,1205);
    await call('/personal-budget/' + budget.entry.entry_id + '/void','POST');
    assert.equal((await call('/personal-budget?month=2026-12')).budget.expense_minor,0);
    const preflight = await call('/security/preflight','POST',{instruction:'Create a read-only study report'});
    assert.equal(preflight.allowed,true);
    const mail = await call('/agents/mailbox','POST',{messages:[{sender:'planner_agent',recipient:'research_agent',content:'Review local notes'}]});
    assert.equal(mail.delivery_status,'stored_in_recipient_inbox');
    assert.equal(mail.executed,false);
    const mailId = mail.messages[0].id;
    assert.equal((await call('/agents/mailbox/research_agent')).messages[0].id,mailId);
    assert.ok((await call('/agents/mailbox/research_agent/'+mailId+'/acknowledge','POST')).message.acknowledged_at);
    const remembered = await call('/personal-os/memory','POST',{kind:'study',title:'Algebra test memory',text:'Practice quadratic equations',tags:['algebra'],recall:true});
    assert.ok(remembered.item.id);
    const mem = await call('/personal-os/memory?q=algebra');
    assert.ok(mem.items.some(x=>x.id===remembered.item.id));
    const graph = await call('/personal-os/graph');
    assert.ok(graph.edges.some(x=>x.source==='memory:'+remembered.item.id && x.target==='tag:algebra'));
    const task=await call('/todos','POST',{title:'Probe overdue notes'});
    await call('/todos/'+task.task.task_id+'/deadline','PATCH',{due_at:'2020-01-01'});
    const brief=await call('/personal-os/briefing?offset_minutes=330');
    assert.ok(brief.overdue.some(x=>x.id===task.task.task_id));
    assert.ok(brief.study.some(x=>x.topic==='Algebra test memory'));
    const check=await call('/personal-os/check-in','POST',{offset_minutes:330,hour:0});
    assert.equal(check.success,true);
    await call('/personal-os/check-in','POST',{offset_minutes:330,hour:0});
    const inbox=await call('/notifications');
    assert.equal(inbox.notifications.filter(x=>x.id.startsWith('due-personal-os-briefing-')).length,1);
    assert.equal(inbox.notifications.filter(x=>x.id.startsWith('due-personal-os-recovery-')).length,1);
    await call('/personal-os/memory/'+remembered.item.id+'/remove','POST',{confirmed:true});
    assert.ok(!(await call('/personal-os/memory?q=algebra')).items.some(x=>x.id===remembered.item.id));
    const diagnostic=await call('/local-workbench/diagnostics','POST',{source:'import math\nimport math\n'});
    let job=diagnostic.job;
    const until=Date.now()+20000;
    while(job.state==='running' && Date.now()<until){
      await new Promise(resolve=>setTimeout(resolve,100));
      job=(await call('/local-workbench/diagnostics/'+job.id)).job;
    }
    assert.equal(job.state,'completed');
    assert.equal(job.result.executed,false);
    assert.equal(job.result.proposed_source,'import math\n');
    const resource=await call('/local-operations/resources');
    assert.ok(resource.pid>0);
    assert.equal((await call('/local-operations/resources','POST',{paused:true})).paused,true);
    assert.equal((await call('/local-operations/resources')).paused,true);
    await call('/local-operations/resources','POST',{paused:false});
    const draft=await call('/local-workbench/mail/draft','POST',{recipient:'study@example.invalid',subject:'Probe draft',body:'Local review'});
    assert.equal(draft.item.state,'draft');
    const found=await call('/local-workbench/mail?q=Probe%20draft');
    assert.ok(found.items.some(x=>x.id===draft.item.id));
    assert.ok((await call('/local-workbench/mail/'+draft.item.id+'/export')).eml.includes('Subject: Probe draft'));
    assert.equal((await call('/local-workbench/mail/'+draft.item.id+'/archive','POST',{confirmed:true})).item.state,'archived');
    const sourceId=process.argv.find(x=>x.startsWith('--workbench-workflow=')).split('=')[1];
    const skill=await call('/local-workbench/skills','POST',{workflow_id:sourceId,title:'Probe checklist',confirmed:true});
    const reuse=await call('/local-workbench/skills/'+skill.item.id+'/reuse','POST',{confirmed:true});
    assert.equal(reuse.executed,false);
    assert.ok(reuse.workflow.tasks.every(t=>t.status==='pending'));
    const voiceId=process.argv.find(x=>x.startsWith('--workbench-session=')).split('=')[1];
    const voices=await call('/local-workbench/voice');
    assert.ok(voices.items.some(x=>x.id===voiceId&&x.turns[0].audio_available===true));
    await call('/local-workbench/voice/'+voiceId+'/pause','POST',{confirmed:true});
    const resumed=await call('/local-workbench/voice/'+voiceId+'/resume','POST',{confirmed:true});
    assert.equal(resumed.recording_started,false);
    assert.equal(resumed.session.status,'active');
    const outcomes = await call('/agents/outcome-review');
    assert.equal(outcomes.policy_changed,false);
    assert.ok(Array.isArray(outcomes.recommendations));
    const permissions = await call('/autonomy/permissions');
    assert.equal(permissions.success,true);
    const revoked = await call('/autonomy/permissions/revoke-all','POST');
    assert.equal(revoked.success,true);
    const refreshed = await call('/autonomy/permissions');
    assert.ok(Object.values(refreshed.permissions).every(record => record.enabled === false));
    assert.ok(outcomes.total > 0);
    assert.ok(outcomes.recent.some(row => row.agent === 'planner_agent'));
    const sound = await call('/creator/local-sound','POST',{style:'soft_chime',duration_seconds:1});
    assert.equal(sound.format,'wav');
    const melody = await call('/creator/local-music','POST',{style:'bright',tempo:120,repeats:1});
    assert.equal(melody.notes.length,8);
    const mesh = await call('/creator/local-model','POST',{shape:'cube',size:2});
    assert.equal(mesh.vertices.length,8);
    const obj = await fetch(base+'/artifacts/'+mesh.artifact.artifact_id+'/content');
    assert.ok(obj.ok && (await obj.text()).includes('v 2 2 2'));
    const archive = await call('/projects/probe-study/v1/export-text','POST');
    assert.deepEqual(archive.files,['README.md']);
    const zip = await fetch(base+'/artifacts/'+archive.artifact.artifact_id+'/content');
    assert.ok(zip.ok && Buffer.from(await zip.arrayBuffer()).subarray(0,2).toString()==='PK');
    if (process.argv.includes('--speech')) {
      const speech=await call('/voice/playback','POST',{text:'Welcome to the study planner.',language:'en'});
      assert.equal(speech.artifact.extension,'wav');
      const audio=await fetch(base+'/artifacts/'+speech.artifact.artifact_id+'/content');
      assert.ok(audio.ok && Buffer.from(await audio.arrayBuffer()).subarray(0,4).toString()==='RIFF');
    }
    const visual=await call('/milestone-studio/image','POST',{scene:'waves',palette:'forest'});
    assert.equal(visual.format,'png');
    const png=await fetch(base+'/artifacts/'+visual.artifact.artifact_id+'/content');
    assert.ok(png.ok&&Buffer.from(await png.arrayBuffer()).subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])));
    const movie=await call('/milestone-studio/video','POST',{scene:'orbit',palette:'ocean',seconds:1});
    const mp4=await fetch(base+'/artifacts/'+movie.artifact.artifact_id+'/content');
    assert.ok(mp4.ok&&Buffer.from(await mp4.arrayBuffer()).subarray(4,8).toString()==='ftyp');
    const wav=Buffer.alloc(32044);wav.write('RIFF',0);wav.writeUInt32LE(32036,4);wav.write('WAVEfmt ',8);
    wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);wav.writeUInt32LE(16000,24);wav.writeUInt32LE(32000,28);wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(32000,40);
    const recording=new FormData();recording.append('audio',new Blob([wav],{type:'audio/wav'}),'silence.wav');
    assert.equal((await call('/milestone-studio/voice-activity','POST',recording)).speech_candidate_ms,0);
    const cpSource='x=1';
    const cp=(await call('/milestone-studio/checkpoints','POST',{source:cpSource})).checkpoint;
    assert.equal(cp.state,'pending');
    const cpUrl='/milestone-studio/checkpoints/'+cp.id;
    let checked=await call(cpUrl+'/run','POST',{source:cpSource,confirmed:true});
    const cpDeadline=Date.now()+20000;
    while(checked.checkpoint.state==='running'&&Date.now()<cpDeadline){await new Promise(r=>setTimeout(r,100));checked=await call(cpUrl);}
    assert.equal(checked.checkpoint.state,'completed');
    assert.equal(checked.job.result.executed,false);
    const proposal=await call('/local-operations/agent-plan','POST',{independent:true,tasks:[{agent:'planner_agent',task:'Plan a study project'}]});
    assert.equal(proposal.executed,false);
    if(process.platform==='win32'){
      const opened=await call('/desktop-tools/companion','POST',{confirmed:true});
      const owned='/desktop-tools/companion/'+opened.session_id;
      try{
        assert.ok(opened.view.visible && opened.pid>0);
        assert.equal((await call('/desktop-tools/companion')).session_id,opened.session_id);
        const result=await call(owned+'/automate','POST',{confirmed:true,steps:[{action:'set',text:'Read'},{action:'append',text:' and recall'},{action:'count'},{action:'assert_word_count',expected:3}]});
        assert.ok(result.success);
        assert.equal(result.view.displayed_status,'Words: 3');
        const observed=await call(owned);
        assert.ok(observed.view.widgets.some(x=>x.role==='editable_text'&&x.visible));
      }finally{assert.equal((await call(owned+'/close','POST',{confirmed:true})).closed,true);}
    }
    const localRelease=await call('/desktop-tools/release','POST',{confirmed:true,title:'Study release',notes:'Review equations'});
    assert.equal(localRelease.tests_passed,4);
    const released=await fetch(base+'/artifacts/'+localRelease.artifact.artifact_id+'/content');
    assert.ok(released.ok&&Buffer.from(await released.arrayBuffer()).subarray(0,2).toString()==='PK');
    const preview=await fetch(base+'/desktop-tools/release/'+localRelease.artifact.artifact_id+'/preview');
    assert.ok(preview.ok&&preview.headers.get('content-security-policy').includes('sandbox')&&(await preview.text()).includes('Review equations'));
    const localTelemetry=await call('/local-voice-device/device/read','POST',{confirmed:true});
    assert.equal(localTelemetry.transport,'authenticated_loopback_http');
    assert.equal(localTelemetry.physical_actuation,false);
    const rule=await call('/local-voice-device/device/rule','POST',{confirmed:true,threshold:1});
    assert.equal(rule.indicator,rule.telemetry.memory_used_percent>=1?'attention':'normal');
    const localSpeech=new FormData();localSpeech.append('audio',new Blob([wav],{type:'audio/wav'}),'silence.wav');localSpeech.append('language','en');localSpeech.append('confirmed','true');
    assert.equal((await call('/local-voice-device/recognize','POST',localSpeech)).wake_detected,false);
    const localVoice=(await call('/local-voice-device/sessions','POST',{language:'en',confirmed:true})).session;
    const localVoicePath='/local-voice-device/sessions/'+localVoice.id;
    try{
      assert.equal((await call(localVoicePath)).session.turns.length,0);
      const turn=new FormData();turn.append('audio',new Blob([wav],{type:'audio/wav'}),'silence.wav');turn.append('confirmed','true');
      assert.equal((await call(localVoicePath+'/turn','POST',turn)).session.turns.length,0);
    }finally{assert.equal((await call(localVoicePath+'/stop','POST',{confirmed:true})).stopped,true);}
    const zlib=require('node:zlib');
    const crc32=(bytes)=>{let crc=0xffffffff;for(const b of bytes){crc^=b;for(let k=0;k<8;k++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}return (crc^0xffffffff)>>>0;};
    const chunk=(kind,data)=>{const header=Buffer.alloc(8);header.writeUInt32BE(data.length,0);header.write(kind,4);const sum=Buffer.alloc(4);sum.writeUInt32BE(crc32(Buffer.concat([Buffer.from(kind),data])));return Buffer.concat([header,data,sum]);};
    const ihdr=Buffer.alloc(13);ihdr.writeUInt32BE(32,0);ihdr.writeUInt32BE(32,4);ihdr[8]=8;ihdr[9]=2;
    const raw=Buffer.alloc(32*97,255);for(let y=0;y<32;y++){raw[y*97]=0;for(let x=8;x<24;x++)if(y>=8&&y<24)raw.fill(0,y*97+1+x*3,y*97+1+x*3+3);}
    const shapePng=Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',ihdr),chunk('IDAT',zlib.deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]);
    const shapeForm=new FormData();shapeForm.append('image',new Blob([shapePng],{type:'image/png'}),'square.png');shapeForm.append('confirmed','true');
    const recognizedShapes=await call('/local-voice-device/shapes','POST',shapeForm);
    assert.deepEqual(recognizedShapes.objects.map(x=>x.kind),['square']);
    const puzzle=await call('/study-grid/solve','POST',{rows:['A#..','...a','....']});
    assert.equal(puzzle.state,'solved');
    assert.equal(puzzle.moves,4);
    const puzzleInfo=await call('/study-grid/inspect','POST',{rows:['A#..','...a','....']});
    assert.equal(puzzleInfo.wall_count,1);
    console.log('LOCAL_CAPABILITY_HTTP_PROBE_OK');
  } finally {
    server.closeAllConnections();
    await new Promise(resolve => server.close(resolve));
  }
}
main().catch(error => {console.error(error.message); process.exitCode = 1;});
