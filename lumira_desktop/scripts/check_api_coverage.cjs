const { isApiRequest } = require('../electron-api-proxy.cjs');
const fs = require('fs'), path = require('path');
const bases = {
  v9Insights: '/v9-insights', v9Creation: '/v9-creation', v9Assurance: '/v9-assurance',
  v9Tools: '/v9-tools', v9Portfolio: '/v9-portfolio', v9Skills: '/v9-skills', v9Trace: '/v9-trace',
  projectWorkshop: '/project-workshop', localVoiceDevice: '/local-voice-device',
  desktopTools: '/desktop-tools', milestoneStudio: '/milestone-studio', localWorkbench: '/local-workbench',
};
const METHODS = ['GET', 'POST', 'PATCH', 'DELETE', 'PUT'];
const bad = new Set();
function walk(d) {
  for (const f of fs.readdirSync(d)) {
    const p = path.join(d, f);
    const st = fs.statSync(p);
    if (st.isDirectory()) { walk(p); continue; }
    if (!/\.(ts|tsx)$/.test(f)) continue;
    const c = fs.readFileSync(p, 'utf8');
    for (const [fn, base] of Object.entries(bases)) {
      // Capture the path literal plus an optional literal method argument,
      // e.g. v9Tools('/x', 'POST', data). Helpers default to GET.
      const re = new RegExp(
        fn + "\\(\\s*[\"'`]([^\"'`]+)[\"'`]\\s*(?:,\\s*[\"'`](GET|POST|PATCH|DELETE|PUT)[\"'`])?",
        'g'
      );
      let m;
      while ((m = re.exec(c))) {
        const sub = m[1].split('?')[0];
        // Skip template fragments and string-concatenation prefixes; a
        // literal ending in '/' is an incomplete path, not a real route.
        if (sub.includes('${') || sub === '' || sub.endsWith('/')) continue;
        const full = base + sub;
        // Helpers default to GET when no literal method argument is given.
        const methods = m[2] ? [m[2]] : ['GET'];
        for (const meth of methods) {
          if (!isApiRequest(full, meth)) bad.add(meth + ' ' + full);
        }
      }
    }
  }
}
walk(path.join(__dirname, '..', 'src'));
console.log([...bad].sort().join('\n') || 'all covered');
process.exit(bad.size ? 1 : 0);
