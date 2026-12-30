'use strict';
// Unified Ollama service manager.
//
// Single authoritative state for automatic and manual Ollama control.
// Process ownership stays in ollama-runtime.cjs (this Lumira instance only
// ever stops a child it spawned); this module adds the persisted control
// mode (auto/manual/off), live status snapshots and bounded auto-recovery.
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const MODES = new Set(['auto', 'manual', 'off']);
const DEFAULT_MODEL = 'qwen2.5-coder:3b';

function readJsonFile(file) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    return null;
  }
}

function writeJsonFile(file, value) {
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const temporary = file + '.' + process.pid + '.tmp';
    fs.writeFileSync(temporary, JSON.stringify(value, null, 2));
    fs.renameSync(temporary, file);
  } catch {}
}

function readLoadedModels(timeoutMs = 1500) {
  return new Promise(resolve => {
    let settled = false;
    const finish = value => { if (!settled) { settled = true; resolve(value); } };
    const req = http.get({ hostname: '127.0.0.1', port: 11434, path: '/api/ps', timeout: timeoutMs }, res => {
      let body = '';
      res.setEncoding('utf8');
      res.on('data', chunk => {
        body += chunk;
        if (body.length > 500000) { finish(null); res.destroy(); }
      });
      res.on('error', () => finish(null));
      res.on('end', () => {
        try {
          const data = JSON.parse(body);
          finish(res.statusCode === 200 && Array.isArray(data.models)
            ? data.models.map(item => item?.name).filter(name => typeof name === 'string')
            : null);
        } catch { finish(null); }
      });
    });
    req.on('error', () => finish(null));
    req.on('timeout', () => { finish(null); req.destroy(); });
  });
}

