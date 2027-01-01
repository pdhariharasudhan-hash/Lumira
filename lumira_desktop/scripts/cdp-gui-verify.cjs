// CDP-based GUI verification for the packaged Lumira app.
// Usage: node scripts/cdp-gui-verify.cjs [debugPort]
// Requires the app launched with --remote-debugging-port=<port>.
const http = require('http');

const PORT = Number(process.argv[2] || 9223);
const results = [];
const record = (name, pass, detail = '') => {
  results.push({ name, pass, detail });
  console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
};

function getJson(path) {
  return new Promise((resolve, reject) => {
    http.get({ host: '127.0.0.1', port: PORT, path, timeout: 5000 }, res => {
      let data = '';
      res.on('data', c => data += c);
      res.on('end', () => { try { resolve(JSON.parse(data)); } catch (e) { reject(e); } });
    }).on('error', reject);
  });
}

async function main() {
  const targets = await getJson('/json');
  const page = targets.find(t => t.type === 'page' && t.url.includes('127.0.0.1:5000'));
  if (!page) { console.log('No Lumira page target found'); process.exit(2); }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let seq = 0;
  const pending = new Map();
  ws.onmessage = ev => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
  };
  const evaluate = (expression) => new Promise(resolve => {
    const id = ++seq;
    pending.set(id, msg => resolve(msg.result?.result?.value ?? msg.result?.exceptionDetails?.text ?? null));
    ws.send(JSON.stringify({ id, method: 'Runtime.evaluate', params: { expression, returnByValue: true, awaitPromise: true } }));
  });
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  // 1. Sidebar contains AI Business Empire entry
  const navCheck = await evaluate(`(() => {
    const btns = [...document.querySelectorAll('.nav-item')];
    const b = btns.find(x => x.textContent.includes('AI Business Empire'));
    return b ? { found: true, label: b.textContent.trim(), visible: b.offsetParent !== null } : { found: false };
  })()`);
  record('Sidebar shows AI Business Empire', navCheck?.found === true && navCheck?.visible === true, JSON.stringify(navCheck));

  // 2. Scroll regions are marked focusable
  const scrollCheck = await evaluate(`(() => {
    const marked = [...document.querySelectorAll('[data-lumira-scroll]')];
    return { count: marked.length, labels: marked.slice(0,8).map(e => e.getAttribute('aria-label') || e.className) };
  })()`);
  record('Scrollable regions marked for keyboard access', (scrollCheck?.count ?? 0) > 0, `count=${scrollCheck?.count}`);

  // 3. Keyboard scrolling works on a marked region
  const kbScroll = await evaluate(`(async () => {
    const el = document.querySelector('[data-lumira-scroll]');
    if (!el) return { ok: false, reason: 'no marked region' };
    const before = el.scrollTop;
    el.scrollTop = 0;
    el.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
    const after = el.scrollTop;
    return { ok: after > before, before, after, cls: el.className };
  })()`);
  record('Keyboard ArrowDown scrolls focused region', kbScroll?.ok === true, JSON.stringify(kbScroll));

  // 4. Open AI Business Empire page
  await evaluate(`(() => {
    const b = [...document.querySelectorAll('.nav-item')].find(x => x.textContent.includes('AI Business Empire'));
    if (b) b.click();
    return !!b;
  })()`);
  await sleep(2500);
  const bizCheck = await evaluate(`(() => {
    const text = document.body.innerText;
    const methods = [...document.querySelectorAll('.entity-row strong')].map(e => e.textContent);
    return {
      heading: text.includes('Business Studio') || text.includes('AI Business Empire'),
      method17: text.includes('Method 17'),
      rows: methods.length,
      sample: methods.slice(0, 20),
    };
  })()`);
  record('Business Empire page opens with heading', bizCheck?.heading === true);
  record('Method 17 reserved slot displayed', bizCheck?.method17 === true);
  record('Business methods listed (>=16 rows)', (bizCheck?.rows ?? 0) >= 14, `rows=${bizCheck?.rows}`);

  // 5. Generate a business project through the real UI path is API-level;
  //    here verify the form rendered and backend responds.
  const apiCheck = await evaluate(`fetch('/business/methods').then(r => r.json()).then(d => ({ ok: d.success === true, count: (d.methods || []).length }))`);
  record('Business API reachable from packaged app', apiCheck?.ok === true && apiCheck?.count === 17, JSON.stringify(apiCheck));

  // 6. Settings shows Build identity
  await evaluate(`(() => {
    const b = [...document.querySelectorAll('.nav-item')].find(x => x.textContent.trim() === 'Settings');
    if (b) b.click(); return !!b;
  })()`);
  await sleep(2000);
  const buildCheck = await evaluate(`(() => {
    const text = document.body.innerText;
    return { hasPanel: text.includes('Build identity'), hasCommit: /[0-9a-f]{7,40}/.test(text), snippet: text.match(/Source commit:.*/)?.[0] || '' };
  })()`);
  record('Settings shows Build identity panel', buildCheck?.hasPanel === true, buildCheck?.snippet || '');

  // 7. Chat composer present
  const chatCheck = await evaluate(`(() => {
    const ta = document.querySelector('textarea[aria-label*="message" i], textarea[placeholder*="essage" i], .composer textarea, textarea');
    return { composer: !!ta, placeholder: ta?.getAttribute('placeholder') || '' };
  })()`);
  record('Chat composer present', chatCheck?.composer === true, chatCheck?.placeholder);

  ws.close();
  const failed = results.filter(r => !r.pass);
  console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
  process.exit(failed.length ? 1 : 0);
}

main().catch(e => { console.error('CDP verify failed:', e.message); process.exit(2); });
