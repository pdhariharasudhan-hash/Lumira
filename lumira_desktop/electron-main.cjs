const { app, BrowserWindow, dialog } = require('electron');
const { spawn, execFile } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');
const { installBackendRuntime, prepareWorkspace } = require('./backend-runtime.cjs');
const { createApiProxyHandler } = require('./electron-api-proxy.cjs');
const { shutdownOllama } = require('./ollama-runtime.cjs');
const { createOllamaManager } = require('./ollama-manager.cjs');

const API_PORT = Number(process.env.LUMIRA_API_PORT || 8000);
const APP_PORT = Number(process.env.LUMIRA_APP_PORT || 5000);
const proxyApiRequest = createApiProxyHandler(API_PORT);
let backend = null;
let ownsBackend = false;
let server = null;
let shuttingDown = false;
let backendRecoveryTimer = null;
let backendRecoveryAttempts = 0;
let shutdownPromise = null;
let allowQuitAfterShutdown = false;
let ollamaManager = null;

const isPackaged = app.isPackaged;
const logDir = app.getPath('userData');
const logFile = path.join(logDir, 'lumira-desktop.log');

function log(message) {
  try {
    fs.mkdirSync(logDir, { recursive: true });
    fs.appendFileSync(logFile, '[' + new Date().toISOString() + '] ' + message + '\n');
  } catch {}
}

function existing(candidates) {
  return candidates.find(candidate => candidate && fs.existsSync(candidate)) || null;
}

function backendWorkspaceRoot() {
  return prepareWorkspace(app.getPath('userData'), message => log(message));
}

function runtimeBackendRoot() {
  if (!isPackaged) return null;
  try {
    return installBackendRuntime({
      userData: app.getPath('userData'),
      bundled: path.join(process.resourcesPath, 'backend'),
      appVersion: app.getVersion(),
      log: message => log(message),
    });
  } catch (error) {
    log('Backend runtime installation failed: ' + (error.message || String(error)));
    return null;
  }
}
function backendRoot() {
  return existing([
    process.env.LUMIRA_PROJECT_ROOT,
    runtimeBackendRoot(),
    isPackaged ? path.join(process.resourcesPath, 'backend') : null,
    'E:\\Hari\\personal_ai_core'
  ]);
}

function pythonExecutable(root) {
  return existing([
    process.env.LUMIRA_PYTHON,
    isPackaged ? path.join(process.resourcesPath, 'python-runtime', 'Scripts', 'python.exe') : null,
    root ? path.join(root, '.venv', 'Scripts', 'python.exe') : null,
    root ? path.join(root, 'venv', 'Scripts', 'python.exe') : null
  ]);
}

const uiRoot = isPackaged
  ? path.join(app.getAppPath(), 'dist')
  : path.join(__dirname, 'dist');

if (!app.requestSingleInstanceLock()) app.quit();
app.on('second-instance', () => {
  const win = BrowserWindow.getAllWindows().find(window => window.isVisible());
  if (win) { if (win.isMinimized()) win.restore(); win.focus(); }
});

function probe(port, route = '/') {
  return new Promise(resolve => {
    const req = http.get({ host: '127.0.0.1', port, path: route, timeout: 1500 }, res => {
      res.resume();
      resolve(res.statusCode >= 200 && res.statusCode < 300);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => { req.destroy(); resolve(false); });
  });
}

async function waitFor(port, route, timeout = 45000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    if (await probe(port, route)) return true;
    await new Promise(resolve => setTimeout(resolve, 400));
  }
  return false;
}

