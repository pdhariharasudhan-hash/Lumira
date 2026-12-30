'use strict';
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { spawn, execFile } = require('node:child_process');

function readModels() {
  return new Promise(resolve => {
    let settled = false;
    const finish = value => { if (!settled) { settled = true; resolve(value); } };
    const req = http.get({ hostname: '127.0.0.1', port: 11434, path: '/api/tags', timeout: 1500 }, res => {
      let body = '';
      res.setEncoding('utf8');
      res.on('data', chunk => {
        body += chunk;
        if (body.length > 1000000) { finish(null); res.destroy(); }
      });
      res.on('error', () => finish(null));
      res.on('end', () => {
        try {
          const data = JSON.parse(body);
          finish(res.statusCode === 200 && Array.isArray(data.models)
            ? data.models.map(item => item?.name).filter(name => typeof name === 'string') : null);
        } catch { finish(null); }
      });
    });
    req.on('error', () => finish(null));
    req.on('timeout', () => { finish(null); req.destroy(); });
  });
}

function findExecutable(env, platform = process.platform) {
  // Only a known installed executable; never a shell command or automatic download.
  const candidates = [
    env.LUMIRA_OLLAMA_EXECUTABLE,
    env.LOCALAPPDATA && path.join(env.LOCALAPPDATA, 'Programs', 'Ollama', 'ollama.exe'),
    env.ProgramFiles && path.join(env.ProgramFiles, 'Ollama', 'ollama.exe'),
  ];
  const pathValue = env.PATH || env.Path || '';
  const separator = platform === 'win32' ? ';' : path.delimiter;
  for (const directory of String(pathValue).split(separator).filter(Boolean)) {
    candidates.push(path.join(directory, platform === 'win32' ? 'ollama.exe' : 'ollama'));
  }
  return candidates.find(candidate =>
    typeof candidate === 'string' && path.isAbsolute(candidate) && fs.existsSync(candidate)
  ) || null;
}

let inFlight = null;
let ownedProcess = null;
let shutdownInFlight = null;

function isChildRunning(child) {
  return !!child && child.__lumiraExited !== true &&
    child.exitCode == null && child.signalCode == null;
}

function markChildExited(child) {
  child.__lumiraExited = true;
  if (ownedProcess === child) ownedProcess = null;
}

function readyResult(models, model) {
  const available = models.includes(model) || models.includes(model + ':latest');
  return {
    state: available ? 'ready' : 'model_missing',
    model,
    managed: isChildRunning(ownedProcess),
  };
}

async function ensureOllama(options = {}) {
  if (inFlight) return inFlight;
  inFlight = start(options);
  try { return await inFlight; } finally { inFlight = null; }
}

