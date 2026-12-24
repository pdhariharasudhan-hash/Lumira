'use strict';

const assert = require('node:assert/strict');
const http = require('node:http');
const { test } = require('node:test');
const { createApiProxyHandler } = require('./electron-api-proxy.cjs');

function listen(server) {
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      server.off('error', reject);
      resolve(server.address().port);
    });
  });
}

function close(server) {
  return new Promise(resolve => server.close(() => resolve()));
}

function request(port, path, method = 'GET', body = '') {
  return new Promise((resolve, reject) => {
    const req = http.request({
      host: '127.0.0.1',
      port,
      path,
      method,
      headers: body ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) } : {},
    }, res => {
      const chunks = [];
      res.on('data', chunk => chunks.push(chunk));
      res.on('end', () => resolve({
        status: res.statusCode,
        body: Buffer.concat(chunks).toString('utf8'),
      }));
    });
    req.on('error', reject);
    req.end(body);
  });
}

test('Electron proxy forwards AI settings GET requests and query strings', async () => {
  let received;
  const backend = http.createServer((req, res) => {
    received = { method: req.method, url: req.url, host: req.headers.host };
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ success: true, mode: 'offline', cloud_enabled: false }));
  });
  const backendPort = await listen(backend);
  const proxy = http.createServer((req, res) => {
    if (!createApiProxyHandler(backendPort)(req, res)) {
      res.writeHead(404);
      res.end();
    }
  });
  const proxyPort = await listen(proxy);

  try {
    const response = await request(proxyPort, '/ai-mode?source=settings');
    assert.equal(response.status, 200);
    assert.deepEqual(JSON.parse(response.body), {
      success: true, mode: 'offline', cloud_enabled: false,
    });
    assert.deepEqual(received, {
      method: 'GET',
      url: '/ai-mode?source=settings',
      host: '127.0.0.1:' + backendPort,
    });
  } finally {
    await close(proxy);
    await close(backend);
  }
});

test('Electron proxy forwards cloud-permission POST bodies unchanged', async () => {
  let receivedBody = '';
  const backend = http.createServer((req, res) => {
    req.setEncoding('utf8');
    req.on('data', chunk => { receivedBody += chunk; });
    req.on('end', () => {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(receivedBody);
    });
  });
  const backendPort = await listen(backend);
  const proxy = http.createServer((req, res) => {
    if (!createApiProxyHandler(backendPort)(req, res)) {
      res.writeHead(404);
      res.end();
    }
  });
  const proxyPort = await listen(proxy);
  const payload = JSON.stringify({ cloud_enabled: true });

  try {
    const response = await request(proxyPort, '/ai-mode/cloud', 'PUT', payload);
    assert.equal(response.status, 200);
    assert.equal(receivedBody, payload);
    assert.equal(response.body, payload);
  } finally {
    await close(proxy);
    await close(backend);
  }
});

test('Electron proxy returns a bounded 502 response when the backend is unavailable', async () => {
  const backend = http.createServer();
  const backendPort = await listen(backend);
  await close(backend);

  const proxy = http.createServer((req, res) => {
    if (!createApiProxyHandler(backendPort)(req, res)) {
      res.writeHead(404);
      res.end();
    }
  });
  const proxyPort = await listen(proxy);

  try {
    const response = await request(proxyPort, '/ai-mode');
    assert.equal(response.status, 502);
    assert.deepEqual(JSON.parse(response.body), { detail: 'Lumira service unavailable.' });
  } finally {
    await close(proxy);
  }
});


