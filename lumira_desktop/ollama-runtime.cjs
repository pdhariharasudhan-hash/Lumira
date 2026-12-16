'use strict';
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');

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

function findExecutable(env) {
  // Only the known installed Windows executable, never a shell command or download.
  const candidates = [
    env.LOCALAPPDATA && path.join(env.LOCALAPPDATA, 'Programs', 'Ollama', 'ollama.exe'),
    env.ProgramFiles && path.join(env.ProgramFiles, 'Ollama', 'ollama.exe'),
  ];
  return candidates.find(candidate => candidate && path.isAbsolute(candidate) && fs.existsSync(candidate)) || null;
}

let inFlight = null;
async function ensureOllama(options = {}) {
  if (inFlight) return inFlight;
  inFlight = start(options);
  try { return await inFlight; } finally { inFlight = null; }
}

async function start({ env = process.env, platform = process.platform, probe = readModels,
  locate = findExecutable, launch = spawn, sleep = ms => new Promise(resolve => setTimeout(resolve, ms)),
  maxAttempts = 12, log = () => {} } = {}) {
  if (['0', 'false', 'no'].includes(String(env.LUMIRA_OLLAMA_AUTOSTART || '').trim().toLowerCase())) return { state: 'disabled' };
  const base = (env.LUMIRA_OLLAMA_BASE_URL || 'http://127.0.0.1:11434/v1').replace(/\/$/, '');
  if (!['http://127.0.0.1:11434/v1', 'http://localhost:11434/v1'].includes(base)) return { state: 'custom_endpoint' };
  const model = env.LUMIRA_OLLAMA_CHAT_MODEL || env.LUMIRA_OLLAMA_MODEL || 'qwen2.5-coder:3b';
  const ready = models => {
    const available = models.includes(model) || models.includes(model + ':latest');
    return { state: available ? 'ready' : 'model_missing', model };
  };
  const existing = await probe();
  if (existing !== null) return ready(existing);
  if (platform !== 'win32') return { state: 'unsupported_platform' };
  const executable = locate(env);
  if (!executable) return { state: 'not_installed' };
  let child;
  let failed = false;
  try {
    child = launch(executable, ['serve'], {
      env: { ...env, OLLAMA_HOST: '127.0.0.1:11434' },
      windowsHide: true, detached: true, stdio: 'ignore', shell: false,
    });
    child.once('error', () => { failed = true; });
    child.once('exit', () => { failed = true; });
    child.unref();
    log('Requested local Ollama startup');
  } catch { return { state: 'launch_failed' }; }
  for (let i = 0; i < maxAttempts; i++) {
    await sleep(500);
    const models = await probe();
    if (models !== null) return ready(models);
    if (failed) return { state: 'launch_failed' };
  }
  return { state: 'startup_timeout' };
}

module.exports = { ensureOllama, readModels };