async function ensureBackend() {
  if (await probe(API_PORT, '/health')) {
    log('Using existing Lumira backend on port ' + API_PORT);
    return;
  }

  const root = backendRoot();
  const python = pythonExecutable(root);
  if (!root || !fs.existsSync(path.join(root, 'run.py'))) {
    throw new Error('Lumira backend files were not found.');
  }
  if (!python) {
    throw new Error('Lumira Python runtime was not found.');
  }

  const workspace = isPackaged ? backendWorkspaceRoot() : root;
  const backendScript = path.join(root, 'run.py');
  const backendEnv = {
    ...process.env,
    HOST: '127.0.0.1',
    PORT: String(API_PORT),
    RELOAD: 'false',
    PYTHONIOENCODING: 'utf-8',
    PYTHONUTF8: '1',
  };
  if (isPackaged) {
    // The desktop shortcut and installer now receive the same local-provider
    // defaults as the development launcher. Explicit user settings still win.
    backendEnv.LUMIRA_OLLAMA_BASE_URL ||= 'http://127.0.0.1:11434/v1';
    backendEnv.LUMIRA_OLLAMA_SUMMARY_ENABLED ||= 'true';
    backendEnv.LUMIRA_OLLAMA_VISION_ENABLED ||= 'true';
    backendEnv.LUMIRA_OLLAMA_VISION_MODEL ||= 'moondream';
    backendEnv.LUMIRA_WINDOWS_SAPI_TTS_ENABLED ||= 'true';
    backendEnv.LUMIRA_LOCAL_TRANSCRIPTION_ENABLED ||= 'true';
    backendEnv.LUMIRA_LOCAL_TRANSCRIPTION_MODEL ||= 'base';
    backendEnv.LUMIRA_LOCAL_TRANSCRIPTION_COMPUTE_TYPE ||= 'int8';
    // Virtual device simulator: exercises the full device pipeline without
    // hardware. Clearly labelled "simulated"; opt out with =0.
    backendEnv.LUMIRA_DEVICE_SIMULATION_ENABLED ||= 'true';
  }

  log('Starting backend code from ' + root + ' with persistent workspace ' + workspace);
  backend = spawn(python, [backendScript], {
    cwd: workspace,
    windowsHide: true,
    env: backendEnv,
    stdio: ['ignore', 'pipe', 'pipe']
  });
  ownsBackend = true;
  backend.stdout?.on('data', data => log('Backend: ' + String(data).trim()));
  backend.stderr?.on('data', data => log('Backend error: ' + String(data).trim()));
  backend.once('error', error => log('Backend process error: ' + error.message));
  backend.once('exit', (code, signal) => {
    log('Backend exited: code=' + code + ' signal=' + signal);
    if (!shuttingDown) scheduleBackendRecovery();
  });

  if (!(await waitFor(API_PORT, '/health'))) {
    throw new Error('Lumira services did not become ready. Diagnostic log: ' + logFile);
  }
  log('Lumira backend is ready');
}

function scheduleBackendRecovery() {
  if (shuttingDown || backendRecoveryTimer) return;
  const delay = Math.min(30000, 2000 * Math.max(1, 2 ** backendRecoveryAttempts));
  backendRecoveryTimer = setTimeout(async () => {
    backendRecoveryTimer = null;
    try {
      log('Attempting backend recovery, attempt ' + (backendRecoveryAttempts + 1));
      await ensureBackend();
      backendRecoveryAttempts = 0;
      log('Backend recovery succeeded');
    } catch (error) {
      backendRecoveryAttempts += 1;
      log('Backend recovery failed: ' + (error.message || String(error)));
      scheduleBackendRecovery();
    }
  }, delay);
}

function getOllamaManager() {
  if (!ollamaManager) {
    ollamaManager = createOllamaManager({
      statePath: path.join(logDir, 'ollama-manager.json'),
      log: message => log(message),
    });
  }
  return ollamaManager;
}

function sendJson(res, status, body) {
  const payload = JSON.stringify(body);
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(payload);
}

function readRequestBody(req, limit = 65536) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', chunk => {
      body += chunk;
      if (body.length > limit) { reject(new Error('Request body too large')); req.destroy(); }
    });
    req.on('end', () => {
      if (!body) { resolve({}); return; }
      try { resolve(JSON.parse(body)); } catch { reject(new Error('Invalid JSON body')); }
    });
    req.on('error', reject);
  });
}

