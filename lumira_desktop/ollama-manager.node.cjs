'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createOllamaManager } = require('./ollama-manager.cjs');

function fixture(overrides = {}) {
  const calls = { ensure: [], shutdown: [] };
  const state = {
    owned: { running: false, pid: null },
    tags: null,       // null = API unreachable
    loaded: [],
    ensureResult: { state: 'ready', managed: true },
    shutdownResult: { state: 'stopped', stopped: true },
  };
  const manager = createOllamaManager({
    statePath: overrides.statePath || null,
    env: {},
    probeTags: async () => state.tags,
    probeLoaded: async () => state.tags === null ? null : state.loaded,
    ownedStatus: () => state.owned,
    ensure: async opts => { calls.ensure.push(opts); return state.ensureResult; },
    shutdown: async opts => { calls.shutdown.push(opts); return state.shutdownResult; },
    freemem: () => 4 * 1024 * 1024 * 1024,
    totalmem: () => 16 * 1024 * 1024 * 1024,
    monitorIntervalMs: 60 * 60 * 1000,
    log: () => {},
    ...overrides.managerOptions,
  });
  return { manager, calls, state };
}

test('auto mode starts Ollama when the API is unreachable', async () => {
  const f = fixture();
  const launch = await f.manager.autoEnsure();
  assert.equal(launch.state, 'ready');
  assert.equal(f.calls.ensure.length, 1);

  f.state.tags = ['qwen2.5:1.5b'];
  f.state.owned = { running: true, pid: 1234 };
  const status = await f.manager.refresh();
  assert.equal(status.mode, 'auto');
  assert.equal(status.service, 'running');
  assert.equal(status.ownership, 'lumira');
  assert.equal(status.api, 'connected');
  assert.equal(status.managed, true);
  assert.equal(status.pid, 1234);
  f.manager.dispose();
});

test('autoEnsure does not start Ollama in manual or off mode', async () => {
  for (const mode of ['manual', 'off']) {
    const f = fixture();
    await f.manager.setMode(mode);
    const result = await f.manager.autoEnsure();
    assert.equal(result.state, mode === 'off' ? 'disabled' : 'manual');
    assert.equal(f.calls.ensure.length, 0);
    f.manager.dispose();
  }
});

test('manual mode allows explicit start and blocks the auto monitor', async () => {
  const f = fixture();
  await f.manager.setMode('manual');
  const started = await f.manager.start();
  assert.equal(started.success, true);
  assert.equal(f.calls.ensure.length, 1);

  // tick() must never auto-start outside auto mode.
  f.state.tags = null;
  f.state.owned = { running: false, pid: null };
  await f.manager.tick();
  assert.equal(f.calls.ensure.length, 1);
  f.manager.dispose();
});

test('off mode disables inference, refuses start, and stops only owned processes', async () => {
  const owned = fixture();
  owned.state.tags = ['qwen2.5:1.5b'];
  owned.state.owned = { running: true, pid: 99 };
  await owned.manager.setMode('off');
  assert.equal(owned.calls.shutdown.length, 1);
  const refused = await owned.manager.start();
  assert.equal(refused.success, false);
  assert.equal(refused.code, 'disabled');
  owned.manager.dispose();

  // External service must survive off mode untouched.
  const external = fixture();
  external.state.tags = ['qwen2.5:1.5b'];
  external.state.owned = { running: false, pid: null };
  await external.manager.setMode('off');
  assert.equal(external.calls.shutdown.length, 0);
  const status = await external.manager.refresh();
  assert.equal(status.ownership, 'external');
  assert.equal(status.api, 'connected');
  external.manager.dispose();
});

test('status reports real service, ownership, models, RAM and errors', async () => {
  const f = fixture();
  f.state.tags = ['qwen2.5:1.5b', 'moondream:latest'];
  f.state.loaded = ['qwen2.5:1.5b'];
  f.state.owned = { running: true, pid: 77 };
  const status = await f.manager.refresh();
  assert.equal(status.service, 'running');
  assert.equal(status.api, 'connected');
  assert.equal(status.selected_model, 'qwen2.5-coder:3b');
  assert.deepEqual(status.installed_models, ['qwen2.5:1.5b', 'moondream:latest']);
  assert.deepEqual(status.loaded_models, ['qwen2.5:1.5b']);
  assert.equal(status.ram_available_mb, 4096);
  assert.equal(status.ram_total_mb, 16384);
  assert.equal(status.last_error, null);
  f.manager.dispose();
});

test('connection failure is visible with a real error and failed service', async () => {
  const thrown = fixture({
    managerOptions: {
      ensure: async () => { throw new Error('spawn ollama.exe ENOENT'); },
    },
  });
  await thrown.manager.autoEnsure();
  const thrownStatus = await thrown.manager.refresh();
  assert.equal(thrownStatus.last_error, 'spawn ollama.exe ENOENT');
  thrown.manager.dispose();

  const g = fixture();
  g.state.ensureResult = { state: 'launch_failed' };
  await g.manager.autoEnsure();
  const status = await g.manager.refresh();
  assert.equal(status.api, 'disconnected');
  assert.equal(status.service, 'failed');
  assert.equal(status.last_error, 'Ollama launch failed');
  g.manager.dispose();
});

test('external Ollama is never stopped by manual stop', async () => {
  const f = fixture();
  f.state.tags = ['qwen2.5:1.5b'];
  f.state.owned = { running: false, pid: null };
  const result = await f.manager.stop({ confirmed: true });
  assert.equal(result.success, false);
  assert.equal(result.code, 'external_service');
  assert.equal(f.calls.shutdown.length, 0);
  f.manager.dispose();
});

test('stop requires confirmation', async () => {
  const f = fixture();
  f.state.owned = { running: true, pid: 5 };
  const result = await f.manager.stop({});
  assert.equal(result.success, false);
  assert.equal(result.code, 'confirmation_required');
  assert.equal(f.calls.shutdown.length, 0);
  f.manager.dispose();
});

test('restart stops the owned process and starts again', async () => {
  const f = fixture();
  f.state.owned = { running: true, pid: 5 };
  const result = await f.manager.restart({ confirmed: true });
  assert.equal(result.success, true);
  assert.equal(f.calls.shutdown.length, 1);
  assert.equal(f.calls.ensure.length, 1);
  f.manager.dispose();
});

test('control mode persists across manager restarts', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ollama-manager-'));
  const statePath = path.join(dir, 'ollama-manager.json');
  const first = fixture({ statePath });
  return first.manager.setMode('manual').then(async () => {
    first.manager.dispose();
    const second = fixture({ statePath });
    assert.equal(second.manager.mode(), 'manual');
    const status = await second.manager.refresh();
    assert.equal(status.mode, 'manual');
    second.manager.dispose();
    fs.rmSync(dir, { recursive: true, force: true });
  });
});