async function start({
  env = process.env,
  platform = process.platform,
  probe = readModels,
  locate = findExecutable,
  launch = spawn,
  sleep = ms => new Promise(resolve => setTimeout(resolve, ms)),
  maxAttempts = 60,
  pollIntervalMs = 500,
  model: requestedModel,
  log = () => {},
  terminateTree,
  waitForExit,
} = {}) {
  if (['0', 'false', 'no'].includes(String(env.LUMIRA_OLLAMA_AUTOSTART || '').trim().toLowerCase())) {
    return { state: 'disabled', managed: false };
  }

  const base = (env.LUMIRA_OLLAMA_BASE_URL || 'http://127.0.0.1:11434/v1').replace(/\/$/, '');
  if (!['http://127.0.0.1:11434/v1', 'http://localhost:11434/v1'].includes(base)) {
    return { state: 'custom_endpoint', managed: false };
  }

  const model = requestedModel || env.LUMIRA_OLLAMA_CHAT_MODEL ||
    env.LUMIRA_OLLAMA_MODEL || 'qwen2.5-coder:3b';

  const safeProbe = async () => {
    try { return await probe(); } catch { return null; }
  };

  // Reuse an existing Ollama service, but never claim ownership of a process
  // that Lumira did not start.
  const existing = await safeProbe();
  if (existing !== null) return readyResult(existing, model);
  if (platform !== 'win32') return { state: 'unsupported_platform', managed: false };

  const executable = locate(env, platform);
  if (!executable) return { state: 'not_installed', managed: false };

  let child;
  let failed = false;
  try {
    child = launch(executable, ['serve'], {
      env: { ...env, OLLAMA_HOST: '127.0.0.1:11434' },
      windowsHide: true,
      detached: false,
      stdio: 'ignore',
      shell: false,
    });
    if (!child || typeof child.once !== 'function') {
      return { state: 'launch_failed', managed: false };
    }
    ownedProcess = child;
    child.once('error', () => {
      failed = true;
      markChildExited(child);
    });
    child.once('exit', () => markChildExited(child));
    log('Started Lumira-owned local Ollama server');
  } catch {
    return { state: 'launch_failed', managed: false };
  }

  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    await sleep(pollIntervalMs);
    const models = await safeProbe();
    if (models !== null) return readyResult(models, model);
    if (failed || !isChildRunning(child)) {
      return { state: 'launch_failed', managed: false };
    }
  }

  // Do not leave an unresponsive Lumira-owned provider running after a
  // bounded startup failure.
  const cleanup = await shutdownOllama({ platform, terminateTree, waitForExit, log });
  return { state: 'startup_timeout', managed: false, cleanup: cleanup.state };
}

function terminateOwnedTree(child, platform) {
  if (!isChildRunning(child)) return Promise.resolve(true);

  if (platform === 'win32' && Number.isInteger(child.pid) && child.pid > 0) {
    return new Promise(resolve => {
      execFile('taskkill', ['/PID', String(child.pid), '/T', '/F'], {
        windowsHide: true,
        timeout: 5000,
      }, error => {
        if (!error) { resolve(true); return; }
        // A direct child kill is a fallback only for the process Lumira spawned.
        try { resolve(child.kill()); } catch { resolve(false); }
      });
    });
  }

  try { return Promise.resolve(child.kill('SIGTERM')); }
  catch { return Promise.resolve(false); }
}

function waitForChildExit(child, timeoutMs = 5000) {
  if (!isChildRunning(child)) return Promise.resolve(true);
  return new Promise(resolve => {
    let settled = false;
    const finish = value => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      child.removeListener('exit', onExit);
      resolve(value);
    };
    const onExit = () => finish(true);
    const timer = setTimeout(() => finish(!isChildRunning(child)), timeoutMs);
    child.once('exit', onExit);
  });
}

async function shutdownOllama({
  platform = process.platform,
  terminateTree = terminateOwnedTree,
  waitForExit = waitForChildExit,
  timeoutMs = 5000,
  log = () => {},
} = {}) {
  if (shutdownInFlight) return shutdownInFlight;

  const child = ownedProcess;
  if (!child) return { state: 'not_owned', stopped: false };
  if (!isChildRunning(child)) {
    markChildExited(child);
    return { state: 'already_stopped', stopped: true };
  }

  shutdownInFlight = (async () => {
    try {
      await terminateTree(child, platform);
      const stopped = await waitForExit(child, timeoutMs);
      if (stopped || !isChildRunning(child)) {
        markChildExited(child);
        log('Stopped Lumira-owned local Ollama server');
        return { state: 'stopped', stopped: true };
      }
      log('Lumira-owned local Ollama server did not exit before shutdown timeout');
      return { state: 'stop_timeout', stopped: false };
    } catch {
      return { state: 'stop_failed', stopped: false };
    }
  })();

  try { return await shutdownInFlight; }
  finally { shutdownInFlight = null; }
}

function ownedStatus() {
  return isChildRunning(ownedProcess)
    ? { running: true, pid: ownedProcess.pid ?? null }
    : { running: false, pid: null };
}

module.exports = { ensureOllama, readModels, shutdownOllama, ownedStatus };