async function handleOllamaApi(req, res, url) {
  const manager = getOllamaManager();
  const route = url.pathname;
  try {
    if (req.method === 'GET' && route === '/local-ollama/status') {
      return sendJson(res, 200, await manager.refresh());
    }
    if (req.method === 'POST') {
      const body = await readRequestBody(req);
      if (route === '/local-ollama/mode') {
        return sendJson(res, 200, await manager.setMode(String(body.mode || '')));
      }
      if (route === '/local-ollama/start') {
        return sendJson(res, 200, await manager.start());
      }
      if (route === '/local-ollama/stop') {
        return sendJson(res, 200, await manager.stop({ confirmed: body.confirmed === true }));
      }
      if (route === '/local-ollama/restart') {
        return sendJson(res, 200, await manager.restart({ confirmed: body.confirmed === true }));
      }
      if (route === '/local-ollama/retry') {
        return sendJson(res, 200, await manager.start());
      }
    }
    return sendJson(res, 404, { success: false, code: 'not_found' });
  } catch (error) {
    return sendJson(res, 500, { success: false, code: 'manager_error', detail: String((error && error.message) || error) });
  }
}

function mime(file) {
  const ext = path.extname(file).toLowerCase();
  return ({'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.ico':'image/x-icon','.woff2':'font/woff2'})[ext] || 'application/octet-stream';
}

function startServer() {
  if (server) return Promise.resolve();
  if (!fs.existsSync(path.join(uiRoot, 'index.html'))) throw new Error('Lumira interface files are missing.');

  server = http.createServer((req, res) => {
    const url = new URL(req.url || '/', 'http://127.0.0.1');
    if (url.pathname.startsWith('/local-ollama/')) {
      handleOllamaApi(req, res, url).catch(error => {
        log('Ollama manager request failed: ' + (error && error.message ? error.message : String(error)));
        if (!res.headersSent) sendJson(res, 500, { success: false, code: 'manager_error' });
        else res.end();
      });
      return;
    }
    if (url.pathname === '/local-build-info' && (req.method || 'GET') === 'GET') {
      let info = {};
      try { info = JSON.parse(fs.readFileSync(path.join(uiRoot, 'build-info.json'), 'utf8')); } catch {}
      sendJson(res, 200, {
        ...info,
        appVersion: app.getVersion(),
        packaged: isPackaged,
        installPath: isPackaged ? path.dirname(process.execPath) : __dirname,
      });
      return;
    }
    if (proxyApiRequest(req, res)) return;

    let requested = '/index.html';
    try { if (url.pathname !== '/') requested = decodeURIComponent(url.pathname); } catch {}
    const root = path.resolve(uiRoot);
    let target = path.resolve(root, '.' + requested);
    if (!target.startsWith(root + path.sep) || !fs.existsSync(target) || fs.statSync(target).isDirectory()) target = path.join(root, 'index.html');

    fs.readFile(target, (error, data) => {
      if (error) { res.writeHead(500); res.end('Lumira interface unavailable.'); return; }
      res.writeHead(200, {'Content-Type': mime(target), 'Cache-Control':'no-cache'});
      res.end(data);
    });
  });

  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(APP_PORT, '127.0.0.1', () => {
      server.off('error', reject);
      resolve();
    });
  });
}

function createSplash() {
  const splash = new BrowserWindow({
    width: 480, height: 300, frame: false, transparent: false,
    resizable: false, movable: true, alwaysOnTop: true, center: true,
    backgroundColor: '#030812',
    webPreferences: { contextIsolation: true, nodeIntegration: false }
  });
  const html = '<!doctype html><html><body style="margin:0;background:#030812;color:#eef4ff;font-family:Segoe UI,Arial;display:flex;align-items:center;justify-content:center;height:100vh"><div style="text-align:center"><div style="font-size:44px;font-weight:700;letter-spacing:2px">LUMIRA</div><div style="margin-top:20px;color:#9fb2d0;font-size:15px">Starting your personal AI...</div><div style="margin:28px auto 0;width:220px;height:3px;background:#16233a;border-radius:4px;overflow:hidden"><div style="width:45%;height:100%;background:#7ea7ff;animation:l 1.2s infinite alternate"></div></div></div><style>@keyframes l{to{transform:translateX(120px)}}</style></body></html>';
  splash.loadURL('data:text/html;charset=UTF-8,' + encodeURIComponent(html));
  return splash;
}