function createOllamaManager(options = {}) {
  const runtime = options.runtime || require('./ollama-runtime.cjs');
  const statePath = options.statePath || null;
  const log = options.log || (() => {});
  const env = options.env || process.env;
  const probeTags = options.probeTags || (() => runtime.readModels());
  const probeLoaded = options.probeLoaded || readLoadedModels;
  const ownedStatus = options.ownedStatus || (() => runtime.ownedStatus ? runtime.ownedStatus() : { running: false, pid: null });
  const ensure = options.ensure || ((opts) => runtime.ensureOllama(opts));
  const shutdown = options.shutdown || ((opts) => runtime.shutdownOllama(opts));
  const freemem = options.freemem || (() => os.freemem());
  const totalmem = options.totalmem || (() => os.totalmem());
  const now = options.now || (() => new Date().toISOString());
  const monitorIntervalMs = options.monitorIntervalMs || 15000;

  const persisted = statePath ? readJsonFile(statePath) : null;
  const initialMode = MODES.has(persisted && persisted.mode) ? persisted.mode : 'auto';
  let mode = initialMode;
  let lastError = null;
  let lastResult = null;
  let ensureInFlight = null;
  let monitorTimer = null;
  let stopped = false;

  function selectedModel() {
    return env.LUMIRA_OLLAMA_CHAT_MODEL || env.LUMIRA_OLLAMA_MODEL || DEFAULT_MODEL;
  }

  function persist() {
    if (statePath) writeJsonFile(statePath, { schema_version: 1, mode, updated_at: now() });
  }

  async function probeSafe(probe) {
    try { return await probe(); } catch { return null; }
  }

  function deriveService({ apiConnected, owned, inFlight }) {
    if (inFlight || (owned.running && !apiConnected)) return 'starting';
    if (apiConnected) return 'running';
    if (lastError) return 'failed';
    return 'stopped';
  }

  function deriveOwnership({ apiConnected, owned }) {
    if (owned.running) return 'lumira';
    if (apiConnected) return 'external';
    return 'none';
  }

  async function refresh() {
    const [models, loaded] = await Promise.all([probeSafe(probeTags), probeSafe(probeLoaded)]);
    const apiConnected = models !== null;
    const owned = ownedStatus();
    const inFlight = !!ensureInFlight;
    return {
      mode,
      service: deriveService({ apiConnected, owned, inFlight }),
      ownership: deriveOwnership({ apiConnected, owned }),
      api: apiConnected ? 'connected' : 'disconnected',
      process_running: owned.running || apiConnected,
      pid: owned.running ? owned.pid : null,
      managed: owned.running,
      selected_model: selectedModel(),
      installed_models: Array.isArray(models) ? models : [],
      loaded_models: Array.isArray(loaded) ? loaded : [],
      // Ollama does not expose per-request inference state; loaded models
      // (keep_alive) are the closest truthful signal.
      inference_active: null,
      ram_available_mb: Math.round(freemem() / 1048576),
      ram_total_mb: Math.round(totalmem() / 1048576),
      last_error: lastError,
      last_result: lastResult,
      checked_at: now(),
    };
  }

  async function runEnsure(reason) {
    if (ensureInFlight) return ensureInFlight;
    lastError = null;
    const promise = (async () => {
      try {
        const result = await ensure({ env, log });
        lastResult = { state: result && result.state, at: now(), reason };
        if (result && ['launch_failed', 'startup_timeout', 'not_installed'].includes(result.state)) {
          lastError = 'Ollama ' + result.state.replace(/_/g, ' ');
        }
        return result;
      } catch (error) {
        lastError = String((error && error.message) || error);
        lastResult = { state: 'error', at: now(), reason };
        return { state: 'error', error: lastError };
      } finally {
        ensureInFlight = null;
      }
    })();
    ensureInFlight = promise;
    return promise;
  }

  async function autoEnsure() {
    // Launch path: only auto mode may start Ollama. Manual/off never do.
    if (mode !== 'auto') return { state: mode === 'off' ? 'disabled' : 'manual', managed: false };
    return runEnsure('launch');
  }

  async function setMode(next) {
    if (!MODES.has(next)) return { success: false, code: 'invalid_mode', mode };
    mode = next;
    persist();
    log('Ollama control mode set to ' + mode);
    if (mode === 'auto') {
      const [models] = await Promise.all([probeSafe(probeTags)]);
      if (models === null) await runEnsure('mode_auto');
    } else if (mode === 'off') {
      // Off disables local inference for Lumira-owned servers only; an
      // external Ollama process is never terminated.
      const owned = ownedStatus();
      if (owned.running) {
        const result = await shutdown({ log });
        lastResult = { state: 'shutdown', at: now(), reason: 'mode_off', detail: result && result.state };
      }
    }
    return { success: true, mode };
  }

  async function start() {
    if (mode === 'off') return { success: false, code: 'disabled', detail: 'Ollama is disabled; set control mode to auto or manual first.' };
    const result = await runEnsure('manual_start');
    return { success: true, result: result && result.state, status: await refresh() };
  }

  async function stop({ confirmed } = {}) {
    if (confirmed !== true) {
      return { success: false, code: 'confirmation_required', detail: 'Confirmation is required to stop an active Ollama service.' };
    }
    const [models, owned] = await Promise.all([probeSafe(probeTags), Promise.resolve(ownedStatus())]);
    if (models !== null && !owned.running) {
      return { success: false, code: 'external_service', detail: 'Ollama is running externally; Lumira does not own this process and will not stop it.' };
    }
    if (!owned.running) {
      return { success: true, result: 'already_stopped', status: await refresh() };
    }
    const result = await shutdown({ log });
    lastResult = { state: 'shutdown', at: now(), reason: 'manual_stop', detail: result && result.state };
    if (result && result.state === 'stop_failed') lastError = 'Ollama stop failed';
    return { success: true, result: result && result.state, status: await refresh() };
  }

  async function restart({ confirmed } = {}) {
    if (confirmed !== true) {
      return { success: false, code: 'confirmation_required', detail: 'Confirmation is required to restart an active Ollama service.' };
    }
    if (mode === 'off') {
      return { success: false, code: 'disabled', detail: 'Ollama is disabled; set control mode to auto or manual first.' };
    }
    const owned = ownedStatus();
    if (owned.running) await shutdown({ log });
    const result = await runEnsure('manual_restart');
    return { success: true, result: result && result.state, status: await refresh() };
  }

  async function tick() {
    if (stopped || mode !== 'auto' || ensureInFlight) return;
    const models = await probeSafe(probeTags);
    if (models === null) await runEnsure('auto_recovery');
  }

  function startMonitor() {
    if (monitorTimer) return;
    monitorTimer = setInterval(() => { void tick(); }, monitorIntervalMs);
    if (monitorTimer.unref) monitorTimer.unref();
  }

  function stopMonitor() {
    if (monitorTimer) clearInterval(monitorTimer);
    monitorTimer = null;
  }

  function dispose() {
    stopped = true;
    stopMonitor();
  }

  return {
    mode: () => mode,
    setMode,
    start,
    stop,
    restart,
    autoEnsure,
    refresh,
    tick,
    startMonitor,
    stopMonitor,
    dispose,
    selectedModel,
  };
}

module.exports = { createOllamaManager, readLoadedModels, MODES };
