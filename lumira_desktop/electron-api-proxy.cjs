'use strict';

const http = require('http');

const API_ROOTS = new Set([
  'brain', 'command', 'health', 'ai-mode', 'intelligence', 'images',
  'modes', 'features', 'notepad', 'sessions', 'memory', 'projects',
  'artifacts', 'goals', 'workflows', 'search', 'runs', 'voice',
  'devices', 'providers', 'resources', 'openapi.json',
  'ai-settings', 'personality', 'vision', 'background-tasks',
  'development', 'data', 'device-profiles', 'market', 'business',
]);

// The new local-library, calendar, audit and learning controls use narrowly
// scoped paths instead of forwarding every route under broad namespaces.
const LOCAL_PATHS = [
  [/^\/v9-tools\/rank-approaches$/, ['POST']],
  [/^\/v9-tools\/privacy-controls$/, ['GET']],
  [/^\/v9-tools\/workspace-improvements$/, ['GET']],
  [/^\/v9-tools\/workspace-improvements\/(preview|apply)$/, ['POST']],
  [/^\/v9-tools\/(action-level|routines|model-selection)$/, ['GET','POST']],
  [/^\/v9-tools\/probe-usage$/, ['GET']],
  [/^\/v9-tools\/(model-selection|probe-usage)\/clear$/, ['POST']],
  [/^\/v9-tools\/routines\/[a-f0-9-]{36}$/, ['POST']],
  [/^\/v9-tools\/privacy-controls\/(restrict|revoke-autonomy)$/, ['POST']],
  [/^\/v9-tools\/(goal-review|approach-handoff|static-review|model-readiness|call-reminder|approach-check|call-alert|approach-check-plan|model-probe|review-team|diagram-review|visual-lesson|code-lesson)$/, ['POST']],
  [/^\/v9-assurance\/selected-backup$/, ['GET','POST']],
  [/^\/v9-tools\/(?:memory-review|privacy-inventory)$/, ['GET']],
  [/^\/v9-tools\/recall-revoke$/, ['GET','POST']],
  [/^\/v9-tools\/memory-review\/[0-9a-f-]{36}\/correct$/, ['POST']],
  [/^\/v9-creation\/games$/, ['GET','POST']],
  [/^\/v9-creation\/games\/design$/, ['POST']],
  [/^\/v9-creation\/(?:primitive|mesh\/stl)$/, ['POST']],
  [/^\/v9-creation\/revisions$/, ['GET','POST']],
  [/^\/v9-creation\/revisions\/[0-9a-f-]{36}$/, ['GET']],
  [/^\/v9-tools\/practice$/, ['GET','POST']],
  [/^\/v9-portfolio\/research-report$/, ['POST']],
  [/^\/v9-assurance\/check-suite$/, ['GET']],
  [/^\/v9-assurance\/check-suite\/(?:smoke|geometry|memory|study|backup|dependencies)$/, ['POST']],
  [/^\/v9-portfolio(?:\/documents)?$/, ['GET']],
  [/^\/v9-portfolio\/(?:milestones|research)$/, ['POST']],
  [/^\/v9-portfolio\/milestones\/[0-9a-f-]{36}\/(?:update|remove)$/, ['POST']],
  [/^\/v9-trace(?:\/(?:workflow|skill)\/[a-zA-Z0-9_-]{1,128})?$/, ['GET']],
  [/^\/v9-insights\/(?:study|productivity|sources|study-plan)$/, ['GET']],
  [/^\/v9-insights\/feedback$/, ['GET','POST']],
  [/^\/v9-insights\/(?:ideas|evidence)$/, ['POST']],
  [/^\/v9-insights\/feedback\/[0-9a-f-]{36}\/remove$/, ['POST']],
  [/^\/v9-skills(?:\/(?:project-spaces|handoffs))?$/, ['GET']],
  [/^\/v9-skills\/(?:register|project-search)$/, ['POST']],
  [/^\/v9-skills\/[0-9a-f-]{36}\/(?:run|remove)$/, ['POST']],
  [/^\/v9-creation\/mesh(?:\/export)?$/, ['POST']],
  [/^\/v9-creation\/(?:drawing|import)$/, ['POST']],
  [/^\/creator\/(?:create|video)$/, ['POST']],
  [/^\/knowledge\/documents\/generate$/, ['POST']],
  [/^\/v9-creation\/evidence\/[a-zA-Z0-9_-]{1,128}$/, ['GET']],
  [/^\/v9-assurance\/(?:weekly-review|diagnostics|resource-review)$/, ['GET']],
  [/^\/v9-assurance\/(?:self-check|backup-rehearsal)$/, ['POST']],
  [/^\/v9-tools\/study$/, ['GET','POST']],
  [/^\/v9-tools\/privacy$/, ['GET']],
  [/^\/v9-tools\/study\/[0-9a-f-]{36}\/(?:attempt|remove)$/, ['POST']],
  [/^\/v9-tools\/privacy\/[0-9a-f-]{36}\/recall$/, ['POST']],
  [/^\/v9-tools\/(?:privacy\/export|idea-stock)$/, ['POST']],
  [/^\/project-workshop\/(?:components|handoff)$/, ['GET','POST']],
  [/^\/project-workshop\/components\/[0-9a-f-]{36}\/(?:update|remove)$/, ['POST']],
  [/^\/project-workshop\/approaches$/, ['POST']],
  [/^\/command-center(?:\/memory)?$/, ['GET']],
  [/^\/command-center\/import\/(?:preview|apply)$/, ['POST']],
  [/^\/command-center\/memory\/[0-9a-f-]{36}\/correct$/, ['POST']],
  [/^\/revision-builder\/[0-9a-f-]{36}\/preview$/, ['GET']],
  [/^\/revision-builder\/develop$/, ['POST']],
  [/^\/study-grid\/(?:inspect|solve)$/, ['POST']],
  [/^\/local-voice-device\/shapes$/, ['POST']],
  [/^\/local-voice-device\/(?:recognize|sessions|device\/(?:read|rule))$/, ['POST']],
  [/^\/local-voice-device\/sessions\/[0-9a-f-]{36}$/, ['GET']],
  [/^\/local-voice-device\/sessions\/[0-9a-f-]{36}\/(?:turn|stop)$/, ['POST']],
  [/^\/desktop-tools\/release\/[0-9a-f-]{36}\/preview$/, ['GET']],
  [/^\/desktop-tools\/companion$/, ['GET']],
  [/^\/desktop-tools\/(?:companion|release)$/, ['POST']],
  [/^\/desktop-tools\/companion\/[0-9a-f-]{36}$/, ['GET']],
  [/^\/desktop-tools\/companion\/[0-9a-f-]{36}\/(?:interact|automate|close|battery-rule)$/, ['POST']],
  [/^\/local-operations\/agent-plan\/execute$/, ['POST']],
  [/^\/milestone-studio\/(?:image|video|voice-activity|checkpoints)$/, ['POST']],
  [/^\/milestone-studio\/checkpoints(?:\/[0-9a-f-]{36})?$/, ['GET']],
  [/^\/milestone-studio\/checkpoints\/[0-9a-f-]{36}\/run$/, ['POST']],
  [/^\/local-operations\/(?:resources|skills)$/, ['GET']],
  [/^\/local-operations\/(?:resources|python-review|agent-plan)$/, ['POST']],
  [/^\/local-operations\/skills\/[A-Za-z0-9_-]+\/review$/, ['POST']],
  [/^\/local-workbench\/(?:mail|skills|voice)$/, ['GET']],
  [/^\/local-workbench\/(?:diagnostics|skills|mail\/(?:draft|import))$/, ['POST']],
  [/^\/local-workbench\/diagnostics\/[0-9a-f-]{36}$/, ['GET']],
  [/^\/local-workbench\/diagnostics\/[0-9a-f-]{36}\/cancel$/, ['POST']],
  [/^\/local-workbench\/mail\/[0-9a-f-]{36}$/, ['PATCH']],
  [/^\/local-workbench\/mail\/[0-9a-f-]{36}\/archive$/, ['POST']],
  [/^\/local-workbench\/mail\/[0-9a-f-]{36}\/export$/, ['GET']],
  [/^\/local-workbench\/skills\/[0-9a-f-]{36}\/(?:reuse|revoke)$/, ['POST']],
  [/^\/local-workbench\/voice\/[A-Za-z0-9_-]+\/(?:resume|pause)$/, ['POST']],
  [/^\/personal-os\/(?:briefing|graph|memory)$/, ['GET']],
  [/^\/personal-os\/(?:memory|check-in)$/, ['POST']],
  [/^\/personal-os\/memory\/[0-9a-f-]{36}\/remove$/, ['POST']],
  [/^\/todos\/[A-Za-z0-9_-]+\/deadline$/, ['PATCH']],
  [/^\/creator\/(?:local-sound|local-music|local-model|audio)$/, ['POST']],
  [/^\/autonomy\/permissions$/, ['GET']],
  [/^\/autonomy\/permissions\/revoke-all$/, ['POST']],
  [/^\/agents\/(?:outcome-review|summary)$/, ['GET']],
  [/^\/agents$/, ['GET']],
  [/^\/agents\/(?:collaborate|evaluate|optimize|dispatch|mailbox)$/, ['POST']],
  [/^\/agents\/mailbox\/(?:planner_agent|research_agent|code_agent)$/, ['GET']],
  [/^\/agents\/mailbox\/(?:planner_agent|research_agent|code_agent)\/[0-9a-f-]{36}\/acknowledge$/, ['POST']],
  [/^\/security\/preflight$/, ['POST']],
  [/^\/personal-budget$/, ['GET', 'POST']],
  [/^\/personal-budget\/[A-Za-z0-9_-]+\/void$/, ['POST']],
  [/^\/calendar$/, ['GET', 'POST']],
  [/^\/calendar\/[A-Za-z0-9_-]+$/, ['PATCH']],
  [/^\/calendar\/[A-Za-z0-9_-]+\/cancel$/, ['POST']],
  [/^\/knowledge\/documents$/, ['POST']],
  [/^\/personal-library(?:\/search)?$/, ['GET']],
  [/^\/personal-library\/[A-Za-z0-9_-]+$/, ['GET', 'PATCH']],
  [/^\/security\/audit\/summary$/, ['GET']],
  [/^\/system\/learning\/(?:registry|patterns|recommendation|guidance|policy|failure-guard|status)$/, ['GET']],
  [/^\/system\/learning\/(?:skills|knowledge)$/, ['POST']],
  [/^\/system\/learning\/knowledge\/reviewed$/, ['GET']],
  [/^\/system\/learning\/knowledge\/[A-Za-z0-9_-]+\/review$/, ['POST']],
  [/^\/research-library\/(?:trends|graph)$/, ['GET']],
  [/^\/todos$/, ['GET', 'POST']],
  [/^\/todos\/[A-Za-z0-9_-]+\/progress$/, ['PATCH']],
  [/^\/todos\/[A-Za-z0-9_-]+\/resolve-blocker$/, ['POST']],
  [/^\/personal-preferences$/, ['PUT']],
  [/^\/personal-preferences\/task-priority$/, ['GET']],
  [/^\/personal-preferences\/personal_task_default_priority$/, ['DELETE']],
  [/^\/reminders$/, ['GET', 'POST']],
  [/^\/reminders\/check-due$/, ['POST']],
  [/^\/reminders\/[A-Za-z0-9_-]+\/cancel$/, ['POST']],
  [/^\/notifications$/, ['GET']],
  [/^\/notifications\/read-all$/, ['POST']],
  [/^\/notifications\/[A-Za-z0-9_-]+\/read$/, ['POST']],
];

function isApiRequest(pathname, method) {
  const first = pathname.split('/').filter(Boolean)[0] || '';
  return API_ROOTS.has(first) || LOCAL_PATHS.some(([pattern, methods]) => methods.includes(method) && pattern.test(pathname));
}

function createApiProxyHandler(apiPort) {
  return function proxyApiRequest(req, res) {
    const url = new URL(req.url || '/', 'http://127.0.0.1');
    if (!isApiRequest(url.pathname, req.method || 'GET')) return false;

    const upstream = http.request({
      host: '127.0.0.1',
      port: apiPort,
      method: req.method,
      path: url.pathname + url.search,
      headers: { ...req.headers, host: '127.0.0.1:' + apiPort },
    }, response => {
      res.writeHead(response.statusCode || 502, response.headers);
      response.pipe(res);
    });

    upstream.on('error', () => {
      if (!res.headersSent) res.writeHead(502, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ detail: 'Lumira service unavailable.' }));
    });

    req.pipe(upstream);
    return true;
  };
}

module.exports = { API_ROOTS, isApiRequest, createApiProxyHandler };