async function launch() {
  const splash = createSplash();
  let win = null;
  try {
    const ollama = await getOllamaManager().autoEnsure();
    log('Local Ollama startup: ' + ollama.state);
    await ensureBackend();
    await startServer();
    getOllamaManager().startMonitor();
    if (['not_installed', 'model_missing', 'launch_failed', 'startup_timeout'].includes(ollama.state)) {
      log('Local chat may be unavailable; Ollama readiness not confirmed.');
    }

    win = new BrowserWindow({
      width: 1440, height: 900, minWidth: 1000, minHeight: 700,
      title: 'Lumira', autoHideMenuBar: true, backgroundColor: '#030812', show: false,
      webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
    });
    win.once('ready-to-show', () => {
      if (!win.isDestroyed()) win.show();
      if (!splash.isDestroyed()) splash.close();
    });
    await win.loadURL('http://127.0.0.1:' + APP_PORT);
  } catch (error) {
    log('Startup failure: ' + (error.stack || error.message || String(error)));
    if (win && !win.isDestroyed()) win.destroy();
    if (!splash.isDestroyed()) splash.close();
    dialog.showErrorBox('Lumira could not start', (error.message || String(error)) + '\n\nLumira saved startup details to:\n' + logFile);
    app.quit();
  }
}

function stop(child) {
  if (!child || child.exitCode != null || child.signalCode != null) return Promise.resolve(true);
  return new Promise(resolve => {
    let settled = false;
    let timer;
    const finish = stopped => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      child.removeListener('exit', onExit);
      resolve(stopped);
    };
    const onExit = () => finish(true);
    child.once('exit', onExit);
    timer = setTimeout(() => finish(child.exitCode != null || child.signalCode != null), 5000);

    if (process.platform === 'win32' && Number.isInteger(child.pid) && child.pid > 0) {
      execFile('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, timeout: 4000 }, error => {
        if (error && child.exitCode == null && child.signalCode == null) {
          try { child.kill(); } catch {}
        }
      });
    } else {
      try { child.kill('SIGTERM'); } catch { finish(false); }
    }
  });
}

async function closeOwnedServices() {
  shuttingDown = true;
  if (backendRecoveryTimer) {
    clearTimeout(backendRecoveryTimer);
    backendRecoveryTimer = null;
  }

  if (server) {
    const activeServer = server;
    server = null;
    await Promise.race([
      new Promise(resolve => activeServer.close(() => resolve())),
      new Promise(resolve => setTimeout(resolve, 1500)),
    ]);
  }

  if (ownsBackend) {
    const stopped = await stop(backend);
    log('Lumira-owned backend shutdown: ' + (stopped ? 'stopped' : 'timeout'));
    backend = null;
    ownsBackend = false;
  }

  // Stop only an Ollama process started by this Lumira instance.
  // A server already running before launch may belong to another app/session.
  if (ollamaManager) ollamaManager.dispose();
  const provider = await shutdownOllama({ log });
  log('Local Ollama shutdown: ' + provider.state);
}

app.whenReady().then(launch);
app.on('window-all-closed', () => app.quit());
app.on('before-quit', event => {
  if (allowQuitAfterShutdown) return;
  event.preventDefault();
  if (shutdownPromise) return;

  shutdownPromise = closeOwnedServices()
    .catch(error => {
      log('Shutdown cleanup failed: ' + (error && error.message ? error.message : String(error)));
    })
    .finally(() => {
      allowQuitAfterShutdown = true;
      app.quit();
    });
});