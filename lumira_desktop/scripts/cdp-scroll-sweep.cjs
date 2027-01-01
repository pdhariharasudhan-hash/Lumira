// Sweeps every sidebar workspace via CDP, verifying scroll regions get marked
// and keyboard scrolling works on each page. Requires --remote-debugging-port.
const http = require('http');
const PORT = Number(process.argv[2] || 9223);

function getJson(path) {
  return new Promise((resolve, reject) => {
    http.get({ host: '127.0.0.1', port: PORT, path, timeout: 5000 }, res => {
      let d = ''; res.on('data', c => d += c);
      res.on('end', () => { try { resolve(JSON.parse(d)); } catch (e) { reject(e); } });
    }).on('error', reject);
  });
}

async function main() {
  const targets = await getJson('/json');
  const page = targets.find(t => t.type === 'page' && t.url.includes('127.0.0.1:5000'));
  if (!page) { console.log('No page target'); process.exit(2); }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let seq = 0; const pending = new Map();
  ws.onmessage = ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  };
  const evaluate = expr => new Promise(resolve => {
    const id = ++seq;
    pending.set(id, m => resolve(m.result?.result?.value ?? null));
    ws.send(JSON.stringify({ id, method: 'Runtime.evaluate', params: { expression: expr, returnByValue: true, awaitPromise: true } }));
  });
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  const pages = await evaluate(`(() => [...document.querySelectorAll('.nav-item')].map(b => b.textContent.trim()))()`);
  console.log('Sidebar entries:', JSON.stringify(pages));

  const results = [];
  for (const label of pages) {
    const clicked = await evaluate(`(() => {
      const b = [...document.querySelectorAll('.nav-item')].find(x => x.textContent.trim() === ${JSON.stringify(label)});
      if (!b) return false; b.click(); return true;
    })()`);
    if (!clicked) { results.push({ label, ok: false, why: 'nav item not found' }); continue; }
    await sleep(1800);
    const r = await evaluate(`(async () => {
      const marked = [...document.querySelectorAll('[data-lumira-scroll]')];
      // try keyboard scroll on the largest marked region
      let kb = null;
      const el = marked.sort((a,b) => b.scrollHeight - a.scrollHeight)[0];
      if (el) {
        el.scrollTop = 0; el.focus?.();
        el.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
        await new Promise(r => setTimeout(r, 60));
        kb = el.scrollTop > 0;
      }
      const overflowing = [...document.querySelectorAll('.workspace-shell *')].filter(e =>
        e.scrollHeight > e.clientHeight + 4 && e.clientHeight > 40 &&
        /(auto|scroll)/.test(getComputedStyle(e).overflowY)).length;
      return { marked: marked.length, kbScroll: kb, overflowingUnmarked: Math.max(0, overflowing - marked.length) };
    })()`);
    const ok = r && r.marked > 0 && r.kbScroll === true;
    results.push({ label, ok, ...r });
    console.log(`${ok ? 'PASS' : 'WARN'}  ${label} — marked=${r?.marked} kbScroll=${r?.kbScroll} unmarkedOverflow=${r?.overflowingUnmarked}`);
  }
  const bad = results.filter(r => !r.ok);
  console.log(`\n${results.length - bad.length}/${results.length} workspaces scroll-verified`);
  ws.close();
  process.exit(0);
}
main().catch(e => { console.error(e); process.exit(2); });
