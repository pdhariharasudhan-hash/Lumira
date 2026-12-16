'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const { ensureOllama } = require('./ollama-runtime.cjs');

function fixture(overrides = {}) {
  const calls = [];
  const child = new EventEmitter();
  child.unref = () => {};
  return { calls, child, options: { env: {}, platform: 'win32', probe: async () => null,
    locate: () => 'C:\\Program Files\\Ollama\\ollama.exe',
    launch: (...args) => { calls.push(args); return child; },
    sleep: async () => {}, maxAttempts: 3, ...overrides } };
}

test('reuses running Ollama and confirms configured model', async () => {
  const f = fixture({probe: async () => ['qwen2.5-coder:3b']});
  assert.deepEqual(await ensureOllama(f.options), {state:'ready',model:'qwen2.5-coder:3b'});
  assert.equal(f.calls.length, 0);
});

test('starts installed Ollama on loopback once and waits for readiness', async () => {
  let n = 0;
  const f = fixture({probe: async () => ++n >= 3 ? ['qwen2.5-coder:3b'] : null});
  const results = await Promise.all([ensureOllama(f.options), ensureOllama(f.options)]);
  assert.ok(results.every(result => result.state === 'ready'));
  assert.equal(f.calls.length, 1);
  assert.deepEqual(f.calls[0][1], ['serve']);
  assert.equal(f.calls[0][2].env.OLLAMA_HOST, '127.0.0.1:11434');
  assert.equal(f.calls[0][2].shell, false);
});

test('reports missing model without downloading or restarting', async () => {
  const f = fixture({probe: async () => ['moondream:latest']});
  assert.equal((await ensureOllama(f.options)).state,'model_missing');
  assert.equal(f.calls.length,0);
});

test('respects opt-out and custom endpoint', async () => {
  for (const [env,state] of [[{LUMIRA_OLLAMA_AUTOSTART:'false'},'disabled'],
    [{LUMIRA_OLLAMA_BASE_URL:'http://127.0.0.1:12345/v1'},'custom_endpoint']]) {
    const f = fixture({env, probe: async () => {throw Error('unexpected probe');}});
    assert.equal((await ensureOllama(f.options)).state,state);
    assert.equal(f.calls.length,0);
  }
});

test('handles missing installation and bounded startup timeout', async () => {
  const missing = fixture({locate: () => null});
  assert.equal((await ensureOllama(missing.options)).state,'not_installed');
  const timed = fixture();
  assert.equal((await ensureOllama(timed.options)).state,'startup_timeout');
  assert.equal(timed.calls.length,1);
});

test('handles process launch failure without crashing Lumira', async () => {
  const f = fixture({launch: () => {throw Error('launch failed');}});
  assert.equal((await ensureOllama(f.options)).state,'launch_failed');
});
