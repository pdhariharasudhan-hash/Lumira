'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const { ensureOllama, shutdownOllama } = require('./ollama-runtime.cjs');

function fixture(overrides = {}) {
  const calls = [];
  const child = new EventEmitter();
  child.exitCode = null;
  child.signalCode = null;
  child.pid = 43210;
  child.kill = () => {
    child.exitCode = 0;
    child.emit('exit', 0, null);
    return true;
  };
  return {
    calls,
    child,
    options: {
      env: {},
      platform: 'win32',
      probe: async () => null,
      locate: () => 'C:\\Program Files\\Ollama\\ollama.exe',
      launch: (...args) => { calls.push(args); return child; },
      sleep: async () => {},
      maxAttempts: 3,
      pollIntervalMs: 1,
      ...overrides,
    },
  };
}

test('reuses running Ollama and confirms configured model without claiming ownership', async () => {
  const f = fixture({ probe: async () => ['qwen2.5-coder:3b'] });
  assert.deepEqual(await ensureOllama(f.options), {
    state: 'ready', model: 'qwen2.5-coder:3b', managed: false,
  });
  assert.equal(f.calls.length, 0);
  assert.deepEqual(await shutdownOllama(), { state: 'not_owned', stopped: false });
});

test('starts installed Ollama once, waits for readiness, and retains the child handle', async () => {
  let probes = 0;
  const f = fixture({
    probe: async () => ++probes >= 3 ? ['qwen2.5-coder:3b'] : null,
  });
  const results = await Promise.all([
    ensureOllama(f.options),
    ensureOllama(f.options),
  ]);

  assert.ok(results.every(result => result.state === 'ready' && result.managed === true));
  assert.equal(f.calls.length, 1);
  assert.deepEqual(f.calls[0][1], ['serve']);
  assert.equal(f.calls[0][2].env.OLLAMA_HOST, '127.0.0.1:11434');
  assert.equal(f.calls[0][2].shell, false);
  assert.equal(f.calls[0][2].detached, false);
  assert.equal(f.child.unref, undefined);

  const terminated = [];
  const stopped = await shutdownOllama({
    platform: 'win32',
    terminateTree: async child => { terminated.push(child.pid); },
    waitForExit: async child => {
      child.exitCode = 0;
      child.emit('exit', 0, null);
      return true;
    },
  });
  assert.deepEqual(terminated, [43210]);
  assert.deepEqual(stopped, { state: 'stopped', stopped: true });
  assert.deepEqual(await shutdownOllama(), { state: 'not_owned', stopped: false });
});

test('reports a missing model without downloading, restarting, or claiming an external process', async () => {
  const f = fixture({ probe: async () => ['moondream:latest'] });
  assert.deepEqual(await ensureOllama(f.options), {
    state: 'model_missing', model: 'qwen2.5-coder:3b', managed: false,
  });
  assert.equal(f.calls.length, 0);
  assert.deepEqual(await shutdownOllama(), { state: 'not_owned', stopped: false });
});

test('respects explicit auto-start opt-out and custom endpoints', async () => {
  for (const [env, state] of [
    [{ LUMIRA_OLLAMA_AUTOSTART: 'false' }, 'disabled'],
    [{ LUMIRA_OLLAMA_BASE_URL: 'http://127.0.0.1:12345/v1' }, 'custom_endpoint'],
  ]) {
    const f = fixture({
      env,
      probe: async () => { throw Error('unexpected probe'); },
    });
    const result = await ensureOllama(f.options);
    assert.equal(result.state, state);
    assert.equal(result.managed, false);
    assert.equal(f.calls.length, 0);
  }
});

test('handles missing installation and cleans up a provider that never becomes ready', async () => {
  const missing = fixture({ locate: () => null });
  assert.deepEqual(await ensureOllama(missing.options), {
    state: 'not_installed', managed: false,
  });

  const timed = fixture({
    terminateTree: async child => { timed.calls.push(['terminate', child.pid]); },
    waitForExit: async child => {
      child.exitCode = 0;
      child.emit('exit', 0, null);
      return true;
    },
  });
  const result = await ensureOllama(timed.options);
  assert.deepEqual(result, {
    state: 'startup_timeout', managed: false, cleanup: 'stopped',
  });
  assert.equal(timed.calls.filter(call => call[0] === 'terminate').length, 1);
});

test('handles process launch failure without crashing Lumira', async () => {
  const f = fixture({ launch: () => { throw Error('launch failed'); } });
  assert.deepEqual(await ensureOllama(f.options), {
    state: 'launch_failed', managed: false,
  });
  assert.deepEqual(await shutdownOllama(), { state: 'not_owned', stopped: false });
});

test('does not claim ownership or stop an Ollama service started outside Lumira', async () => {
  const f = fixture({ probe: async () => ['qwen2.5-coder:3b'] });
  const result = await ensureOllama(f.options);
  assert.equal(result.managed, false);

  let terminateCalls = 0;
  const stopped = await shutdownOllama({
    terminateTree: async () => { terminateCalls += 1; },
    waitForExit: async () => true,
  });
  assert.equal(stopped.state, 'not_owned');
  assert.equal(terminateCalls, 0);
});