test('Electron proxy forwards AI settings, personality, vision and ops namespaces', async () => {
  const requests = [];
  const backend = http.createServer((req, res) => {
    let body = '';
    req.setEncoding('utf8');
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      requests.push([req.method, req.url]);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ success: true, ollama: { reachable: true }, installed_models: ['qwen2.5:1.5b'] }));
    });
  });
  const backendPort = await listen(backend);
  const proxy = http.createServer((req, res) => {
    if (!createApiProxyHandler(backendPort)(req, res)) {
      res.writeHead(404);
      res.end();
    }
  });
  const proxyPort = await listen(proxy);
  try {
    const cases = [
      ['GET', '/ai-settings/status'],
      ['POST', '/ai-settings/select'],
      ['POST', '/ai-settings/clear'],
      ['POST', '/ai-settings/test'],
      ['GET', '/personality'],
      ['PUT', '/personality'],
      ['GET', '/vision/status'],
      ['POST', '/vision/analyze'],
      ['GET', '/background-tasks?limit=50'],
      ['POST', '/background-tasks'],
      ['GET', '/development/status'],
      ['POST', '/development/local-worker/start'],
      ['GET', '/data/backup'],
      ['POST', '/data/restore'],
      ['POST', '/device-profiles'],
      ['GET', '/market/watchlist'],
      // Namespaces the desktop client calls; missing roots previously
      // returned index.html and panels rendered empty state.
      ['GET', '/agents'],
      ['GET', '/agents/mailbox/planner_agent'],
      ['POST', '/agents/mailbox/planner_agent/00000000-0000-0000-0000-000000000000/acknowledge'],
      ['GET', '/calendar'],
      ['POST', '/calendar'],
      ['GET', '/command-center/memory'],
      ['POST', '/creator/create'],
      ['POST', '/creator/video'],
      // creator/audio and local-* were already scoped; create/video were not.
      ['POST', '/creator/audio'],
      ['GET', '/desktop-tools/companion'],
      ['POST', '/knowledge/documents/generate'],
      ['POST', '/local-operations/agent-plan'],
      ['POST', '/local-voice-device/sessions'],
      ['GET', '/local-workbench/mail'],
      ['GET', '/milestone-studio/checkpoints'],
      ['GET', '/notifications'],
      ['GET', '/personal-budget'],
      ['GET', '/personal-library'],
      ['GET', '/personal-os/memory'],
      ['PUT', '/personal-preferences'],
      ['GET', '/project-workshop/components'],
      ['GET', '/reminders'],
      ['GET', '/research-library/trends'],
      ['GET', '/revision-builder/00000000-0000-0000-0000-000000000000/preview'],
      ['GET', '/security/audit/summary'],
      ['POST', '/study-grid/inspect'],
      ['GET', '/system/learning/status'],
      ['GET', '/todos'],
      // Scoped v9 paths that were missing from LOCAL_PATHS.
      ['POST', '/v9-creation/drawing'],
      ['POST', '/v9-creation/import'],
    ];
    for (const [method, path] of cases) {
      const response = await request(proxyPort, path, method, method === 'GET' ? '' : '{}');
      assert.equal(response.status, 200, `${method} ${path}`);
    }
    assert.deepEqual(requests, cases);
    // Unknown first segments must still fall through to the UI server.
    assert.equal((await request(proxyPort, '/totally-unknown-namespace/x')).status, 404);
  } finally {
    await close(proxy);
    await close(backend);
  }
});

test('shared proxy forwards scoped local capability requests and rejects unlisted methods', async () => {
  const requests = [];
  const backend = http.createServer((req, res) => {
    let body = '';
    req.setEncoding('utf8');
    req.on('data', chunk => {body += chunk;});
    req.on('end', () => {
      requests.push([req.method, req.url, body]);
      res.writeHead(200, {'Content-Type': 'application/json'});
      res.end(JSON.stringify({success: true}));
    });
  });
  const backendPort = await listen(backend);
  const proxy = http.createServer((req, res) => {
    if (!createApiProxyHandler(backendPort)(req, res)) {
      res.writeHead(404);
      res.end();
    }
  });
  const proxyPort = await listen(proxy);
  try {
    const allowed = [
      ['GET', '/calendar?start_at=2026-12-15T00%3A00Z&end_at=2026-12-16T00%3A00Z', ''],
      ['POST', '/calendar', '{"title":"study"}'],
      ['PATCH', '/calendar/event-1', '{"title":"updated"}'],
      ['POST', '/calendar/event-1/cancel', ''],
      ['POST', '/knowledge/documents', 'sample input'],
      ['GET', '/personal-library/search?item_type=document&q=study', ''],
      ['PATCH', '/personal-library/doc-1', '{"title":"Updated"}'],
      ['GET', '/security/audit/summary?limit=50', ''],
      ['GET', '/system/learning/registry', ''],
      ['POST', '/system/learning/knowledge/id-1/review', '{"approved":true}'],
      ['GET', '/system/learning/knowledge/reviewed?q=study', ''],
      ['GET', '/research-library/graph', ''],
      ['POST', '/todos', '{"title":"study"}'],
      ['PUT', '/personal-preferences', '{"key":"personal_task_default_priority","value":"medium"}'],
      ['POST', '/reminders/check-due', ''],
      ['POST', '/notifications/n1/read', ''],
      ['POST', '/agents/mailbox', '{"messages":[]}'],
      ['GET', '/agents/mailbox/research_agent?limit=50', ''],
      ['POST', '/agents/mailbox/research_agent/12345678-1234-1234-1234-123456789abc/acknowledge', ''],
      ['POST', '/agents/collaborate', '{"tasks":[]}'],
    ];
    for (const [method, path, body] of allowed) assert.equal((await request(proxyPort, path, method, body)).status, 200);
    assert.deepEqual(requests, allowed);
    for (const [method, path] of [['POST','/security/audit/summary'], ['GET','/system/unlisted'], ['POST','/knowledge/unlisted'], ['GET','/reminders/check-due'], ['DELETE','/calendar/event-1'], ['DELETE','/agents/mailbox'], ['GET','/agents/mailbox/unknown'], ['POST','/agents/unlisted']]) {
      assert.equal((await request(proxyPort, path, method)).status, 404);
    }
    assert.equal(requests.length, allowed.length);
  } finally {
    await close(proxy);
    await close(backend);
  }
});
