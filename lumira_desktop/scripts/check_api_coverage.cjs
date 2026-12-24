const { isApiRequest } = require('../electron-api-proxy.cjs');
const fs = require('fs'), path = require('path');
const bases = {
  v9Insights: '/v9-insights', v9Creation: '/v9-creation', v9Assurance: '/v9-assurance',
  v9Tools: '/v9-tools', v9Portfolio: '/v9-portfolio', v9Skills: '/v9-skills', v9Trace: '/v9-trace',
  projectWorkshop: '/project-workshop', localVoiceDevice: '/local-voice-device',
  desktopTools: '/desktop-tools', milestoneStudio: '/milestone-studio', localWorkbench: '/local-workbench',
};
const bad = new Set();
function walk(d) {
  for (const f of fs.readdirSync(d)) {
    const p = path.join(d, f);
    const st = fs.statSync(p);
    if (st.isDirectory()) { walk(p); continue; }
    if (!/\.(ts|tsx)$/.test(f)) continue;
    const c = fs.readFileSync(p, 'utf8');
    for (const [fn, base] of Object.entries(bases)) {
      const re = new RegExp(fn + "\\(\\s*[\"'`]([^\"'`]+)", 'g');
      let m;
      while ((m = re.exec(c))) {
        const sub = m[1].split('?')[0];
        if (sub.includes('${')) continue;
        const full = base + sub;
        for (const meth of ['GET', 'POST', 'PATCH', 'DELETE', 'PUT']) {
          if (!isApiRequest(full, meth)) bad.add(meth + ' ' + full);
        }
      }
    }
  }
}
walk(path.join(__dirname, '..', 'src'));
console.log([...bad].sort().join('\n') || 'all covered');
